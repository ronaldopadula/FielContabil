#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Demonstração dos Fluxos de Caixa, pelo método direto, com a conciliação.

POR QUE O MÉTODO DIRETO
-----------------------
O CPC 03 (R2) admite os dois métodos para as atividades operacionais (item
18), e a Nota Explicativa NE2 registra que o IASB prefere e encoraja o
direto: ele mostra os recebimentos e os pagamentos brutos, em vez de partir
do lucro e ajustá-lo. O item 20A exige, de quem adota o direto, a
conciliação entre o lucro líquido e o caixa gerado nas operações -- que é,
na prática, o método indireto. As duas coisas saem daqui, uma embaixo da
outra.

COMO O SISTEMA CONSEGUE FAZER O DIRETO
--------------------------------------
Porque tem as partidas. Todo lançamento que toca uma conta de caixa tem
contrapartida, e é a contrapartida que diz em que atividade aquele dinheiro
se enquadra. O caminho é:

    para cada partida em conta marcada C (caixa e equivalentes)
        olhe as contrapartidas do mesmo lançamento
        classifique o valor pela atividade delas (O, I ou F)

Um lançamento com contrapartidas de atividades diferentes tem o valor
rateado entre elas, na proporção de cada uma.

O QUE O SISTEMA NÃO ADIVINHA
----------------------------
A marcação de cada conta. Ela é SUGERIDA pelo grupo e pelo referencial e
CONFIRMADA por quem escritura. Deduzir e seguir em frente daria uma DFC
verossímil e errada, que é o pior resultado possível numa demonstração que
vai a assembleia -- erro verossímil não é conferido por ninguém.

JUROS E DIVIDENDOS
------------------
O item 34A encoraja fortemente: juros recebidos ou pagos e dividendos
recebidos como OPERACIONAL; dividendos e juros sobre capital próprio pagos
como FINANCIAMENTO. É o padrão que a sugestão adota. Tratamento diferente
é permitido, mas o item 34A manda divulgá-lo em nota -- e o documento
avisa quando a classificação foge do padrão.

PROCEDÊNCIA
-----------
Os itens citados foram lidos na reprodução do CPC 03 (R2) publicada pelo
Banco Central no manual do COSIF. Confira no sítio do CPC antes de usar com
um cliente.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import demonstracoes as DEM                                        # noqa: E402
from escrituracao import ErroEscrituracao, registrar               # noqa: E402

CAIXA, OPERACIONAL, INVESTIMENTO, FINANCIAMENTO = 'C', 'O', 'I', 'F'
CLASSES = {
    CAIXA: 'Caixa e equivalentes de caixa',
    OPERACIONAL: 'Atividades operacionais',
    INVESTIMENTO: 'Atividades de investimento',
    FINANCIAMENTO: 'Atividades de financiamento',
}


# ------------------------------------------------------------- sugestão
# Palavras que identificam a conta pelo nome, quando o código não basta.
# Vêm dos exemplos do próprio CPC 03: itens 16 (investimento) e 17
# (financiamento).
NOMES = [
    (CAIXA, ('caixa', 'banco', 'bancos', 'numerário', 'disponível',
             'disponibilidade', 'aplicação de liquidez imediata',
             'equivalente de caixa')),
    (FINANCIAMENTO, ('empréstimo', 'financiamento', 'debênture',
                     'capital social', 'capital subscrito',
                     'ações em tesouraria', 'dividendo',
                     'juros sobre capital', 'jcp',
                     'arrendamento a pagar', 'mútuo')),
    (INVESTIMENTO, ('imobilizado', 'intangível', 'investimento',
                    'participação societária', 'máquina', 'equipamento',
                    'veículo', 'imóvel', 'edifício', 'terreno', 'software',
                    'marca', 'patente', 'depreciação acumulada',
                    'amortização acumulada')),
]

# Itens que reduzem o lucro sem tirar dinheiro do caixa -- os ajustes da
# conciliação do item 20A.
SEM_CAIXA = ('depreciação', 'amortização', 'exaustão',
             'provisão para contingência', 'provisão para perda',
             'provisão para devedores', 'provisão para crédito',
             'perda estimada', 'impairment', 'equivalência patrimonial',
             'variação cambial não realizada', 'ajuste a valor presente')

