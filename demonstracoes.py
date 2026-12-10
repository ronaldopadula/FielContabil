#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Demonstrações contábeis calculadas a partir da escrituração.

Até aqui o sistema exibia demonstrações lidas das ECDs já transmitidas. Isso
serve para consultar o passado e não serve para nada mais: um exercício novo
não tem ECD de onde ler. Aqui elas são CALCULADAS dos saldos, que é o que uma
contabilidade faz.

    BP    balanço patrimonial  — contas dos grupos 1 e 2, saldo inicial e final
    DRE   resultado            — contas do grupo 3, movimento do período
    DMPL  mutações do PL       — contas analíticas do grupo 2.03, com os fatos

A ESTRUTURA DA DEMONSTRAÇÃO
---------------------------
O balanço não é o plano de contas: é um conjunto de linhas em que as contas
somam. Mas um plano de contas bem desenhado já é essa estrutura, e a ECD
admite usá-lo diretamente, com o código de aglutinação igual ao código da
conta. É o caminho mais simples para quem já tem um plano bem estruturado.

Então há dois modos:

    plano    a estrutura é o próprio plano de contas (padrão)
    linhas   estrutura própria, cadastrada, com as contas amarradas a ela

Não embuti a estrutura da Lei 6.404 transcrita: não consegui conferir o texto
em fonte oficial nesta montagem, e transcrever de memória um dispositivo legal
é o tipo de coisa que passa despercebida por anos. Quem quiser essa estrutura
cadastra as linhas, conferindo na lei. O modo "plano" cobre quem já tem o
plano estruturado, e o referencial da Receita -- esse sim conferido -- está
disponível como ponto de partida.

SOBRE O ENCERRAMENTO
--------------------
O manual da ECD é explícito quanto ao J150: é o "valor final da linha ANTES do
encerramento do exercício". Sem isso a demonstração sai zerada, que era o
defeito do gerador antigo.

Mas "antes do encerramento" não é o mesmo que "ignorar o que está marcado como
encerramento". Há escriturações reais com lançamentos marcados IND_LCTO = E que
são receita, não encerramento -- a apropriação de subvenção, por exemplo,
credita conta de resultado contra passivo. Excluí-los deturparia a DRE.

O critério que o sistema usa é o do fato, não o da marcação: encerramento é o
lançamento que transfere resultado para a CONTA DE APURAÇÃO. Em termos de
escrituração, é o lançamento que toca o grupo 4. Esse é excluído; o resto,
não.
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import ErroEscrituracao, config

TIPOS = {'BP': 'Balanço Patrimonial',
         'DRE': 'Demonstração do Resultado do Exercício',
         'DMPL': 'Demonstração das Mutações do Patrimônio Líquido'}

# Grupo do balanço, campo IND_GRP_BAL do J100.
GRUPO_BAL = {'1': 'A', '2': 'P'}


# ------------------------------------------------------------------- saldos
def _escriturado(cx):
    """Cláusula que exclui rascunho e cancelado, nas bases que os têm."""
    cols = {r[1] for r in cx.execute('PRAGMA table_info(lancamento)')}
    if 'estado' in cols:
        return " AND l.estado = 'escriturado'"
    return " AND l.situacao <> 'Cancelado'"


# Lançamento de encerramento é o que transfere resultado para a conta de
# apuração -- ou seja, o que toca o grupo 4. Vale o fato, não a marcação.
SEM_ENCERRAMENTO = (
    " AND p.lancamento_id NOT IN (SELECT lancamento_id FROM partida "
    "                              WHERE substr(conta, 1, 1) = '4')")


def tem_abertura(cx, exercicio):
    return bool(cx.execute('SELECT 1 FROM saldo_abertura WHERE exercicio = ?',
                           (int(exercicio),)).fetchone())


