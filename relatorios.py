#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Demonstrações contábeis e relatórios de cadastro, em documento e em CSV.

DUAS COISAS DIFERENTES MORAM AQUI
---------------------------------
  demonstracoes()   o conjunto que a companhia leva à assembleia e publica:
                    balanço, DRE, DRA, DMPL, DLPA e o espaço das notas
  cadastro()        o que está cadastrado no sistema -- plano de contas,
                    participantes, signatários, usuários, diários, modelos,
                    exercícios, livros -- em papel ou em CSV

O QUE A LEI PEDE DE UMA COMPANHIA
---------------------------------
A Lei 6.404/1976, art. 176, manda a diretoria elaborar, ao fim de cada
exercício e com base na escrituração: balanço patrimonial (I), demonstração
dos lucros ou prejuízos acumulados (II), demonstração do resultado do
exercício (III), demonstração dos fluxos de caixa (IV) e, se companhia
aberta, demonstração do valor adicionado (V). O § 6º dispensa da DFC a
companhia fechada com patrimônio líquido inferior a R$ 2.000.000,00 na data
do balanço. O art. 186, § 2º permite incluir a DLPA na demonstração das
mutações do patrimônio líquido.

A demonstração do resultado abrangente não está na Lei 6.404: vem do CPC 26,
que a inclui no conjunto completo das demonstrações contábeis.

O QUE AINDA NÃO SAI DAQUI, E POR QUÊ
------------------------------------
  DFC   exige saber, de cada conta, se o que passou por ela é fluxo
        operacional, de investimento ou de financiamento. Essa classificação
        não existe no plano de contas. Deduzi-la do código da conta daria
        uma demonstração verossímil e errada -- e uma DFC errada vai a
        assembleia com cara de certa, que é o pior resultado possível.
  DVA   só obriga companhia aberta (art. 176, V), e depende da mesma
        classificação que falta.
  notas o documento abre o espaço delas e traz os números a que elas se
        referem, mas o texto é do contabilista. Um gerador de notas
        produziria prosa plausível sem lastro, e isso vai assinado.

PROCEDÊNCIA
-----------
Os artigos acima foram lidos em material secundário: o sítio do Planalto não
é alcançável a partir do ambiente onde este código foi escrito. Confira o
texto oficial antes de usar com um cliente -- em especial o limite de R$ 2
milhões, que é o tipo de número que muda.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import demonstracoes as DEM                                        # noqa: E402
import documento as DOC                                            # noqa: E402
import empresa as EMP                                              # noqa: E402
from escrituracao import ErroEscrituracao, brl                     # noqa: E402

# Dispensa da DFC: companhia fechada com PL abaixo disto na data do balanço
# (Lei 6.404/1976, art. 176, § 6º).
PL_DISPENSA_DFC = 2_000_000.00


def _num(v):
    return brl(int(round(abs(v) * 100)))


def _val(v):
    """Valor com o sinal visível: negativo entre parênteses.

    Sem isto, um pagamento a fornecedores aparecia como 715.000,00 na
    coluna do líquido, com a mesma cara de um recebimento -- e a leitura
    natural é que a conta GEROU caixa. Em demonstração, perder o sinal é
    perder o sentido.
    """
    if abs(v) < 0.005:
        return '—'
    return _num(v) if v > 0 else f'({_num(v)})'


def _dc(v, natureza='C'):
    """Valor com a marca de natureza quando ela contraria a esperada."""
    if abs(v) < 0.005:
        return '—'
    return _num(v) + ('' if (v >= 0) == (natureza == 'C') else ' (−)')


# =========================================================== demonstrações
def confere(cx, exercicio):
    """O que impede o conjunto de sair. Lista vazia = pode emitir."""
    faltas = []
    emp = EMP.atual(cx) or {}
    if not DOC.texto(emp.get('nome')):
        faltas.append('O cadastro da empresa está sem nome empresarial.')
    if not DOC.texto(emp.get('cnpj')):
        faltas.append('O cadastro da empresa está sem CNPJ.')
    ex = EMP.exercicio(cx, int(exercicio))
    if not ex:
        faltas.append(f'O exercício de {exercicio} não está cadastrado.')
    n = cx.execute(
        "SELECT COUNT(*) n FROM lancamento WHERE estado = 'escriturado'"
        '  AND ano = ?', (int(exercicio),)).fetchone()['n']
    if not n:
        faltas.append(f'Não há escrituração em {exercicio}.')
    return faltas


def _dispensa_dfc(cx, exercicio, ate):
    """A companhia fechada pequena é dispensada da DFC. Qual é o caso?"""
    pl = -DEM.saldo(cx, '2.03', ate, abertura=int(exercicio))
    return {'pl': round(pl, 2), 'limite': PL_DISPENSA_DFC,
            'dispensada': pl < PL_DISPENSA_DFC}