# "Provisão para IRPJ" e "Provisão para CSLL" são o nome brasileiro da
# despesa do tributo, não um item sem efeito caixa: ela vira passivo e é
# paga. Tratá-la como ajuste faria a conciliação somar duas vezes.
NAO_E_SEM_CAIXA = ('irpj', 'csll', 'imposto de renda',
                   'contribuição social', 'tributo')


def _sem_acento(t):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', (t or '').lower())
                   if unicodedata.category(c) != 'Mn')


def sugere(conta):
    """A classificação provável de uma conta. Sugestão, não veredito.

    A ordem importa: o nome ganha do grupo, porque "Empréstimos a Pagar"
    dentro do passivo circulante é financiamento, e o grupo sozinho diria
    operacional.
    """
    cod = conta.get('codigo') or ''
    nome = _sem_acento(conta.get('descricao'))
    sem_caixa = (any(_sem_acento(t) in nome for t in SEM_CAIXA)
                 and not any(_sem_acento(t) in nome
                             for t in NAO_E_SEM_CAIXA))
    # Só conta de RESULTADO entra como ajuste da conciliação. A depreciação
    # acumulada é patrimonial: marcá-la somaria o mesmo ajuste duas vezes.
    if not cod.startswith('3'):
        sem_caixa = False

    for classe, termos in NOMES:
        if any(_sem_acento(t) in nome for t in termos):
            # depreciação acumulada é redutora do imobilizado, mas o que
            # importa para a DFC é que a despesa não afeta caixa
            return classe, sem_caixa

    g = cod[:1]
    if g == '1':
        # circulante operacional; não circulante é investimento
        return (OPERACIONAL if cod.startswith('1.01') else INVESTIMENTO,
                sem_caixa)
    if g == '2':
        if cod.startswith('2.03'):
            return FINANCIAMENTO, sem_caixa
        return OPERACIONAL, sem_caixa
    if g in ('3', '4'):
        # resultado: operacional por padrão, inclusive juros (item 34A)
        return OPERACIONAL, sem_caixa
    return '', sem_caixa


def tem_colunas(cx):
    """A base já conhece a classificação de fluxo?

    Base criada antes desta funcionalidade não tem as colunas. Consultar o
    que não existe derrubaria a tela inteira de quem abre Rotinas -- e
    quem abre Rotinas numa base antiga tem direito a ver o sistema, não um
    erro de SQL.
    """
    cols = {r[1] for r in cx.execute('PRAGMA table_info(conta)')}
    return 'fluxo' in cols and 'sem_caixa' in cols


def prepara(cx):
    """Acrescenta as colunas da classificação. Pode rodar duas vezes."""
    cols = {r[1] for r in cx.execute('PRAGMA table_info(conta)')}
    if 'fluxo' not in cols:
        cx.execute("ALTER TABLE conta ADD COLUMN fluxo TEXT NOT NULL "
                   "DEFAULT ''")
    if 'sem_caixa' not in cols:
        cx.execute('ALTER TABLE conta ADD COLUMN sem_caixa INTEGER NOT NULL '
                   'DEFAULT 0')


def sugestoes(cx):
    """Toda conta analítica com a classificação que o sistema propõe."""
    if not tem_colunas(cx):
        return []
    saida = []
    for r in cx.execute(
            'SELECT codigo, descricao, tipo, fluxo, sem_caixa'
            "  FROM conta WHERE tipo = 'A' ORDER BY codigo"):
        c = dict(r)
        prop, sem = sugere(c)
        c['sugestao'] = prop
        c['sugestao_sem_caixa'] = 1 if sem else 0
        saida.append(c)
    return saida