def saldo(cx, conta, ate, abertura=None, sem_encerramento=False):
    """Saldo devedor da conta e das subordinadas até a data.

    'abertura' é o exercício cuja abertura inicia a contagem. O critério é
    existir saldo de abertura gravado para aquele exercício, e não ele estar
    aberto: um exercício já encerrado continua partindo da sua própria
    abertura, e um exercício sem abertura gravada soma desde o começo da
    escrituração.
    """
    v, de = 0.0, ''
    if abertura is not None and tem_abertura(cx, abertura):
        v = cx.execute(
            'SELECT COALESCE(SUM(valor), 0) FROM saldo_abertura '
            ' WHERE exercicio = ? AND (conta = ? OR conta LIKE ?)',
            (int(abertura), conta, conta + '.%')).fetchone()[0] or 0.0
        de = f'{int(abertura)}-01-01'

    sql = ('SELECT COALESCE(SUM(p.debito - p.credito), 0) FROM partida p '
           '  JOIN lancamento l ON l.id = p.lancamento_id '
           ' WHERE (p.conta = ? OR p.conta LIKE ?) AND p.data <= ?'
           + _escriturado(cx))
    arg = [conta, conta + '.%', ate]
    if de:
        sql += ' AND p.data >= ?'
        arg.append(de)
    if sem_encerramento:
        sql += SEM_ENCERRAMENTO
    return round(v + (cx.execute(sql, arg).fetchone()[0] or 0.0), 2)


def movimento(cx, conta, de, ate, sem_encerramento=False):
    """Movimento líquido devedor da conta e das subordinadas no período."""
    sql = ('SELECT COALESCE(SUM(p.debito - p.credito), 0) FROM partida p '
           '  JOIN lancamento l ON l.id = p.lancamento_id '
           ' WHERE (p.conta = ? OR p.conta LIKE ?) '
           '   AND p.data BETWEEN ? AND ?' + _escriturado(cx))
    if sem_encerramento:
        sql += SEM_ENCERRAMENTO
    return round(cx.execute(sql, (conta, conta + '.%', de, ate)
                            ).fetchone()[0] or 0.0, 2)


def dc(v):
    """Indicador D ou C a partir do saldo devedor."""
    return 'D' if v >= 0 else 'C'


def abs2(v):
    return round(abs(v), 2)


# ---------------------------------------------------------------- estrutura
def contas_do_grupo(cx, grupos, usadas_em=None):
    """As contas do plano nos grupos pedidos, na ordem da árvore.

    Com 'usadas_em' (um par de datas), devolve só as contas que o exercício
    efetivamente usa, mais toda a linhagem até a raiz -- que é o que a ECD
    traz. Uma demonstração não lista as 1.100 contas do plano: lista as que
    têm história, com os totais que as agrupam.
    """
    marcas = ','.join('?' * len(grupos))
    contas = [dict(zip(('codigo', 'descricao', 'tipo', 'nivel', 'cod_sup'), r))
              for r in cx.execute(
                  f'SELECT codigo, descricao, tipo, nivel, cod_sup FROM conta '
                  f' WHERE substr(codigo, 1, 1) IN ({marcas}) ORDER BY codigo',
                  list(grupos))]
    if not usadas_em:
        return contas

    de, ate = usadas_em
    usadas = {r[0] for r in cx.execute(
        'SELECT DISTINCT p.conta FROM partida p '
        '  JOIN lancamento l ON l.id = p.lancamento_id '
        ' WHERE p.data BETWEEN ? AND ?' + _escriturado(cx), (de, ate))}
    usadas |= {r[0] for r in cx.execute(
        'SELECT conta FROM saldo_abertura WHERE exercicio = ?',
        (int(de[:4]),))}
    completo = set()
    for c in usadas:
        partes = c.split('.')
        for i in range(len(partes)):
            completo.add('.'.join(partes[:i + 1]))
    return [c for c in contas if c['codigo'] in completo]


def modo(cx):
    """Como a estrutura das demonstrações é montada nesta base."""
    return config(cx, 'estrutura_demonstracao', 'plano')