def _tabela(titulo, cabecalho, linhas, nota='', marcas=None, peca=''):
    """Um bloco de demonstração: título, colunas e linhas.

    `marcas` é o mapa de marcadores das notas. Quando há notas marcando
    linhas desta peça, a tabela ganha uma coluna "Nota" -- e só então: uma
    coluna vazia em toda linha é ruído.
    """
    marcas = marcas or {}
    usa_nota = peca and any(p == peca for p, _ in marcas)
    cab = ''.join(f'<th class="{c.get("classe","")}">{DOC.esc(c["rotulo"])}'
                  '</th>' for c in cabecalho)
    if usa_nota:
        cab = '<th class="c-nota">Nota</th>' + cab
    corpo = []
    for l in linhas:
        tds = ''.join(
            f'<td class="{c.get("classe","")}{" forte" if l.get("forte") else ""}">'
            f'{l["cel"][i]}</td>' for i, c in enumerate(cabecalho))
        if usa_nota:
            nums = marcas.get((peca, l.get('conta') or ''), [])
            tds = (f'<td class="c-nota">'
                   f'{", ".join(str(x) for x in nums)}</td>') + tds
        corpo.append(f'<tr class="{l.get("classe","")}">{tds}</tr>')
    gerais = marcas.get((peca, ''), []) if peca else []
    rodape = (f'<p class="dem-nota">Ver nota'
              f'{"s" if len(gerais) > 1 else ""} '
              f'{", ".join(str(x) for x in gerais)}.</p>') if gerais else ''
    return {'titulo': titulo, 'nota': nota,
            'html': (f'<table class="dem"><thead><tr>{cab}</tr></thead>'
                     f'<tbody>{"".join(corpo)}</tbody></table>' + rodape)}


# ------------------------------------------------- o exercício ao lado
#
# Art. 176, § 1º, da Lei 6.404/1976: "As demonstrações de cada exercício
# serão publicadas com a indicação dos valores correspondentes das
# demonstrações do exercício anterior." Não é recomendação: sem a coluna, a
# demonstração não está em condição de ser publicada.

def _anterior(cx, exercicio):
    """(ano, início, fim) do exercício anterior, ou None se for o primeiro."""
    e = DEM.exercicio_anterior(cx, exercicio)
    if not e:
        return None
    return e['ano'], e['dt_ini'], e['dt_fim']


def _une_por_conta(atual, ant):
    """Une as linhas dos dois exercícios pela conta.

    Uma conta que teve movimento só no exercício anterior PRECISA aparecer,
    com zero na coluna de hoje. Omiti-la esconderia justamente a variação
    que a comparação existe para mostrar -- a despesa que havia e sumiu é
    informação, não ausência de informação.
    """
    por_conta = {l['cod_agl']: l for l in ant}
    saida, vistos = [], set()
    for l in atual:
        a = por_conta.get(l['cod_agl'])
        n = dict(l)
        n['vl_ant'] = a['vl_fim'] if a else 0.0
        n['dc_ant'] = (a.get('dc_fim') or '') if a else ''
        saida.append(n)
        vistos.add(l['cod_agl'])
    for a in ant:
        if a['cod_agl'] not in vistos:
            saida.append(dict(a, vl_fim=0.0, dc_fim='',
                              vl_ant=a['vl_fim'],
                              dc_ant=a.get('dc_fim') or ''))
    saida.sort(key=lambda l: l['cod_agl'])
    return saida


def _sem_anterior(linhas):
    """As mesmas linhas, com a coluna do exercício anterior vazia.

    Vazia, e não zerada: no primeiro exercício não existe comparação, e
    zero afirmaria que não houve movimento. O travessão diz a verdade.
    """
    return [dict(l, vl_ant=None, dc_ant='') for l in linhas]


def _cel_ant(l):
    """A célula do exercício anterior: valor, ou travessão quando não há."""
    if l.get('vl_ant') is None:
        return '—'
    return f'{_num(l["vl_ant"])} {l.get("dc_ant","")}'.strip()


def _cabecalho_comparativo(exercicio, ant, segundo='Descrição'):
    """As duas colunas de valor, com o ano em cada uma.

    "Exercício anterior" e "Exercício" não dizem qual ano é qual a quem lê a
    demonstração impressa meses depois. O ano, sim.
    """
    return [{'rotulo': 'Conta', 'classe': 'c-cod'},
            {'rotulo': segundo},
            {'rotulo': f'{ant[0]}' if ant else 'Exercício anterior',
             'classe': 'val'},
            {'rotulo': f'{exercicio}', 'classe': 'val'}]


def _bloco_balanco(cx, exercicio, de, ate, marcas=None):
    linhas = DEM.balanco(cx, exercicio, de, ate)
    ant = _anterior(cx, exercicio)
    if ant:
        linhas = _une_por_conta(
            linhas, DEM.balanco(cx, ant[0], ant[1], ant[2]))
    else:
        linhas = _sem_anterior(linhas)
    out = []
    for l in linhas:
        recuo = (l['nivel'] - 1) * 14 if l.get('nivel') else 0
        forte = (l.get('tipo') or 'S') == 'S'
        out.append({'forte': forte, 'conta': l['cod_agl'], 'cel': [
            f'<span class="cod">{DOC.esc(l["cod_agl"])}</span>',
            f'<span style="padding-left:{recuo}px">'
            f'{DOC.esc(l["descricao"])}</span>',
            _cel_ant(l),
            f'{_num(l["vl_fim"])} {l.get("dc_fim","")}'.strip()]})
    nota = 'Lei 6.404/1976, art. 176, I e § 1º.'
    if not ant:
        nota += (' Não há exercício anterior cadastrado: este é o primeiro, '
                 'e a coluna de comparação sai vazia.')
    return _tabela('Balanço Patrimonial',
                   _cabecalho_comparativo(exercicio, ant), out,
                   nota, marcas, 'BP')


