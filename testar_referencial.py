#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes do plano de contas referencial da Receita Federal."""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste

# Contas DA EMPRESA usadas nas regras de amarração. Saem do plano da base de
# demonstração; os códigos do plano referencial (os do outro lado da regra)
# são da Receita e não mudam.
CONTA_ATIVO = '1.01.01.02'        # Banco Conta Movimento, analítica
# Do outro lado da regra: códigos do plano referencial da Receita, que não
# dependem do plano de nenhuma empresa.
REF_ANALITICO = '1.01.01.02.01'   # Bancos Conta Movimento - No País
REF_SINTETICO = '1.01.01.02'      # Depósitos Bancários à Vista
CONTA_RESULT = '3.01.01'          # Receita de Vendas, analítica
CONTA_RESULT_SINT = '3.01'        # Receita Operacional Bruta, sintética
import escrituracao as E                                           # noqa: E402
import referencial as R                                            # noqa: E402

COPIA = '/tmp/teste-referencial.db'
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA)
cx.row_factory = sqlite3.Row
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def recusa(fn, trecho, msg):
    """A operacao tem de falhar, e a mensagem tem de explicar por que."""
    try:
        fn()
        ok(False, msg, 'foi aceito')
    except E.ErroEscrituracao as e:
        achou = trecho.lower() in str(e).lower()
        ok(achou, msg, f'mensagem: {e}')


print('1. Carga das tabelas da Receita')
n = cx.execute('SELECT COUNT(*) FROM plano_referencial').fetchone()[0]
ok(n == 22462, f'22.462 contas referenciais carregadas', f'tem {n}')
p = cx.execute('SELECT COUNT(*) FROM referencial_perfil').fetchone()[0]
ok(p == 11, '11 perfis fiscais', f'tem {p}')
for perfil, tabs in (('lucro-real-geral', ('L100A', 'L300A')),
                     ('presumido-geral', ('P100A', 'P150A')),
                     ('imune-isenta-partido', ('U100E', 'U150E')),
                     ('futebol-saf', ('S100', 'S150'))):
    r = cx.execute('SELECT tab_patrimonial, tab_resultado '
                   '  FROM referencial_perfil WHERE perfil = ?',
                   (perfil,)).fetchone()
    ok(r and tuple(r) == tabs, f'{perfil} -> {"+".join(tabs)}',
       f'deu {tuple(r) if r else None}')

print('\n2. Vigencia das contas referenciais')
ok(cx.execute("SELECT COUNT(*) FROM plano_referencial "
              " WHERE dt_ini = ''").fetchone()[0] == 0,
   'toda conta referencial tem data inicial')
ok(cx.execute("SELECT COUNT(*) FROM plano_referencial "
              " WHERE dt_fim LIKE '9999%'").fetchone()[0] == 0,
   'a sentinela 31/12/9999 foi normalizada para vigente')
extintas = cx.execute("SELECT COUNT(*) FROM plano_referencial "
                      " WHERE dt_fim <> ''").fetchone()[0]
ok(extintas > 0, f'{extintas} contas referenciais extintas preservadas')
ref = R.conta_ref(cx, 'L100A', '1.01.01.01.01')
ok(ref and ref['dt_ini'] == '2015-01-01', 'Caixa Matriz vigente desde 2015')
ok(ref and 'dinheiro' in ref['orientacao'].lower(),
   'a orientacao da Receita vem junto')
ok(R.vigente(ref, '2026-01-01') and not R.vigente(ref, '2014-12-31'),
   'vigencia respeita a data')

print('\n3. Perfil fiscal da empresa')
p = R.perfil(cx)
ok(p['perfil'] == 'lucro-real-geral', 'a base usa o perfil lucro real, PJ em geral')
ok(p['tabelas'] == ('L100A', 'L300A'), 'usa L100A + L300A')
ok(len(R.perfis(cx)) == 11, 'os 11 perfis ficam disponiveis para troca')

