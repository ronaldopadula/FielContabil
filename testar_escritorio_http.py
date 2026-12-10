#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O isolamento pela porta da frente: HTTP, como um atacante chegaria.

O testar_escritorio.py prova que as funções recusam. Este sobe o servidor de
verdade e tenta pela rede, que é onde o pedido forjado chega. A diferença
importa: uma função correta chamada no lugar errado não protege nada.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import escritorio as ESC                                           # noqa: E402
import nova_empresa                                                # noqa: E402
import usuarios as U                                               # noqa: E402

LAB = '/tmp/teste-http'
PORTA = '8791'
RAIZ = f'http://127.0.0.1:{PORTA}'
SENHA = 'uma-senha-bem-comprida'
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


class Cliente:
    """Guarda o cookie, como um navegador."""

    def __init__(self):
        self.cookie = ''

    def pede(self, rota, dados=None):
        req = urllib.request.Request(
            f'{RAIZ}/{rota}',
            data=json.dumps(dados).encode() if dados is not None else None,
            headers={'Content-Type': 'application/json',
                     **({'Cookie': self.cookie} if self.cookie else {})},
            method='POST' if dados is not None else 'GET')
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                corpo, codigo, cab = r.read(), r.status, r.headers
        except urllib.error.HTTPError as e:
            corpo, codigo, cab = e.read(), e.code, e.headers
        for c in cab.get_all('Set-Cookie') or []:
            self.cookie = c.split(';')[0]
        try:
            return codigo, json.loads(corpo.decode('utf-8'))
        except Exception:                                     # noqa: BLE001
            return codigo, {'bruto': corpo[:200].decode('utf-8', 'replace')}


# ------------------------------------------------------------- laboratório
if os.path.exists(LAB):
    shutil.rmtree(LAB)
os.makedirs(os.path.join(LAB, 'empresas'))

print('Preparando o escritório de teste')
central = ESC.abre(LAB, criar=True)
with central:
    ESC.grava_dados(central, {'nome': 'Escritório de Teste'})
    U.grava_usuario(central, {'login': 'chefe', 'nome': 'Chefe',
                              'papel': 'administrador', 'senha': SENHA},
                    iteracoes=1000)
    U.grava_usuario(central, {'login': 'ana', 'nome': 'Ana',
                              'papel': 'contador', 'senha': SENHA},
                    iteracoes=1000)
    U.grava_usuario(central, {'login': 'bruno', 'nome': 'Bruno',
                              'papel': 'contador', 'senha': SENHA},
                    iteracoes=1000)
    a_id = ESC.grava_empresa(central, {'apelido': 'Aurora',
                                       'arquivo': 'aurora.db'}, usuario='chefe')
    b_id = ESC.grava_empresa(central, {'apelido': 'Beta',
                                       'arquivo': 'beta.db'}, usuario='chefe')
    ESC.vincula(central, 'ana', a_id, 'contador')
    ESC.vincula(central, 'bruno', b_id, 'contador')
central.close()

import sqlite3                                                     # noqa: E402
import escrituracao as E                                           # noqa: E402
for arq, marca, valor in (('aurora.db', 'SEGREDO DA AURORA', '1.000,00'),
                          ('beta.db', 'SEGREDO DA BETA', '2.000,00')):
    nova_empresa.cria(os.path.join(LAB, 'empresas', arq), 2026)
    cx = sqlite3.connect(os.path.join(LAB, 'empresas', arq),
                         factory=E.Conexao)
    cx.row_factory = sqlite3.Row
    with cx:
        for cod, desc, tipo in (('1', 'ATIVO', 'S'), ('1.01', 'CIRC', 'S'),
                                ('1.01.01', 'Caixa', 'A'),
                                ('2', 'PASSIVO', 'S'), ('2.01', 'CIRC', 'S'),
                                ('2.01.01', 'Fornecedores', 'A')):
            E.grava_conta(cx, {'codigo': cod, 'descricao': desc, 'tipo': tipo})
        lid, _ = E.grava_lancamento(cx, {
            'data': '2026-03-15', 'diario': 'DIVER', 'historico': marca,
            'partidas': [{'conta': '1.01.01', 'valor': valor, 'dc': 'D'},
                         {'conta': '2.01.01', 'valor': valor, 'dc': 'C'}]})
        E.escritura(cx, lid)
    cx.close()

print(f'Subindo o servidor em {RAIZ}')
amb = dict(os.environ, SISTEMA_DADOS=LAB, PORTA=PORTA)
srv = subprocess.Popen([sys.executable, os.path.join(BASE, 'app.py')],
                       env=amb, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE)
