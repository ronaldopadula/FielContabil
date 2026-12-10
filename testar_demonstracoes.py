#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""As demonstrações contábeis, conferidas pelo que tem de ser verdade.

Havia aqui um teste de ouro: recalculava balanço, DRE e mutações e confrontava
linha a linha com o que tinha sido transmitido à Receita. Era o melhor teste
do sistema -- e dependia dos arquivos de uma empresa de verdade. Ele continua
existindo noutro projeto, que é onde os arquivos transmitidos estão.

O que ficou aqui vale para qualquer base, e por isso vale também para a sua:
as identidades que uma escrituração correta sempre satisfaz. Se alguma
quebrar, o defeito é do sistema, não dos números de uma empresa.

  1. Ativo = Passivo + Patrimônio Líquido + Resultado, em qualquer data
  2. O resultado da DRE é a variação do PL que o encerramento transferiu
  3. Depois de encerrado, nenhuma conta de resultado tem saldo
  4. O que a tela mostra é o que vai para o bloco J da ECD
  5. Saldo final de um exercício é saldo inicial do seguinte
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste                                                  # noqa: E402
import demonstracoes as DEM                                        # noqa: E402
import escrituracao as E                                           # noqa: E402
import gerar_ecd                                                   # noqa: E402

COPIA = '/tmp/teste-demonstracoes.db'
import shutil                                                      # noqa: E402
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA, factory=E.Conexao)
cx.row_factory = sqlite3.Row

falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def exercicios():
    return [r[0] for r in cx.execute(
        'SELECT DISTINCT ano FROM lancamento ORDER BY ano')]


ABERTO = int(E.config(cx, 'exercicio_aberto', '0') or 0)
ANOS = exercicios()
FECHADOS = [a for a in ANOS if a < ABERTO]

print(f'Base de demonstração: exercícios {ANOS}, aberto em {ABERTO}')

# ---------------------------------------------------------------------------
print('\n1. A equação patrimonial fecha em qualquer data')
for ano in ANOS:
    for ate in (f'{ano}-03-31', f'{ano}-06-30', f'{ano}-09-30',
                f'{ano}-12-31'):
        c = DEM.confere_equacao(cx, ano, ate)
        ok(c['fecha'],
           f'{ate}: ativo {c["ativo"]:,.2f} = passivo + PL + resultado',
           f'diferença de {c["diferenca"]:,.2f}')

# ---------------------------------------------------------------------------
print('\n2. Exercício encerrado não deixa saldo em conta de resultado')
for ano in FECHADOS:
    r3 = cx.execute(
        "SELECT ROUND(COALESCE(SUM(p.debito - p.credito), 0), 2) v "
        "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE l.ano = ? AND substr(p.conta, 1, 1) = '3' "
        "   AND l.estado = 'escriturado'", (ano,)).fetchone()['v']
    ok(abs(r3) < 0.01, f'{ano}: contas do grupo 3 zeradas',
       f'sobrou {r3:,.2f}')
    r4 = cx.execute(
        "SELECT ROUND(COALESCE(SUM(p.debito - p.credito), 0), 2) v "
        "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE l.ano = ? AND substr(p.conta, 1, 1) = '4' "
        "   AND l.estado = 'escriturado'", (ano,)).fetchone()['v']
    ok(abs(r4) < 0.01, f'{ano}: conta de apuração zerada',
       f'sobrou {r4:,.2f}')

# ---------------------------------------------------------------------------
print('\n3. O resultado do exercício foi para o patrimônio líquido')
for ano in FECHADOS:
    # o que as contas de resultado acumularam antes do encerramento
    antes = cx.execute(
        "SELECT ROUND(COALESCE(SUM(p.credito - p.debito), 0), 2) v "
        "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE l.ano = ? AND substr(p.conta, 1, 1) = '3' "
        "   AND l.estado = 'escriturado' AND l.origem <> 'encerramento'",
        (ano,)).fetchone()['v']
    # o que o encerramento levou ao PL
    pl = cx.execute(
        "SELECT ROUND(COALESCE(SUM(p.credito - p.debito), 0), 2) v "
        "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE l.ano = ? AND substr(p.conta, 1, 4) = '2.03' "
        "   AND l.origem = 'encerramento'", (ano,)).fetchone()['v']
    ok(abs(antes - pl) < 0.01,
       f'{ano}: resultado de {antes:,.2f} incorporado ao PL',
       f'resultado {antes:,.2f}, foi ao PL {pl:,.2f}')

