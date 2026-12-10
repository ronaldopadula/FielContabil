#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A instalação nova, pela rede, nos dois modos.

Quem baixa o programa percorre este caminho uma vez, e é o único caminho em
que o sistema ainda não tem base, nem usuário, nem modo definido. Um defeito
aqui não aparece em nenhum outro teste -- eles todos partem de uma base já
pronta -- e aparece na primeira tela que o usuário vê.

Sobe o servidor de verdade sobre uma pasta vazia e percorre: escolher o modo,
criar o administrador, cadastrar a empresa, abrir as telas. Duas vezes, uma
para cada modo.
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
from escrituracao import base_pronta                          # noqa: E402

LAB = '/tmp/teste-instalacao'
SENHA = 'uma-senha-bem-comprida'
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}'
          + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


class Cliente:
    def __init__(self, raiz):
        self.raiz, self.cookie = raiz, ''

    def pede(self, rota, dados=None):
        req = urllib.request.Request(
            f'{self.raiz}/{rota}',
            data=json.dumps(dados).encode() if dados is not None else None,
            headers={'Content-Type': 'application/json',
                     **({'Cookie': self.cookie} if self.cookie else {})},
            method='POST' if dados is not None else 'GET')
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                corpo, codigo, cab = r.read(), r.status, r.headers
        except urllib.error.HTTPError as e:
            corpo, codigo, cab = e.read(), e.code, e.headers
        for c in cab.get_all('Set-Cookie') or []:
            self.cookie = c.split(';')[0]
        try:
            return codigo, json.loads(corpo.decode('utf-8'))
        except Exception:                                     # noqa: BLE001
            return codigo, {'bruto': corpo[:200].decode('utf-8', 'replace')}


def sobe(pasta, porta):
    """Servidor sobre uma pasta vazia. Devolve (processo, raiz)."""
    raiz = f'http://127.0.0.1:{porta}'
    amb = dict(os.environ, SISTEMA_DADOS=pasta, PORTA=str(porta))
    srv = subprocess.Popen([sys.executable, os.path.join(BASE, 'app.py')],
                           env=amb, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE)
    for _ in range(80):
        time.sleep(0.25)
        try:
            urllib.request.urlopen(f'{raiz}/api/escritorio', timeout=2)
            return srv, raiz
        except urllib.error.HTTPError:
            return srv, raiz
        except Exception:                                     # noqa: BLE001
            if srv.poll() is not None:
                print(srv.stderr.read().decode('utf-8', 'replace')[-2000:])
                raise SystemExit('o servidor morreu ao subir')
    raise SystemExit('o servidor não respondeu')


def desce(srv, rotulo):
    srv.send_signal(signal.SIGTERM)
    try:
        srv.wait(timeout=10)
    except subprocess.TimeoutExpired:
        srv.kill()
    err = srv.stderr.read().decode('utf-8', 'replace')
    graves = [l for l in err.splitlines()
              if 'Traceback' in l or ('Error' in l and 'HTTPError' not in l)]
    ok(not graves, f'{rotulo}: o servidor não registrou erro no console',
       err[-600:])


# ------------------------------------------------- 1. a pasta vazia pergunta
if os.path.exists(LAB):
    shutil.rmtree(LAB)
os.makedirs(os.path.join(LAB, 'unica'))
os.makedirs(os.path.join(LAB, 'escr'))