def _bloco_resultado(cx, exercicio, de, ate, ini, marcas=None):
    # A coluna de comparação é o EXERCÍCIO anterior inteiro, apurado sobre o
    # período dele -- e não o "período imediatamente anterior" do J150, que
    # é outra coisa e era o que saía aqui antes.
    linhas = DEM.resultado(cx, exercicio, de, ate, inicio_exercicio=ini)
    ant = _anterior(cx, exercicio)
    if ant:
        linhas = _une_por_conta(linhas, DEM.resultado(
            cx, ant[0], ant[1], ant[2], inicio_exercicio=ant[1]))
    else:
        linhas = _sem_anterior(linhas)
    out = []
    for l in linhas:
        recuo = (l['nivel'] - 1) * 14 if l.get('nivel') else 0
        forte = (l.get('tipo') or 'S') == 'S'
        out.append({'forte': forte, 'conta': l['cod_agl'], 'cel': [
            f'<span class="cod">{DOC.esc(l["cod_agl"])}</span>',
            f'<span style="padding-left:{recuo}px">'
            f'{DOC.esc(l["descricao"])}</span>',
            _cel_ant(l),
            f'{_num(l["vl_fim"])} {l.get("dc_fim","")}'.strip()]})
    nota = 'Lei 6.404/1976, art. 176, III e § 1º.'
    if not ant:
        nota += (' Não há exercício anterior cadastrado: este é o primeiro, '
                 'e a coluna de comparação sai vazia.')
    return _tabela('Demonstração do Resultado do Exercício',
                   _cabecalho_comparativo(exercicio, ant), out,
                   nota, marcas, 'DRE')


def _bloco_abrangente(cx, exercicio, de, ate, ini):
    d = DEM.abrangente(cx, exercicio, de, ate, inicio_exercicio=ini)
    ant = _anterior(cx, exercicio)
    da = (DEM.abrangente(cx, ant[0], ant[1], ant[2], inicio_exercicio=ant[1])
          if ant else None)
    outros_ant = {i['codigo']: i['valor'] for i in (da['outros'] if da else [])}

    def par(rotulo, valor, valor_ant, **kw):
        return dict(kw, cel=[rotulo,
                             _num(valor_ant) if valor_ant is not None else '—',
                             _num(valor)])

    out = [par('Resultado líquido do exercício', d['resultado_liquido'],
               da['resultado_liquido'] if da else None, forte=True)]
    codigos = [i['codigo'] for i in d['outros']]
    for i in d['outros']:
        out.append(par(f'<span class="cod">{DOC.esc(i["codigo"])}</span> '
                       + DOC.esc(i['descricao']), i['valor'],
                       outros_ant.get(i['codigo'], 0.0) if da else None))
    # item que existiu só no exercício anterior não pode sumir da comparação
    for i in (da['outros'] if da else []):
        if i['codigo'] not in codigos:
            out.append(par(f'<span class="cod">{DOC.esc(i["codigo"])}</span> '
                           + DOC.esc(i['descricao']), 0.0, i['valor']))
    if d['sem_itens'] and not (da and da['outros']):
        out.append({'cel': ['Outros resultados abrangentes', '—', '—']})
    else:
        out.append(par('Total dos outros resultados abrangentes',
                       d['total_outros'],
                       da['total_outros'] if da else None, forte=True))
    out.append(par('Resultado abrangente do exercício',
                   d['resultado_abrangente'],
                   da['resultado_abrangente'] if da else None,
                   forte=True, classe='total'))
    nota = ('CPC 26. ' + ('Esta companhia não tem itens de outros resultados '
                          'abrangentes no período: o resultado abrangente '
                          'é igual ao resultado líquido.'
                          if d['sem_itens'] else
                          'Itens que transitaram pelo patrimônio líquido '
                          'sem passar pelo resultado.'))
    return _tabela('Demonstração do Resultado Abrangente',
                   [{'rotulo': 'Descrição'},
                    {'rotulo': f'{ant[0]}' if ant else 'Exercício anterior',
                     'classe': 'val'},
                    {'rotulo': f'{exercicio}', 'classe': 'val'}], out, nota)


def _mutacoes_tabela(cx, ano, de, ate, marcas, titulo):
    linhas = DEM.mutacoes(cx, ano, de, ate)
    out = []
    for l in linhas:
        out.append({'conta': l['cod_agl'], 'cel': [
            f'<span class="cod">{DOC.esc(l["cod_agl"])}</span>',
            DOC.esc(l['descricao']),
            f'{_num(l["vl_ini"])} {l.get("dc_ini","")}'.strip(),
            f'{_num(l["vl_fim"])} {l.get("dc_fim","")}'.strip()]})
    return _tabela(titulo,
                   [{'rotulo': 'Conta', 'classe': 'c-cod'},
                    {'rotulo': 'Descrição'},
                    {'rotulo': 'Saldo inicial', 'classe': 'val'},
                    {'rotulo': 'Saldo final', 'classe': 'val'}], out,
                   '', marcas, 'DMPL')


