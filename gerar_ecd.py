#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gera o arquivo da ECD a partir da escrituracao, pronto para validar no PVA.

As regras aqui foram apuradas contra os erros que o proprio PVA aponta: cada
uma custou uma rejeicao para ser descoberta. As mais caras de reaprender estao
comentadas no ponto em que valem. O Manual de Orientacao da ECD e a fonte;
quando a Receita publica leiaute novo, e nele que se confere o que mudou.
"""
import os, sqlite3, sys, unicodedata
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from escrituracao import ErroEscrituracao, config                     # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, 'contabilidade.db')


# ----------------------------------------------------------------- formatacao
def val(v):
    """Valor no padrao SPED: sem separador de milhar, virgula decimal."""
    return f'{abs(v or 0):.2f}'.replace('.', ',')


def dc(v):
    return 'D' if (v or 0) >= 0 else 'C'


def dt(iso):
    """aaaa-mm-dd -> ddmmaaaa"""
    return f'{iso[8:10]}{iso[5:7]}{iso[0:4]}' if iso else ''


def limpo(s):
    """Texto apto a Latin-1: sem travessao, sem espaco inseparavel, sem controle."""
    if not s:
        return ''
    s = str(s)
    for de, para in (('–', '-'), ('—', '-'), (' ', ' '),
                     ('‘', "'"), ('’', "'"),
                     ('“', '"'), ('”', '"'), ('­', '')):
        s = s.replace(de, para)
    s = ''.join(' ' if unicodedata.category(c) == 'Cc' else c for c in s)
    s = unicodedata.normalize('NFC', s)
    # qualquer resto fora do Latin-1 vira a letra sem acento, e nao um ponto de interrogacao
    saida = []
    for c in s:
        try:
            c.encode('latin-1')
            saida.append(c)
        except UnicodeEncodeError:
            base = unicodedata.normalize('NFD', c)
            saida.append(''.join(x for x in base if unicodedata.category(x) != 'Mn') or ' ')
    return ' '.join(''.join(saida).split())


def reg(*campos):
    return '|' + '|'.join('' if c is None else str(c) for c in campos) + '|'


# ----------------------------------------------------------------- geracao
def gerar(cx, exercicio, saida=None, assinantes=None):
    cfg = {r['chave']: r['valor'] for r in cx.execute('SELECT * FROM config')}

    # O cadastro da empresa é a fonte; a configuração fica de reserva para a
    # base que ainda não migrou.
    try:
        import empresa as EMP
        emp = EMP.atual(cx) or {}
        pendencias = EMP.falta(cx) if emp else []
        if pendencias:
            raise ErroEscrituracao(*pendencias)
        # o exercício de abertura não começa em 1º de janeiro
        ini, fim = EMP.periodo(cx, int(exercicio))
        ex = EMP.exercicio(cx, int(exercicio)) or {}
        pendencias += EMP.valida_plano_referencial(
            cx, emp.get('cod_plan_ref', ''))
        if pendencias:
            raise ErroEscrituracao(*pendencias)
    except ImportError:
        emp, ex = {}, {}
        ini, fim = f'{exercicio}-01-01', f'{exercicio}-12-31'

    try:
        import participantes as PART
        p = PART.confere(cx, ini, fim)
        if p:
            raise ErroEscrituracao(*p)
        participantes = PART.para_ecd(cx, ini, fim)
    except ImportError:
        participantes = []

    nome = limpo(emp.get('nome') or cfg.get('empresa_nome', ''))
    cnpj = emp.get('cnpj') or cfg.get('empresa_cnpj', '')

    lancs = [dict(r) for r in cx.execute("""
        SELECT * FROM lancamento WHERE ano = ? AND estado = 'escriturado'
        ORDER BY data, id""", (exercicio,))]
    if not lancs:
        raise ErroEscrituracao(f'Não há escrituração definitiva em {exercicio}.')

    rascunhos = cx.execute("SELECT COUNT(*) n FROM lancamento WHERE ano=? AND estado='rascunho'",
                           (exercicio,)).fetchone()['n']

    contas = {r['codigo']: dict(r) for r in cx.execute(
        'SELECT * FROM conta ORDER BY codigo')}

    # A amarracao ao plano referencial da Receita tem vigencia propria: a ECD
    # de um exercicio ja entregue precisa continuar saindo com o referencial
    # que valia naquele ano, mesmo que a amarracao tenha mudado depois.
    if cx.execute("SELECT name FROM sqlite_master WHERE type='table' "
                  " AND name='conta_referencial'").fetchone():
        for c in contas.values():
            c['referencial'] = ''
        for r in cx.execute(
                "SELECT conta, referencial FROM conta_referencial "
                " WHERE dt_ini <= ? AND (dt_fim = '' OR dt_fim >= ?) "
                " ORDER BY dt_ini", (fim, fim)):
            if r['conta'] in contas:
                contas[r['conta']]['referencial'] = r['referencial']
    partidas = {}
    for r in cx.execute("""SELECT p.* FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
                           WHERE p.ano = ? AND l.estado = 'escriturado'
                           ORDER BY p.lancamento_id, p.id""", (exercicio,)):
        partidas.setdefault(r['lancamento_id'], []).append(dict(r))

    # contas que o exercicio efetivamente usa, mais toda a linhagem ate a raiz
    usadas = {p['conta'] for ps in partidas.values() for p in ps}
    usadas |= {r['conta'] for r in cx.execute(
        'SELECT conta FROM saldo_abertura WHERE exercicio = ?', (exercicio,))}
    completo = set()
    for c in usadas:
        partes = c.split('.')
        for i in range(1, len(partes) + 1):
            completo.add('.'.join(partes[:i]))
    relevantes = [c for c in sorted(contas, key=lambda x: [int(p) if p.isdigit() else p
                                                           for p in x.split('.')])
                  if c in completo]

    linhas = []

    # ---------------------------------------------------------- bloco 0
    # Registro 0000 com os vinte e três campos que o leiaute exige, nesta
    # ordem — trocar a ordem ou omitir um campo faz o PVA recusar o arquivo
    # inteiro. Os valores vêm todos do cadastro da empresa; nada fica
    # escrito aqui.
    linhas.append(reg(
        '0000', 'LECD', dt(ini), dt(fim), nome, cnpj,
        emp.get('uf', ''),                      # UF
        emp.get('inscricao_estadual', ''),      # IE
        emp.get('cod_municipio', ''),           # município no IBGE
        emp.get('inscricao_municipal', ''),     # IM
        ex.get('ind_sit_esp', ''),              # do exercício, não da empresa
        ex.get('ind_sit_ini_per', '0'),
        emp.get('ind_nire', '0'),
        ex.get('ind_fin_esc', '0'),
        ex.get('cod_hash_sub', ''),
        emp.get('ind_grande_porte', '0'),
        emp.get('tip_ecd', '0'),
        emp.get('cod_scp', ''),
        emp.get('ident_mf', 'N'),
        emp.get('ind_esc_cons', 'N'),
        emp.get('ind_centralizada', '0'),
        ex.get('ind_mudanc_pc', '0'),
        emp.get('cod_plan_ref', '1')))
    linhas.append(reg('0001', '0'))
    linhas.append(reg('0007', '00', ''))

    # 0150 / 0180 — participantes citados nas partidas do exercício.
    # Participante não é cliente nem fornecedor: são as partes relacionadas,
    # e o 0180 é obrigatório para todo 0150.
    for p, rels in participantes:
        linhas.append(reg('0150', p['cod_part'], limpo(p['nome']),
                          p['cod_pais'], p['cnpj'], p['cpf'], p['nit'],
                          p['uf'], p['ie'], p['ie_st'], p['cod_mun'],
                          p['im'], p['suframa']))
        for r in rels:
            linhas.append(reg('0180', r['cod_rel'], dt(r['dt_ini']),
                              dt(r['dt_fim']) if r['dt_fim'] else ''))

    linhas.append(reg('0990', len(linhas) + 1))

    # ---------------------------------------------------------- bloco I
    bloco_i = [reg('I001', '0'), reg('I010', 'G', '9.00')]
    bloco_i.append(reg('I030', 'TERMO DE ABERTURA', '4', 'Livro Diário', '<QTD>',
                       nome, '', cnpj, dt(ini), '', '', dt(fim)))

    # I050 / I051 / I052 — a ordem importa: o I052 vem depois do I051 da mesma conta
    for cod in relevantes:
        c = contas[cod]
        nat = c['natureza'] or cod.split('.')[0]
        # grupo 4 usa COD_NAT 09, para casar com as ECDs ja aceitas
        if cod.split('.')[0] == '4':
            nat = '09'
        elif nat not in ('01', '02', '03', '04', '05', '09'):
            nat = {'1': '01', '2': '02', '3': '04', '4': '09',
                   '5': '05'}.get(cod.split('.')[0], '01')
        # conta de nivel 1 leva o campo de superior em branco, nunca 'NA'
        sup = c['cod_sup'] or ''
        linhas_i = reg('I050', dt(ini), nat, c['tipo'], c['nivel'], cod, sup,
                       limpo(c['descricao']))
        bloco_i.append(linhas_i)
        if c['tipo'] == 'A':
            if c['referencial']:
                bloco_i.append(reg('I051', '01', c['referencial']))
            bloco_i.append(reg('I052', '01', cod))

    # I075 — historicos padronizados
    historicos = {}
    for l in lancs:
        h = limpo(l['historico'])
        if h and h not in historicos:
            historicos[h] = len(historicos) + 1
    for h, n in historicos.items():
        bloco_i.append(reg('I075', n, h[:255]))

    bloco_i.append(reg('I100', dt(ini), '01', 'MATRIZ'))

    # I150 / I155 — saldos periodicos, por trimestre
    for t, (pi, pf) in enumerate(trimestres(exercicio), 1):
        bloco_i.append(reg('I150', dt(pi), dt(pf)))
        for cod in relevantes:
            if contas[cod]['tipo'] != 'A':
                continue
            ant = saldo_ate(cx, cod, pi, exercicio, antes=True)
            d, c = movimento(cx, cod, pi, pf)
            fim_s = ant + d - c
            if abs(ant) < 0.005 and abs(d) < 0.005 and abs(c) < 0.005:
                continue
            bloco_i.append(reg('I155', cod, '01', val(ant), dc(ant),
                               val(d), val(c), val(fim_s), dc(fim_s)))

    # I200 / I250 — lancamentos e partidas
    for n, l in enumerate(lancs, 1):
        ps = partidas.get(l['id'], [])
        total = sum(p['debito'] for p in ps)
        # IND_LCTO = E so para o encerramento; o reconhecimento de subvencao nao e
        ind = 'E' if l['origem'] == 'encerramento' else 'N'
        bloco_i.append(reg('I200', n, dt(l['data']), val(total), ind, ''))
        for p in ps:
            h = limpo(p['texto_ecd'] or l['historico'])
            cod_h = historicos.get(limpo(l['historico']), '')
            bloco_i.append(reg('I250', p['conta'], '01',
                               val(p['debito'] or p['credito']),
                               'D' if p['debito'] else 'C', '', cod_h,
                               h[:255], p.get('cod_part', '')))

    # I350 / I355 — saldos das contas de resultado antes do encerramento
    bloco_i.append(reg('I350', dt(fim)))
    for cod in relevantes:
        c = contas[cod]
        if c['tipo'] != 'A' or cod.split('.')[0] != '3':
            continue
        # contas de COD_NAT 09 (grupo 4) ficam fora do I355
        s = saldo_resultado_pre_encerramento(cx, cod, exercicio)
        if abs(s) < 0.005:
            continue
        bloco_i.append(reg('I355', cod, '01', val(s), dc(s)))

    bloco_i.append(reg('I990', len(bloco_i) + 1))
    linhas += bloco_i

    # ---------------------------------------------------------- bloco J
    # As demonstracoes sao CALCULADAS dos saldos, pelo mesmo motor que a tela
    # usa -- nao ha duas verdades sobre o balanco da empresa.
    import demonstracoes as DEM
    bloco_j = [reg('J001', '0')]
    for de, ate in DEM.periodos(cx, int(exercicio)):
        bloco_j.append(reg('J005', dt(de), dt(ate), '1',
                           f'DEMONSTRAÇÕES CONTÁBEIS {nome}'.replace('  ', ' ')))

        for b in DEM.balanco(cx, exercicio, de, ate):
            bloco_j.append(reg('J100', b['cod_agl'], b['ind_cod_agl'],
                               b['nivel'], b['cod_agl_sup'], b['grupo'],
                               limpo(b['descricao']),
                               val(b['vl_ini']), b['dc_ini'],
                               val(b['vl_fim']), b['dc_fim'], ''))

        for d in DEM.resultado(cx, exercicio, de, ate, inicio_exercicio=ini):
            bloco_j.append(reg('J150', d['ordem'], d['cod_agl'],
                               d['ind_cod_agl'], d['nivel'], d['cod_agl_sup'],
                               limpo(d['descricao']),
                               val(d['vl_ini']), d['dc_ini'],
                               val(d['vl_fim']), d['dc_fim'],
                               d['grupo'], '', ''))

        # J210 - mutacoes do patrimonio liquido; IND_TIP = 1 e DMPL.
        # Cada J215 descreve um fato que alterou a conta do J210 anterior.
        for m in DEM.mutacoes(cx, exercicio, de, ate):
            bloco_j.append(reg('J210', '1', m['cod_agl'],
                               limpo(m['descricao']),
                               val(m['vl_ini']), m['dc_ini'],
                               val(m['vl_fim']), m['dc_fim'], ''))
            for f in m['fatos']:
                bloco_j.append(reg('J215', f['cod_hist'],
                                   limpo(f['descricao'])[:255],
                                   val(f['valor']), f['dc']))

    bloco_j.append(reg('J900', 'TERMO DE ENCERRAMENTO', '4', 'Livro Diário',
                       nome, '<QTD>', dt(ini), dt(fim)))
    for a in (assinantes or assinantes_de(cx)):
        bloco_j.append(reg('J930', *a))
    bloco_j.append(reg('J990', len(bloco_j) + 1))
    linhas += bloco_j

    # ---------------------------------------------------------- bloco 9
    from collections import Counter
    tags = Counter(l.split('|')[1] for l in linhas)
    # o bloco 9 conta a si mesmo: ha um 9900 por tipo de registro, inclusive
    # pelos quatro do proprio bloco, e os contadores precisam incluir isso
    ordem_tags = list(dict.fromkeys(list(tags.keys()) + ['9001', '9900', '9990', '9999']))
    n_9900 = len(ordem_tags)
    tags['9001'] = tags['9990'] = tags['9999'] = 1
    tags['9900'] = n_9900
    bloco_9 = n_9900 + 3                       # 9001 + os 9900 + 9990 + 9999
    total = len(linhas) + bloco_9

    b9 = [reg('9001', '0')]
    for t in ordem_tags:
        b9.append(reg('9900', t, tags.get(t, 0)))
    b9.append(reg('9990', bloco_9 - 1))        # 9001 nao entra na contagem do 9990
    b9.append(reg('9999', total))
    linhas += b9

    # contadores que so se conhecem no fim
    linhas = [l.replace('<QTD>', str(total)) for l in linhas]

    texto = '\r\n'.join(linhas) + '\r\n'
    if saida:
        with open(saida, 'w', encoding='latin-1', errors='replace', newline='') as fh:
            fh.write(texto)
    return {'arquivo': saida, 'linhas': len(linhas), 'lancamentos': len(lancs),
            'contas': len(relevantes), 'historicos': len(historicos),
            'rascunhos_ignorados': rascunhos, 'texto': texto}


# ----------------------------------------------------------------- apoio
def trimestres(ano):
    return [(f'{ano}-01-01', f'{ano}-03-31'), (f'{ano}-04-01', f'{ano}-06-30'),
            (f'{ano}-07-01', f'{ano}-09-30'), (f'{ano}-10-01', f'{ano}-12-31')]


def saldo_ate(cx, conta, data, exercicio, antes=False):
    """Saldo da conta na data, partindo da abertura do exercicio."""
    ab = cx.execute('SELECT valor FROM saldo_abertura WHERE exercicio=? AND conta=?',
                    (exercicio, conta)).fetchone()
    s = ab['valor'] if ab else 0.0
    op = '<' if antes else '<='
    r = cx.execute(f"""SELECT COALESCE(SUM(p.debito-p.credito),0) v FROM partida p
                       JOIN lancamento l ON l.id=p.lancamento_id
                       WHERE p.conta=? AND p.data>=? AND p.data {op} ?
                         AND l.estado='escriturado'""",
                   (conta, f'{exercicio}-01-01', data)).fetchone()
    return round(s + r['v'], 2)


def movimento(cx, conta, de, ate):
    r = cx.execute("""SELECT COALESCE(SUM(p.debito),0) d, COALESCE(SUM(p.credito),0) c
                      FROM partida p JOIN lancamento l ON l.id=p.lancamento_id
                      WHERE p.conta=? AND p.data BETWEEN ? AND ? AND l.estado='escriturado'""",
                   (conta, de, ate)).fetchone()
    return round(r['d'], 2), round(r['c'], 2)


def movimento_liquido(cx, conta, de, ate):
    d, c = movimento(cx, conta, de, ate)
    return round(d - c, 2)


def saldo_resultado_pre_encerramento(cx, conta, exercicio):
    """Saldo da conta de resultado antes dos lancamentos de encerramento."""
    r = cx.execute("""SELECT COALESCE(SUM(p.debito-p.credito),0) v FROM partida p
                      JOIN lancamento l ON l.id=p.lancamento_id
                      WHERE p.conta=? AND p.ano=? AND l.estado='escriturado'
                        AND l.origem <> 'encerramento'""", (conta, exercicio)).fetchone()
    return round(r['v'], 2)


def assinantes_de(cx, cfg=None):
    """Os signatarios cadastrados. Sem eles a ECD nao sai.

    O J930 exige ao menos o contabilista e o representante legal, cada um com
    documento, qualificacao e, no caso do contabilista, o CRC. Um padrao
    embutido no codigo preencheria esses campos com o nome de outra pessoa --
    e quem assina a escrituracao responde por ela. Recusar, dizendo o que
    falta, e a unica saida honesta.
    """
    import signatarios
    if cx.execute("SELECT name FROM sqlite_master WHERE type='table' "
                  " AND name='signatario'").fetchone():
        a = signatarios.para_j930(cx)
        if a:
            return a
    raise ErroEscrituracao(
        'Nenhum signatário cadastrado. A ECD exige ao menos o contabilista e '
        'o representante legal da empresa. Cadastre em "Acesso e assinatura", '
        'seção "Signatários da escrituração".')


if __name__ == '__main__':
    ano = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
    cx = sqlite3.connect(DB)
    cx.row_factory = sqlite3.Row
    try:
        r = gerar(cx, ano, f'/tmp/ECD-{ano}.txt')
        print(f'Arquivo: {r["arquivo"]}')
        for k in ('linhas', 'lancamentos', 'contas', 'historicos', 'rascunhos_ignorados'):
            print(f'   {k}: {r[k]:,}')
    except ErroEscrituracao as e:
        print('Não foi possível gerar:', e)
    cx.close()