print('\n1. Pasta vazia: o sistema não decide por conta própria')
srv, raiz = sobe(os.path.join(LAB, 'unica'), 8795)
try:
    c = Cliente(raiz)
    cod, d = c.pede('api/escritorio')
    ok(cod == 200 and d.get('modo') == 'indefinido',
       'instalação nova responde modo indefinido', f'HTTP {cod} {d}')
    ok(not os.path.exists(os.path.join(LAB, 'unica', 'contabilidade.db')),
       'e não criou base nenhuma só por ter sido aberta')
    ok(not os.path.exists(os.path.join(LAB, 'unica', 'escritorio.db')),
       'nem escritório')
    cod, d = c.pede('api/sessao/instalar',
                    {'login': 'chefe', 'nome': 'Chefe', 'senha': SENHA})
    ok(cod == 409 and 'Escolha primeiro' in str(d.get('erro', '')),
       'criar usuário antes de escolher o modo é recusado', f'HTTP {cod} {d}')
    ok(not base_pronta(os.path.join(LAB, 'unica', 'contabilidade.db')),
       'e a tentativa não deixou base pela metade -- a escolha segue aberta')
    cod, d = c.pede('api/escritorio')
    ok(d.get('modo') == 'indefinido',
       'a tela de escolha continua sendo a tela', f'{d}')

    print('\n1b. A demonstração é oferecida, e não consome a escolha')
    # O desenho inteiro existe para impedir um erro só: alguém escriturar de
    # verdade dentro da demonstração. A garantia é a pasta de trabalho
    # continuar vazia e a pergunta do modo voltar intacta. Se isso deixar de
    # valer, o sistema passa a levar a pessoa ao erro em vez de afastá-la.
    raiz_unica = os.path.join(LAB, 'unica')
    cod, d = c.pede('api/escritorio')
    ok(d.get('pode_demonstrar') is True,
       'instalação nova oferece a demonstração', f'{d}')
    cod, d = c.pede('api/escritorio/modo', {'modo': 'demonstracao'})
    ok(cod == 200 and d.get('demonstracao') is True,
       'a demonstração foi montada', f'HTTP {cod} {str(d)[:140]}')
    ok(bool(d.get('entrar')) and d.get('senha'),
       'e diz com quais usuários entrar -- senão ninguém entra',
       f'{str(d)[:120]}')
    ok(os.path.isdir(os.path.join(raiz_unica, 'demonstracao')),
       'ela nasceu em pasta própria')
    ok(not os.path.exists(os.path.join(raiz_unica, 'escritorio.db')),
       'e NÃO escreveu escritório na pasta de trabalho')
    ok(not base_pronta(os.path.join(raiz_unica, 'contabilidade.db')),
       'nem contabilidade na pasta de trabalho')
    cod, d = c.pede('api/escritorio')
    ok(d.get('demonstracao') is True,
       'o sistema se declara em demonstração -- é o que acende a faixa',
       f'{str(d)[:120]}')
    demo = Cliente(raiz)
    cod, d = demo.pede('api/sessao/entrar',
                       {'login': 'ana.contadora',
                        'senha': 'horizonte-demo-2026'})
    ok(cod == 200 and not d.get('erro'), 'dá para entrar na demonstração',
       f'HTTP {cod} {str(d)[:120]}')

    cod, d = c.pede('api/escritorio/sair-demonstracao', {})
    ok(cod == 200 and d.get('modo') == 'indefinido',
       'e dá para sair dela', f'HTTP {cod} {d}')
    cod, d = c.pede('api/escritorio')
    ok(d.get('modo') == 'indefinido',
       'a pergunta "como você vai usar?" volta inteira: a demonstração não '
       'respondeu por ninguém', f'{d}')
    ok(os.path.isdir(os.path.join(raiz_unica, 'demonstracao')),
       'a pasta da demonstração fica no disco -- sair não apaga dado')

    print('\n2. Escolhido "empresa única"')
    cod, d = c.pede('api/escritorio/modo', {'modo': 'empresa'})
    ok(cod == 200 and d.get('modo') == 'empresa',
       'o modo foi aceito', f'HTTP {cod} {d}')
    ok(os.path.exists(os.path.join(LAB, 'unica', 'contabilidade.db')),
       'a base da contabilidade nasceu no disco')
    ok(not os.path.exists(os.path.join(LAB, 'unica', 'escritorio.db')),
       'e escritório nenhum foi criado')
    cod, d = c.pede('api/escritorio')
    ok(d.get('modo') == 'empresa' and not d.get('escritorio'),
       'a instalação agora se diz modo empresa', f'{d}')

    print('\n3. Escolher o modo é uma vez só')
    cod, d = c.pede('api/escritorio/modo', {'modo': 'escritorio'})
    ok(cod >= 400 or d.get('erro'),
       'a segunda escolha é recusada', f'HTTP {cod} {d}')
    ok(not os.path.exists(os.path.join(LAB, 'unica', 'escritorio.db')),
       'e não converteu a instalação pelas costas')
    cod, d = c.pede('api/escritorio')
    ok(d.get('pode_demonstrar') is not True,
       'e a demonstração deixa de ser oferecida: quem já tem contabilidade '
       'aqui não deve ser convidado a brincar com dados fictícios', f'{d}')
    cod, d = c.pede('api/escritorio/modo', {'modo': 'demonstracao'})
    ok(cod >= 400 or d.get('erro'),
       'pedir a demonstração depois da escolha é recusado', f'HTTP {cod} {d}')

    print('\n4. Primeiro acesso e as telas, em modo empresa')
    cod, d = c.pede('api/sessao/instalar',
                    {'login': 'chefe', 'nome': 'Chefe', 'senha': SENHA})
    ok(cod == 200 and not d.get('erro'), 'o administrador foi criado',
       f'HTTP {cod} {d}')
    for rota in ('api/sessao', 'api/empresa', 'api/contas', 'api/config',
                 'api/balancete', 'api/referencial?q=caixa'):
        cod, d = c.pede(rota)
        ok(cod == 200 and 'erro' not in d, f'{rota} responde',
           f'HTTP {cod} {str(d)[:120]}')