def _bloco_mutacoes(cx, exercicio, de, ate, marcas=None):
    """A DMPL do exercício, e abaixo a do exercício anterior.

    Esta peça mostra movimentação, não saldo: a comparação não cabe numa
    coluna ao lado, porque cada exercício tem o seu próprio par de saldos
    inicial e final. Dois blocos empilhados é como se apresenta uma DMPL
    comparativa, e é o que atende ao § 1º do art. 176 sem distorcer a peça.
    """
    titulo = 'Demonstração das Mutações do Patrimônio Líquido'
    atual = _mutacoes_tabela(cx, exercicio, de, ate, marcas,
                             f'{titulo} — exercício de {exercicio}')
    ant = _anterior(cx, exercicio)
    html = atual['html']
    if ant:
        anterior = _mutacoes_tabela(cx, ant[0], ant[1], ant[2], marcas,
                                    f'Exercício de {ant[0]}')
        html = (f'<h3 class="dem-sub">Exercício de {exercicio}</h3>' + html
                + f'<h3 class="dem-sub">Exercício de {ant[0]}</h3>'
                + anterior['html'])
    nota = ('Lei 6.404/1976, art. 186, § 2º — a demonstração de lucros ou '
            'prejuízos acumulados está incluída a seguir.')
    if not ant:
        nota += (' Não há exercício anterior cadastrado: este é o primeiro, '
                 'e não há bloco de comparação.')
    return {'titulo': titulo, 'nota': nota, 'html': html}


def _dlpa_tabela(cx, ano, de, ate, titulo):
    d = DEM.lucros_acumulados(cx, ano, de, ate)
    out = [{'forte': True, 'cel': ['Saldo no início do exercício',
                                   f'{_num(d["saldo_inicial"])} '
                                   f'{d["dc_inicial"]}'.strip()]}]
    for f in d['fatos']:
        out.append({'cel': [DOC.esc(f['descricao']), _num(f['valor'])]})
    out.append({'forte': True, 'classe': 'total',
                'cel': ['Saldo no fim do exercício',
                        f'{_num(d["saldo_final"])} {d["dc_final"]}'.strip()]})
    return _tabela(titulo,
                   [{'rotulo': f'Conta {d["conta"]} — {d["descricao"]}'},
                    {'rotulo': 'Valor', 'classe': 'val'}], out, '')


def _bloco_dlpa(cx, exercicio, de, ate):
    """Como a DMPL: movimentação de um exercício, comparada em dois blocos."""
    titulo = 'Demonstração de Lucros ou Prejuízos Acumulados'
    try:
        atual = _dlpa_tabela(cx, exercicio, de, ate, titulo)
    except ErroEscrituracao as e:
        return {'titulo': titulo, 'nota': '',
                'html': f'<p class="aviso">{DOC.esc(str(e))}</p>'}
    html = atual['html']
    ant = _anterior(cx, exercicio)
    nota = 'Lei 6.404/1976, art. 176, II e § 1º.'
    if ant:
        try:
            anterior = _dlpa_tabela(cx, ant[0], ant[1], ant[2],
                                    f'Exercício de {ant[0]}')
            html = (f'<h3 class="dem-sub">Exercício de {exercicio}</h3>'
                    + html
                    + f'<h3 class="dem-sub">Exercício de {ant[0]}</h3>'
                    + anterior['html'])
        except ErroEscrituracao as e:
            # o exercício anterior pode não ter conta de lucros acumulados
            # definida; dizer por que a comparação falta é melhor do que
            # omiti-la em silêncio
            html += (f'<p class="dem-nota">Exercício de {ant[0]}: '
                     f'{DOC.esc(str(e))}</p>')
    else:
        nota += (' Não há exercício anterior cadastrado: este é o primeiro, '
                 'e não há bloco de comparação.')
    return {'titulo': titulo, 'nota': nota, 'html': html}


