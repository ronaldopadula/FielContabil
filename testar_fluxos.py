#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A DFC e as notas explicativas.

Uma DFC que fecha e mente é o pior resultado possível: ninguém confere o
que bate. Então aqui não se confere só se "sai alguma coisa" -- confere-se
que o método direto chega ao mesmo caixa que a conciliação do item 20A, e
que a variação apurada chega ao saldo do balanço. Se qualquer um dos dois
deixar de valer, a classificação das contas está errada em algum lugar.

Das notas, o que se confere é a amarração: o número que aparece na peça
tem de ser o número da nota, inclusive depois de excluir ou mover uma --
que é quando a numeração costuma sair do lugar.
"""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste                                                  # noqa: E402
import empresa as EMP                                              # noqa: E402
import escrituracao as E                                           # noqa: E402
import fluxos as FX                                                # noqa: E402
import notas as NT                                                 # noqa: E402
import relatorios as REL                                           # noqa: E402

LAB = '/tmp/teste-fluxos'
ANO = 2025
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


shutil.rmtree(LAB, ignore_errors=True)
os.makedirs(LAB)
base_teste.garante()
cam = base_teste.copia('fluxos', LAB)
cx = sqlite3.connect(cam, factory=E.Conexao)
cx.row_factory = sqlite3.Row
cx.usuario = 'teste'
INI, FIM = EMP.periodo(cx, ANO)

# ------------------------------------------------- 1. sem classificação
print('\n1. Sem classificação, a DFC não é calculada')
with cx:
    FX.prepara(cx)
    cx.execute("UPDATE conta SET fluxo = '', sem_caixa = 0")
faltas = FX.confere(cx, ANO, INI, FIM)
ok(any('caixa' in f.lower() for f in faltas),
   'sem conta de caixa marcada, recusa', f'{faltas}')
ok(any('classificação' in f for f in faltas),
   'e aponta as contas que faltam classificar', f'{faltas}')

# ------------------------------------------------------- 2. a sugestão
print('\n2. A sugestão, que quem escritura confirma')
with cx:
    n = FX.aplica_sugestoes(cx)
ok(n > 20, f'classificou {n} contas', f'{n}')
caixas = [r['codigo'] for r in cx.execute(
    "SELECT codigo FROM conta WHERE fluxo = 'C' ORDER BY codigo")]
ok('1.01.01.01' in caixas and '1.01.01.02' in caixas,
   'caixa e banco reconhecidos como caixa e equivalentes', f'{caixas}')
inv = {r['codigo'] for r in cx.execute("SELECT codigo FROM conta "
                                       " WHERE fluxo = 'I'")}
ok('1.02.03.01' in inv, 'máquinas e equipamentos como investimento')
fin = {r['codigo'] for r in cx.execute("SELECT codigo FROM conta "
                                       " WHERE fluxo = 'F'")}
ok('2.03.01.01' in fin, 'capital social como financiamento')

sem = {r['codigo'] for r in cx.execute('SELECT codigo FROM conta '
                                       ' WHERE sem_caixa = 1')}
ok('3.04.02.03' in sem, 'depreciação marcada como item sem efeito caixa')
ok('3.05.01' not in sem,
   'e a provisão para IRPJ NÃO: ela vira passivo e é paga, não é ajuste',
   f'{sorted(sem)}')
ok(not any(c.startswith('1') or c.startswith('2') for c in sem),
   'só conta de resultado entra como ajuste -- a depreciação acumulada '
   'somaria o mesmo ajuste duas vezes', f'{sorted(sem)}')
ok(not FX.confere(cx, ANO, INI, FIM), 'agora a DFC pode ser calculada',
   f'{FX.confere(cx, ANO, INI, FIM)}')

# -------------------------------------------- 3. o direto fecha com tudo
print('\n3. O método direto fecha com o balanço')
d = FX.direto(cx, ANO, INI, FIM)
ok(d['confere'],
   'caixa inicial mais a variação apurada dá o caixa final do balanço',
   f'{d["caixa_inicial"]} + {d["total"]} != {d["caixa_final"]}')
ok(not d['nao_classificado'], 'nenhum movimento ficou fora dos grupos',
   f'{d["nao_classificado"][:3]}')
ok(len(d['grupos']) == 3, 'três grupos de atividade')

# A integralização da Aurora foi parte em dinheiro e parte em bens. Só a
# parte em dinheiro é fluxo de caixa; a outra é transação do item 43.
inv_total = [g for g in d['grupos'] if g['classe'] == FX.INVESTIMENTO][0]
ok(abs(inv_total['total']) < 0.005,
   'a aquisição integralizada em bens não entra como investimento: não '
   'houve caixa', f'{inv_total["total"]}')
fin_total = [g for g in d['grupos'] if g['classe'] == FX.FINANCIAMENTO][0]
ok(abs(fin_total['total'] - 180000.00) < 0.01,
   'o financiamento traz só a parte em dinheiro da integralização',
   f'{fin_total["total"]}')

sc = FX.sem_caixa_relevantes(cx, INI, FIM)
total_sc = round(sum(x['valor'] for x in sc), 2)
ok(abs(total_sc - 120000.00) < 0.01,
   'e os bens integralizados aparecem como transação sem caixa (item 43)',
   f'{total_sc}: {[(x["conta"], x["valor"]) for x in sc]}')
ok(not any('Deprecia' in x['descricao'] for x in sc),
   'a depreciação não é listada ali: é ajuste, não transação com terceiro',
   f'{[x["descricao"] for x in sc]}')

# ------------------------------------- 4. a conciliação do item 20A fecha
print('\n4. A conciliação do item 20A bate com o direto')
oper = [g for g in d['grupos'] if g['classe'] == FX.OPERACIONAL][0]['total']
c = FX.conciliacao(cx, ANO, INI, FIM, oper)
ok(c['confere'],
   'do lucro líquido, pelos ajustes e variações, chega-se ao mesmo caixa '
   'operacional que o método direto apurou',
   f'conciliação {c["caixa_operacional"]} contra direto {oper}, '
   f'diferença {c["diferenca"]}')
ok(any('Deprecia' in a['descricao'] for a in c['ajustes']),
   'a depreciação entra como ajuste')
ok(c['ajustes'] and all(a['valor'] > 0 for a in c['ajustes']),
   'somando de volta ao lucro, porque não saiu dinheiro')

print('\n   classificação fora do que o item 34A encoraja')
with cx:
    cx.execute("INSERT OR REPLACE INTO conta (codigo, descricao, tipo,"
               " nivel, fluxo) VALUES ('3.06.01','Juros Recebidos','A',3,'I')")
avisos = FX.fora_do_padrao(cx)
ok(any('34A' in a or 'operacional' in a for a in avisos),
   'juros recebidos fora do operacional geram aviso', f'{avisos}')
with cx:
    cx.execute("DELETE FROM conta WHERE codigo = '3.06.01'")

# ------------------------------------------------ 5. notas e marcadores
print('\n5. Notas: o número na peça é o número da nota')
with cx:
    NT.prepara(cx)
    a = NT.grava(cx, {'exercicio': ANO, 'titulo': 'Contexto operacional',
                      'texto': 'A companhia fabrica móveis.', 'marcas': []})
    b = NT.grava(cx, {'exercicio': ANO, 'titulo': 'Imobilizado',
                      'texto': 'Ao custo, menos depreciação.',
                      'marcas': [{'peca': 'BP', 'conta': '1.02.03.01'}]})
    cc = NT.grava(cx, {'exercicio': ANO, 'titulo': 'Receita',
                       'texto': 'Reconhecida na transferência de controle.',
                       'marcas': [{'peca': 'DRE', 'conta': '3.01.01'}]})
ok([n['numero'] for n in NT.lista(cx, ANO)] == [1, 2, 3],
   'as notas são numeradas em sequência')
m = NT.marcadores(cx, ANO)
ok(m.get(('BP', '1.02.03.01')) == [2], 'o marcador do imobilizado é a nota 2',
   f'{m}')

html, _ = REL.demonstracoes(cx, ANO)
ok('<th class="c-nota">Nota</th>' in html,
   'a peça marcada ganha a coluna Nota')
ok('2. Imobilizado' in html, 'e a nota aparece numerada no documento')

print('\n   excluir uma nota renumera as seguintes')
with cx:
    NT.exclui(cx, a['id'])
restantes = NT.lista(cx, ANO)
ok([n['numero'] for n in restantes] == [1, 2],
   'as seguintes andam para trás', f'{[n["numero"] for n in restantes]}')
m = NT.marcadores(cx, ANO)
ok(m.get(('BP', '1.02.03.01')) == [1],
   'e o marcador acompanha: o imobilizado agora aponta para a nota 1',
   f'{m}')
ok(m.get(('DRE', '3.01.01')) == [2], 'a receita, para a 2', f'{m}')

print('\n   mover uma nota leva o marcador junto')
with cx:
    NT.move(cx, cc['id'], 1)
m = NT.marcadores(cx, ANO)
ok(m.get(('DRE', '3.01.01')) == [1] and m.get(('BP', '1.02.03.01')) == [2],
   'a receita virou nota 1 e o imobilizado, nota 2', f'{m}')

print('\n   uma nota precisa de texto')
erro = None
try:
    with cx:
        NT.grava(cx, {'exercicio': ANO, 'titulo': 'Vazia', 'texto': '  '})
except E.ErroEscrituracao as ex:
    erro = str(ex)
ok(erro and 'texto' in erro, 'nota sem texto é recusada', f'{erro}')

erro = None
try:
    with cx:
        NT.grava(cx, {'exercicio': ANO, 'titulo': 'Marcador solto',
                      'texto': 'Texto qualquer.',
                      'marcas': [{'peca': 'BP', 'conta': '9.99.99'}]})
except E.ErroEscrituracao as ex:
    erro = str(ex)
ok(erro and 'não existe' in erro,
   'marcador apontando para conta inexistente é recusado', f'{erro}')

# -------------------------------------------- 6. base sem as novidades
print('\n6. Base criada antes destas funcionalidades')
velha = os.path.join(LAB, 'velha.db')
shutil.copy(cam, velha)
cx2 = sqlite3.connect(velha, factory=E.Conexao)
cx2.row_factory = sqlite3.Row
with cx2:
    cx2.execute('DROP TABLE IF EXISTS nota')
    cx2.execute('DROP TABLE IF EXISTS nota_marca')
ok(NT.lista(cx2, ANO) == [], 'listar notas não quebra')
ok(NT.marcadores(cx2, ANO) == {}, 'nem os marcadores')
html2, _ = REL.demonstracoes(cx2, ANO)
ok('Notas Explicativas' in html2,
   'e o documento sai com o roteiro das notas')
cx2.close()

cx.close()
shutil.rmtree(LAB, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
