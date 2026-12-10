#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Livro Diário e Livro Razão fechados, com termo de abertura e encerramento.

PARA QUE SERVE
--------------
A empresa que entrega a ECD não precisa disto: a autenticação pelo SPED
desobriga qualquer outra (IN DREI nº 82/2021, art. 2º, § 1º). Quem NÃO
entrega continua tendo de autenticar o livro na Junta Comercial, e é para
essa entrega que este módulo monta o documento.

NÃO É LIVRO DE PAPEL
--------------------
A mesma IN determina que os livros sejam exclusivamente digitais (art. 3º) e
que as Juntas não recebam novos livros em papel, preenchidos ou em branco
(art. 4º). O que sai daqui é um documento fechado, para ser assinado
digitalmente e submetido pela plataforma da Junta -- e que também imprime,
para quem quiser a via física no próprio arquivo.

O QUE OS TERMOS LEVAM (art. 5º)
-------------------------------
  abertura      finalidade do livro com o seu nome; número de ordem; nome
                empresarial; CNPJ; município da sede ou filial; número e
                data do arquivamento dos atos constitutivos na Junta;
                data e assinaturas
  encerramento  finalidade do livro com o seu nome; número de ordem; nome
                empresarial; período da escrituração; data e assinaturas

Assinam o interessado ou procurador e, quando for o caso, o contabilista
habilitado, com o número de inscrição no CRC (art. 6º). O sistema traz os
signatários do próprio cadastro -- os mesmos que vão ao J930 da ECD.

PROCEDÊNCIA DESTAS REGRAS
-------------------------
Os artigos acima foram lidos no texto da IN publicado fora do sítio do DREI,
porque o PDF oficial não abre para leitura automática. Confira a íntegra em
gov.br/empresas-e-negocios (DREI) antes de usar com um cliente, e confirme
a exigência de formato da Junta do seu estado, que varia.