def _bloco_fluxos(cx, exercicio, de, ate, dispensa):
    """DFC pelo método direto, com a conciliação do item 20A."""
    import fluxos as FX
    faltas = FX.confere(cx, exercicio, de, ate)
    if faltas:
        texto = ('<p class="aviso"><b>A demonstração dos fluxos de caixa '
                 'não foi calculada.</b></p><ul class="aviso-lista">'
                 + ''.join(f'<li>{DOC.esc(f)}</li>' for f in faltas)
                 + '</ul>')
        if dispensa['dispensada']:
            texto += ('<p class="dem-nota">A companhia fechada cujo '
                      f'patrimônio líquido ({_num(dispensa["pl"])}) seja '
                      'inferior a R$ 2.000.000,00 na data do balanço está '
                      'dispensada de elaborá-la — Lei 6.404/1976, art. 176, '
                      '§ 6º. Confirme o enquadramento.</p>')
        return {'titulo': 'Demonstração dos Fluxos de Caixa', 'nota': '',
                'html': texto}

    d = FX.direto(cx, exercicio, de, ate)

    # A coluna do exercício anterior traz só o líquido de cada linha:
    # repetir recebimentos e pagamentos dos dois anos daria oito colunas
    # numa folha A4, e o que se compara numa DFC é o fluxo líquido.
    ant = _anterior(cx, exercicio)
    da = None
    if ant:
        try:
            if not FX.confere(cx, ant[0], ant[1], ant[2]):
                da = FX.direto(cx, ant[0], ant[1], ant[2])
        except ErroEscrituracao:
            da = None
    liq_ant, grupo_ant = {}, {}
    if da:
        for g in da['grupos']:
            grupo_ant[g['nome']] = g['total']
            for l in g['linhas']:
                liq_ant[l['conta']] = l['liquido']

    def ca(v):
        """A célula do exercício anterior."""
        return _val(v) if da and v is not None else '—'

    out = []
    for g in d['grupos']:
        out.append({'forte': True, 'classe': 'grupo',
                    'cel': [DOC.esc(g['nome']), '', '',
                            ca(grupo_ant.get(g['nome'], 0.0)),
                            _val(g['total'])]})
        for l in g['linhas']:
            out.append({'cel': [
                f'<span class="cod">{DOC.esc(l["conta"])}</span> '
                + DOC.esc(l['descricao']),
                _num(l['recebimentos']) if l['recebimentos'] else '',
                _val(l['pagamentos']) if l['pagamentos'] else '',
                ca(liq_ant.get(l['conta'], 0.0)),
                _val(l['liquido'])]})
    out.append({'forte': True, 'classe': 'total',
                'cel': ['Variação líquida do caixa e equivalentes',
                        '', '', ca(da['total'] if da else None),
                        _val(d['total'])]})
    out.append({'cel': ['Caixa e equivalentes no início do período',
                        '', '', ca(da['caixa_inicial'] if da else None),
                        _val(d['caixa_inicial'])]})
    out.append({'forte': True,
                'cel': ['Caixa e equivalentes no fim do período',
                        '', '', ca(da['caixa_final'] if da else None),
                        _val(d['caixa_final'])]})

    nota_dfc = ('Método direto — CPC 03 (R2), item 18, a. A Nota Explicativa '
                'NE2 registra que o IASB o prefere e encoraja.')
    if ant and not da:
        nota_dfc += (f' A coluna de {ant[0]} não pôde ser apurada: as contas '
                     'daquele exercício não estão todas classificadas quanto '
                     'ao fluxo de caixa.')
    elif not ant:
        nota_dfc += (' Não há exercício anterior cadastrado: este é o '
                     'primeiro, e a coluna de comparação sai vazia.')

    tab = _tabela(
        'Demonstração dos Fluxos de Caixa',
        [{'rotulo': 'Descrição'},
         {'rotulo': 'Recebimentos', 'classe': 'val'},
         {'rotulo': 'Pagamentos', 'classe': 'val'},
         {'rotulo': f'{ant[0]} líquido' if ant else 'Exercício anterior',
          'classe': 'val'},
         {'rotulo': f'{exercicio} líquido', 'classe': 'val'}], out, nota_dfc)

    extra = ''
    if not d['confere']:
        extra += ('<p class="aviso"><b>A demonstração não fecha com o '
                  'balanço.</b> A variação apurada não chega ao saldo de '
                  'caixa do fim do período. Confira a classificação das '
                  'contas antes de usar esta peça.</p>')

    c = FX.conciliacao(cx, exercicio, de, ate,
                       d['grupos'][0]['total'])
    linhas_c = [{'forte': True, 'cel': ['Resultado líquido do exercício',
                                        _val(c['resultado_liquido'])]}]
    for a in c['ajustes']:
        linhas_c.append({'cel': ['Ajuste: ' + DOC.esc(a['descricao']),
                                 _val(a['valor'])]})
    for v2 in c['variacoes']:
        linhas_c.append({'cel': ['Variação: ' + DOC.esc(v2['descricao']),
                                 _val(v2['valor'])]})
    linhas_c.append({'forte': True, 'classe': 'total',
                     'cel': ['Caixa líquido das atividades operacionais',
                             _val(c['caixa_operacional'])]})
    conc = _tabela('', [{'rotulo': 'Conciliação'},
                        {'rotulo': 'Valor', 'classe': 'val'}], linhas_c)
    extra += ('<h3 class="sub-dem">Conciliação entre o resultado e o caixa '
              'das operações</h3>'
              '<p class="dem-nota">Exigida de quem adota o método direto — '
              'CPC 03 (R2), item 20A.</p>' + conc['html'])
    if not c['confere']:
        extra += ('<p class="aviso">A conciliação chega a '
                  f'{_num(c["caixa_operacional"])} e o método direto apurou '
                  f'{_num(c["caixa_operacional_direto"])}: diferença de '
                  f'{_num(c["diferenca"])}. Alguma conta está classificada '
                  'em atividade diferente da que o seu movimento indica.</p>')

    sem = FX.sem_caixa_relevantes(cx, de, ate)
    if sem:
        itens = ''.join(
            f'<li>{DOC.data_br(x["data"])} — {DOC.esc(x["descricao"])}: '
            f'{_num(x["valor"])} ({x["classe"].lower()})</li>' for x in sem)
        extra += ('<h3 class="sub-dem">Transações que não envolveram '
                  'caixa</h3><p class="dem-nota">Excluídas da demonstração '
                  'e divulgadas aqui, como manda o item 43 do CPC 03 (R2).'
                  f'</p><ul class="roteiro">{itens}</ul>')

    fora = FX.fora_do_padrao(cx)
    if fora:
        extra += ('<h3 class="sub-dem">Classificações que fogem do '
                  'encorajado</h3><p class="dem-nota">O item 34A encoraja '
                  'juros e dividendos recebidos como operacionais e '
                  'dividendos e JCP pagos como financiamento; tratamento '
                  'diverso deve ser divulgado.</p><ul class="roteiro">'
                  + ''.join(f'<li>{DOC.esc(a)}</li>' for a in fora)
                  + '</ul>')

    return {'titulo': tab['titulo'], 'nota': tab['nota'],
            'html': tab['html'] + extra}


