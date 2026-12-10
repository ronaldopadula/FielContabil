#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nenhuma rota pode quebrar. Nem na base cheia, nem na base recém-criada.

Este arquivo existe por causa de um defeito real: `ep_empresa` desempacotava
quatro campos de uma tabela que tinha passado a ter seis. A rota devolvia 500,
e a tela de cadastro da empresa -- a PRIMEIRA que um usuário novo abre --
morria com "Cannot read properties of undefined". Nenhum teste pegou, porque
todos chamavam as funções de dentro e nenhum passava pelo servidor.

A base recém-criada é o caso que mais quebra e o menos testado: sem empresa,
sem plano de contas, sem lançamento, sem exercício escriturado. É onde as
consultas encontram None onde esperavam lista, e é exatamente o estado em que
o sistema chega às mãos de quem acabou de instalar.

Aqui se percorre toda rota declarada, nos dois estados, e exige-se que
nenhuma devolva 500 nem erro de programação. O conteúdo é assunto dos outros
testes; o que se confere aqui é que a porta abre.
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

import base_teste                                                  # noqa: E402

PORTA = 8793
RAIZ = f'http://127.0.0.1:{PORTA}'
SENHA = 'uma-senha-bem-comprida'
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


class Cliente:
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
            with urllib.request.urlopen(req, timeout=20) as r:
                corpo, codigo, cab = r.read(), r.status, r.headers
        except urllib.error.HTTPError as e:
            corpo, codigo, cab = e.read(), e.code, e.headers
        for c in cab.get_all('Set-Cookie') or []:
            self.cookie = c.split(';')[0]
        try:
            return codigo, json.loads(corpo.decode('utf-8'))
        except Exception:                                     # noqa: BLE001
            return codigo, {'bruto': corpo[:200].decode('utf-8', 'replace')}