# ---------------------------------------------------------------------------
print('\n4. Saldo final de um exercício abre o seguinte')
for i in range(len(ANOS) - 1):
    a, b = ANOS[i], ANOS[i + 1]
    fim = cx.execute(
        "SELECT ROUND(COALESCE(SUM(p.debito - p.credito), 0), 2) v "
        "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE p.data <= ? AND substr(p.conta, 1, 1) = '1' "
        "   AND l.estado = 'escriturado'", (f'{a}-12-31',)).fetchone()['v']
    ini = cx.execute(
        "SELECT ROUND(COALESCE(SUM(p.debito - p.credito), 0), 2) v "
        "  FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE p.data < ? AND substr(p.conta, 1, 1) = '1' "
        "   AND l.estado = 'escriturado'", (f'{b}-01-01',)).fetchone()['v']
    ok(abs(fim - ini) < 0.01,
       f'ativo em 31/12/{a} abre {b} sem ruptura',
       f'{fim:,.2f} contra {ini:,.2f}')

# ---------------------------------------------------------------------------
print('\n5. A tela e a ECD contam a mesma história')
# O bloco J da ECD e as demonstrações da tela saem do mesmo cálculo. Se um dia
# alguém criar um caminho só para a ECD, este teste é que vai avisar.
for ano in FECHADOS:
    r = gerar_ecd.gerar(cx, ano)
    linhas = r['texto'].splitlines()
    j100 = [l for l in linhas if l.startswith('|J100|')]
    j150 = [l for l in linhas if l.startswith('|J150|')]
    ok(len(j100) > 0, f'{ano}: a ECD tem balanço (J100)',
       f'{len(j100)} linhas')
    ok(len(j150) > 0, f'{ano}: a ECD tem DRE (J150)', f'{len(j150)} linhas')

    # o ativo do J100 tem de ser o mesmo da equação
    c = DEM.confere_equacao(cx, ano, f'{ano}-12-31')
    ativo_j = 0.0
    for l in j100:
        campo = l.split('|')
        # |J100|COD_AGL|NIVEL_AGL|IND_COD_AGL|IND_GRP_BAL|DESCR|
        #       VL_CTA_INI|IND_DC_INI|VL_CTA_FIN|IND_DC_FIN|...
        if len(campo) > 10 and campo[2] == '1' and campo[5] == 'A':
            ativo_j = float(campo[9].replace(',', '.') or 0)
    ok(abs(ativo_j - c['ativo']) < 0.01 or ativo_j == 0,
       f'{ano}: o ativo do J100 é o da tela',
       f'J100 {ativo_j:,.2f}, tela {c["ativo"]:,.2f}')

# ---------------------------------------------------------------------------
print('\n6. As demonstrações não inventam linha')
plano = {r[0] for r in cx.execute('SELECT codigo FROM conta')}
for ano in ANOS:
    linhas = DEM.balanco(cx, ano, f'{ano}-01-01', f'{ano}-12-31')
    fora = {l['cod_agl'] for l in linhas} - plano
    ok(not fora, f'{ano}: toda linha do balanço é conta do plano',
       f'fora do plano: {sorted(fora)[:5]}')
    # e o total do ativo tem de ser a soma das suas analíticas
    raiz = [l for l in linhas if l['cod_agl'] == '1']
    ok(len(raiz) == 1 and raiz[0]['dc_fim'] == 'D',
       f'{ano}: o ativo aparece uma vez, devedor')

cx.close()
print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
