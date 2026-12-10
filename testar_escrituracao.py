#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes do nucleo de escrituracao, sobre uma copia descartavel da base."""
import os, shutil, sqlite3, sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste
import escrituracao as E                                              # noqa: E402

COPIA = '/tmp/teste-escrituracao.db'
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA)

# Retrato ANTES de o teste mexer em qualquer coisa.
ABERTO_ANTES = int(cx.execute(
    "SELECT valor FROM config WHERE chave = 'exercicio_aberto'"
).fetchone()[0] or 0)
PARTIDAS_ANTES = [(r[0], r[1]) for r in cx.execute(
    'SELECT ano, COUNT(*) FROM partida GROUP BY ano ORDER BY ano')]
ATIVO_ANTES = cx.execute(
    "SELECT ROUND(SUM(debito-credito),2) FROM partida "
    " WHERE data<=? AND SUBSTR(conta,1,1)='1'",
    (f'{ABERTO_ANTES - 1}-12-31',)).fetchone()[0]
cx.row_factory = sqlite3.Row

falhas = []


def ok(cond, msg, det=''):
    print(f'  [{"OK " if cond else "FALHA"}] {msg}' + (f' -> {det}' if not cond and det else ''))
    if not cond:
        falhas.append(msg)


def recusa(dados, esperado, msg):
    """O lancamento deve ser recusado, e a mensagem deve explicar por que."""
    try:
        E.grava_lancamento(cx, dados)
        ok(False, msg, 'foi aceito, deveria ter sido recusado')
    except E.ErroEscrituracao as e:
        achou = any(esperado.lower() in x.lower() for x in e.erros)
        ok(achou, msg, f'recusou por outro motivo: {e.erros}')


BOM = {'data': '2026-11-15', 'diario': 'DIVER',
       'historico': 'Pagamento de energia elétrica da sede, conforme fatura 123.',
       'referencia': 'Energia Elétrica - Pagamento',
       'partidas': [{'conta': '3.04.02.01', 'valor': '1.234,56', 'dc': 'D'},
                    {'conta': '1.01.01.02', 'valor': '1.234,56', 'dc': 'C'}]}

print('1. Conversao de valores')
for entrada, esperado in [('1.234,56', 123456), ('1234.56', 123456), ('0,01', 1),
                          (1234.56, 123456), ('1.000.000,00', 100000000), ('', 0),
                          ('0,07', 7), (0.1 + 0.2, 30)]:
    ok(E.cent(entrada) == esperado, f'{entrada!r} -> {esperado} centavos', f'deu {E.cent(entrada)}')

print('\n2. Lancamento recusado quando nao deve passar')
recusa({**BOM, 'partidas': [{'conta': '3.04.02.01', 'valor': '100,00', 'dc': 'D'},
                            {'conta': '1.01.01.02', 'valor': '99,99', 'dc': 'C'}]},
       'não fecha', 'Debitos diferentes de creditos')
recusa({**BOM, 'data': '2025-12-31'}, 'encerrado', 'Data em exercicio encerrado')
recusa({**BOM, 'data': '2026-02-30'}, 'inexistente', 'Data que nao existe no calendario')
recusa({**BOM, 'data': ''}, 'informe a data', 'Data em branco')
recusa({**BOM, 'historico': 'pago'}, 'histórico', 'Historico curto demais')
recusa({**BOM, 'diario': 'XPTO'}, 'desconhecido', 'Diario inexistente')
recusa({**BOM, 'partidas': [{'conta': '1.01.01', 'valor': '10,00', 'dc': 'D'},
                            {'conta': '1.01.01.02', 'valor': '10,00', 'dc': 'C'}]},
       'sintética', 'Lancamento em conta sintetica')
recusa({**BOM, 'partidas': [{'conta': '9.99.99', 'valor': '10,00', 'dc': 'D'},
                            {'conta': '1.01.01.02', 'valor': '10,00', 'dc': 'C'}]},
       'não existe', 'Conta fora do plano')
recusa({**BOM, 'partidas': [{'conta': '1.01.01.02', 'valor': '10,00', 'dc': 'D'}]},
       'duas partidas', 'Lancamento com uma partida so')
recusa({**BOM, 'partidas': [{'conta': '1.01.01.02', 'valor': '-10,00', 'dc': 'D'},
                            {'conta': '1.01.01.02.02', 'valor': '-10,00', 'dc': 'C'}]},
       'negativo', 'Valor negativo')
