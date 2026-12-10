#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes de modelos, encerramento de exercicio e conciliacao bancaria."""
import os, shutil, sqlite3, sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste
import escrituracao as E                                              # noqa: E402
import rotinas as R                                                   # noqa: E402

COPIA = '/tmp/teste-rotinas.db'
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA)
cx.row_factory = sqlite3.Row

# Retrato do ativo de cada exercicio ANTES de o teste mexer em qualquer coisa.
SQL_ATIVO = """SELECT ROUND(SUM(p.debito-p.credito),2) v FROM partida p
        JOIN lancamento l ON l.id=p.lancamento_id
        WHERE p.data<=? AND SUBSTR(p.conta,1,1)='1' AND l.estado='escriturado'"""
ANOS = [r[0] for r in cx.execute(
    'SELECT DISTINCT ano FROM lancamento ORDER BY ano')]
ATIVO_ANTES = [(a, cx.execute(SQL_ATIVO, (f'{a}-12-31',)).fetchone()['v'])
               for a in ANOS]
# tambem no inicio: o teste encerra o exercicio aberto no meio do caminho, e
# depois disso a configuracao ja aponta para o seguinte
ABERTO_ANTES = int(cx.execute(
    "SELECT valor FROM config WHERE chave = 'exercicio_aberto'"
).fetchone()[0] or 0)
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def saldo(conta, ate='2026-12-31'):
    v = cx.execute("""SELECT COALESCE(ROUND(SUM(p.debito-p.credito),2),0) v FROM partida p
                      JOIN lancamento l ON l.id=p.lancamento_id
                      WHERE p.conta=? AND p.data<=? AND p.data>='2026-01-01'
                        AND l.estado='escriturado'""", (conta, ate)).fetchone()['v']
    return v


print('1. Formulas do modelo')
for f, base, esp in [('valor', 100000, 100000), ('valor * 0,08', 100000, 8000),
                     ('valor*0.08', 100000, 8000), ('', 50000, 50000),
                     ('valor / 2', 100000, 50000), ('resto', 100000, None)]:
    try:
        r = R.calcula(f, base)
        ok(r == esp, f'{f!r} sobre {base} -> {esp}', f'deu {r}')
    except E.ErroEscrituracao as e:
        ok(False, f'{f!r}', str(e))
try:
    R.calcula('xpto', 1000)
    ok(False, 'Formula invalida recusada')
except E.ErroEscrituracao:
    ok(True, 'Formula invalida recusada')

print('\n2. Modelo de folha de pagamento')
mid = R.grava_modelo(cx, {
    'nome': 'Folha de pagamento', 'diario': 'FOLHA',
    'referencia': 'FOLHA - Cálculo dos salários brutos',
    'historico': 'Reconhecimento da folha de pagamento do mês, com desconto previdenciário.',
    'partidas': [
        {'conta': '3.04.01.01', 'dc': 'D', 'formula': 'valor',
         'texto': 'Salários brutos'},
        {'conta': '2.01.02.01', 'dc': 'C', 'formula': 'valor * 0,08',
         'texto': 'INSS retido'},
        {'conta': '2.01.01.01', 'dc': 'C', 'formula': 'resto',
         'texto': 'Líquido a pagar'}]})
ok(mid > 0, f'Modelo criado: id {mid}')

d = R.aplica_modelo(cx, mid, {'data': '2026-01-31', 'valor': '100.000,00'})
vals = {p['conta']: (p['valor'], p['dc']) for p in d['partidas']}
ok(vals['3.04.01.01'] == (100000.0, 'D'), f'Salário bruto: {vals["3.04.01.01"]}')
ok(vals['2.01.02.01'] == (8000.0, 'C'), f'INSS 8%: {vals["2.01.02.01"]}')
ok(vals['2.01.01.01'] == (92000.0, 'C'), f'Líquido pelo resto: {vals["2.01.01.01"]}')
lid, num = E.grava_lancamento(cx, {**d, 'estado': E.ESCRITURADO})
ok(num.startswith('FOLHA/2026/01/'), f'Lançamento gerado: {num}')
s = cx.execute('SELECT ROUND(SUM(debito-credito),2) v FROM partida '
               'WHERE lancamento_id=?', (lid,)).fetchone()['v']
ok(abs(s) < 0.001, 'Lançamento do modelo fecha')