# -------------------------------------------------------------------- BP
def balanco(cx, exercicio, de, ate, zerados=False):
    """Balanço patrimonial do período.

    O saldo inicial é o do dia anterior ao começo do período; o final, o do
    último dia. Contas sintéticas consolidam as subordinadas, como no razão.
    """
    exercicio = int(exercicio)
    anterior = _dia_anterior(de)
    linhas = []
    janela = None if zerados else _janela(cx, exercicio)
    for c in contas_do_grupo(cx, ('1', '2'), usadas_em=janela):
        ini = saldo(cx, c['codigo'], anterior, abertura=exercicio)
        fim = saldo(cx, c['codigo'], ate, abertura=exercicio)
        if not zerados and abs(ini) < 0.005 and abs(fim) < 0.005:
            continue
        linhas.append({
            'cod_agl': c['codigo'],
            'ind_cod_agl': 'T' if c['tipo'] == 'S' else 'D',
            'nivel': c['nivel'], 'cod_agl_sup': c['cod_sup'] or '',
            'grupo': GRUPO_BAL.get(c['codigo'][:1], ''),
            'descricao': c['descricao'],
            'vl_ini': abs2(ini), 'dc_ini': dc(ini),
            'vl_fim': abs2(fim), 'dc_fim': dc(fim),
        })
    return linhas


def exercicio_anterior(cx, exercicio):
    """O exercício social imediatamente anterior, ou None se não houver.

    Não confundir com _periodo_anterior(), logo abaixo: aquele serve ao
    registro J150 da ECD, onde "anterior" quer dizer o período de apuração
    imediatamente anterior -- que pode ser um trimestre do mesmo ano. Este
    aqui é o EXERCÍCIO anterior, que é o que o art. 176, § 1º, da Lei
    6.404/1976 manda pôr ao lado na demonstração publicada.

    Confundir os dois foi exatamente o defeito que esta função corrige: a
    DRE saía com uma coluna rotulada "Exercício anterior" que trazia o
    movimento de outro período.
    """
    r = cx.execute('SELECT * FROM exercicio WHERE ano < ? '
                   ' ORDER BY ano DESC LIMIT 1', (int(exercicio),)).fetchone()
    return dict(r) if r else None


def _periodo_anterior(cx, exercicio, de, inicio_exercicio):
    """O período imediatamente anterior a este, para o campo inicial do J150.

    No primeiro período do exercício, é o último período do exercício
    anterior -- o manual diz "período imediatamente anterior", não "período
    anterior deste exercício".
    """
    for p_de, p_ate in periodos(cx, exercicio):
        if p_ate < de:
            anterior = (p_de, p_ate)
        else:
            break
    else:
        anterior = None
    if de <= inicio_exercicio:
        try:
            ps = periodos(cx, int(exercicio) - 1)
            return ps[-1] if ps else None
        except Exception:                                  # noqa: BLE001
            return None
    return locals().get('anterior')


def _janela(cx, exercicio):
    """O exercício inteiro — é nele que se decide quais contas a demonstração
    lista, não no trimestre: uma conta usada em março continua na estrutura
    em dezembro."""
    import empresa as EMP
    return EMP.periodo(cx, int(exercicio))


def _dia_anterior(iso):
    import datetime
    d = datetime.date.fromisoformat(iso) - datetime.timedelta(days=1)
    return d.isoformat()


# ------------------------------------------------------------------- DRE
def resultado(cx, exercicio, de, ate, inicio_exercicio=None,
              zerados=False, anterior=None):
    """Demonstração do resultado do período.

    O manual define o J150 assim: o campo final é o valor da linha no período,
    e o campo inicial é "o saldo final da linha no período imediatamente
    anterior". Então a demonstração é DO PERÍODO, não acumulada desde janeiro
    -- o que também é o que faz sentido para quem apura por trimestre: a cada
    apuração as contas de resultado voltam a zero.

    Os valores são apurados antes do encerramento daquele período.
    """
    inicio = inicio_exercicio or f'{int(exercicio)}-01-01'
    ant = anterior or _periodo_anterior(cx, exercicio, de, inicio)
    linhas, ordem = [], 1
    janela = None if zerados else _janela(cx, exercicio)
    for c in contas_do_grupo(cx, ('3',), usadas_em=janela):
        ini = (movimento(cx, c['codigo'], ant[0], ant[1],
                         sem_encerramento=True) if ant else 0.0)
        fim = movimento(cx, c['codigo'], de, ate, sem_encerramento=True)
        if not zerados and abs(ini) < 0.005 and abs(fim) < 0.005:
            continue
        linhas.append({
            'ordem': ordem, 'cod_agl': c['codigo'],
            'ind_cod_agl': 'T' if c['tipo'] == 'S' else 'D',
            'nivel': c['nivel'], 'cod_agl_sup': c['cod_sup'] or '',
            'descricao': c['descricao'],
            'vl_ini': abs2(ini), 'dc_ini': dc(ini),
            'vl_fim': abs2(fim), 'dc_fim': dc(fim),
            # D é dedução (a conta reduz o resultado), R é receita/resultado
            'grupo': 'D' if '(-)' in (c['descricao'] or '') else 'R',
        })
        ordem += 1
    return linhas


