#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rotinas de escrituracao: modelos de lancamento recorrente, encerramento de
exercicio e conciliacao bancaria.
"""
import csv, io, os, re, sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from escrituracao import (ErroEscrituracao, ESCRITURADO, agora, brl, cent,   # noqa: E402
                          config, grava_lancamento, reais, registrar)


# =========================================================== modelos
# As partidas de um modelo tem formula em vez de valor fixo:
#   vazio ou 'valor'  -> o proprio valor informado ao aplicar
#   'valor * 0,08'    -> percentual ou fracao desse valor
#   'resto'           -> o que falta para o lancamento fechar
FORMULA = re.compile(r'^\s*valor\s*(?:([*/])\s*([\d.,]+)\s*)?$', re.I)


def calcula(formula, base_cent):
    """Resolve a formula de uma partida do modelo, em centavos."""
    f = (formula or '').strip()
    if f.lower() == 'resto':
        return None                                    # resolvido depois
    if not f:
        return base_cent                               # em branco é o próprio valor
    m = FORMULA.match(f)
    if not m:
        raise ErroEscrituracao(f'Fórmula não reconhecida: {formula}')
    op, num = m.group(1), m.group(2)
    if not op:
        return base_cent
    fator = float(num.replace('.', '').replace(',', '.')) if ',' in num else float(num)
    if op == '*':
        return int(round(base_cent * fator))
    if fator == 0:
        raise ErroEscrituracao('Divisão por zero na fórmula do modelo.')
    return int(round(base_cent / fator))


def aplica_modelo(cx, modelo_id, dados):
    """Monta um lancamento a partir do modelo e do valor informado."""
    m = cx.execute('SELECT * FROM modelo WHERE id = ?', (modelo_id,)).fetchone()
    if not m:
        raise ErroEscrituracao('Modelo não encontrado.')
    linhas = [dict(r) for r in cx.execute(
        'SELECT * FROM modelo_partida WHERE modelo_id = ? ORDER BY ordem, id', (modelo_id,))]
    if len(linhas) < 2:
        raise ErroEscrituracao('O modelo precisa de ao menos duas partidas.')

    base = cent(dados.get('valor'))
    if base <= 0:
        raise ErroEscrituracao('Informe o valor base do lançamento.')

    partidas, resto_em = [], []
    deb = cre = 0
    for i, l in enumerate(linhas):
        v = calcula(l['formula'], base)
        if v is None:
            resto_em.append(i)
            partidas.append({'conta': l['conta'], 'dc': l['dc'], 'valor': 0,
                             'texto': l['texto'] or ''})
            continue
        partidas.append({'conta': l['conta'], 'dc': l['dc'], 'valor': reais(v),
                         'texto': l['texto'] or ''})
        if l['dc'] == 'D':
            deb += v
        else:
            cre += v

    if len(resto_em) > 1:
        raise ErroEscrituracao('O modelo tem mais de uma partida com "resto"; '
                               'só uma pode fechar o lançamento.')
    if resto_em:
        i = resto_em[0]
        falta = abs(deb - cre)
        if falta == 0:
            raise ErroEscrituracao('O modelo já fecha sem a partida "resto".')
        partidas[i]['valor'] = reais(falta)
        # a partida de resto assume o lado que falta, qualquer que seja o declarado
        partidas[i]['dc'] = 'C' if deb > cre else 'D'

    return {'data': dados.get('data'), 'diario': m['diario'],
            'referencia': dados.get('referencia') or m['referencia'] or '',
            'historico': dados.get('historico') or m['historico'] or '',
            'partidas': partidas, 'estado': dados.get('estado', 'rascunho'),
            'origem': 'modelo', 'modelo_id': modelo_id}


def grava_modelo(cx, dados, modelo_id=None):
    nome = (dados.get('nome') or '').strip()
    if not nome:
        raise ErroEscrituracao('Dê um nome ao modelo.')
    diario = (dados.get('diario') or '').strip()
    if not cx.execute('SELECT 1 FROM diario WHERE codigo = ?', (diario,)).fetchone():
        raise ErroEscrituracao(f'Diário desconhecido: {diario}.')
    linhas = [p for p in (dados.get('partidas') or []) if (p.get('conta') or '').strip()]
    if len(linhas) < 2:
        raise ErroEscrituracao('O modelo precisa de ao menos duas partidas.')

    erros = []
    for i, p in enumerate(linhas, 1):
        r = cx.execute('SELECT tipo, ativa FROM conta WHERE codigo = ?',
                       (p['conta'].strip(),)).fetchone()
        if not r:
            erros.append(f'Partida {i}: a conta {p["conta"]} não existe.')
        elif r['tipo'] != 'A':
            erros.append(f'Partida {i}: a conta {p["conta"]} é sintética.')
        if (p.get('dc') or '').upper() not in ('D', 'C'):
            erros.append(f'Partida {i}: indique débito ou crédito.')
        f = (p.get('formula') or '').strip()
        if f and f.lower() != 'resto' and not FORMULA.match(f):
            erros.append(f'Partida {i}: fórmula não reconhecida — {f}')
    if sum(1 for p in linhas if (p.get('formula') or '').strip().lower() == 'resto') > 1:
        erros.append('Só uma partida pode ser "resto".')
    if erros:
        raise ErroEscrituracao(*erros)

    usuario = config(cx, 'usuario', '')
    if modelo_id:
        cx.execute("""UPDATE modelo SET nome=?, diario=?, referencia=?, historico=?, ativo=?
                      WHERE id=?""",
                   (nome, diario, (dados.get('referencia') or '').strip(),
                    (dados.get('historico') or '').strip(),
                    1 if dados.get('ativo', True) else 0, modelo_id))
        cx.execute('DELETE FROM modelo_partida WHERE modelo_id = ?', (modelo_id,))
        op = 'alterar'
    else:
        cur = cx.execute("""INSERT INTO modelo (nome, diario, referencia, historico,
                            ativo, criado_em, criado_por) VALUES (?,?,?,?,1,?,?)""",
                         (nome, diario, (dados.get('referencia') or '').strip(),
                          (dados.get('historico') or '').strip(), agora(), usuario))
        modelo_id = cur.lastrowid
        op = 'criar'

    for ordem, p in enumerate(linhas, 1):
        cx.execute("""INSERT INTO modelo_partida (modelo_id, ordem, conta, dc, formula, texto)
                      VALUES (?,?,?,?,?,?)""",
                   (modelo_id, ordem, p['conta'].strip(), p['dc'].upper(),
                    (p.get('formula') or '').strip(), (p.get('texto') or '').strip()))
    registrar(cx, op, 'modelo', nome, f'{len(linhas)} partidas')
    return modelo_id


def exclui_modelo(cx, modelo_id):
    m = cx.execute('SELECT nome FROM modelo WHERE id = ?', (modelo_id,)).fetchone()
    if not m:
        raise ErroEscrituracao('Modelo não encontrado.')
    cx.execute('DELETE FROM modelo_partida WHERE modelo_id = ?', (modelo_id,))
    cx.execute('DELETE FROM modelo WHERE id = ?', (modelo_id,))
    registrar(cx, 'excluir', 'modelo', m['nome'])
    return m['nome']


# =========================================================== encerramento
def apura_encerramento(cx, exercicio):
    """Levanta o que o encerramento vai fazer, sem gravar nada."""
    fim = f'{exercicio}-12-31'
    ini = f'{exercicio}-01-01'
    apur = config(cx, 'conta_apuracao', '4.01.01.01.01')
    acum = config(cx, 'conta_resultado_acumulado', '2.03.04.01.11')

    resultado = [dict(r) for r in cx.execute("""
        SELECT p.conta, c.descricao, ROUND(SUM(p.debito - p.credito), 2) saldo
        FROM partida p
        JOIN lancamento l ON l.id = p.lancamento_id
        LEFT JOIN conta c ON c.codigo = p.conta
        WHERE p.data BETWEEN ? AND ? AND SUBSTR(p.conta,1,1) = '3'
          AND l.estado = 'escriturado'
        GROUP BY p.conta HAVING ABS(SUM(p.debito - p.credito)) > 0.004
        ORDER BY p.conta""", (ini, fim))]

    saldo_apur = cx.execute("""
        SELECT COALESCE(ROUND(SUM(p.debito - p.credito), 2), 0) v
        FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
        WHERE p.data BETWEEN ? AND ? AND p.conta = ? AND l.estado = 'escriturado'
    """, (ini, fim, apur)).fetchone()['v']

    # o resultado do exercicio e o que as contas de resultado acumulam, com sinal trocado
    total = round(sum(r['saldo'] for r in resultado), 2)
    ja_feito = bool(cx.execute("""
        SELECT 1 FROM lancamento WHERE ano = ? AND origem = 'encerramento'
          AND estado = 'escriturado'""", (exercicio,)).fetchone())

    return {'exercicio': exercicio, 'conta_apuracao': apur,
            'conta_acumulado': acum, 'contas': resultado,
            'total_resultado': total, 'saldo_apuracao': round(saldo_apur, 2),
            'resultado_liquido': round(-(total + saldo_apur), 2),
            'ja_encerrado': ja_feito}


def encerra_exercicio(cx, exercicio, data=None, so_simular=False):
    """Zera as contas de resultado, leva a apuração ao patrimônio líquido e
    gera os saldos de abertura do exercício seguinte."""
    aberto = int(config(cx, 'exercicio_aberto', '2026'))
    if exercicio < aberto:
        raise ErroEscrituracao(
            f'O exercício de {exercicio} está encerrado e a ECD foi transmitida.')

    a = apura_encerramento(cx, exercicio)
    if a['ja_encerrado']:
        raise ErroEscrituracao(f'O exercício de {exercicio} já foi encerrado.')
    if not a['contas'] and not a['saldo_apuracao']:
        raise ErroEscrituracao(f'Não há movimento de resultado em {exercicio} para encerrar.')

    data = data or f'{exercicio}-12-31'
    apur, acum = a['conta_apuracao'], a['conta_acumulado']
    gerados = []

    # 1) transfere cada conta de resultado para a conta de apuracao
    partidas, soma = [], 0
    for r in a['contas']:
        v = cent(r['saldo'])
        soma += v
        partidas.append({'conta': r['conta'], 'dc': 'C' if v > 0 else 'D',
                         'valor': reais(abs(v)),
                         'texto': 'Transferência para apuração do resultado'})
    if partidas:
        partidas.append({'conta': apur, 'dc': 'D' if soma > 0 else 'C',
                         'valor': reais(abs(soma)),
                         'texto': 'Apuração do resultado do exercício'})
        dados = {'data': data, 'diario': 'DRE',
                 'referencia': f'Apuração do resultado de {exercicio}',
                 'historico': (f'Encerramento do exercício de {exercicio}: transferência dos '
                               f'saldos das contas de resultado para a conta de apuração '
                               f'{apur}, conforme {len(a["contas"])} contas movimentadas.'),
                 'partidas': partidas, 'estado': ESCRITURADO, 'origem': 'encerramento'}
        if not so_simular:
            _, num = grava_lancamento(cx, dados)
            gerados.append(num)
        else:
            gerados.append('(apuração)')

    # 2) leva o saldo da apuracao ao patrimonio liquido.
    # Depois da transferencia acima, a apuracao acumula o que tinha mais o
    # resultado das contas encerradas: positivo e saldo devedor (prejuizo),
    # negativo e saldo credor (lucro).
    saldo_final = cent(a['saldo_apuracao']) + soma
    if saldo_final:
        lucro = saldo_final < 0        # apuracao credora = lucro
        partidas2 = [
            {'conta': apur, 'dc': 'C' if saldo_final > 0 else 'D',
             'valor': reais(abs(saldo_final)), 'texto': 'Encerramento da apuração'},
            {'conta': acum, 'dc': 'D' if saldo_final > 0 else 'C',
             'valor': reais(abs(saldo_final)),
             'texto': 'Incorporação do resultado ao patrimônio líquido'}]
        dados2 = {'data': data, 'diario': 'DRE',
                  'referencia': f'Incorporação do resultado de {exercicio} ao patrimônio líquido',
                  'historico': (f'Encerramento do exercício de {exercicio}: transferência do '
                                f'{"lucro" if lucro else "prejuízo"} apurado, de '
                                f'R$ {brl(abs(saldo_final))}, da conta de apuração {apur} '
                                f'para {acum}.'),
                  'partidas': partidas2, 'estado': ESCRITURADO, 'origem': 'encerramento'}
        if not so_simular:
            _, num2 = grava_lancamento(cx, dados2)
            gerados.append(num2)
        else:
            gerados.append('(incorporação)')

    if so_simular:
        return {'simulacao': True, 'lancamentos': gerados,
                'resultado': reais(-saldo_final) if saldo_final else 0.0}

    # 3) abertura do exercicio seguinte
    seguinte = exercicio + 1
    cx.execute('DELETE FROM saldo_abertura WHERE exercicio = ?', (seguinte,))
    saldos = cx.execute("""
        SELECT p.conta, ROUND(SUM(p.debito - p.credito), 2) v
        FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
        WHERE p.data <= ? AND SUBSTR(p.conta,1,1) IN ('1','2') AND l.estado = 'escriturado'
        GROUP BY p.conta HAVING ABS(SUM(p.debito - p.credito)) > 0.004
    """, (f'{exercicio}-12-31',)).fetchall()
    # o acumulado inclui exercicios anteriores, entao a abertura ja vem pronta
    cx.executemany('INSERT INTO saldo_abertura VALUES (?,?,?)',
                   [(seguinte, c, v) for c, v in saldos])
    desvio = round(sum(v for _, v in saldos), 2)
    if abs(desvio) > 0.004:
        raise ErroEscrituracao(
            f'A abertura de {seguinte} não fecha: diferença de R$ {brl(cent(desvio))}.')

    cx.execute("INSERT INTO config (chave,valor) VALUES ('exercicio_aberto',?) "
               "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor", (str(seguinte),))
    registrar(cx, 'encerrar', 'exercicio', str(exercicio),
              f'lançamentos {", ".join(gerados)}; abertura de {seguinte} com {len(saldos)} contas')
    return {'exercicio': exercicio, 'lancamentos': gerados,
            'resultado': reais(-saldo_final) if saldo_final else 0.0,
            'abertura': {'exercicio': seguinte, 'contas': len(saldos)}}


# =========================================================== conciliação
def importa_extrato(cx, conta, texto, formato='csv'):
    """Le um extrato em CSV e guarda as linhas para conferencia.

    Espera colunas de data, descricao e valor, em qualquer ordem, com
    cabecalho. Aceita valor unico com sinal ou colunas separadas de
    entrada e saida.
    """
    if not cx.execute('SELECT 1 FROM conta WHERE codigo = ?', (conta,)).fetchone():
        raise ErroEscrituracao(f'A conta {conta} não existe no plano.')

    amostra = texto[:2000]
    sep = ';' if amostra.count(';') > amostra.count(',') else ','
    leitor = csv.DictReader(io.StringIO(texto), delimiter=sep)
    if not leitor.fieldnames:
        raise ErroEscrituracao('O arquivo não tem cabeçalho reconhecível.')

    def acha(*nomes):
        for campo in leitor.fieldnames:
            limpo = (campo or '').strip().lower()
            if any(n in limpo for n in nomes):
                return campo
        return None

    c_data = acha('data', 'dt')
    c_desc = acha('histor', 'descri', 'lancamento', 'lançamento', 'memo')
    c_val = acha('valor', 'montante')
    c_ent = acha('credito', 'crédito', 'entrada')
    c_sai = acha('debito', 'débito', 'saida', 'saída')
    c_doc = acha('documento', 'doc', 'numero', 'número')
    if not c_data or not (c_val or (c_ent and c_sai)):
        raise ErroEscrituracao(
            'Não encontrei as colunas de data e valor. '
            f'Colunas lidas: {", ".join(leitor.fieldnames)}.')

    def quando(s):
        s = (s or '').strip()[:10]
        for f in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%y'):
            try:
                return date.fromisoformat(
                    __import__('datetime').datetime.strptime(s, f).date().isoformat())
            except ValueError:
                continue
        return None

    linhas, ignoradas = [], 0
    for r in leitor:
        d = quando(r.get(c_data))
        if not d:
            ignoradas += 1
            continue
        if c_val:
            v = cent(r.get(c_val))
        else:
            v = cent(r.get(c_ent)) - abs(cent(r.get(c_sai)))
        if v == 0:
            ignoradas += 1
            continue
        linhas.append((conta, d.isoformat(), (r.get(c_doc) or '').strip(),
                       (r.get(c_desc) or '').strip(), reais(v), agora()))

    if not linhas:
        raise ErroEscrituracao('Nenhuma linha aproveitável no arquivo.')

    cx.executemany("""INSERT INTO extrato (conta, data, documento, descricao, valor,
                      importado_em) VALUES (?,?,?,?,?,?)""", linhas)
    registrar(cx, 'importar', 'extrato', conta, f'{len(linhas)} linhas')
    return {'importadas': len(linhas), 'ignoradas': ignoradas, 'conta': conta,
            'de': min(l[1] for l in linhas), 'ate': max(l[1] for l in linhas)}


def sugere_conciliacao(cx, conta, de, ate, tolerancia_dias=3):
    """Confronta extrato e escrituracao, propondo os pares que casam."""
    ext = [dict(r) for r in cx.execute("""
        SELECT * FROM extrato WHERE conta = ? AND data BETWEEN ? AND ?
          AND partida_id IS NULL ORDER BY data, id""", (conta, de, ate))]
    livres = [dict(r) for r in cx.execute("""
        SELECT p.id, p.data, p.debito, p.credito, l.numero, l.historico, l.referencia
        FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
        WHERE p.conta = ? AND p.data BETWEEN ? AND ? AND l.estado = 'escriturado'
          AND p.extrato_id IS NULL
        ORDER BY p.data, p.id""", (conta, de, ate))]

    usados, pares, sem_par = set(), [], []
    for e in ext:
        alvo = cent(e['valor'])
        achou = None
        for p in livres:
            if p['id'] in usados:
                continue
            v = cent(p['debito']) - cent(p['credito'])
            if v != alvo:
                continue
            dif = abs((date.fromisoformat(p['data']) - date.fromisoformat(e['data'])).days)
            if dif <= tolerancia_dias:
                achou = p
                break
        if achou:
            usados.add(achou['id'])
            pares.append({'extrato': e, 'partida': achou})
        else:
            sem_par.append(e)

    na_escrita = [p for p in livres if p['id'] not in usados]
    return {'pares': pares, 'extrato_sem_par': sem_par, 'escrituracao_sem_par': na_escrita,
            'conta': conta, 'de': de, 'ate': ate}


def concilia(cx, pares):
    """Grava o vinculo entre linha de extrato e partida."""
    n = 0
    for p in pares:
        cx.execute('UPDATE extrato SET partida_id=?, conciliado_em=?, conciliado_por=? '
                   'WHERE id=? AND partida_id IS NULL',
                   (p['partida_id'], agora(), config(cx, 'usuario', ''), p['extrato_id']))
        cx.execute('UPDATE partida SET extrato_id=? WHERE id=?',
                   (p['extrato_id'], p['partida_id']))
        n += 1
    registrar(cx, 'conciliar', 'extrato', '', f'{n} linhas')
    return n