def _bloco_notas(cx, exercicio, ate, dispensa, notas_texto=''):
    """As notas do exercício, numeradas. Sem notas, o roteiro do que falta."""
    import notas as NT
    emp = EMP.atual(cx) or {}
    escritas = NT.lista(cx, exercicio)
    if escritas:
        itens = []
        for n in escritas:
            onde = []
            for m in n['marcas']:
                peca = NT.PECAS.get(m['peca'], m['peca'])
                onde.append(peca + (f' — conta {m["conta"]}'
                                    if m['conta'] else ''))
            ref = (f'<p class="nota-ref">Marcada em: '
                   f'{"; ".join(DOC.esc(o) for o in onde)}.</p>'
                   if onde else '')
            itens.append(
                f'<div class="nota-item" id="nota-{n["numero"]}">'
                f'<h3 class="nota-tit">{n["numero"]}. '
                f'{DOC.esc(n["titulo"])}</h3>'
                f'<div class="notas-texto">{DOC.esc(n["texto"])}</div>'
                f'{ref}</div>')
        corpo = ''.join(itens)
        nota = ''
    elif notas_texto:
        corpo = f'<div class="notas-texto">{DOC.esc(notas_texto)}</div>'
        nota = ''
    else:
        itens = [
            f'<li><b>Contexto operacional.</b> {DOC.esc(emp.get("nome",""))}, '
            f'CNPJ {DOC.cnpj(emp.get("cnpj"))}, com sede em '
            f'{DOC.esc(emp.get("municipio",""))}'
            + (f' — {DOC.esc(emp.get("uf"))}' if emp.get('uf') else '')
            + '. Descreva a atividade e o que mais for relevante.</li>',
            '<li><b>Base de preparação e práticas contábeis.</b></li>',
            '<li><b>Critérios de avaliação.</b> Estoques, imobilizado, '
            'depreciação, provisões.</li>',
            '<li><b>Patrimônio líquido.</b> Capital social e as mutações '
            'do exercício.</li>',
        ]
        if dispensa['dispensada']:
            itens.append(
                '<li><b>Fluxos de caixa.</b> A companhia fechada cujo '
                f'patrimônio líquido ({_num(dispensa["pl"])}) seja inferior '
                'a R$ 2.000.000,00 na data do balanço está dispensada de '
                'elaborar a DFC — Lei 6.404/1976, art. 176, § 6º. Confirme '
                'o enquadramento.</li>')
        corpo = f'<ol class="roteiro">{"".join(itens)}</ol>'
        nota = ('Nenhuma nota escrita para este exercício. O roteiro abaixo '
                'lista o que costuma ser exigido; escreva as notas em '
                'Rotinas → Notas explicativas, e elas passam a aparecer '
                'aqui, numeradas e marcadas nas peças.')
    return {'titulo': 'Notas Explicativas', 'nota': nota, 'html': corpo}


def demonstracoes(cx, exercicio, notas=''):
    """O conjunto completo, em HTML pronto para imprimir ou virar PDF."""
    exercicio = int(exercicio)
    faltas = confere(cx, exercicio)
    if faltas:
        raise ErroEscrituracao(*faltas)
    ini, fim = EMP.periodo(cx, exercicio)
    emp = EMP.atual(cx) or {}
    import signatarios as SG
    assinantes = SG.lista(cx, so_ativos=True)
    dispensa = _dispensa_dfc(cx, exercicio, fim)

    import notas as NT
    marcas = NT.marcadores(cx, exercicio)

    blocos = [_bloco_balanco(cx, exercicio, ini, fim, marcas),
              _bloco_resultado(cx, exercicio, ini, fim, ini, marcas),
              _bloco_abrangente(cx, exercicio, ini, fim, ini),
              _bloco_mutacoes(cx, exercicio, ini, fim, marcas),
              _bloco_dlpa(cx, exercicio, ini, fim),
              _bloco_fluxos(cx, exercicio, ini, fim, dispensa),
              _bloco_notas(cx, exercicio, fim, dispensa, notas)]

    cab = (f"{DOC.esc(emp.get('nome'))} &middot; CNPJ "
           f"{DOC.cnpj(emp.get('cnpj'))} &middot; Exercício de {exercicio}")
    corpo = ''.join(
        f'<div class="bloco" data-continua="1">'
        f'<h2 class="dem-tit">{DOC.esc(b["titulo"])}</h2>'
        + (f'<p class="dem-nota">{b["nota"]}</p>' if b['nota'] else '')
        + b['html'] + '</div>' for b in blocos)

    return _documento(
        titulo=f'Demonstrações contábeis de {exercicio} — '
               f'{DOC.esc(emp.get("nome"))}',
        capa=f'''
  <h1>Demonstrações Contábeis</h1>
  <p class="capa-emp">{DOC.esc(emp.get('nome'))}</p>
  <dl>
    <dt>CNPJ</dt><dd>{DOC.cnpj(emp.get('cnpj'))}</dd>
    <dt>Exercício social</dt>
      <dd>{DOC.data_br(ini)} a {DOC.data_br(fim)}</dd>
    <dt>Peças que acompanham</dt>
      <dd>{', '.join(b['titulo'] for b in blocos)}</dd>
    <dt>Folhas</dt><dd><span class="js-total-folhas">—</span></dd>
  </dl>
  <p class="nota">Elaboradas com base na escrituração contábil do exercício,
    na forma do art. 176 da Lei 6.404/1976.</p>
  <p class="local">{DOC.esc(emp.get('municipio'))},
    {DOC.data_br(fim)}.</p>
  {DOC.assinaturas(assinantes)}''',
        cab=cab, corpo=corpo), {'exercicio': exercicio,
                                'blocos': len(blocos),
                                'dispensa_dfc': dispensa}