# ------------------------------------------------------------------ DMPL
def mutacoes(cx, exercicio, de, ate, conta_pl='2.03'):
    """Mutações do patrimônio líquido, conta analítica por conta analítica.

    O J210 lista as contas ANALÍTICAS do patrimônio líquido com o saldo no
    início e no fim do período. O J215 descreve os fatos que alteraram cada
    uma delas.
    """
    exercicio = int(exercicio)
    anterior = _dia_anterior(de)
    linhas = []
    for c in contas_do_grupo(cx, ('2',)):
        if c['tipo'] != 'A' or not c['codigo'].startswith(conta_pl):
            continue
        ini = saldo(cx, c['codigo'], anterior, abertura=exercicio)
        fim = saldo(cx, c['codigo'], ate, abertura=exercicio)
        if abs(ini) < 0.005 and abs(fim) < 0.005:
            continue
        linhas.append({
            'cod_agl': c['codigo'], 'descricao': c['descricao'],
            'vl_ini': abs2(ini), 'dc_ini': dc(ini),
            'vl_fim': abs2(fim), 'dc_fim': dc(fim),
            'fatos': _fatos(cx, c['codigo'], de, ate),
        })
    return linhas


def _fatos(cx, conta, de, ate):
    """Os fatos contábeis que alteraram a conta no período, para o J215.

    O J215 descreve o FATO, não copia o histórico da partida: o campo é uma
    descrição ("Total de despesas apuradas no período"), numerada em sequência
    dentro da conta. Quando há histórico padronizado, ele é a descrição
    natural -- é para isso que ele existe. Sem ele, usa-se o histórico do
    lançamento, resumido.
    """
    sql = ("SELECT COALESCE(NULLIF(h.descricao, ''), "
           "                NULLIF(p.texto_ecd, ''), l.historico) d, "
           "       SUM(p.debito - p.credito) "
           "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
           "  LEFT JOIN historico_padrao h ON h.codigo = p.cod_hist_pad "
           "                              AND h.ano = p.ano "
           " WHERE p.conta = ? AND p.data BETWEEN ? AND ?" + _escriturado(cx)
           + ' GROUP BY 1 ORDER BY MIN(p.data), MIN(p.id)')
    fatos = []
    for r in cx.execute(sql, (conta, de, ate)):
        if abs(r[1]) < 0.005:
            continue
        texto = ' '.join((r[0] or '').split())
        if len(texto) > 120:
            texto = texto[:117].rstrip() + '...'
        fatos.append({'cod_hist': str(len(fatos) + 1), 'descricao': texto,
                      'valor': abs2(r[1]), 'dc': dc(r[1])})
    return fatos


# ------------------------------------------------------------------ fechamento
def confere_equacao(cx, exercicio, ate):
    """Ativo = Passivo + Patrimônio Líquido. Se não fecha, algo está errado.

    Conferência elementar, e por isso mesmo a que não pode faltar: um balanço
    que não fecha não é uma demonstração, é um defeito.
    """
    exercicio = int(exercicio)
    ativo = saldo(cx, '1', ate, abertura=exercicio)
    passivo = -saldo(cx, '2', ate, abertura=exercicio)
    # antes do encerramento, o resultado do exercício ainda não foi ao PL
    resultado_ = -saldo(cx, '3', ate, abertura=exercicio)
    apuracao = -saldo(cx, '4', ate, abertura=exercicio)
    dif = round(ativo - passivo - resultado_ - apuracao, 2)
    return {'ativo': round(ativo, 2), 'passivo': round(passivo, 2),
            'resultado': round(resultado_, 2), 'apuracao': round(apuracao, 2),
            'diferenca': dif, 'fecha': abs(dif) < 0.005}