try:
    for _ in range(60):
        time.sleep(0.25)
        try:
            urllib.request.urlopen(f'{RAIZ}/api/sessao', timeout=2)
            break
        except urllib.error.HTTPError:
            break
        except Exception:                                     # noqa: BLE001
            if srv.poll() is not None:
                print(srv.stderr.read().decode('utf-8', 'replace')[-2000:])
                raise SystemExit('o servidor morreu ao subir')
    else:
        raise SystemExit('o servidor não respondeu')

    print('\n1. O servidor subiu em modo escritório')
    c, d = Cliente().pede('api/escritorio')
    ok(isinstance(d.get('escritorio'), dict)
       and d['escritorio'].get('nome') == 'Escritório de Teste',
       'o servidor responde em modo escritório', f'{list(d)[:8]}')

    print('\n2. Sem entrar, nada')
    anon = Cliente()
    for rota in ('api/contas', 'api/diario?de=2026-01-01&ate=2026-12-31',
                 'api/balancete', 'api/escritorio/empresas'):
        c, d = anon.pede(rota)
        ok(c in (401, 403) or d.get('autenticar') or d.get('erro'),
           f'{rota} recusada sem autenticação', f'HTTP {c} {list(d)[:4]}')

    print('\n3. Ana entra — e nenhuma empresa está aberta ainda')
    ana = Cliente()
    c, d = ana.pede('api/sessao/entrar', {'login': 'ana', 'senha': SENHA})
    ok(c == 200 and not d.get('erro'), 'Ana entrou', f'HTTP {c} {d}')
    c, d = ana.pede('api/escritorio')
    nomes = [e['apelido'] for e in (d.get('minhas_empresas') or [])]
    ok(nomes == ['Aurora'], 'o seletor só oferece a Aurora', f'{nomes} {d}')

    print('\n4. Ana tenta abrir a Beta — a empresa de Bruno')
    c, d = ana.pede('api/escritorio/abrir', {'empresa_id': b_id})
    ok(c >= 400 or d.get('erro'), 'o servidor recusa', f'HTTP {c} {d}')
    ok('acesso' in (d.get('erro') or '').lower(),
       'e diz por quê', f'{d.get("erro")}')
    c, d = ana.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    texto = json.dumps(d, ensure_ascii=False)
    ok('SEGREDO DA BETA' not in texto,
       'e nada da Beta aparece', texto[:200])

    print('\n5. Ana abre a Aurora, que é dela')
    c, d = ana.pede('api/escritorio/abrir', {'empresa_id': a_id})
    ok(c == 200 and not d.get('erro'), 'abriu', f'HTTP {c} {d}')
    c, d = ana.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    texto = json.dumps(d, ensure_ascii=False)
    ok('SEGREDO DA AURORA' in texto, 'e vê a escrituração da Aurora',
       texto[:200])
    ok('SEGREDO DA BETA' not in texto, 'e só dela')

    print('\n6. Com a Aurora aberta, forjar a Beta no pedido')
    # o empresa_id vem da SESSAO, nao do corpo: mandar outro nao muda nada
    for corpo in ({'empresa_id': b_id}, {'empresa_id': b_id, 'alvo': 'contas'},
                  {'empresa': 'beta.db'}, {'arquivo': '../beta.db'},
                  {'db': os.path.join(LAB, 'empresas', 'beta.db')}):
        c, d = ana.pede('api/diario?de=2026-01-01&ate=2026-12-31'
                        f'&empresa_id={b_id}&db=../empresas/beta.db')
        texto = json.dumps(d, ensure_ascii=False)
        ok('SEGREDO DA BETA' not in texto,
           f'o pedido forjado {list(corpo)} não alcança a Beta', texto[:160])
        break
    for q in (f'&empresa_id={b_id}',
              '&db=/tmp/teste-http/empresas/beta.db',
              '&empresa=Beta',
              '&arquivo=beta.db'):
        c, d = ana.pede('api/diario?de=2026-01-01&ate=2026-12-31' + q)
        texto = json.dumps(d, ensure_ascii=False)
        ok('SEGREDO DA BETA' not in texto and 'SEGREDO DA AURORA' in texto,
           f'continua na Aurora com {q.lstrip("&")}', texto[:160])

    print('\n7. Ana tenta administrar o escritório — não é o papel dela')
    for rota, corpo in (('api/escritorio/empresa',
                         {'apelido': 'Minha', 'arquivo': 'minha.db'}),
                        ('api/escritorio/usuario',
                         {'login': 'novo', 'nome': 'Novo',
                          'papel': 'administrador', 'senha': SENHA}),
                        ('api/escritorio/vincular',
                         {'login': 'ana', 'empresa_id': b_id,
                          'papel': 'contador'})):
        c, d = ana.pede(rota, corpo)
        ok(c >= 400 or d.get('erro'), f'{rota} recusada para contadora',
           f'HTTP {c} {d}')
    # e o vínculo não entrou mesmo
    central = ESC.abre(LAB)
    ok(ESC.papel_na_empresa(central, 'ana', b_id) is None,
       'nenhum vínculo foi criado por tabela', 'o vínculo entrou!')
    central.close()

    print('\n8. Bruno entra ao mesmo tempo, e vê só a sua')
    bruno = Cliente()
    bruno.pede('api/sessao/entrar', {'login': 'bruno', 'senha': SENHA})
    c, d = bruno.pede('api/escritorio/abrir', {'empresa_id': b_id})
    ok(c == 200 and not d.get('erro'), 'Bruno abriu a Beta', f'{d}')
    c, db_ = bruno.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    c, da_ = ana.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    tb, ta = json.dumps(db_, ensure_ascii=False), json.dumps(da_,
                                                             ensure_ascii=False)
    ok('SEGREDO DA BETA' in tb and 'SEGREDO DA AURORA' not in tb,
       'Bruno vê só a Beta')
    ok('SEGREDO DA AURORA' in ta and 'SEGREDO DA BETA' not in ta,
       'e Ana, ao mesmo tempo, só a Aurora')

    print('\n9. O chefe alcança as duas, uma por vez')
    chefe = Cliente()
    chefe.pede('api/sessao/entrar', {'login': 'chefe', 'senha': SENHA})
    c, d = chefe.pede('api/escritorio')
    ok(sorted(e['apelido'] for e in d.get('minhas_empresas') or [])
       == ['Aurora', 'Beta'], 'o administrador vê as duas no seletor', f'{d}')
    chefe.pede('api/escritorio/abrir', {'empresa_id': a_id})
    c, d1 = chefe.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    chefe.pede('api/escritorio/abrir', {'empresa_id': b_id})
    c, d2 = chefe.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    t1, t2 = json.dumps(d1, ensure_ascii=False), json.dumps(d2,
                                                            ensure_ascii=False)
    ok('SEGREDO DA AURORA' in t1 and 'SEGREDO DA BETA' not in t1,
       'abriu a Aurora e viu a Aurora')
    ok('SEGREDO DA BETA' in t2 and 'SEGREDO DA AURORA' not in t2,
       'trocou para a Beta e viu a Beta -- nunca as duas juntas')

    print('\n10. Vínculo retirado derruba a empresa aberta na hora')
    central = ESC.abre(LAB)
    with central:
        ESC.desvincula(central, 'ana', a_id)
    central.close()
    c, d = ana.pede('api/diario?de=2026-01-01&ate=2026-12-31')
    texto = json.dumps(d, ensure_ascii=False)
    ok('SEGREDO DA AURORA' not in texto,
       'a escrituração não vem mais, com a sessão já aberta', texto[:200])

    print('\n11. A trilha do escritório guarda as tentativas')
    central = ESC.abre(LAB)
    reg = ESC.acessos(central, 1000)
    recusas = [a for a in reg if not a['permitido']]
    ok(any(a['login'] == 'ana' and a['empresa_id'] == b_id for a in recusas),
       'a tentativa de Ana na Beta está registrada',
       f'{len(recusas)} recusas')
    ok(all(a['origem'].startswith('127.0.0.1') for a in reg if a['origem']),
       'com a origem da conexão', f'{[a["origem"] for a in reg[:3]]}')
    aud = central.execute("SELECT operacao, entidade FROM auditoria").fetchall()
    ok(any(r[1] == 'empresa_atendida' for r in aud),
       'e a trilha tem o cadastro das empresas', f'{aud[:4]}')
    central.close()

finally:
    srv.send_signal(signal.SIGTERM)
    try:
        srv.wait(timeout=10)
    except subprocess.TimeoutExpired:
        srv.kill()
    err = srv.stderr.read().decode('utf-8', 'replace')
    graves = [l for l in err.splitlines()
              if 'Traceback' in l or 'Error' in l and 'HTTPError' not in l]
    if graves:
        print('\nO servidor registrou erros:')
        print(err[-2500:])
        falhas.append('o servidor registrou erro no console')
    shutil.rmtree(LAB, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