print('\n4. Busca para a tela de amarracao')
r = R.busca(cx, 'caixa', grupo='1')
ok(r and all(x['tipo'] == 'A' for x in r), 'so devolve contas analiticas')
ok(all(x['natureza'] == '01' for x in r),
   'conta do grupo 1 so ve referencial de ativo')
ok(all(not x['dt_fim'] for x in r), 'so devolve contas vigentes')
r3 = R.busca(cx, 'receita', grupo='3')
ok(r3 and all(x['natureza'] == '04' for x in r3),
   'conta do grupo 3 so ve referencial de resultado')
ok(all(x['tabela'] in ('L100A', 'L300A') for x in R.busca(cx, 'banco')),
   'a busca nao escapa do perfil da empresa')
orient = R.busca(cx, 'cheques em caixa', grupo='1')
ok(bool(orient), 'procura tambem dentro da orientacao da Receita')

print('\n5. Regra 1 — a conta referencial tem de ser analitica')
e = R.valida_amarracao(cx, CONTA_ATIVO, '1.01.01.01', '2026-01-01')
ok(any('sintética' in x for x in e), 'recusa referencial sintetico')
ok(any('J051' in x for x in e), 'a mensagem cita o erro da ECF')

print('\n6. Regra 3 — natureza compativel')
e = R.valida_amarracao(cx, CONTA_ATIVO, '3.01.01.01.01.01', '2026-01-01')
ok(any('incompat' in x.lower() for x in e),
   'conta do ativo nao amarra em referencial de resultado')
e = R.valida_amarracao(cx, CONTA_RESULT, REF_ANALITICO, '2026-01-01')
ok(any('incompat' in x.lower() for x in e),
   'conta de resultado nao amarra em referencial de ativo')
# a ordem importa: numa conta sintetica, a regra 5 responde antes da regra 3
e = R.valida_amarracao(cx, CONTA_RESULT_SINT, REF_ANALITICO, '2026-01-01')
ok(any('não leva' in x for x in e),
   'em conta sintetica, a recusa e por ser sintetica, nao por natureza')
e = R.valida_amarracao(cx, '2.03.01.01.01', '2.03.01.01.01', '2026-01-01')
ok(not any('incompat' in x.lower() for x in e),
   'conta 2.03 aceita referencial de patrimonio liquido')

print('\n7. Regra 4 — vigencia na data')
alvo = cx.execute("SELECT codigo, dt_ini FROM plano_referencial "
                  " WHERE tabela = 'L100A' AND tipo = 'A' "
                  "   AND dt_ini > '2015-01-01' "
                  " ORDER BY dt_ini DESC LIMIT 1").fetchone()
if alvo:
    e = R.valida_amarracao(cx, CONTA_ATIVO, alvo['codigo'], '2015-06-30')
    ok(any('passou a existir' in x for x in e),
       f'{alvo["codigo"]} recusado antes de {alvo["dt_ini"]}')

print('\n8. Regra 5 — conta sintetica nao leva referencial')
e = R.valida_amarracao(cx, '1.01', REF_ANALITICO, '2026-01-01')
ok(any('sintética' in x and 'não leva' in x for x in e),
   'recusa referencial em conta sintetica da empresa')

print('\n9. Referencial inexistente')
e = R.valida_amarracao(cx, CONTA_ATIVO, '9.99.99.99.99', '2026-01-01')
ok(any('não existe' in x for x in e), 'recusa codigo que nao existe no plano')
# conta valida, mas de outro perfil
e = R.valida_amarracao(cx, CONTA_ATIVO, '1.1.1.1.1.10.00', '2026-01-01')
ok(any('não existe' in x for x in e),
   'recusa conta do plano das financeiras num perfil de PJ em geral')

print('\n10. Amarracao com vigencia, sem reescrever o passado')
cx.execute('BEGIN')
antes = R.amarracao(cx, CONTA_ATIVO)
mudou = R.grava_amarracao(cx, CONTA_ATIVO, '1.01.01.01.02', '2027-01-01')
ok(mudou, 'o vinculo novo foi gravado')
ok(R.amarracao(cx, CONTA_ATIVO, '2027-06-30')['referencial']
   == '1.01.01.01.02', 'em 2027 vale o referencial novo')