def aplica_sugestoes(cx, so_vazias=True):
    """Grava a sugestão nas contas. Por padrão só nas ainda não marcadas."""
    prepara(cx)
    n = 0
    for c in sugestoes(cx):
        if so_vazias and c['fluxo']:
            continue
        if not c['sugestao']:
            continue
        cx.execute('UPDATE conta SET fluxo = ?, sem_caixa = ?'
                   ' WHERE codigo = ?',
                   (c['sugestao'], c['sugestao_sem_caixa'], c['codigo']))
        n += 1
    if n:
        registrar(cx, 'alterar', 'conta', '(classificação de fluxo)',
                  f'{n} conta(s) classificadas pela sugestão do sistema')
    return n


def classifica(cx, codigo, fluxo, sem_caixa=None):
    """Marca uma conta. Quem decide é quem escritura."""
    prepara(cx)
    if fluxo and fluxo not in CLASSES:
        raise ErroEscrituracao(f'Classificação desconhecida: {fluxo}.')
    r = cx.execute('SELECT codigo, tipo FROM conta WHERE codigo = ?',
                   (codigo,)).fetchone()
    if not r:
        raise ErroEscrituracao(f'A conta {codigo} não existe.')
    if r['tipo'] != 'A':
        raise ErroEscrituracao(
            f'{codigo} é conta sintética. A classificação é das analíticas, '
            'que são as que recebem lançamento.')
    if sem_caixa is None:
        cx.execute('UPDATE conta SET fluxo = ? WHERE codigo = ?',
                   (fluxo, codigo))
    else:
        cx.execute('UPDATE conta SET fluxo = ?, sem_caixa = ? '
                   ' WHERE codigo = ?', (fluxo, 1 if sem_caixa else 0, codigo))
    registrar(cx, 'alterar', 'conta', codigo,
              f'fluxo = {fluxo or "(sem)"}'
              + ('' if sem_caixa is None
                 else f', sem efeito caixa = {"sim" if sem_caixa else "não"}'))


# ------------------------------------------------------------ conferência
def confere(cx, exercicio, de, ate):
    """O que impede a DFC de ser calculada."""
    faltas = []
    if not tem_colunas(cx):
        return ['Esta base ainda não tem a classificação de fluxo das '
                'contas. Ela é criada na primeira vez que você classificar '
                'uma conta, em Rotinas → Fluxos de caixa.']
    caixas = [r['codigo'] for r in cx.execute(
        "SELECT codigo FROM conta WHERE tipo = 'A' AND fluxo = ?", (CAIXA,))]
    if not caixas:
        faltas.append(
            'Nenhuma conta marcada como caixa e equivalentes. Sem saber '
            'quais contas são o caixa, não há fluxo de caixa a demonstrar.')

    # contas que MOVIMENTARAM no período e não estão classificadas
    sem = [r['conta'] for r in cx.execute(
        '  SELECT DISTINCT p.conta'
        '    FROM partida p JOIN lancamento l ON l.id = p.lancamento_id'
        "   WHERE l.estado = 'escriturado' AND p.data >= ? AND p.data <= ?"
        '     AND EXISTS (SELECT 1 FROM conta c WHERE c.codigo = p.conta'
        "                  AND (c.fluxo IS NULL OR c.fluxo = ''))"
        '   ORDER BY p.conta', (de, ate))]
    if sem:
        amostra = ', '.join(sem[:6]) + ('…' if len(sem) > 6 else '')
        faltas.append(
            f'{len(sem)} conta(s) com movimento no período ainda não têm '
            f'classificação de fluxo: {amostra}. Classifique em Rotinas, '
            'na aba dos fluxos de caixa — o sistema sugere e você confirma.')
    return faltas