def periodos(cx, exercicio, trimestral=True):
    """Os períodos em que as demonstrações são apuradas.

    A ECD admite a apuração por trimestre, e é o padrão aqui. Cada período
    vai do início do exercício ao fim do trimestre.
    """
    import empresa as EMP
    ini, fim = EMP.periodo(cx, int(exercicio))
    if not trimestral:
        return [(ini, fim)]

    import calendar
    import datetime
    d_ini = datetime.date.fromisoformat(ini)
    d_fim = datetime.date.fromisoformat(fim)
    saida, comeco = [], d_ini
    for mes in (3, 6, 9, 12):
        ultimo = datetime.date(d_fim.year, mes,
                               calendar.monthrange(d_fim.year, mes)[1])
        if ultimo < d_ini:
            continue
        corte = min(ultimo, d_fim)
        if corte < comeco:
            continue
        saida.append((comeco.isoformat(), corte.isoformat()))
        comeco = corte + datetime.timedelta(days=1)
        if corte >= d_fim:
            break
    return saida or [(ini, fim)]


def tudo(cx, exercicio, trimestral=True):
    """Todas as demonstrações do exercício, período a período."""
    import empresa as EMP
    ini, _ = EMP.periodo(cx, int(exercicio))
    saida = []
    for de, ate in periodos(cx, exercicio, trimestral):
        saida.append({
            'de': de, 'ate': ate,
            'BP': balanco(cx, exercicio, de, ate),
            'DRE': resultado(cx, exercicio, de, ate, inicio_exercicio=ini),
            'DMPL': mutacoes(cx, exercicio, de, ate),
            'equacao': confere_equacao(cx, exercicio, ate),
        })
    return saida


# ------------------------------------------------------------- conferência
def compara_guardada(cx, exercicio, tipo='BP'):
    """Compara o calculado com o que a ECD transmitida trouxe.

    É a conferência que vale num exercício já entregue: as demonstrações que
    foram aceitas pela Receita são o gabarito. Se o motor as reproduz a
    partir da escrituração, ele está certo; divergência é defeito do motor
    ou lançamento alterado depois da entrega, e os dois precisam aparecer.
    """
    exercicio = int(exercicio)
    guardadas = {}
    for r in cx.execute(
            'SELECT dt_fim, cod_agl, vl_ini, dc_ini, vl_fim, dc_fim, nivel, '
            '       ind_cod_agl, descricao FROM demonstracao '
            ' WHERE ano = ? AND tipo = ?', (exercicio, tipo)):
        guardadas.setdefault(r[0], {})[r[1]] = {
            'vl_ini': round(r[2] or 0, 2), 'dc_ini': r[3],
            'vl_fim': round(r[4] or 0, 2), 'dc_fim': r[5],
            'nivel': r[6], 'ind_cod_agl': r[7], 'descricao': r[8]}
    if not guardadas:
        return {'tem': False}

    import empresa as EMP
    ini, _ = EMP.periodo(cx, exercicio)
    difs, iguais, so_calc, so_guard = [], 0, [], []
    for ate in sorted(guardadas):
        de = _primeiro_dia(sorted(guardadas), ate, ini)
        if tipo == 'BP':
            calc = balanco(cx, exercicio, de, ate, zerados=True)
        elif tipo == 'DRE':
            calc = resultado(cx, exercicio, de, ate, inicio_exercicio=ini,
                             zerados=True)
        else:
            calc = [dict(x, ind_cod_agl='D', nivel=0)
                    for x in mutacoes(cx, exercicio, de, ate)]
        porcod = {x['cod_agl']: x for x in calc}
        g = guardadas[ate]
        for cod, gv in sorted(g.items()):
            c = porcod.get(cod)
            if not c:
                so_guard.append((ate, cod, gv['descricao'], gv['vl_fim']))
                continue
            for campo in ('vl_ini', 'vl_fim'):
                if abs(gv[campo] - c[campo]) >= 0.005:
                    difs.append((ate, cod, campo, gv[campo], c[campo],
                                 gv.get('descricao', '')))
            # saldo zero sai como D ou C indiferentemente; só confere o sinal
            # quando há valor
            dci, dcf = gv['dc_ini'], gv['dc_fim']
            if gv['vl_ini'] >= 0.005 and dci != c['dc_ini']:
                difs.append((ate, cod, 'dc_ini', dci, c['dc_ini'],
                             gv.get('descricao', '')))
            if gv['vl_fim'] >= 0.005 and dcf != c['dc_fim']:
                difs.append((ate, cod, 'dc_fim', dcf, c['dc_fim'],
                             gv.get('descricao', '')))
            iguais += 1
        for cod, cv in sorted(porcod.items()):
            if cod not in g:
                so_calc.append((ate, cod, cv['descricao'], cv['vl_fim']))

    return {'tem': True, 'tipo': tipo, 'exercicio': exercicio,
            'conferidas': iguais, 'diferencas': difs,
            'so_no_calculo': so_calc, 'so_na_transmitida': so_guard,
            'periodos': sorted(guardadas)}