ok(R.amarracao(cx, CONTA_ATIVO, '2026-06-30')['referencial']
   == antes['referencial'], 'em 2026 continua valendo o antigo')
h = R.historico(cx, CONTA_ATIVO)
ok(len(h) >= 2, 'o historico guarda as duas versoes')
ok(h[-1]['dt_fim'] == '2026-12-31',
   'o vinculo anterior foi encerrado em 31/12/2026', f'deu {h[-1]["dt_fim"]}')
ok(not R.grava_amarracao(cx, CONTA_ATIVO, '1.01.01.01.02', '2027-01-01'),
   'regravar o mesmo vinculo nao cria versao nova')
cx.execute('ROLLBACK')

print('\n11. Recusa na gravacao, nao so na validacao')
cx.execute('BEGIN')
recusa(lambda: R.grava_amarracao(cx, CONTA_ATIVO, '1.01.01.01',
                                 '2026-01-01'),
       'sintética', 'grava_amarracao recusa referencial sintetico')
recusa(lambda: R.grava_amarracao(cx, CONTA_ATIVO, REF_ANALITICO, ''),
       'data', 'grava_amarracao exige a data de inicio')
cx.execute('ROLLBACK')

print('\n12. Cadastro de conta valida a amarracao')
cx.execute('BEGIN')
recusa(lambda: E.grava_conta(cx, {
    'codigo': '1.01.03.91', 'descricao': 'Conta de teste',
    'tipo': 'A', 'referencial': '3.01.01.01.01.01',
    'referencial_desde': '2026-01-01'}),
       'incompat', 'o formulario recusa natureza incompativel')
recusa(lambda: E.grava_conta(cx, {
    'codigo': '1.01.03.92', 'descricao': 'Conta de teste',
    'tipo': 'A', 'referencial': '1.01.01.01',
    'referencial_desde': '2026-01-01'}),
       'sintétic', 'o formulario recusa referencial sintetico')
cod = E.grava_conta(cx, {
    'codigo': '1.01.03.93', 'descricao': 'Conta de teste',
    'tipo': 'A', 'referencial': REF_ANALITICO,
    'referencial_desde': '2026-01-01'})
v = R.amarracao(cx, cod, '2026-06-30')
ok(v and v['referencial'] == REF_ANALITICO,
   'conta nova nasce com a amarracao gravada na tabela')
ok(cx.execute('SELECT referencial FROM conta WHERE codigo = ?',
              (cod,)).fetchone()[0] == REF_ANALITICO,
   'a coluna antiga segue espelhada')
cx.execute('ROLLBACK')

print('\n13. Conferencia de todo o plano')
r = R.conferir(cx, '2026-12-31')
# A conta de apuracao do resultado e transitoria e nao tem linha no plano
# referencial: o I051 mapeia ativo, passivo, PL, receitas e despesas, e a
# apuracao leva COD_NAT 09. Acusa-la seria falso positivo, e um falso positivo
# num relatorio cujo contrato e "isto o PVA apontaria" desacredita o resto.
achados = {k: v for k, v in r['achados'].items() if v}
ok(r['problemas'] == 0,
   'o plano da base passa nas seis regras, sem nenhum achado',
   f'{r["problemas"]} problemas: {[(k, len(v)) for k, v in achados.items()]}')
ok(any(c[0].startswith('4.') for c in r['apuracao']),
   'a conta de apuração aparece em balde próprio, fora dos problemas',
   f'apuracao={r["apuracao"]}')
ok(not any(c[0].startswith('4.') for c in r['achados']['sem_referencial']),
   'e não aparece como "sem referencial"',
   f'sem_referencial={r["achados"]["sem_referencial"]}')
n_contas = cx.execute("SELECT COUNT(*) FROM conta").fetchone()[0]
ok(r['contas'] == n_contas,
   f'conferiu as {n_contas} contas do plano', f'conferiu {r["contas"]}')

