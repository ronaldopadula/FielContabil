#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Os livros para a Junta Comercial: o que os termos têm de levar.

Um livro mal formado só é recusado lá na Junta, depois de assinado e
submetido -- e aí o contador descobre que o termo de abertura não tinha o
número do arquivamento. Por isso o que a norma exige está conferido aqui,
campo a campo, e não só no olho de quem leu a tela uma vez.

A referência é a Instrução Normativa DREI nº 82/2021, art. 5º, que lista o
conteúdo do termo de abertura (inciso I) e o do encerramento (inciso II), e
art. 6º, sobre quem assina. A paginação -- que o termo declara -- é medida
no navegador, e por isso não tem como ser conferida aqui; o que este
arquivo garante é que o número declarado vem do que foi medido, e não de
uma estimativa.
"""
import os
import re
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste                                                  # noqa: E402
import empresa as EMP                                              # noqa: E402
import escrituracao as E                                           # noqa: E402
import livros as LIV                                               # noqa: E402

LAB = '/tmp/teste-livros'
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


shutil.rmtree(LAB, ignore_errors=True)
os.makedirs(LAB)
base_teste.garante()
cam = base_teste.copia('livros', LAB)
cx = sqlite3.connect(cam, factory=E.Conexao)
cx.row_factory = sqlite3.Row
cx.usuario = 'teste'

DE, ATE = '2025-01-01', '2025-12-31'

# ------------------------------------------------- 1. o que falta, aparece
print('\n1. O livro não fecha enquanto faltar o que o termo exige')
faltas = LIV.confere(cx, 'diario', DE, ATE)
ok(any('arquivamento' in f and 'número' in f for f in faltas),
   'sem o número do arquivamento, não fecha', f'{faltas}')
ok(any('arquivamento' in f and 'data' in f for f in faltas),
   'sem a data do arquivamento, também não', f'{faltas}')

with cx:
    cx.execute("UPDATE empresa SET num_arquivamento = '', nome = ''")
faltas = LIV.confere(cx, 'diario', DE, ATE)
ok(any('nome empresarial' in f for f in faltas),
   'sem nome empresarial, não fecha', f'{faltas}')

with cx:
    cx.execute("UPDATE empresa SET nome = 'MARCENARIA AURORA LTDA.',"
               " num_arquivamento = '35212345678',"
               " data_arquivamento = '2021-06-15'")
ok(not LIV.confere(cx, 'diario', DE, ATE),
   'com tudo preenchido, fecha', f'{LIV.confere(cx, "diario", DE, ATE)}')

print('\n   período sem escrituração, e período com rascunho')
ok(any('Não há lançamento' in f
       for f in LIV.confere(cx, 'diario', '2019-01-01', '2019-12-31')),
   'período sem lançamento escriturado é recusado')

# o exercício aberto, porque 2025 está encerrado e não recebe lançamento
ABERTO_DE, ABERTO_ATE = '2026-01-01', '2026-12-31'
ok(not LIV.confere(cx, 'diario', ABERTO_DE, ABERTO_ATE),
   'o exercício aberto também fecha, antes do rascunho',
   f'{LIV.confere(cx, "diario", ABERTO_DE, ABERTO_ATE)}')
lid, _ = E.grava_lancamento(cx, {
    'data': '2026-06-10', 'diario': 'DIVER', 'estado': 'rascunho',
    'historico': 'Rascunho que não deveria deixar o livro fechar',
    'partidas': [{'conta': '1.01.01.01', 'dc': 'D', 'valor': '10,00'},
                 {'conta': '1.01.01.02', 'dc': 'C', 'valor': '10,00'}]})
cx.commit()
faltas = LIV.confere(cx, 'diario', ABERTO_DE, ABERTO_ATE)
ok(any('rascunho' in f for f in faltas),
   'rascunho dentro do período impede o fechamento -- ele não entraria no '
   'livro, e o livro sairia incompleto sem ninguém notar', f'{faltas}')
with cx:
    cx.execute('DELETE FROM partida WHERE lancamento_id = ?', (lid,))
    cx.execute('DELETE FROM lancamento WHERE id = ?', (lid,))
ok(not LIV.confere(cx, 'diario', ABERTO_DE, ABERTO_ATE),
   'sem o rascunho, volta a fechar')

# ------------------------------------- 2. o termo leva o que a norma pede
print('\n2. Termo de abertura: o conteúdo do art. 5º, I')
html, resumo = LIV.monta(cx, 'diario', DE, ATE)
abertura = html[html.find('Termo de Abertura'):html.find('id="blocos"')]
emp = EMP.atual(cx)

exigidos = [
    ('a) finalidade com o nome do livro', 'Livro Diário'),
    ('b) número de ordem', 'Número de ordem'),
    ('c) nome empresarial', emp['nome']),
    ('d) CNPJ', '11.222.333/0001-81'),
    ('e) município da sede', emp['municipio']),
    ('f) número do arquivamento', '35212345678'),
    ('f) data do arquivamento', '15/06/2021'),
]
for rotulo, trecho in exigidos:
    ok(trecho in abertura, f'o termo de abertura traz {rotulo}', trecho)
ok('Folhas' in abertura, 'e declara a quantidade de folhas')
ok('class="js-total-folhas"' in abertura,
   'o número de folhas é preenchido pela medição, não escrito pelo servidor')
# A classe tem prefixo js- de propósito: o paginador SOBRESCREVE o conteúdo
# do que ela marca. Quando se chamava "total", a linha de total de uma
# tabela -- "Resultado abrangente do exercício" -- era substituída pelo
# número de folhas, e a demonstração saía com uma linha virada em "4".
ok('class="total"' not in abertura,
   'e a classe que o paginador sobrescreve não colide com total de tabela')

print('\n   Termo de encerramento: o conteúdo do art. 5º, II')
encerramento = html[html.rfind('Termo de Encerramento'):]
for rotulo, trecho in (('a) finalidade', 'Livro Diário'),
                       ('b) número de ordem', 'Número de ordem'),
                       ('c) nome empresarial', emp['nome']),
                       ('d) período da escrituração', '31/12/2025')):
    ok(trecho in encerramento, f'o termo de encerramento traz {rotulo}')

print('\n   Assinaturas: art. 6º')
import signatarios as SG                                           # noqa: E402
assinantes = SG.lista(cx, so_ativos=True)
for a in assinantes:
    ok(a['nome'] in abertura and a['nome'] in encerramento,
       f'{a["nome"]} assina os dois termos')
contabil = [a for a in assinantes if a['crc']]
ok(contabil and all(f"CRC" in abertura for _ in contabil),
   'o contabilista aparece com o número do CRC, como o art. 6º exige')
ok('CPF 111.444.777-35' in abertura,
   'e o documento sai formatado, não como número cru')

# ----------------------------------------- 3. o número de ordem é sério
print('\n3. O número de ordem é sequencial e não se repete')
ok(LIV.proximo_numero(cx, 'diario') == 1,
   'o primeiro livro de um tipo é o número 1')
with cx:
    LIV.prepara(cx)
    cx.execute('INSERT INTO livro (tipo, numero_ordem, dt_ini, dt_fim,'
               ' folhas, lancamentos) VALUES (?,?,?,?,?,?)',
               ('diario', 1, DE, ATE, 20, 122))
ok(LIV.proximo_numero(cx, 'diario') == 2,
   'depois de registrado o 1, o próximo é o 2')
ok(LIV.proximo_numero(cx, 'razao') == 1,
   'e a sequência do razão é independente da do diário')
erro = None
try:
    with cx:
        cx.execute('INSERT INTO livro (tipo, numero_ordem, dt_ini, dt_fim)'
                   ' VALUES (?,?,?,?)', ('diario', 1, DE, ATE))
except sqlite3.IntegrityError as e:
    erro = str(e)
ok(erro is not None,
   'a própria base recusa dois livros com o mesmo número de ordem', f'{erro}')
ok(len(LIV.emitidos(cx)) == 1, 'e só o primeiro ficou registrado')

# --------------------------------------------------- 4. o miolo do livro
print('\n4. O miolo traz a escrituração')
ok(resumo['blocos'] > 100,
   f'o diário do ano tem {resumo["blocos"]} lançamentos', f'{resumo}')
ok('FOLHA/2025/01/0001' in html or re.search(r'\d{2}/\d{2}/2025', html),
   'com data e número de lançamento')
ok('Salários e Ordenados' in html, 'com o nome das contas')
ok('window.FOLHAS_DO_LIVRO' in html,
   'e com o script que pagina e conta as folhas')

html_r, resumo_r = LIV.monta(cx, 'razao', DE, ATE)
ok('Livro Razão' in html_r, 'o razão também sai')
ok('Saldo anterior' in html_r and 'Saldo final' in html_r,
   'com saldo anterior e final de cada conta')
ok(resumo_r['blocos'] > 10,
   f'e uma seção por conta com movimento ({resumo_r["blocos"]})')

# --------------------------------------- 5. base antiga não quebra a tela
print('\n5. Base criada antes desta funcionalidade')
velha = os.path.join(LAB, 'velha.db')
shutil.copy(cam, velha)
cx2 = sqlite3.connect(velha, factory=E.Conexao)
cx2.row_factory = sqlite3.Row
with cx2:
    cx2.execute('DROP TABLE IF EXISTS livro')
ok(not LIV.tem_tabela(cx2), 'a base não tem a tabela dos livros')
ok(LIV.emitidos(cx2) == [], 'listar não quebra, devolve vazio')
ok(LIV.proximo_numero(cx2, 'diario') == 1, 'e o próximo número é 1')
with cx2:
    LIV.prepara(cx2)
ok(LIV.tem_tabela(cx2), 'a primeira gravação cria a tabela')
cx2.close()

# ----------------------------------------------------- 6. o CSV exportado
print('\n6. CSV do diário e do razão')
# O CSV do diário ignorava o período: quem pedia um mês recebia a
# escrituração inteira da empresa, sem aviso. Num escritório, isso é
# exportar o ano todo de um cliente achando que exportou janeiro.
import app                                                        # noqa: E402

def csv(tipo, **q):
    return app.ep_exportar(cx, {'tipo': [tipo],
                                **{k: [v] for k, v in q.items()}})

inteiro = csv('diario', de='2025-01-01', ate='2025-12-31')
mes = csv('diario', de='2025-01-01', ate='2025-01-31')
ok(len(mes.splitlines()) < len(inteiro.splitlines()),
   'o CSV do diário respeita o período pedido',
   f'{len(mes.splitlines())} linhas no mês contra '
   f'{len(inteiro.splitlines())} no ano')
ok(all('/2025/01/' in l or l.startswith('Data') or '2025-01' in l
       for l in mes.splitlines()[1:]),
   'e só traz lançamentos do mês pedido',
   f'{[l[:40] for l in mes.splitlines()[1:4]]}')
ok(mes.splitlines()[0].startswith('Data;'),
   'com cabeçalho de colunas separado por ponto-e-vírgula')
ok(';' in inteiro and ',' in inteiro,
   'e decimal com vírgula, que é o que o Excel brasileiro espera')

conta = csv('diario', de='2025-01-01', ate='2025-12-31', conta='1.01.01.02')
ok(len(conta.splitlines()) < len(inteiro.splitlines()),
   'o filtro de conta também vale no CSV',
   f'{len(conta.splitlines())} contra {len(inteiro.splitlines())}')

razao = csv('razao', conta='1.01.01.02', de='2025-01-01', ate='2025-12-31')
ok(razao.splitlines()[0].startswith('Data;'), 'o razão exporta com cabeçalho')
ok(len(razao.splitlines()) > 2, 'e com movimento', f'{len(razao.splitlines())}')

cx.close()
shutil.rmtree(LAB, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
