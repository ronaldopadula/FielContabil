#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes de concorrência, limite de tentativas e migrações versionadas.

Os testes de concorrência usam threads de verdade, escriturando ao mesmo
tempo na mesma base. É a única forma de provar que a correção funciona: o
defeito não aparece em execução sequencial, que é como todo o resto do
sistema é testado.
"""
import os
import shutil
import sqlite3
import sys
import threading
import time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste
import escrituracao as E                                          # noqa: E402
import migrar_tudo as M                                           # noqa: E402
import usuarios as U                                              # noqa: E402

COPIA = '/tmp/teste-concorrencia.db'
for sufixo in ('', '-wal', '-shm'):
    if os.path.exists(COPIA + sufixo):
        os.remove(COPIA + sufixo)
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA, factory=E.Conexao, timeout=30)
cx.row_factory = sqlite3.Row
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def escriturador(n, modo, resultados, erros, trava, dia='2026-06-10'):
    """Uma thread escriturando, como o servidor faz numa requisição."""
    c = sqlite3.connect(COPIA, factory=E.Conexao, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        c.execute(modo)
        _, num = E.grava_lancamento(c, {
            'data': dia, 'diario': 'DIVER',
            'historico': f'Lancamento simultaneo {n} do teste de concorrencia',
            'partidas': [{'conta': base_teste.CONTA_BANCO, 'valor': '100,00',
                          'dc': 'D'},
                         {'conta': base_teste.CONTA_FORNECEDOR, 'valor': '100,00',
                          'dc': 'C'}]})
        time.sleep(0.04)                   # alarga a janela da corrida
        c.commit()
        with trava:
            resultados.append(num)
    except Exception as e:                                 # noqa: BLE001
        c.rollback()
        with trava:
            erros.append(f'{type(e).__name__}: {str(e)[:60]}')
    finally:
        c.close()


def corrida(modo, quantos=8, dia='2026-06-10'):
    res, err, trava = [], [], threading.Lock()
    ts = [threading.Thread(target=escriturador,
                           args=(i, modo, res, err, trava, dia))
          for i in range(quantos)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return res, err


print('1. A base está preparada para concorrência')
ok(cx.execute('PRAGMA journal_mode').fetchone()[0].lower() == 'wal',
   'journal em WAL — leitura e escrita deixam de se serializar',
   cx.execute('PRAGMA journal_mode').fetchone()[0])
idx = {r[0] for r in cx.execute(
    "SELECT name FROM sqlite_master WHERE type = 'index' "
    "   AND tbl_name = 'lancamento'")}
ok('ix_lanc_num_unico' in idx,
   'índice único no número do lançamento', f'{sorted(idx)}')

print('\n2. Oito lançamentos ao mesmo tempo')
res, err = corrida('BEGIN IMMEDIATE', 8)
ok(len(res) == 8, 'os oito gravaram', f'gravaram {len(res)}; erros: {err[:2]}')
ok(not err, 'nenhum recebeu "database is locked"', f'{err[:2]}')
ok(len(set(res)) == len(res), 'os oito números são distintos',
   f'{sorted(res)}')
ok(all(r.startswith('DIVER/2026/06/') for r in res),
   'todos seguem o padrão de numeração do diário')

print('\n3. O banco recusa número repetido, mesmo se o programa falhar')
cx.execute('BEGIN IMMEDIATE')
um = cx.execute("SELECT numero FROM lancamento WHERE numero <> '' "
                " LIMIT 1").fetchone()[0]
try:
    cx.execute("INSERT INTO lancamento (ano, data, numero, estado, situacao) "
               " VALUES (2026, '2026-06-11', ?, 'escriturado', 'Lançado')",
               (um,))
    ok(False, 'o índice único recusa o número repetido', 'foi aceito')
except sqlite3.IntegrityError:
    ok(True, 'o índice único recusa o número repetido')
cx.execute('ROLLBACK')

print('\n4. O defeito antigo é reproduzível')
# com BEGIN comum, a transação só pega o lock ao escrever: as outras batem
# no banco travado e perdem o lançamento
res2, err2 = corrida('BEGIN', 8, dia='2026-07-15')
ok(len(err2) > 0,
   f'com BEGIN comum, {len(err2)} de 8 falham — era o defeito',
   'nenhum falhou; a corrida pode não ter se formado nesta máquina')
if err2:
    ok(any('locked' in e.lower() for e in err2),
       'e a falha é "database is locked"', f'{err2[:2]}')

print('\n5. Leitura durante escrita')
# em WAL, ler nao espera escrever
pronto, lido = threading.Event(), []


def leitor():
    c = sqlite3.connect(COPIA, timeout=5)
    pronto.wait(3)
    try:
        lido.append(c.execute('SELECT COUNT(*) FROM lancamento').fetchone()[0])
    except Exception as e:                                 # noqa: BLE001
        lido.append(f'ERRO: {e}')
    finally:
        c.close()


t = threading.Thread(target=leitor)
t.start()
c2 = sqlite3.connect(COPIA, factory=E.Conexao, timeout=30)
c2.execute('BEGIN IMMEDIATE')
c2.execute("INSERT INTO lancamento (ano, data, numero, estado, situacao) "
           " VALUES (2026, '2026-08-01', 'TESTE/LEITURA', 'rascunho', 'L')")
pronto.set()
time.sleep(0.3)
c2.rollback()
c2.close()
t.join()
ok(lido and isinstance(lido[0], int),
   'consultar não trava enquanto alguém escreve', f'{lido}')

print('\n6. Limite de tentativas de entrada')
cx.execute('BEGIN IMMEDIATE')
U.grava_usuario(cx, {'login': 'alvo', 'nome': 'Alvo do Teste',
                     'papel': 'consulta', 'senha': 'uma-senha-comprida'},
                iteracoes=1000)
cx.commit()

erros_login = []
for i in range(U.TENTATIVAS + 2):
    try:
        U.autentica(cx, 'alvo', 'chute-errado', '192.0.2.10')
        erros_login.append('entrou')
    except E.ErroEscrituracao as e:
        erros_login.append(str(e))
ok(erros_login[0].startswith('Usuário ou senha'),
   'a primeira tentativa errada dá a mensagem genérica')
ok(any('Tente de novo' in x for x in erros_login),
   f'depois de {U.TENTATIVAS} erros, a entrada trava',
   f'{erros_login[-1]}')
travadas = [x for x in erros_login if 'Tente de novo' in x]
ok(len(travadas) == 2, 'e segue travada nas seguintes', f'{len(travadas)}')

try:
    U.autentica(cx, 'alvo', 'uma-senha-comprida', '192.0.2.10')
    ok(False, 'a senha certa também é recusada durante a trava', 'entrou')
except E.ErroEscrituracao as e:
    ok('Tente de novo' in str(e),
       'a senha certa também é recusada durante a trava', str(e))

ok(U.travado(cx, 'outro-login', '198.51.100.7') == 0,
   'outro usuário, de outro endereço, não é afetado')
ok(U.travado(cx, 'alvo', '198.51.100.7') > 0,
   'mas o mesmo usuário é barrado de qualquer endereço')
ok(U.travado(cx, 'ninguem', '192.0.2.10') > 0,
   'e o endereço que errou demais é barrado mesmo com outro login — '
   'é o que impede varrer uma lista de nomes')

n = cx.execute("SELECT COUNT(*) FROM tentativa WHERE login = 'alvo' "
               "   AND sucesso = 0").fetchone()[0]
ok(n >= U.TENTATIVAS,
   'as tentativas erradas ficaram gravadas, apesar do erro que as segue',
   f'gravadas {n}')

print('\n7. Migrações versionadas')
ok(M.versao(cx) == M.VERSAO_ATUAL,
   f'a base está na versão {M.VERSAO_ATUAL}', f'está na {M.versao(cx)}')
ok(not M.pendentes(cx), 'nada pendente')
antes = M.versao(cx)
M.aplica(cx)
ok(M.versao(cx) == antes,
   'aplicar de novo não repete nada')
nomes = [n for _, n, _ in M.MIGRACOES]
ok(len(set(nomes)) == len(nomes), 'nenhuma migração repetida na lista')
ok([v for v, _, _ in M.MIGRACOES] == sorted(v for v, _, _ in M.MIGRACOES),
   'as migrações estão em ordem crescente')

print('\n8. O servidor atende mais de um ao mesmo tempo')
import app                                                        # noqa: E402
from http.server import ThreadingHTTPServer                       # noqa: E402

ok(app.ThreadingHTTPServer is ThreadingHTTPServer,
   'o servidor é ThreadingHTTPServer, não o de uma requisição por vez')
ok('--sem-navegador' in open(os.path.join(BASE, 'app.py'),
                             encoding='utf-8').read(),
   'há como subir sem tentar abrir o navegador')
ok(hasattr(app.Handler, '_origem'),
   'o servidor identifica a origem da requisição para o limite')

print('\n9. Os exercícios fechados seguem intactos')
orig = sqlite3.connect(base_teste.garante())
for ano in ('2022', '2023', '2024', '2025'):
    q = ("SELECT COUNT(*) FROM lancamento WHERE substr(data,1,4) = ? "
         "   AND estado = 'escriturado'")
    ok(cx.execute(q, (ano,)).fetchone()[0]
       == orig.execute(q, (ano,)).fetchone()[0], f'{ano} sem alteração')
orig.close()

cx.close()
print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