print('\n3. Modelo com valor quebrado')
d2 = R.aplica_modelo(cx, mid, {'data': '2026-02-28', 'valor': '33.333,33'})
tot_d = sum(E.cent(p['valor']) for p in d2['partidas'] if p['dc'] == 'D')
tot_c = sum(E.cent(p['valor']) for p in d2['partidas'] if p['dc'] == 'C')
ok(tot_d == tot_c, f'Fecha mesmo com centavo quebrado: D {tot_d} C {tot_c}')

print('\n4. Modelo mal formado e recusado')
for dados, esperado, msg in [
        ({'nome': '', 'diario': 'FOLHA', 'partidas': []}, 'nome', 'Modelo sem nome'),
        ({'nome': 'X', 'diario': 'ZZZ', 'partidas': [
            {'conta': '1.01.01.02', 'dc': 'D'}, {'conta': '1.01.01.02.02', 'dc': 'C'}]},
         'diário', 'Diário inexistente'),
        ({'nome': 'X', 'diario': 'FOLHA', 'partidas': [{'conta': '1.01.01.02', 'dc': 'D'}]},
         'duas partidas', 'Modelo com uma partida'),
        ({'nome': 'X', 'diario': 'FOLHA', 'partidas': [
            {'conta': '1.01.01', 'dc': 'D'}, {'conta': '1.01.01.02', 'dc': 'C'}]},
         'sintética', 'Conta sintética no modelo'),
        ({'nome': 'X', 'diario': 'FOLHA', 'partidas': [
            {'conta': '1.01.01.02', 'dc': 'D', 'formula': 'resto'},
            {'conta': '1.01.01.02.02', 'dc': 'C', 'formula': 'resto'}]},
         'só uma partida', 'Dois restos')]:
    try:
        R.grava_modelo(cx, dados)
        ok(False, msg, 'foi aceito')
    except E.ErroEscrituracao as e:
        ok(any(esperado.lower() in x.lower() for x in e.erros), msg, str(e.erros))

print('\n5. Encerramento do exercicio')
# mais um lancamento de resultado, para o encerramento ter o que apurar
E.grava_lancamento(cx, {
    'data': '2026-06-30', 'diario': 'DIVER', 'referencia': 'Subvenção para custeio',
    'historico': 'Reconhecimento da subvenção recebida para custeio das despesas do período.',
    'estado': E.ESCRITURADO,
    'partidas': [{'conta': '1.01.01.02', 'valor': '150.000,00', 'dc': 'D'},
                 {'conta': '3.01.01', 'valor': '150.000,00', 'dc': 'C'}]})

ant = R.apura_encerramento(cx, 2026)
ok(len(ant['contas']) >= 2, f'{len(ant["contas"])} contas de resultado a encerrar')
ok(not ant['ja_encerrado'], 'Exercicio ainda aberto')

res3_antes = cx.execute("""SELECT ROUND(SUM(p.debito-p.credito),2) v FROM partida p
    JOIN lancamento l ON l.id=p.lancamento_id
    WHERE p.ano=2026 AND SUBSTR(p.conta,1,1)='3' AND l.estado='escriturado'""").fetchone()['v']
pl_antes = saldo('2.03.04.01')

r = R.encerra_exercicio(cx, 2026)
ok(len(r['lancamentos']) == 2, f'Dois lancamentos gerados: {r["lancamentos"]}')

res3 = cx.execute("""SELECT COALESCE(ROUND(SUM(p.debito-p.credito),2),0) v FROM partida p
    JOIN lancamento l ON l.id=p.lancamento_id
    WHERE p.ano=2026 AND SUBSTR(p.conta,1,1)='3' AND l.estado='escriturado'""").fetchone()['v']
ok(abs(res3) < 0.01, f'Contas de resultado zeradas: {res3:,.2f}')
apur = saldo('4.01')
ok(abs(apur) < 0.01, f'Conta de apuracao zerada: {apur:,.2f}')
pl_depois = saldo('2.03.04.01')
ok(abs((pl_depois - pl_antes) - res3_antes) < 0.01,
   f'Resultado de {-res3_antes:,.2f} incorporado ao PL: '
   f'{pl_antes:,.2f} -> {pl_depois:,.2f}')
ok(res3_antes < 0 and pl_depois < pl_antes + 0.01,
   'Lucro do exercício reduziu os prejuízos acumulados')

print('\n6. Abertura do exercicio seguinte')
ok(r['abertura']['exercicio'] == 2027, 'Abertura de 2027 gerada')
soma = cx.execute('SELECT ROUND(SUM(valor),2) v FROM saldo_abertura '
                  'WHERE exercicio=2027').fetchone()['v']