# ============================================================== cadastros
# Cada relatório é uma consulta e um conjunto de colunas. A forma é a mesma
# para todos, então acrescentar um cadastro novo é acrescentar uma linha
# aqui -- e não escrever mais um relatório à mão, que é como relatórios
# passam a divergir uns dos outros.
CADASTROS = {
    'plano': {
        'nome': 'Plano de contas',
        'sql': 'SELECT codigo, descricao, tipo, nivel, natureza,'
               '       referencial, CASE ativa WHEN 1 THEN %s ELSE %s END ativa'
               '  FROM conta ORDER BY codigo',
        'colunas': [('codigo', 'Conta', 'cod'), ('descricao', 'Descrição', ''),
                    ('tipo', 'Tipo', 'meio'), ('nivel', 'Nível', 'num'),
                    ('natureza', 'Natureza', 'meio'),
                    ('referencial', 'Referencial', 'cod'),
                    ('ativa', 'Ativa', 'meio')],
    },
    'participantes': {
        'nome': 'Participantes',
        'sql': 'SELECT cod_part, nome, cod_pais, cnpj, cpf, uf, cod_mun, ie,'
               '       CASE ativo WHEN 1 THEN %s ELSE %s END ativo'
               '  FROM participante ORDER BY nome',
        'colunas': [('cod_part', 'Código', 'cod'), ('nome', 'Nome', ''),
                    ('cod_pais', 'País', 'meio'), ('cnpj', 'CNPJ', 'cod'),
                    ('cpf', 'CPF', 'cod'), ('uf', 'UF', 'meio'),
                    ('cod_mun', 'Município (IBGE)', 'cod'),
                    ('ie', 'Inscrição estadual', 'cod'),
                    ('ativo', 'Ativo', 'meio')],
    },
    'signatarios': {
        'nome': 'Signatários da escrituração',
        'sql': 'SELECT nome, documento, qualificacao, cod_assin, crc,'
               '       crc_uf, CASE resp_legal WHEN 1 THEN %s ELSE %s END resp'
               '  FROM signatario ORDER BY ordem, id',
        'colunas': [('nome', 'Nome', ''), ('documento', 'Documento', 'cod'),
                    ('qualificacao', 'Qualificação', ''),
                    ('cod_assin', 'Código', 'meio'), ('crc', 'CRC', 'cod'),
                    ('crc_uf', 'UF', 'meio'),
                    ('resp', 'Resp. legal', 'meio')],
    },
    'usuarios': {
        'nome': 'Usuários',
        'sql': 'SELECT login, nome, papel, crc, ultimo_acesso,'
               '       CASE ativo WHEN 1 THEN %s ELSE %s END ativo'
               '  FROM usuario ORDER BY login',
        'colunas': [('login', 'Usuário', 'cod'), ('nome', 'Nome', ''),
                    ('papel', 'Papel', ''), ('crc', 'CRC', 'cod'),
                    ('ultimo_acesso', 'Último acesso', 'cod'),
                    ('ativo', 'Ativo', 'meio')],
    },
    'diarios': {
        'nome': 'Diários',
        'sql': 'SELECT codigo, nome, tipo, conta_padrao, ordem,'
               '       CASE ativo WHEN 1 THEN %s ELSE %s END ativo'
               '  FROM diario ORDER BY ordem, codigo',
        'colunas': [('codigo', 'Código', 'cod'), ('nome', 'Nome', ''),
                    ('tipo', 'Tipo', ''),
                    ('conta_padrao', 'Conta padrão', 'cod'),
                    ('ordem', 'Ordem', 'num'), ('ativo', 'Ativo', 'meio')],
    },
    'modelos': {
        'nome': 'Modelos de lançamento',
        'sql': 'SELECT m.nome, m.diario, m.referencia, m.historico,'
               '       (SELECT COUNT(*) FROM modelo_partida p'
               '         WHERE p.modelo_id = m.id) partidas'
               '  FROM modelo m WHERE m.ativo = 1 ORDER BY m.nome',
        'colunas': [('nome', 'Modelo', ''), ('diario', 'Diário', 'cod'),
                    ('referencia', 'Referência', ''),
                    ('historico', 'Histórico', ''),
                    ('partidas', 'Partidas', 'num')],
    },
    'exercicios': {
        'nome': 'Exercícios sociais',
        'sql': 'SELECT ano, dt_ini, dt_fim, situacao, transmitida, recibo'
               '  FROM exercicio ORDER BY ano',
        'colunas': [('ano', 'Ano', 'num'), ('dt_ini', 'De', 'cod'),
                    ('dt_fim', 'Até', 'cod'), ('situacao', 'Situação', ''),
                    ('transmitida', 'ECD transmitida', 'cod'),
                    ('recibo', 'Recibo', 'cod')],
    },
    'livros': {
        'nome': 'Livros emitidos',
        'sql': 'SELECT tipo, numero_ordem, dt_ini, dt_fim, folhas,'
               '       lancamentos, emitido_em, emitido_por'
               '  FROM livro ORDER BY tipo, numero_ordem',
        'colunas': [('tipo', 'Livro', ''),
                    ('numero_ordem', 'Nº de ordem', 'num'),
                    ('dt_ini', 'De', 'cod'), ('dt_fim', 'Até', 'cod'),
                    ('folhas', 'Folhas', 'num'),
                    ('lancamentos', 'Lançamentos', 'num'),
                    ('emitido_em', 'Emitido em', 'cod'),
                    ('emitido_por', 'Por', '')],
    },
}