def _primeiro_dia(todos, ate, inicio_exercicio):
    """O começo do período que termina em 'ate', dada a lista de períodos."""
    anteriores = [x for x in todos if x < ate]
    if not anteriores:
        return inicio_exercicio
    return _dia_anterior_mais_um(max(anteriores))


def _dia_anterior_mais_um(iso):
    import datetime
    d = datetime.date.fromisoformat(iso) + datetime.timedelta(days=1)
    return d.isoformat()


def main():
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    cx.row_factory = sqlite3.Row
    anos = sys.argv[1:] or [r[0] for r in cx.execute(
        'SELECT DISTINCT ano FROM demonstracao ORDER BY ano')]
    try:
        for ano in anos:
            print(f'\n{"=" * 62}\nExercício de {ano}\n{"=" * 62}')
            for tipo in ('BP', 'DRE', 'DMPL'):
                r = compara_guardada(cx, ano, tipo)
                if not r['tem']:
                    print(f'  {tipo:5} sem demonstração transmitida '
                          'para comparar')
                    continue
                n = len(r['diferencas'])
                print(f'  {tipo:5} {r["conferidas"]:4} linhas conferidas, '
                      f'{n} diferença(s), '
                      f'{len(r["so_no_calculo"])} só no cálculo, '
                      f'{len(r["so_na_transmitida"])} só na transmitida')
                for d in r['diferencas'][:6]:
                    print(f'        {d[0]} {d[1]:20} {d[2]:7} '
                          f'transmitido {d[3]!r} x calculado {d[4]!r}')
                for d in r['so_na_transmitida'][:6]:
                    print(f'        {d[0]} {d[1]:20} só na transmitida: '
                          f'{d[2][:36]} {d[3]}')
                for d in r['so_no_calculo'][:6]:
                    print(f'        {d[0]} {d[1]:20} só no cálculo: '
                          f'{d[2][:36]} {d[3]}')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())


# ------------------------------------------- lucros ou prejuízos acumulados
def lucros_acumulados(cx, exercicio, de, ate, conta=None):
    """DLPA: o que entrou e saiu da conta de lucros ou prejuízos acumulados.

    A Lei 6.404 pede a demonstração de lucros ou prejuízos acumulados (art.
    176, II) e permite incluí-la na demonstração das mutações do patrimônio
    líquido (art. 186, § 2º). As duas saem daqui: esta é o recorte da DMPL
    numa conta só, com os fatos que a movimentaram no período.

    A conta vem da configuração (conta_resultado_acumulado); informá-la
    explicitamente serve para quem tem mais de uma.
    """
    exercicio = int(exercicio)
    cod = conta or config(cx, 'conta_resultado_acumulado', '')
    if not cod:
        raise ErroEscrituracao(
            'A conta de lucros ou prejuízos acumulados não está definida. '
            'Escolha-a em Rotinas, no encerramento do exercício.')
    r = cx.execute('SELECT descricao FROM conta WHERE codigo = ?',
                   (cod,)).fetchone()
    if not r:
        raise ErroEscrituracao(f'A conta {cod} não existe no plano.')

    ini = saldo(cx, cod, _dia_anterior(de), abertura=exercicio)
    fim = saldo(cx, cod, ate, abertura=exercicio)

    # Cada lançamento que tocou a conta no período é um fato a demonstrar.
    # Agrupa pelo histórico, que é o que descreve o fato -- destinação,
    # ajuste de exercícios anteriores, dividendos.
    fatos = []
    for x in cx.execute(
            'SELECT l.historico, l.referencia, l.origem,'
            '       SUM(COALESCE(p.credito,0) - COALESCE(p.debito,0)) v'
            '  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id'
            " WHERE l.estado = 'escriturado' AND p.conta = ?"
            '   AND p.data >= ? AND p.data <= ?'
            '  GROUP BY l.historico, l.referencia, l.origem'
            '  HAVING ABS(v) > 0.004'
            '  ORDER BY MIN(p.data), MIN(p.id)', (cod, de, ate)):
        fatos.append({'descricao': (x['referencia'] or x['historico'] or
                                    'Movimentação'),
                      'historico': x['historico'] or '',
                      'origem': x['origem'] or '',
                      'valor': round(x['v'], 2)})
    return {'conta': cod, 'descricao': r['descricao'],
            'saldo_inicial': abs2(ini), 'dc_inicial': dc(ini),
            'saldo_final': abs2(fim), 'dc_final': dc(fim),
            'fatos': fatos}