def fora_do_padrao(cx):
    """Ver abaixo. Devolve vazio em base que não tem a classificação."""
    """Classificações que o item 34A manda divulgar em nota.

    O item encoraja juros recebidos e pagos e dividendos recebidos como
    operacional, e dividendos e JCP pagos como financiamento. Quem escolhe
    diferente pode -- mas tem de dizer.
    """
    avisos = []
    if not tem_colunas(cx):
        return avisos
    for r in cx.execute("SELECT codigo, descricao, fluxo FROM conta "
                        " WHERE tipo = 'A' AND fluxo <> ''"):
        nome = _sem_acento(r['descricao'])
        if ('juro' in nome or 'dividendo' in nome) and 'receb' in nome \
                and r['fluxo'] != OPERACIONAL:
            avisos.append(f'{r["codigo"]} {r["descricao"]}: classificada '
                          f'como {CLASSES[r["fluxo"]].lower()}, e o item 34A '
                          'encoraja operacional.')
        if ('dividendo' in nome or 'capital proprio' in nome) \
                and 'pag' in nome and r['fluxo'] != FINANCIAMENTO:
            avisos.append(f'{r["codigo"]} {r["descricao"]}: classificada '
                          f'como {CLASSES[r["fluxo"]].lower()}, e o item 34A '
                          'encoraja financiamento.')
    return avisos


# --------------------------------------------------------- método direto
def _movimentos_de_caixa(cx, de, ate):
    """Cada partida que entrou ou saiu do caixa, com a sua contrapartida.

    O valor é rateado quando o lançamento tem contrapartidas de atividades
    diferentes -- é o que acontece quando um pagamento quita fornecedor e
    juros no mesmo lançamento.
    """
    caixas = {r['codigo'] for r in cx.execute(
        "SELECT codigo FROM conta WHERE tipo = 'A' AND fluxo = ?", (CAIXA,))}
    if not caixas:
        return []

    marcas = ','.join('?' * len(caixas))
    lancs = {}
    for r in cx.execute(
            '  SELECT p.lancamento_id, p.conta, p.debito, p.credito,'
            '         p.data, l.numero, l.historico, l.referencia,'
            '         c.descricao, COALESCE(c.fluxo, \'\') fluxo'
            '    FROM partida p'
            '    JOIN lancamento l ON l.id = p.lancamento_id'
            '    LEFT JOIN conta c ON c.codigo = p.conta'
            "   WHERE l.estado = 'escriturado'"
            '     AND p.data >= ? AND p.data <= ?'
            '     AND EXISTS (SELECT 1 FROM partida q'
            f'                  WHERE q.lancamento_id = p.lancamento_id'
            f'                    AND q.conta IN ({marcas}))'
            '   ORDER BY p.data, p.id', [de, ate] + sorted(caixas)):
        lancs.setdefault(r['lancamento_id'], []).append(dict(r))

    movimentos = []
    for lid, partidas in lancs.items():
        do_caixa = [p for p in partidas if p['conta'] in caixas]
        outras = [p for p in partidas if p['conta'] not in caixas]
        # transferência entre contas de caixa não é fluxo: o dinheiro não
        # saiu do caixa, só mudou de lugar dentro dele
        if not outras:
            continue
        entrada = sum((p['debito'] or 0) - (p['credito'] or 0)
                      for p in do_caixa)
        if abs(entrada) < 0.005:
            continue

        # Só as contrapartidas de SINAL OPOSTO ao caixa explicam o que
        # entrou ou saiu dele. Numa integralização de capital feita parte
        # em dinheiro e parte em bens -- D Banco, D Máquinas, C Capital --
        # a entrada de caixa é explicada pelo crédito em Capital; as
        # máquinas entraram sem passar pelo caixa. Ratear por todas as
        # contrapartidas, como esta função fazia antes, punha a compra de
        # máquinas na DFC como se tivesse entrado dinheiro por ela.
        explicam = [o for o in outras
                    if ((o['credito'] or 0) > 0) == (entrada > 0)]
        if not explicam:
            explicam = outras
        total = sum(abs((o['debito'] or 0) - (o['credito'] or 0))
                    for o in explicam) or 1.0
        for o in explicam:
            peso = abs((o['debito'] or 0) - (o['credito'] or 0)) / total
            movimentos.append({
                'data': o['data'], 'numero': o['numero'],
                'conta': o['conta'], 'descricao': o['descricao'] or '',
                'fluxo': o['fluxo'],
                'historico': o['historico'] or o['referencia'] or '',
                'valor': round(entrada * peso, 2)})
    return movimentos