def sobe(pasta):
    srv = subprocess.Popen(
        [sys.executable, os.path.join(BASE, 'app.py'), '--sem-navegador'],
        env=dict(os.environ, SISTEMA_DADOS=pasta, PORTA=str(PORTA)),
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for _ in range(80):
        time.sleep(0.25)
        try:
            urllib.request.urlopen(f'{RAIZ}/api/sessao', timeout=2)
            return srv
        except urllib.error.HTTPError:
            return srv
        except Exception:                                     # noqa: BLE001
            if srv.poll() is not None:
                print(srv.stderr.read().decode('utf-8', 'replace')[-1500:])
                raise SystemExit('o servidor morreu ao subir')
    raise SystemExit('o servidor não respondeu')


def desce(srv):
    srv.send_signal(signal.SIGTERM)
    try:
        return srv.stderr.read().decode('utf-8', 'replace')
    finally:
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()


def percorre(nome, pasta, login, senha):
    """Pede toda rota declarada e exige que nenhuma quebre."""
    import app
    srv = sobe(pasta)
    try:
        c = Cliente()
        cod, d = c.pede('api/sessao/entrar', {'login': login, 'senha': senha})
        ok(cod == 200 and not d.get('erro'), f'{nome}: entrou', f'{cod} {d}')

        quebradas, negadas = [], []
        for rota in sorted(app.ROTAS):
            cod, d = c.pede(f'api/{rota}')
            if cod >= 500 or (isinstance(d, dict)
                              and any(t in str(d.get('erro', ''))
                                      for t in ('Error:', 'Exception',
                                                'Traceback', 'NoneType',
                                                'unpack', 'subscript'))):
                quebradas.append((rota, cod, str(d.get('erro', d))[:90]))
            elif cod >= 400:
                negadas.append((rota, cod))
        ok(not quebradas, f'{nome}: nenhuma das {len(app.ROTAS)} rotas quebra',
           '\n        ' + '\n        '.join(f'{r} HTTP {c} {e}'
                                            for r, c, e in quebradas))
        if negadas:
            print(f'        (recusadas por permissão ou estado: '
                  f'{[r for r, _ in negadas]})')
    finally:
        erro = desce(srv)
    graves = [l for l in erro.splitlines() if 'Traceback' in l]
    ok(not graves, f'{nome}: o servidor não registrou exceção',
       erro[-700:] if graves else '')


# ===========================================================================
print('1. Base recém-criada — o estado em que o sistema é instalado')
LAB = '/tmp/teste-rotas-nova'
shutil.rmtree(LAB, ignore_errors=True)
os.makedirs(LAB)
import nova_empresa                                                # noqa: E402
nova_empresa.cria(os.path.join(LAB, 'contabilidade.db'), 2026)

import sqlite3                                                     # noqa: E402
import escrituracao as E                                           # noqa: E402
import usuarios as U                                               # noqa: E402
cx = sqlite3.connect(os.path.join(LAB, 'contabilidade.db'),
                     factory=E.Conexao)
cx.row_factory = sqlite3.Row
with cx:
    U.grava_usuario(cx, {'login': 'novo', 'nome': 'Usuário Novo',
                         'papel': 'administrador', 'senha': SENHA},
                    iteracoes=1000)
cx.close()
percorre('base nova', LAB, 'novo', SENHA)

print('\n2. Base de demonstração — com empresa, plano e escrituração')
LAB2 = '/tmp/teste-rotas-demo'
shutil.rmtree(LAB2, ignore_errors=True)
os.makedirs(LAB2)
shutil.copy(base_teste.garante(), os.path.join(LAB2, 'contabilidade.db'))
cx = sqlite3.connect(os.path.join(LAB2, 'contabilidade.db'), factory=E.Conexao)
cx.row_factory = sqlite3.Row
with cx:
    U.grava_usuario(cx, {'login': 'novo', 'nome': 'Usuário Novo',
                         'papel': 'administrador', 'senha': SENHA},
                    iteracoes=1000)
cx.close()
percorre('base de demonstração', LAB2, 'novo', SENHA)

print('\n3. As AÇÕES de escrita, pela rede')
# As seções acima percorrem rotas GET. Uma ação quebrada não aparece ali --
# e a geração da ECD, que é o que o sistema existe para fazer, nunca tinha
# sido exercitada por HTTP em teste nenhum. Um erro de nome de parâmetro
# entre a tela e o servidor passaria pela suíte inteira e só apareceria
# para quem clicasse no botão.
srv = sobe(LAB2)
try:
    c = Cliente()
    c.pede('api/sessao/entrar', {'login': 'novo', 'senha': SENHA})

    cod, d = c.pede('api/ecd/gerar', {'exercicio': 2025})
    ok(cod == 200 and d.get('linhas', 0) > 100,
       'a ECD é gerada pela rota, e com conteúdo',
       f'HTTP {cod} {str(d)[:120]}')
    ok(d.get('nome', '').endswith('.txt'), 'com nome de arquivo',
       f'{d.get("nome")}')

    cod, d = c.pede('api/lancamento/gravar', {
        'data': '2026-03-10', 'diario': 'DIVER', 'estado': 'escriturado',
        'historico': 'Lançamento gravado pelo teste das ações HTTP.',
        'partidas': [{'conta': '1.01.01.01', 'dc': 'D', 'valor': '100,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '100,00'}]})
    ok(cod == 200 and d.get('numero'), 'um lançamento é escriturado pela rota',
       f'HTTP {cod} {str(d)[:120]}')
    lanc_id = d.get('id')

    cod, d = c.pede('api/lancamento/estornar',
                    {'id': lanc_id, 'motivo': 'teste'})
    ok(cod == 200 and not d.get('erro'), 'e estornado', f'HTTP {cod} {d}')

    cod, d = c.pede('api/fluxo/classificar', {'aplicar_sugestoes': True})
    ok(cod == 200 and d.get('contas', 0) > 0,
       'a classificação de fluxo é aplicada pela rota',
       f'HTTP {cod} {str(d)[:100]}')

    cod, d = c.pede('api/nota/gravar', {
        'exercicio': 2025, 'titulo': 'Nota do teste',
        'texto': 'Texto da nota gravada pelo teste.',
        'marcas': [{'peca': 'BP', 'conta': '1.01.01.01'}]})
    ok(cod == 200 and d.get('numero') == 1, 'uma nota é gravada pela rota',
       f'HTTP {cod} {str(d)[:120]}')

    cod, d = c.pede('api/livro/registrar', {
        'tipo': 'diario', 'de': '2025-01-01', 'ate': '2025-12-31',
        'folhas': 20})
    ok(cod >= 400 or d.get('numero_ordem'),
       'registrar livro responde (recusa com motivo ou registra)',
       f'HTTP {cod} {str(d)[:140]}')

    for doc in ('demonstracoes', 'cadastro'):
        alvo = '&alvo=plano' if doc == 'cadastro' else '&exercicio=2025'
        cod, d = c.pede(f'api/documento?doc={doc}{alvo}')
        ok(cod == 200, f'o documento {doc} é servido', f'HTTP {cod}')
finally:
    desce(srv)

print('\n4. A tela abre sem erro de JavaScript')
# Sem navegador aqui: o que se confere é que a página chega inteira e que o
# que ela pede no início vem completo. O passeio com navegador de verdade
# está em testar_escritorio_http.py.
srv = sobe(LAB)
try:
    c = Cliente()
    cod, d = c.pede('api/sessao/entrar', {'login': 'novo', 'senha': SENHA})
    with urllib.request.urlopen(f'{RAIZ}/', timeout=10) as r:
        pagina = r.read().decode('utf-8')
    ok('<title>Fiel Contábil</title>' in pagina, 'a página vem com título')
    ok('MARCA_PORTA' in pagina, 'e com a marca embutida')
    ok(pagina.count('<script>') == pagina.count('</script>'),
       'os blocos de script fecham')
    cod, emp = c.pede('api/empresa')
    ok(cod == 200, 'api/empresa responde 200 na base nova', f'{cod} {emp}')
    for chave in ('empresa', 'exercicios', 'indicadores', 'ufs', 'pendencias'):
        ok(chave in emp, f'api/empresa traz {chave}')
    ok(isinstance(emp.get('indicadores'), list) and emp['indicadores'],
       'e os indicadores vêm preenchidos',
       f'{emp.get("indicadores")}')
    ok(all('rotulo' in i and 'campo' in i for i in emp.get('indicadores', [])),
       'cada indicador tem campo e rótulo')
finally:
    desce(srv)

# ------------------------------------------- a interface não chuta códigos
print('\nA interface não traz código de conta escrito nela')
# Dois defeitos nasceram disto: o razão abria numa conta de um plano antigo
# e dizia "sem movimento" para sempre, e a conciliação apontava para uma
# conta de banco que não existia. O plano é de cada empresa, e a interface
# tem de perguntar ao plano, não a si mesma. Teste de arquitetura: um
# código escrito ali não quebra teste de comportamento nenhum -- ele apenas
# aponta para o nada, em silêncio, em toda base que não seja aquela.
HTML = open(os.path.join(BASE, 'interface.html'), encoding='utf-8').read()
import re as _re
# Só `value`: é o sistema escolhendo por quem usa, e escolhendo errado em
# toda base cujo plano não seja aquele. Um `placeholder` com código é
# ilustração -- ensina o formato hierárquico e não vira dado nenhum.
fixos = _re.findall(r'value="(\d[\d.]{6,})"', HTML)
ok(not fixos, 'nenhum código de conta fixo como valor de campo',
   f'{sorted(set(fixos))[:4]}')

# A confirmação de uma escrituração não pode ser apagada pelo redesenho que
# vem logo depois: foi assim que o sistema passou a gravar sem avisar.
corpo = HTML[HTML.find('async function salvar('):]
corpo = corpo[:corpo.find('\n}')]
# sem os comentários: o que importa é a chamada, não a explicação dela
codigo = '\n'.join(l for l in corpo.split('\n')
                   if not l.strip().startswith('//'))
ok('vEscriturar()' not in codigo,
   'salvar() não redesenha a tela por cima da confirmação',
   'salvar() ainda chama vEscriturar() ao final')
ok('mostraComprovante' in corpo,
   'e mostra o lançamento escriturado na própria tela')

shutil.rmtree(LAB, ignore_errors=True)
shutil.rmtree(LAB2, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