# ---------------------------------------------------- resultado abrangente
# As contas de outros resultados abrangentes vivem no patrimônio líquido e
# NÃO passam pelo resultado do exercício: ajuste de avaliação patrimonial é
# o caso típico. Elas são reconhecidas pelo código referencial da Receita,
# que as separa em grupo próprio -- e, na falta de amarração, pelo nome.
PREFIXO_AAP = '2.03.08'          # ajustes de avaliação patrimonial
NOME_ORA = ('ajuste de avaliação patrimonial', 'ajustes de avaliação',
            'resultado abrangente', 'variação cambial de investimento',
            'ganhos e perdas atuariais', 'hedge')


def _campo(linha, nome):
    """Lê um campo que pode não ter vindo na consulta."""
    try:
        return linha[nome] or ''
    except (KeyError, IndexError):
        return ''


def _parece_ora(c):
    nome = _campo(c, 'descricao').lower()
    if _campo(c, 'referencial').startswith(PREFIXO_AAP):
        return True
    if _campo(c, 'codigo').startswith(PREFIXO_AAP):
        return True
    return any(t in nome for t in NOME_ORA)


def abrangente(cx, exercicio, de, ate, inicio_exercicio=None):
    """DRA: o resultado do exercício mais os outros resultados abrangentes.

    Não está no art. 176 da Lei 6.404 -- vem do CPC 26, que a inclui no
    conjunto completo das demonstrações. A estrutura é simples e é toda
    derivada do que já está escriturado: parte-se do resultado líquido e
    somam-se os itens que transitaram direto pelo patrimônio líquido.

    Numa empresa sem esses itens, a demonstração sai com o resultado
    líquido e a linha de outros resultados abrangentes zerada. Isso é o
    certo, e é o caso da maioria: a DRA não some por ser pequena.
    """
    exercicio = int(exercicio)
    inicio = inicio_exercicio or f'{int(exercicio)}-01-01'
    linhas_res = resultado(cx, exercicio, de, ate, inicio_exercicio=inicio)
    # a primeira linha do resultado é o total do grupo 3
    liquido = linhas_res[0]['vl_fim'] if linhas_res else 0.0
    if linhas_res and linhas_res[0].get('dc_fim') == 'D':
        liquido = -liquido

    itens = []
    for c in contas_do_grupo(cx, ('2',)):
        if c['tipo'] != 'A' or not _parece_ora(c):
            continue
        mov = (saldo(cx, c['codigo'], ate, abertura=exercicio)
               - saldo(cx, c['codigo'], _dia_anterior(de), abertura=exercicio))
        if abs(mov) < 0.005:
            continue
        # conta de PL é credora: variação credora aumenta o abrangente
        itens.append({'codigo': c['codigo'], 'descricao': c['descricao'],
                      'valor': round(-mov, 2)})
    total_ora = round(sum(i['valor'] for i in itens), 2)
    return {'resultado_liquido': round(liquido, 2),
            'outros': itens, 'total_outros': total_ora,
            'resultado_abrangente': round(liquido + total_ora, 2),
            'sem_itens': not itens}