def sem_caixa_relevantes(cx, de, ate):
    """Transações de investimento e financiamento que não usaram caixa.

    O item 43 do CPC 03 (R2) manda excluí-las da demonstração e divulgá-las
    em nota: integralização de capital em bens, aquisição por arrendamento,
    conversão de dívida em capital. Elas não aparecem na DFC justamente
    porque não houve fluxo -- e é por isso que alguém precisa ser avisado
    de que existiram.

    O que NÃO é isto, e por que fica de fora: depreciação (não é transação,
    é ajuste, e já entra na conciliação) e o encerramento do exercício (a
    incorporação do resultado ao patrimônio líquido não é operação com
    terceiro). Ambos tocam contas de investimento e financiamento, e uma
    primeira versão desta função os listou como se fossem -- e deixou
    passar o caso de verdade, a integralização em bens.
    """
    caixas = {r['codigo'] for r in cx.execute(
        "SELECT codigo FROM conta WHERE tipo = 'A' AND fluxo = ?", (CAIXA,))}
    estrutural = (INVESTIMENTO, FINANCIAMENTO)
    lancs = {}
    for r in cx.execute(
            '  SELECT p.lancamento_id, p.conta, p.debito, p.credito,'
            '         p.data, l.numero, l.historico, l.origem,'
            "         COALESCE(c.fluxo, '') fluxo, c.sem_caixa,"
            '         c.descricao'
            '    FROM partida p'
            '    JOIN lancamento l ON l.id = p.lancamento_id'
            '    LEFT JOIN conta c ON c.codigo = p.conta'
            "   WHERE l.estado = 'escriturado' AND l.origem <> 'encerramento'"
            '     AND p.data >= ? AND p.data <= ?'
            '   ORDER BY p.data, p.id', (de, ate)):
        lancs.setdefault(r['lancamento_id'], []).append(dict(r))

    achados = []
    for partidas in lancs.values():
        do_caixa = [p for p in partidas if p['conta'] in caixas]
        entrada = sum((p['debito'] or 0) - (p['credito'] or 0)
                      for p in do_caixa)
        # Lançamento com item sem efeito caixa é ajuste, não transação com
        # terceiro: a depreciação credita o imobilizado e não é aquisição
        # de nada.
        if any(p['sem_caixa'] for p in partidas):
            continue
        estruturais = [p for p in partidas
                       if p['conta'] not in caixas
                       and p['fluxo'] in estrutural]
        if not estruturais:
            continue
        for p in estruturais:
            valor = (p['debito'] or 0) - (p['credito'] or 0)
            if abs(valor) < 0.005:
                continue
            # A partida de sinal OPOSTO ao do caixa é a que o explica: ela
            # passou por ele. A de MESMO sinal não passou -- é essa que o
            # item 43 quer ver divulgada.
            if do_caixa and ((p['credito'] or 0) > 0) == (entrada > 0):
                continue
            achados.append({'data': p['data'], 'numero': p['numero'],
                            'conta': p['conta'],
                            'descricao': p['descricao'] or '',
                            'historico': p['historico'] or '',
                            'valor': round(abs(valor), 2),
                            'classe': CLASSES[p['fluxo']]})
    return achados


def direto(cx, exercicio, de, ate):
    """A DFC pelo método direto: recebimentos e pagamentos por atividade."""
    movimentos = _movimentos_de_caixa(cx, de, ate)
    por_classe = {OPERACIONAL: {}, INVESTIMENTO: {}, FINANCIAMENTO: {}}
    nao_classificado = {}
    for m in movimentos:
        destino = por_classe.get(m['fluxo'])
        if destino is None:
            destino = nao_classificado
        linha = destino.setdefault(
            m['conta'], {'conta': m['conta'], 'descricao': m['descricao'],
                         'recebimentos': 0.0, 'pagamentos': 0.0})
        if m['valor'] >= 0:
            linha['recebimentos'] += m['valor']
        else:
            linha['pagamentos'] += m['valor']

    grupos = []
    total_geral = 0.0
    for classe in (OPERACIONAL, INVESTIMENTO, FINANCIAMENTO):
        linhas = sorted(por_classe[classe].values(), key=lambda x: x['conta'])
        for l in linhas:
            l['recebimentos'] = round(l['recebimentos'], 2)
            l['pagamentos'] = round(l['pagamentos'], 2)
            l['liquido'] = round(l['recebimentos'] + l['pagamentos'], 2)
        total = round(sum(l['liquido'] for l in linhas), 2)
        total_geral += total
        grupos.append({'classe': classe, 'nome': CLASSES[classe],
                       'linhas': linhas, 'total': total})

    ini = _caixa_em(cx, exercicio, _dia_anterior(de))
    fim = _caixa_em(cx, exercicio, ate)
    return {'grupos': grupos,
            'total': round(total_geral, 2),
            'caixa_inicial': ini, 'caixa_final': fim,
            'variacao': round(fim - ini, 2),
            'confere': abs((ini + total_geral) - fim) < 0.01,
            'nao_classificado': sorted(nao_classificado.values(),
                                       key=lambda x: x['conta'])}