def _linhas_cadastro(cx, alvo):
    d = CADASTROS[alvo]
    sql = d['sql']
    if '%s' in sql:
        sql = sql.replace('%s', '?')
    n = sql.count('?')
    try:
        cur = cx.execute(sql, ['sim', 'não'] * (n // 2))
    except Exception as e:                                    # noqa: BLE001
        # tabela que a base ainda não tem (livro, por exemplo)
        if 'no such table' in str(e):
            return []
        raise
    return [dict(r) for r in cur]


def cadastro_csv(cx, alvo):
    if alvo not in CADASTROS:
        raise ErroEscrituracao(f'Relatório desconhecido: {alvo}.')
    d = CADASTROS[alvo]
    linhas = _linhas_cadastro(cx, alvo)

    def cel(v):
        if isinstance(v, float):
            return f'{v:.2f}'.replace('.', ',')
        s = '' if v is None else str(v)
        return '"' + s.replace('"', '""') + '"' if (';' in s or '"' in s) else s

    cab = ';'.join(r for _, r, _ in d['colunas'])
    corpo = '\r\n'.join(
        ';'.join(cel(l.get(c)) for c, _, _ in d['colunas']) for l in linhas)
    return cab + '\r\n' + corpo


def cadastro(cx, alvo):
    """Um cadastro em documento, com a mesma folha dos livros."""
    if alvo not in CADASTROS:
        raise ErroEscrituracao(f'Relatório desconhecido: {alvo}.')
    d = CADASTROS[alvo]
    linhas = _linhas_cadastro(cx, alvo)
    emp = EMP.atual(cx) or {}

    cab_cols = ''.join(f'<th class="{cl}">{DOC.esc(r)}</th>'
                       for _, r, cl in d['colunas'])
    corpo_linhas = ''.join(
        '<tr>' + ''.join(
            f'<td class="{cl}">{DOC.esc(l.get(c))}</td>'
            for c, _, cl in d['colunas']) + '</tr>' for l in linhas)
    tabela = (f'<table class="dem"><thead><tr>{cab_cols}</tr></thead>'
              f'<tbody>{corpo_linhas}</tbody></table>') if linhas else \
             '<p class="aviso">Nada cadastrado.</p>'

    cab = (f"{DOC.esc(emp.get('nome'))} &middot; {d['nome']}")
    return _documento(
        titulo=f'{d["nome"]} — {DOC.esc(emp.get("nome"))}',
        capa=f'''
  <h1>{DOC.esc(d['nome'])}</h1>
  <p class="capa-emp">{DOC.esc(emp.get('nome'))}</p>
  <dl>
    <dt>CNPJ</dt><dd>{DOC.cnpj(emp.get('cnpj'))}</dd>
    <dt>Registros</dt><dd>{len(linhas)}</dd>
    <dt>Folhas</dt><dd><span class="js-total-folhas">—</span></dd>
  </dl>
  <p class="nota">Retrato do cadastro no momento da emissão.</p>''',
        cab=cab,
        corpo=f'<div class="bloco" data-continua="1">{tabela}</div>'), \
        {'alvo': alvo, 'nome': d['nome'], 'registros': len(linhas)}


# ---------------------------------------------------------------- a folha
def _documento(titulo, capa, cab, corpo):
    """Capa, miolo paginado pelo navegador, e o estilo comum."""
    return f'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>{titulo}</title>
<style>{DOC.ESTILO}{_ESTILO}</style>
</head><body>

<section class="folha termo">{capa}</section>

<div id="blocos" hidden data-cabecalho="{cab}" data-colunas="">{corpo}</div>

<script>{DOC.PAGINA}</script>
</body></html>'''


_ESTILO = """
.capa-emp{font-size:13pt; margin:0 0 16px}
.dem-tit{font-size:12pt; margin:0 0 3px; page-break-after:avoid}
.dem-nota{font-size:9pt; color:#555; margin:0 0 9px; max-width:86ch}
table.dem{width:100%; border-collapse:collapse; font-size:10pt;
          margin-bottom:14px}
table.dem th{font-size:8.5pt; text-transform:uppercase; letter-spacing:.04em;
             border-bottom:1px solid var(--linha); text-align:left;
             padding:3px 5px}
table.dem td{padding:2.5px 5px; border-bottom:1px solid #E8E8E8;
             vertical-align:top}
table.dem td.val,table.dem th.val,
table.dem td.num,table.dem th.num{text-align:right;
  font-variant-numeric:tabular-nums; white-space:nowrap; width:30mm}
table.dem td.cod,table.dem th.c-cod{font-family:'Courier New',monospace;
  font-size:9pt; white-space:nowrap}
table.dem td.meio,table.dem th.meio{text-align:center}
table.dem td.forte{font-weight:bold}
table.dem tr.total td{border-top:1.5px solid var(--linha)}
.roteiro{margin:0; padding-left:20px; font-size:10pt}
.roteiro li{margin-bottom:9px}
.notas-texto{white-space:pre-wrap; font-size:10.5pt}
.aviso{font-size:10pt; color:#8A5200}
table.dem th.c-nota,table.dem td.c-nota{width:13mm; text-align:center;
  font-size:9pt; color:#444}
.nota-item{margin-bottom:14px; page-break-inside:avoid}
.nota-tit{font-size:10.5pt; margin:0 0 4px}
.nota-ref{font-size:9pt; color:#555; margin:4px 0 0}
.aviso-lista{font-size:10pt; color:#8A5200; margin:4px 0 0; padding-left:20px}
.sub-dem{font-size:10.5pt; margin:14px 0 2px; page-break-after:avoid}
table.dem tr.grupo td{border-top:1px solid var(--linha);
  padding-top:5px}
"""