recusa({**BOM, 'partidas': [{'conta': '1.01.01.02', 'valor': '10,00', 'dc': 'X'},
                            {'conta': '1.01.01.02.02', 'valor': '10,00', 'dc': 'C'}]},
       'débito (d) ou crédito', 'Natureza que nao e D nem C')

print('\n3. Lancamento aceito e numerado')
lid, num = E.grava_lancamento(cx, BOM)
ok(num == 'DIVER/2026/11/0001', f'Primeiro numero do mes: {num}')
lid2, num2 = E.grava_lancamento(cx, BOM)
ok(num2 == 'DIVER/2026/11/0002', f'Numero seguinte: {num2}')
lid3, num3 = E.grava_lancamento(cx, {**BOM, 'data': '2026-12-02'})
ok(num3 == 'DIVER/2026/12/0001', f'Reinicia no mes seguinte: {num3}')
lid4, num4 = E.grava_lancamento(cx, {**BOM, 'diario': 'FOLHA'})
ok(num4 == 'FOLHA/2026/11/0001',
   f'Sequencia propria por diario: {num4}')

print('\n4. Partidas gravadas corretamente')
ps = [dict(r) for r in cx.execute(
    'SELECT * FROM partida WHERE lancamento_id = ? ORDER BY id', (lid,))]
ok(len(ps) == 2, 'Duas partidas gravadas')
ok(abs(ps[0]['debito'] - 1234.56) < 0.001, f'Debito de 1.234,56 -> {ps[0]["debito"]}')
ok(abs(ps[1]['credito'] - 1234.56) < 0.001, f'Credito de 1.234,56 -> {ps[1]["credito"]}')
ok(ps[0]['credito'] == 0 and ps[1]['debito'] == 0, 'Contrapartida zerada do outro lado')
soma = cx.execute('SELECT ROUND(SUM(debito-credito),2) FROM partida '
                  'WHERE lancamento_id = ?', (lid,)).fetchone()[0]
ok(abs(soma) < 0.001, 'Lancamento fecha no banco')
r = dict(cx.execute('SELECT * FROM lancamento WHERE id = ?', (lid,)).fetchone())
ok(r['estado'] == 'rascunho', 'Nasce como rascunho')
ok(abs(r['valor'] - 1234.56) < 0.001, 'Valor total do lancamento')
ok(r['ano'] == 2026, 'Exercicio atribuido')

print('\n5. Ciclo de vida')
E.escritura(cx, lid)
ok(cx.execute('SELECT estado FROM lancamento WHERE id=?', (lid,)).fetchone()[0] == 'escriturado',
   'Rascunho passa a escriturado')
try:
    E.grava_lancamento(cx, BOM, lanc_id=lid)
    ok(False, 'Escriturado recusa alteracao')
except E.ErroEscrituracao as e:
    ok('estorno' in str(e).lower(), 'Escriturado recusa alteracao', str(e))
try:
    E.exclui_rascunho(cx, lid)
    ok(False, 'Escriturado recusa exclusao')
except E.ErroEscrituracao:
    ok(True, 'Escriturado recusa exclusao')
n = E.exclui_rascunho(cx, lid2)
ok(not cx.execute('SELECT 1 FROM lancamento WHERE id=?', (lid2,)).fetchone(),
   f'Rascunho {n} excluido')
ok(not cx.execute('SELECT 1 FROM partida WHERE lancamento_id=?', (lid2,)).fetchone(),
   'Partidas do rascunho excluido tambem saem')

print('\n6. Estorno')
eid, enum = E.estorna(cx, lid, '2026-11-20', 'Fatura cancelada pela concessionária')
pe = [dict(r) for r in cx.execute(
    'SELECT * FROM partida WHERE lancamento_id = ? ORDER BY id', (eid,))]
ok(abs(pe[0]['debito'] - 1234.56) < 0.001 or abs(pe[1]['debito'] - 1234.56) < 0.001,
   'Estorno inverte as naturezas')
liq = cx.execute("""SELECT ROUND(SUM(debito-credito),2) FROM partida
                    WHERE conta='1.01.01.02' AND lancamento_id IN (?,?)""",
                 (lid, eid)).fetchone()[0]
ok(abs(liq) < 0.001, 'Original e estorno se anulam na conta')
ok(cx.execute('SELECT estado FROM lancamento WHERE id=?', (eid,)).fetchone()[0] == 'escriturado',
   'Estorno nasce escriturado')
try:
    E.estorna(cx, lid)
    ok(False, 'Recusa estornar duas vezes')