def _caixa_em(cx, exercicio, data):
    total = 0.0
    for r in cx.execute("SELECT codigo FROM conta WHERE tipo = 'A' "
                        ' AND fluxo = ?', (CAIXA,)):
        total += DEM.saldo(cx, r['codigo'], data, abertura=int(exercicio))
    return round(total, 2)


def _dia_anterior(iso):
    from datetime import datetime, timedelta
    return (datetime.strptime(iso, '%Y-%m-%d')
            - timedelta(days=1)).strftime('%Y-%m-%d')


# ------------------------------------------------- conciliação (item 20A)
def conciliacao(cx, exercicio, de, ate, caixa_operacional):
    """Do lucro líquido ao caixa gerado nas operações.

    Exigida de quem adota o método direto (CPC 03 (R2), item 20A). É o
    método indireto apresentado como conferência: se a conta não fecha no
    mesmo número que o direto apurou, alguma coisa está classificada
    errado -- e a demonstração diz isso em vez de esconder.
    """
    exercicio = int(exercicio)
    linhas_res = DEM.resultado(cx, exercicio, de, ate, inicio_exercicio=de)
    liquido = linhas_res[0]['vl_fim'] if linhas_res else 0.0
    if linhas_res and linhas_res[0].get('dc_fim') == 'D':
        liquido = -liquido

    ajustes = []
    for r in cx.execute(
            "SELECT codigo, descricao FROM conta WHERE tipo = 'A'"
            "   AND sem_caixa = 1 AND codigo LIKE '3%' ORDER BY codigo"):
        mov = DEM.movimento(cx, r['codigo'], de, ate, sem_encerramento=True)
        if abs(mov) < 0.005:
            continue
        # despesa sem caixa volta para o lucro
        ajustes.append({'codigo': r['codigo'], 'descricao': r['descricao'],
                        'valor': round(abs(mov), 2)})

    variacoes = []
    for r in cx.execute(
            "SELECT codigo, descricao FROM conta WHERE tipo = 'A'"
            "   AND fluxo = ? AND sem_caixa = 0"
            "   AND (codigo LIKE '1%' OR codigo LIKE '2%')"
            '  ORDER BY codigo', (OPERACIONAL,)):
        ini = DEM.saldo(cx, r['codigo'], _dia_anterior(de), abertura=exercicio)
        fim = DEM.saldo(cx, r['codigo'], ate, abertura=exercicio)
        var = round(fim - ini, 2)
        if abs(var) < 0.005:
            continue
        # ativo que cresce consome caixa; passivo que cresce libera
        efeito = -var if r['codigo'].startswith('1') else -var
        variacoes.append({'codigo': r['codigo'], 'descricao': r['descricao'],
                          'valor': round(efeito, 2)})

    soma = (liquido + sum(a['valor'] for a in ajustes)
            + sum(v['valor'] for v in variacoes))
    return {'resultado_liquido': round(liquido, 2),
            'ajustes': ajustes, 'variacoes': variacoes,
            'caixa_operacional': round(soma, 2),
            'caixa_operacional_direto': round(caixa_operacional, 2),
            'diferenca': round(soma - caixa_operacional, 2),
            'confere': abs(soma - caixa_operacional) < 0.01}
