#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""As demonstrações contábeis e os relatórios de cadastro.

Uma demonstração errada é pior do que nenhuma: ela vai a assembleia com
cara de certa. Então o que se confere aqui não é se "sai alguma coisa" --
é se os números batem entre as peças e com a escrituração.

A DRA tem de fechar com a DRE, a DLPA tem de fechar com a DMPL, e o
patrimônio líquido que decide a dispensa da DFC tem de ser o do balanço.
Quando isso deixar de valer, o defeito aparece aqui, e não na mesa de quem
assinou.
"""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste                                                  # noqa: E402
import demonstracoes as DEM                                        # noqa: E402
import empresa as EMP                                              # noqa: E402
import escrituracao as E                                           # noqa: E402
import relatorios as REL                                           # noqa: E402

LAB = '/tmp/teste-relatorios'
ANO = 2025
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


shutil.rmtree(LAB, ignore_errors=True)
os.makedirs(LAB)
base_teste.garante()
cam = base_teste.copia('relatorios', LAB)
cx = sqlite3.connect(cam, factory=E.Conexao)
cx.row_factory = sqlite3.Row
cx.usuario = 'teste'
INI, FIM = EMP.periodo(cx, ANO)

# -------------------------------------------- 1. as peças fecham entre si
print('\n1. Os números batem entre as peças')
dre = DEM.resultado(cx, ANO, INI, FIM, inicio_exercicio=INI)
liquido = dre[0]['vl_fim'] * (-1 if dre[0].get('dc_fim') == 'D' else 1)
dra = DEM.abrangente(cx, ANO, INI, FIM, inicio_exercicio=INI)
ok(abs(dra['resultado_liquido'] - liquido) < 0.005,
   'a DRA parte do mesmo resultado líquido da DRE',
   f'DRA {dra["resultado_liquido"]} contra DRE {liquido}')
ok(abs(dra['resultado_abrangente']
       - (dra['resultado_liquido'] + dra['total_outros'])) < 0.005,
   'e o abrangente é o líquido mais os outros resultados abrangentes')
ok(dra['sem_itens'] == (not dra['outros']),
   'a marca de "sem itens" corresponde à lista vazia')

dlpa = DEM.lucros_acumulados(cx, ANO, INI, FIM)
soma = sum(f['valor'] for f in dlpa['fatos'])
ini_c = dlpa['saldo_inicial'] * (1 if dlpa['dc_inicial'] == 'C' else -1)
fim_c = dlpa['saldo_final'] * (1 if dlpa['dc_final'] == 'C' else -1)
ok(abs((ini_c + soma) - fim_c) < 0.005,
   'na DLPA, saldo inicial mais os fatos do período dá o saldo final',
   f'{ini_c} + {soma} != {fim_c}')

mut = DEM.mutacoes(cx, ANO, INI, FIM)
conta_lpa = [m for m in mut if m['cod_agl'] == dlpa['conta']]
ok(conta_lpa, 'a conta da DLPA aparece na DMPL', f'{dlpa["conta"]}')
if conta_lpa:
    m = conta_lpa[0]
    ok(abs(m['vl_fim'] - dlpa['saldo_final']) < 0.005
       and m['dc_fim'] == dlpa['dc_final'],
       'e com o mesmo saldo final nas duas peças',
       f'DMPL {m["vl_fim"]} {m["dc_fim"]} contra '
       f'DLPA {dlpa["saldo_final"]} {dlpa["dc_final"]}')

bal = DEM.balanco(cx, ANO, INI, FIM)
pl = [l for l in bal if l['cod_agl'] == '2.03']
disp = REL._dispensa_dfc(cx, ANO, FIM)
if pl:
    ok(abs(disp['pl'] - pl[0]['vl_fim']) < 0.005,
       'o PL que decide a dispensa da DFC é o do balanço',
       f'{disp["pl"]} contra {pl[0]["vl_fim"]}')
ok(disp['limite'] == 2_000_000.00,
   'o limite da dispensa é R$ 2.000.000,00 — Lei 6.404/1976, art. 176, § 6º',
   f'{disp["limite"]}')
ok(disp['dispensada'] is (disp['pl'] < disp['limite']),
   'e a dispensa é decidida por comparação com esse limite')

# ------------------------------------------ 2. o documento traz as peças
print('\n2. O conjunto que a lei pede')
ok(not REL.confere(cx, ANO), 'o conjunto pode ser emitido',
   f'{REL.confere(cx, ANO)}')
html, r = REL.demonstracoes(cx, ANO)
ok(r['blocos'] == 7, 'sete peças no conjunto', f'{r["blocos"]}')
for peca in ('Balanço Patrimonial',
             'Demonstração do Resultado do Exercício',
             'Demonstração do Resultado Abrangente',
             'Demonstração das Mutações do Patrimônio Líquido',
             'Demonstração de Lucros ou Prejuízos Acumulados',
             'Demonstração dos Fluxos de Caixa',
             'Notas Explicativas'):
    ok(peca in html, f'o documento traz: {peca}')

ok('art. 176' in html, 'e cita a norma de que a exigência vem')
ok('fluxos de caixa' in html.lower(),
   'a DFC é mencionada — ausência sem explicação é pior do que ausência')
ok('não calcula a DFC' in html or 'dispensada' in html,
   'dizendo se a companhia está dispensada ou se o sistema não a calcula')

print('\n   o que o paginador sobrescreve não colide com as tabelas')
ok('class="js-total-folhas"' in html,
   'o total de folhas tem classe própria')
ok(html.count('<tr class="total">') > 0,
   'e as linhas de total das tabelas continuam com a sua')

print('\n   notas explicativas')
ok('<ol class="roteiro">' in html,
   'sem texto, o documento abre o roteiro das notas')
ok('escreva as notas' in html and 'Rotinas' in html,
   'e diz onde escrever as notas, em vez de inventá-las')
com_notas, _ = REL.demonstracoes(cx, ANO, notas='Nota 1. Texto do contador.')
ok('Nota 1. Texto do contador.' in com_notas,
   'com texto, o documento o transcreve')
ok('<ol class="roteiro">' not in com_notas,
   'e o roteiro sai de cena -- a palavra fica no estilo, o roteiro não')

# ------------------------------------------- 3. relatórios de cadastro
print('\n3. Relatórios de cadastro, em documento e em CSV')
ok(len(REL.CADASTROS) >= 8, f'{len(REL.CADASTROS)} cadastros cobertos')
for alvo, d in REL.CADASTROS.items():
    linhas = REL._linhas_cadastro(cx, alvo)
    doc, resumo = REL.cadastro(cx, alvo)
    csv = REL.cadastro_csv(cx, alvo)
    cab = csv.splitlines()[0]
    esperado = ';'.join(r for _, r, _ in d['colunas'])
    bom = (resumo['registros'] == len(linhas)
           and cab == esperado
           and len(csv.splitlines()) == len(linhas) + 1
           and d['nome'] in doc)
    ok(bom, f'{d["nome"]}: documento e CSV com os mesmos {len(linhas)} '
            'registros e as mesmas colunas',
       f'doc {resumo["registros"]} | csv {len(csv.splitlines())-1} | {cab}')

print('\n   casos que não podem derrubar a tela')
erro = None
try:
    REL.cadastro(cx, 'inexistente')
except E.ErroEscrituracao as e:
    erro = str(e)
ok(erro and 'desconhecido' in erro, 'relatório inexistente é recusado com '
   'mensagem, não com erro de SQL', f'{erro}')

sem_livro = os.path.join(LAB, 'sem-livro.db')
shutil.copy(cam, sem_livro)
cx2 = sqlite3.connect(sem_livro, factory=E.Conexao)
cx2.row_factory = sqlite3.Row
with cx2:
    cx2.execute('DROP TABLE IF EXISTS livro')
ok(REL._linhas_cadastro(cx2, 'livros') == [],
   'base sem a tabela de livros devolve lista vazia, e não exceção')
doc, resumo = REL.cadastro(cx2, 'livros')
ok(resumo['registros'] == 0 and 'Nada cadastrado' in doc,
   'e o documento sai dizendo que não há nada')
cx2.close()

# ------------------------------------------ 4. exercício sem escrituração
print('\n4. Exercício sem escrituração')
faltas = REL.confere(cx, 2019)
ok(any('Não há escrituração' in f or 'não está cadastrado' in f
       for f in faltas),
   'um exercício vazio é recusado antes de gerar documento nenhum',
   f'{faltas}')

cx.close()
shutil.rmtree(LAB, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