finally:
    desce(srv, 'modo empresa')

# ------------------------------------------------------- 5. o outro caminho
print('\n5. Pasta vazia, escolhido "escritório"')
srv, raiz = sobe(os.path.join(LAB, 'escr'), 8796)
try:
    c = Cliente(raiz)
    cod, d = c.pede('api/escritorio')
    ok(d.get('modo') == 'indefinido', 'também começa indefinido', f'{d}')
    cod, d = c.pede('api/escritorio/modo', {'modo': 'escritorio'})
    ok(cod == 200 and d.get('modo') == 'escritorio',
       'o modo escritório foi aceito', f'HTTP {cod} {d}')
    ok(os.path.exists(os.path.join(LAB, 'escr', 'escritorio.db')),
       'a base central nasceu')
    ok(os.path.isdir(os.path.join(LAB, 'escr', 'empresas')),
       'e a pasta das empresas, junto -- sem ela o primeiro cadastro falharia')
    ok(not os.path.exists(os.path.join(LAB, 'escr', 'contabilidade.db')),
       'nenhuma contabilidade solta na raiz')

    print('\n6. Primeiro acesso cria o administrador do escritório')
    cod, d = c.pede('api/sessao/instalar',
                    {'login': 'chefe', 'nome': 'Chefe', 'senha': SENHA})
    ok(cod == 200 and not d.get('erro'), 'administrador criado',
       f'HTTP {cod} {d}')
    cod, d = c.pede('api/escritorio')
    ok(isinstance(d.get('escritorio'), dict),
       'e a instalação responde como escritório', f'{list(d)[:8]}')
    ok(d.get('minhas_empresas') == [] or not d.get('minhas_empresas'),
       'sem empresa nenhuma ainda', f'{d.get("minhas_empresas")}')

    print('\n7. Cadastrar a empresa cria a base da empresa')
    cod, d = c.pede('api/escritorio/empresa',
                    {'apelido': 'Aurora', 'nome': 'MARCENARIA AURORA LTDA',
                     'arquivo': 'aurora.db'})
    ok(cod == 200 and d.get('id'), 'empresa cadastrada', f'HTTP {cod} {d}')
    ok(os.path.exists(os.path.join(LAB, 'escr', 'empresas', 'aurora.db')),
       'a base da empresa existe no disco -- cadastro e base andam juntos')
    eid = d.get('id')

    print('\n8. Abrir a empresa e percorrer as telas')
    cod, d = c.pede('api/escritorio/abrir', {'empresa_id': eid})
    ok(cod == 200 and not d.get('erro'), 'a empresa abriu', f'HTTP {cod} {d}')
    for rota in ('api/sessao', 'api/empresa', 'api/contas', 'api/config',
                 'api/balancete', 'api/escritorio/empresas',
                 'api/escritorio/usuarios'):
        cod, d = c.pede(rota)
        ok(cod == 200 and 'erro' not in d, f'{rota} responde',
           f'HTTP {cod} {str(d)[:120]}')

    print('\n9. Usuário se cadastra no escritório, não na empresa')
    # Gravar na base da empresa criaria um usuário que nunca entra: no modo
    # escritório o login é conferido contra a base central. Quem o criasse
    # concluiria que errou a senha, e não que o usuário está no lugar errado.
    cod, d = c.pede('api/usuario/gravar',
                    {'login': 'fantasma', 'nome': 'Fantasma',
                     'papel': 'administrador', 'senha': SENHA})
    ok(cod >= 400 and 'escritório' in str(d.get('erro', '')),
       'criar usuário pela tela da empresa é recusado, dizendo onde se faz',
       f'HTTP {cod} {d}')
    anon = Cliente(raiz)
    cod, d = anon.pede('api/sessao/entrar',
                       {'login': 'fantasma', 'senha': SENHA})
    ok(cod >= 400 and not d.get('usuario'),
       'e o usuário recusado não entra de forma nenhuma', f'HTTP {cod} {d}')

    print('\n10. Instalação já definida não volta a perguntar')
    cod, d = c.pede('api/escritorio/modo', {'modo': 'empresa'})
    ok(cod >= 400 or d.get('erro'),
       'a troca de modo é recusada', f'HTTP {cod} {d}')
    ok(not os.path.exists(os.path.join(LAB, 'escr', 'contabilidade.db')),
       'e nada foi criado na raiz')
finally:
    desce(srv, 'modo escritório')
    shutil.rmtree(LAB, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