# A conferencia tem de ACHAR o que esta errado, nao so dizer que esta tudo
# bem. Entao o teste estraga uma amarracao de proposito e exige o achado --
# o que antes dependia de a base ter, por acaso, duas contas erradas.
cx.execute('BEGIN')
cx.execute("UPDATE conta SET referencial = '1.01.01.02' WHERE codigo = ?",
           (CONTA_ATIVO,))
cx.execute("UPDATE conta_referencial SET referencial = '1.01.01.02' "
           " WHERE conta = ? AND dt_fim = ''", (CONTA_ATIVO,))
ruim = R.conferir(cx, '2026-12-31')
ok(ruim['problemas'] >= 1,
   'a conferencia acha a amarracao em conta sintetica',
   f'{ruim["problemas"]} problemas')
ok(CONTA_ATIVO in str(ruim['achados'].get('referencial_sintetico', [])),
   'e diz qual conta e', f'{ruim["achados"].get("referencial_sintetico")}')
cx.execute('ROLLBACK')

print('\n14. A ECD sai com o referencial que valia no exercicio')
import gerar_ecd                                                   # noqa: E402

cx.execute('BEGIN')
conta = cx.execute(
    "SELECT p.conta FROM partida p JOIN lancamento l ON l.id = p.lancamento_id "
    " WHERE p.ano = '2025' AND l.estado = 'escriturado' "
    "   AND p.conta LIKE '1.%' "
    " GROUP BY p.conta ORDER BY COUNT(*) DESC LIMIT 1").fetchone()['conta']
antigo = R.amarracao(cx, conta)['referencial']
novo = cx.execute(
    "SELECT codigo FROM plano_referencial WHERE tabela = 'L100A' "
    "   AND tipo = 'A' AND natureza = '01' AND dt_fim = '' "
    "   AND codigo <> ? LIMIT 1", (antigo,)).fetchone()['codigo']
R.grava_amarracao(cx, conta, novo, '2026-01-01')

# lancamento em 2026, so para haver o que gerar
lid, _num = E.grava_lancamento(cx, {
    'data': '2026-03-10', 'diario': 'DIVER',
    'historico': 'Lancamento de teste da amarracao referencial',
    'partidas': [{'conta': conta, 'valor': '100,00', 'dc': 'D'},
                 {'conta': '2.01.01.01', 'valor': '100,00', 'dc': 'C'}]})
E.escritura(cx, lid)


def i051_de(ano, conta):
    gerar_ecd.gerar(cx, ano, f'/tmp/teste-ecd-{ano}.txt')
    L = open(f'/tmp/teste-ecd-{ano}.txt', encoding='latin-1').read().split('\n')
    for i, l in enumerate(L):
        if l.startswith('|I050|') and f'|{conta}|' in l:
            prox = L[i + 1] if i + 1 < len(L) else ''
            return prox.split('|')[3] if prox.startswith('|I051|') else ''
    return None


ok(i051_de('2025', conta) == antigo,
   f'ECD 2025 sai com {antigo}, como foi transmitida',
   f'deu {i051_de("2025", conta)}')
ok(i051_de('2026', conta) == novo,
   f'ECD 2026 sai com {novo}, a amarracao nova',
   f'deu {i051_de("2026", conta)}')
cx.execute('ROLLBACK')

print('\n15. Os exercicios fechados seguem intactos')
for ano, esperado in (('2022', None), ('2023', None), ('2024', None),
                      ('2025', None)):
    n = cx.execute("SELECT COUNT(*) FROM lancamento "
                   " WHERE substr(data,1,4) = ? AND estado = 'escriturado'",
                   (ano,)).fetchone()[0]
    orig = sqlite3.connect(base_teste.garante())
    o = orig.execute("SELECT COUNT(*) FROM lancamento "
                     " WHERE substr(data,1,4) = ? AND estado = 'escriturado'",
                     (ano,)).fetchone()[0]
    orig.close()
    ok(n == o, f'{ano}: {n} lancamentos, sem alteracao')

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