ok(abs(soma) < 0.01, f'Abertura de 2027 fecha: {soma}')
novo = cx.execute("SELECT valor FROM config WHERE chave='exercicio_aberto'").fetchone()['valor']
ok(novo == '2027', f'Exercicio aberto avancou para {novo}')
try:
    E.grava_lancamento(cx, {'data': '2026-07-01', 'diario': 'DIVER',
                            'historico': 'Tentativa em exercicio ja encerrado.',
                            'partidas': [{'conta': '1.01.01.02', 'valor': '1,00', 'dc': 'D'},
                                         {'conta': '1.01.01.02.02', 'valor': '1,00', 'dc': 'C'}]})
    ok(False, '2026 fica travado apos o encerramento')
except E.ErroEscrituracao as e:
    ok('encerrado' in str(e).lower(), '2026 fica travado apos o encerramento')
try:
    R.encerra_exercicio(cx, 2026)
    ok(False, 'Recusa encerrar duas vezes')
except E.ErroEscrituracao:
    ok(True, 'Recusa encerrar duas vezes')

print('\n7. Importacao de extrato')
# um pagamento pela conta do banco, para a conciliacao ter o que casar
cx2 = cx  # mesma conexao
E.grava_lancamento(cx2, {
    'data': '2026-01-05', 'diario': 'DIVER', 'referencia': 'Energia Elétrica',
    'historico': 'Pagamento da fatura de energia elétrica da sede, janeiro de 2026.',
    'estado': E.ESCRITURADO,
    'partidas': [{'conta': '3.04.02.01', 'valor': '2.345,67', 'dc': 'D'},
                 {'conta': '1.01.01.02', 'valor': '2.345,67', 'dc': 'C'}]}) \
    if cx2.execute("SELECT valor FROM config WHERE chave='exercicio_aberto'"
                   ).fetchone()['valor'] == '2026' else None
csv_txt = """Data;Documento;Historico;Valor
05/01/2026;001;Pagamento de energia;-2.345,67
15/01/2026;002;Transferencia recebida;10.000,00
31/01/2026;003;Tarifa bancaria;-45,00
"""
imp = R.importa_extrato(cx, '1.01.01.02', csv_txt)
ok(imp['importadas'] == 3, f'{imp["importadas"]} linhas importadas')
ok(imp['de'] == '2026-01-05' and imp['ate'] == '2026-01-31', f'Periodo {imp["de"]} a {imp["ate"]}')
v = cx.execute("SELECT ROUND(SUM(valor),2) v FROM extrato WHERE conta='1.01.01.02'").fetchone()['v']
ok(abs(v - 7609.33) < 0.01, f'Soma do extrato: {v:,.2f}')
try:
    R.importa_extrato(cx, '1.01.01.02', 'coluna_a;coluna_b\n1;2\n')
    ok(False, 'Arquivo sem data e valor recusado')
except E.ErroEscrituracao as e:
    ok('colunas' in str(e).lower(), 'Arquivo sem data e valor recusado')

print('\n8. Conciliacao')
s = R.sugere_conciliacao(cx, '1.01.01.02', '2026-01-01', '2026-01-31')
ok(isinstance(s['pares'], list), f'{len(s["pares"])} par(es) sugerido(s), '
   f'{len(s["extrato_sem_par"])} do extrato sem par')
if s['pares']:
    n = R.concilia(cx, [{'extrato_id': p['extrato']['id'],
                         'partida_id': p['partida']['id']} for p in s['pares']])
    ok(n == len(s['pares']), f'{n} conciliada(s)')
    s2 = R.sugere_conciliacao(cx, '1.01.01.02', '2026-01-01', '2026-01-31')
    ok(len(s2['pares']) == 0, 'Conciliado nao reaparece como pendente')

print('\n9. Exercicios encerrados intactos')
# Nada do que este teste fez pode ter vazado para exercicio ja encerrado. O
# confronto e contra o retrato tirado no inicio, nao contra numeros escritos
# aqui: assim vale em qualquer base, e nao so naquela em que foi escrito.
for ano, esp in ATIVO_ANTES:
    if ano >= ABERTO_ANTES:   # o aberto muda: e para isso que esta aberto
        continue
    a = cx.execute(SQL_ATIVO, (f'{ano}-12-31',)).fetchone()['v'] or 0.0
    ok(abs(a - (esp or 0.0)) < 0.01,
       f'{ano}: ativo {a:,.2f} como no inicio', f'era {esp}')

cx.commit()
print('\n' + '=' * 60)
print('Todos os testes passaram.' if not falhas else f'{len(falhas)} falha(s):')
for f in falhas:
    print(f'   - {f}')
cx.close()
sys.exit(1 if falhas else 0)