O que este módulo NÃO faz: assinar digitalmente, transmitir à Junta, nem
decidir se a empresa está dispensada. Nada disso é tarefa de um gerador de
documento, e prometer o contrário seria pior do que não fazer.
"""
import os
import sys
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import demonstracoes as DEM
import documento as DOC                                        # noqa: E402
import empresa as EMP                                              # noqa: E402
from escrituracao import ErroEscrituracao, agora, brl              # noqa: E402

TIPOS = {
    'diario': {'nome': 'Livro Diário',
               'finalidade': 'Registro dos fatos contábeis em ordem '
                             'cronológica, por partidas dobradas'},
    'razao': {'nome': 'Livro Razão',
              'finalidade': 'Registro do movimento de cada conta do plano, '
                            'em ordem cronológica, com saldo'},
}

# A PAGINAÇÃO ACONTECE NO NAVEGADOR, e não aqui.
#
# O termo de abertura declara quantas folhas o livro tem, e esse número
# precisa ser o número de páginas que saem impressas. Tentar prever isso no
# servidor não funciona: a altura de cada linha depende de quantas vezes o
# histórico quebra na largura da coluna, o que depende da fonte, do corpo e
# da largura do papel. Duas tentativas de estimar erraram -- a primeira por
# 3 folhas, a segunda pelo dobro.
#
# Então o servidor entrega os blocos e um script que, ao abrir o documento,
# mede cada bloco de verdade, monta as folhas até encher, numera e escreve
# o total nos dois termos. É medido, não estimado.
#
# A consequência: o número de folhas só existe depois de o documento abrir.
# Quem registra o livro no sistema informa esse número, que a tela lê da
# própria página.

def tem_tabela(cx):
    """A base já conhece a tabela dos livros?

    Base criada antes desta funcionalidade não a tem, e consultar o que
    ainda não existe não pode derrubar a tela inteira -- quem abre Rotinas
    numa base antiga veria um erro de SQL no lugar do sistema.
    """
    return bool(cx.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' "
        " AND name = 'livro'").fetchone())


def prepara(cx):
    """Cria a tabela dos livros. Chamado na primeira gravação."""
    cx.executescript("""
        CREATE TABLE IF NOT EXISTS livro (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL, numero_ordem INTEGER NOT NULL,
            dt_ini TEXT NOT NULL, dt_fim TEXT NOT NULL,
            folhas INTEGER NOT NULL DEFAULT 0,
            lancamentos INTEGER NOT NULL DEFAULT 0,
            emitido_em TEXT NOT NULL DEFAULT '',
            emitido_por TEXT NOT NULL DEFAULT '',
            observacao TEXT NOT NULL DEFAULT ''
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ix_livro_ordem
            ON livro(tipo, numero_ordem);
    """)


def proximo_numero(cx, tipo):
    """O próximo número de ordem para este tipo de livro."""
    if not tem_tabela(cx):
        return 1
    r = cx.execute('SELECT MAX(numero_ordem) m FROM livro WHERE tipo = ?',
                   (tipo,)).fetchone()
    return (r['m'] or 0) + 1


def emitidos(cx, tipo=None):
    if not tem_tabela(cx):
        return []
    sql = 'SELECT * FROM livro'
    par = []
    if tipo:
        sql += ' WHERE tipo = ?'
        par.append(tipo)
    sql += ' ORDER BY tipo, numero_ordem'
    return [dict(r) for r in cx.execute(sql, par)]


def confere(cx, tipo, de, ate):
    """O que impede este livro de ser fechado. Lista vazia = pode fechar."""
    faltas = []
    if tipo not in TIPOS:
        faltas.append(f'Tipo de livro desconhecido: {tipo}.')
        return faltas

    emp = EMP.atual(cx) or {}
    for campo, rotulo in (('nome', 'nome empresarial'), ('cnpj', 'CNPJ'),
                          ('municipio', 'município da sede')):
        if not DOC.texto(emp.get(campo)):
            faltas.append(f'O cadastro da empresa está sem {rotulo}, que o '
                          'termo de abertura exige.')
    if not DOC.texto(emp.get('num_arquivamento')):
        faltas.append('Falta o número do arquivamento dos atos constitutivos '
                      'na Junta Comercial, exigido no termo de abertura. '
                      'Preencha em Empresa.')
    if not DOC.texto(emp.get('data_arquivamento')):
        faltas.append('Falta a data do arquivamento dos atos constitutivos '
                      'na Junta Comercial, exigida no termo de abertura. '
                      'Preencha em Empresa.')

    import signatarios as SG
    assinantes = SG.lista(cx, so_ativos=True)
    if not assinantes:
        faltas.append('Nenhum signatário cadastrado. Os termos são assinados '
                      'pelo interessado e, quando for o caso, pelo '
                      'contabilista com o número do CRC.')
    else:
        contabil = [a for a in assinantes if DOC.texto(a['crc'])]
        if not contabil:
            faltas.append('Nenhum signatário com CRC. O termo assinado por '
                          'contabilista leva o número de inscrição no CRC.')

    if de > ate:
        faltas.append('A data inicial é posterior à final.')

    n = cx.execute(
        "SELECT COUNT(*) n FROM lancamento WHERE estado = 'escriturado'"
        '  AND data >= ? AND data <= ?', (de, ate)).fetchone()['n']
    if not n:
        faltas.append('Não há lançamento escriturado neste período. Um livro '
                      'sem escrituração não se autentica.')

    rasc = cx.execute(
        "SELECT COUNT(*) n FROM lancamento WHERE estado = 'rascunho'"
        '  AND data >= ? AND data <= ?', (de, ate)).fetchone()['n']
    if rasc:
        faltas.append(f'Há {rasc} lançamento(s) em rascunho dentro do '
                      'período. Eles não entram no livro: escriture ou '
                      'descarte antes de fechar.')
    return faltas


# ------------------------------------------------------------- o conteúdo
def _lancamentos(cx, de, ate):
    """Os lançamentos do período, cada um com as suas partidas."""
    lancs = [dict(r) for r in cx.execute(
        "SELECT id, data, numero, diario, referencia, historico, valor"
        "  FROM lancamento WHERE estado = 'escriturado'"
        '   AND data >= ? AND data <= ?'
        '  ORDER BY data, num_ecd, id', (de, ate))]
    if not lancs:
        return []
    marcas = ','.join('?' * len(lancs))
    porlanc = {}
    for r in cx.execute(
            'SELECT p.lancamento_id, p.conta, p.debito, p.credito,'
            '       p.texto_ecd, c.descricao nome'
            '  FROM partida p LEFT JOIN conta c ON c.codigo = p.conta'
            f' WHERE p.lancamento_id IN ({marcas})'
            '  ORDER BY p.debito DESC, p.id', [x['id'] for x in lancs]):
        porlanc.setdefault(r['lancamento_id'], []).append(dict(r))
    for l in lancs:
        l['partidas'] = porlanc.get(l['id'], [])
    return lancs


def _contas_do_razao(cx, de, ate):
    """Cada conta analítica com movimento, com as suas linhas e saldos."""
    codigos = [r['conta'] for r in cx.execute(
        'SELECT DISTINCT p.conta FROM partida p'
        '  JOIN lancamento l ON l.id = p.lancamento_id'
        " WHERE l.estado = 'escriturado' AND p.data >= ? AND p.data <= ?"
        '  ORDER BY p.conta', (de, ate))]
    saida = []
    ano = int(de[:4])
    for cod in codigos:
        nome = cx.execute('SELECT descricao FROM conta WHERE codigo = ?',
                          (cod,)).fetchone()
        linhas = [dict(r) for r in cx.execute(
            'SELECT p.data, l.numero, p.referencia, l.historico,'
            '       p.debito, p.credito'
            '  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id'
            " WHERE l.estado = 'escriturado' AND p.conta = ?"
            '   AND p.data >= ? AND p.data <= ?'
            '  ORDER BY p.data, l.num_ecd, p.id', (cod, de, ate))]
        ant = DEM.saldo(cx, cod, _dia_anterior(de), abertura=ano)
        saldo = ant
        for l in linhas:
            saldo += (l['debito'] or 0) - (l['credito'] or 0)
            l['saldo'] = saldo
        saida.append({'codigo': cod,
                      'nome': nome['descricao'] if nome else '',
                      'saldo_anterior': ant, 'saldo_final': saldo,
                      'linhas': linhas})
    return saida


def _dia_anterior(iso):
    from datetime import datetime, timedelta
    d = datetime.strptime(iso, '%Y-%m-%d') - timedelta(days=1)
    return d.strftime('%Y-%m-%d')


# --------------------------------------------------------------- o papel
def monta(cx, tipo, de, ate, numero_ordem=None, folhas=None):
    """O livro inteiro, em HTML pronto para imprimir ou virar PDF.

    Devolve (html, resumo). O resumo serve para registrar o livro.
    """
    if tipo not in TIPOS:
        raise ErroEscrituracao(f'Tipo de livro desconhecido: {tipo}.')
    emp = EMP.atual(cx) or {}
    import signatarios as SG
    assinantes = SG.lista(cx, so_ativos=True)
    T = TIPOS[tipo]
    ordem = numero_ordem or proximo_numero(cx, tipo)

    blocos = (_blocos_diario(cx, de, ate) if tipo == 'diario'
              else _blocos_razao(cx, de, ate))
    n_itens = sum(len(b['linhas']) for b in blocos)

    # Pagina primeiro, escreve os termos depois: é a contagem real das
    # folhas que entra no termo de abertura, e não uma estimativa. As duas
    # folhas dos termos entram na conta, como manda a praxe de livro
    # encadernado -- elas são folhas do mesmo instrumento.
    miolo = ''.join(_bloco_html(b) for b in blocos)

    # O diário repete os títulos de coluna em toda folha; o razão já os
    # traz na tabela de cada conta.
    colunas = ('&lt;div class=&quot;colunas&quot;&gt;&lt;span&gt;Data&lt;/span&gt;'
               '&lt;span&gt;Lançamento&lt;/span&gt;&lt;span&gt;Conta&lt;/span&gt;'
               '&lt;span&gt;Débito&lt;/span&gt;&lt;span&gt;Crédito&lt;/span&gt;'
               '&lt;/div&gt;') if tipo == 'diario' else ''
    hoje = date.today().strftime('%Y-%m-%d')
    cab = (f"{DOC.esc(emp.get('nome'))} &middot; CNPJ {DOC.cnpj(emp.get('cnpj'))}"
           f" &middot; {T['nome']} nº {ordem}")

    html = f'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>{T['nome']} nº {ordem} — {DOC.esc(emp.get('nome'))}</title>
<style>{DOC.ESTILO}</style>
</head><body>

<section class="folha termo">
  <h1>Termo de Abertura</h1>
  <dl>
    <dt>Finalidade</dt><dd>{T['nome']} — {T['finalidade']}</dd>
    <dt>Número de ordem</dt><dd>{ordem}</dd>
    <dt>Nome empresarial</dt><dd>{DOC.esc(emp.get('nome'))}</dd>
    <dt>CNPJ</dt><dd>{DOC.cnpj(emp.get('cnpj'))}</dd>
    <dt>Município da sede</dt>
      <dd>{DOC.esc(emp.get('municipio'))}{
          ' — ' + DOC.esc(emp.get('uf')) if emp.get('uf') else ''}</dd>
    <dt>Arquivamento dos atos constitutivos</dt>
      <dd>nº {DOC.esc(emp.get('num_arquivamento'))}, em
          {DOC.data_br(emp.get('data_arquivamento'))}{
          ', NIRE ' + DOC.esc(emp.get('nire')) if emp.get('nire') else ''}</dd>
    <dt>Folhas</dt><dd><span class="js-total-folhas">—</span>, numeradas
      sequencialmente</dd>
  </dl>
  <p class="nota">Este instrumento contém a escrituração do período de
    {DOC.data_br(de)} a {DOC.data_br(ate)}.</p>
  <p class="local">{DOC.esc(emp.get('municipio'))}, {DOC.data_br(hoje)}.</p>
  {DOC.assinaturas(assinantes)}
</section>

<div id="blocos" hidden data-cabecalho="{cab}"
     data-colunas="{colunas}">{miolo}</div>

<section class="folha termo">
  <h1>Termo de Encerramento</h1>
  <dl>
    <dt>Finalidade</dt><dd>{T['nome']} — {T['finalidade']}</dd>
    <dt>Número de ordem</dt><dd>{ordem}</dd>
    <dt>Nome empresarial</dt><dd>{DOC.esc(emp.get('nome'))}</dd>
    <dt>Período da escrituração</dt>
      <dd>{DOC.data_br(de)} a {DOC.data_br(ate)}</dd>
    <dt>Folhas</dt><dd><span class="js-total-folhas">—</span></dd>
  </dl>
  <p class="local">{DOC.esc(emp.get('municipio'))}, {DOC.data_br(hoje)}.</p>
  {DOC.assinaturas(assinantes)}
</section>

<script>{DOC.PAGINA}</script>
</body></html>'''

    # As folhas só se sabem depois de o documento abrir e se medir; quem
    # registra o livro informa o número que a página mostra.
    resumo = {'tipo': tipo, 'numero_ordem': ordem, 'dt_ini': de,
              'dt_fim': ate, 'folhas': 0, 'itens': n_itens,
              'blocos': len(blocos), 'nome': T['nome']}
    return html, resumo


def _blocos_diario(cx, de, ate):
    """Cada lançamento vira um bloco indivisível de linhas HTML."""
    blocos = []
    for l in _lancamentos(cx, de, ate):
        linhas = [f'''<tr class="lanc-cab">
        <td class="dt">{DOC.data_br(l['data'])}</td>
        <td class="num">{DOC.esc(l['numero'])}</td>
        <td class="ref" colspan="3">{DOC.esc(l['referencia'] or '')}</td></tr>''']
        for p in l['partidas']:
            d = brl(int(round((p['debito'] or 0) * 100))) if p['debito'] else ''
            c = brl(int(round((p['credito'] or 0) * 100))) if p['credito'] else ''
            linhas.append(f'''<tr><td></td>
        <td class="cod">{DOC.esc(p['conta'])}</td>
        <td>{DOC.esc(p['nome'] or '')}</td>
        <td class="val">{d}</td><td class="val">{c}</td></tr>''')
        linhas.append(f'''<tr class="hist"><td></td>
        <td colspan="4">{DOC.esc(l['historico'] or '')}</td></tr>''')
        blocos.append({'linhas': linhas, 'cab': None,
                       'thead': False})
    return blocos


def _blocos_razao(cx, de, ate):
    """Cada conta vira um bloco, com cabeçalho repetido se ela continuar."""
    blocos = []
    for c in _contas_do_razao(cx, de, ate):
        cab = (f'''<h2 class="conta-tit"><span class="cod">{DOC.esc(c['codigo'])}'''
               f'''</span> {DOC.esc(c['nome'])}</h2>''')
        linhas = [f'''<tr class="ant"><td colspan="5">Saldo anterior</td>
        <td class="val">{_saldo(c['saldo_anterior'])}</td></tr>''']
        for l in c['linhas']:
            d = brl(int(round((l['debito'] or 0) * 100))) if l['debito'] else ''
            cr = brl(int(round((l['credito'] or 0) * 100))) if l['credito'] else ''
            linhas.append(f'''<tr><td class="dt">{DOC.data_br(l['data'])}</td>
        <td class="num">{DOC.esc(l['numero'])}</td>
        <td>{DOC.esc(l['historico'] or '')}</td>
        <td class="val">{d}</td><td class="val">{cr}</td>
        <td class="val">{_saldo(l['saldo'])}</td></tr>''')
        linhas.append(f'''<tr class="fim"><td colspan="5">Saldo final</td>
        <td class="val">{_saldo(c['saldo_final'])}</td></tr>''')
        blocos.append({'linhas': linhas, 'cab': cab,
                       'thead': True})
    return blocos


CAB_RAZAO = ('''<thead><tr><th>Data</th><th>Lançamento</th><th>Histórico</th>
      <th class="val">Débito</th><th class="val">Crédito</th>
      <th class="val">Saldo</th></tr></thead>''')


def _bloco_html(b):
    """Um bloco solto: o script da página decide em que folha ele cai."""
    partes = []
    if b['cab']:
        partes.append(b['cab'])
    thead = CAB_RAZAO if b.get('thead') else ''
    classe = 'razao' if b.get('thead') else 'lanc'
    partes.append(f'<table class="{classe}">{thead}<tbody>'
                  + ''.join(b['linhas']) + '</tbody></table>')
    return ('<div class="bloco" data-continua="'
            + ('1' if b['cab'] else '0') + '">'
            + ''.join(partes) + '</div>')



def _saldo(v):
    if abs(v) < 0.005:
        return '—'
    return brl(int(round(abs(v) * 100))) + (' D' if v > 0 else ' C')