except E.ErroEscrituracao as e:
    ok('já foi estornado' in str(e).lower(), 'Recusa estornar duas vezes')

print('\n7. Plano de contas')
cod = E.grava_conta(cx, {'codigo': '1.01.03.91', 'descricao': 'Material de Consumo',
                         'tipo': 'A'})
ok(cod == '1.01.03.91', f'Conta criada: {cod}')
r = dict(cx.execute('SELECT * FROM conta WHERE codigo=?', (cod,)).fetchone())
ok(r['cod_sup'] == '1.01.03' and r['nivel'] == 4,
   'Superior e nivel deduzidos do codigo',
   f"sup={r['cod_sup']} nivel={r['nivel']}")


def recusa_conta(dados, esperado, msg, atual=None):
    try:
        E.grava_conta(cx, dados, atual)
        ok(False, msg, 'foi aceita')
    except E.ErroEscrituracao as e:
        ok(any(esperado.lower() in x.lower() for x in e.erros), msg, str(e.erros))


recusa_conta({'codigo': '1.01.03.91', 'descricao': 'Repetida'}, 'já existe', 'Codigo repetido')
recusa_conta({'codigo': '1.99.99.99', 'descricao': 'Orfa'}, 'precisa existir',
             'Conta sem superior')
recusa_conta({'codigo': 'ABC', 'descricao': 'Invalida'}, 'apenas números', 'Codigo nao numerico')
recusa_conta({'codigo': '1.01.01.02.01', 'descricao': 'Abaixo de analitica'},
             'analítica', 'Conta abaixo de conta analitica')
recusa_conta({'codigo': '9.01', 'descricao': 'Grupo inexistente'}, 'precisa existir',
             'Grupo fora do plano')
recusa_conta({'codigo': '1.01.01.02', 'descricao': 'Tentando virar sintetica', 'tipo': 'S'},
             'não pode virar sintética', 'Conta com lancamentos nao vira sintetica',
             '1.01.01.02')
try:
    E.exclui_conta(cx, '1.01.01.02')
    ok(False, 'Conta com lancamentos nao pode ser excluida')
except E.ErroEscrituracao as e:
    ok('não pode ser excluída' in str(e).lower(), 'Conta com lancamentos nao pode ser excluida')
E.exclui_conta(cx, cod)
ok(not cx.execute('SELECT 1 FROM conta WHERE codigo=?', (cod,)).fetchone(),
   'Conta sem uso pode ser excluida')

print('\n8. Exercicios encerrados permanecem intactos')
# Confronto contra o retrato tirado no inicio: nada do que este teste fez
# pode ter chegado a exercicio ja encerrado. Numeros escritos aqui so
# valeriam na base em que foram escritos.
for ano, esperado in PARTIDAS_ANTES:
    n = cx.execute('SELECT COUNT(*) FROM partida WHERE ano=?',
                   (ano,)).fetchone()[0]
    marca = ' (aberto, muda de proposito)' if ano >= ABERTO_ANTES else ''
    if ano >= ABERTO_ANTES:
        continue
    ok(n == esperado, f'{ano}: {n:,} partidas intactas{marca}',
       f'eram {esperado}')
a = cx.execute("""SELECT ROUND(SUM(debito-credito),2) FROM partida
                  WHERE data<=? AND SUBSTR(conta,1,1)='1'""",
               (f'{ABERTO_ANTES - 1}-12-31',)).fetchone()[0]
ok(abs((a or 0) - (ATIVO_ANTES or 0)) < 0.01,
   f'Ativo de 31/12/{ABERTO_ANTES - 1} inalterado: {a:,.2f}',
   f'era {ATIVO_ANTES}')

print('\n9. Trilha de auditoria')
n = cx.execute('SELECT COUNT(*) FROM auditoria').fetchone()[0]
ok(n >= 10, f'{n} operacoes registradas')
ops = {r[0] for r in cx.execute('SELECT DISTINCT operacao FROM auditoria')}
ok({'criar', 'escriturar', 'estornar', 'excluir'} <= ops, f'Operacoes cobertas: {sorted(ops)}')
ok(all(r[0] for r in cx.execute('SELECT quando FROM auditoria')), 'Toda linha tem data e hora')

cx.commit()
print('\n' + '=' * 60)
print('Todos os testes passaram.' if not falhas else f'{len(falhas)} falha(s):')
for f in falhas:
    print(f'   - {f}')
cx.close()
sys.exit(1 if falhas else 0)
