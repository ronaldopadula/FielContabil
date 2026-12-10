#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""As ações de lançamento pelo HTTP, com usuário de verdade e permissão real.

Testar só o motor não basta: a ação pode existir em escrituracao.py e não
estar no mapa de permissões, e aí ninguém a alcança -- ou, pior, alcança
quem não devia.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
PORTA = int(os.environ.get('PORTA_TESTE', '9134'))
RAIZ = f'http://127.0.0.1:{PORTA}'
LAB = os.path.join(BASE, '_lab_rotas_lanc')
SENHA = 'uma-senha-bem-comprida-2026'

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
            return codigo, {'bruto': corpo[:300].decode('utf-8', 'replace')}


def monta_base(pasta, exige_autorizacao=True):
    import sqlite3
    import esquema, empresa, participantes, signatarios, usuarios
    os.makedirs(pasta, exist_ok=True)
    cx = sqlite3.connect(os.path.join(pasta, 'contabilidade.db'))
    cx.row_factory = sqlite3.Row
    esquema.cria_tudo(cx)
    empresa.prepara(cx)
    participantes.prepara(cx)
    signatarios.prepara(cx)
    usuarios.prepara(cx)
    cx.execute("INSERT OR REPLACE INTO config (chave,valor) VALUES ('exercicio_aberto','2026')")
    if exige_autorizacao:
        cx.execute("INSERT OR REPLACE INTO config (chave,valor) "
                   "VALUES ('exige_autorizacao','1')")
    cx.execute("""INSERT INTO exercicio (ano,dt_ini,dt_fim,situacao)
                  VALUES (2026,'2026-01-01','2026-12-31','aberto')""")
    cx.execute("INSERT INTO diario (codigo,nome) VALUES ('1','Diário Geral')")
    for c, d, t in [('1', 'ATIVO', 'S'), ('1.01', 'CIRCULANTE', 'S'),
                    ('1.01.01', 'Caixa e Bancos', 'S'),
                    ('1.01.01.01', 'Caixa', 'A'),
                    ('1.01.01.02', 'Banco Conta Movimento', 'A'),
                    ('3', 'DESPESAS', 'S'), ('3.01', 'Operacionais', 'S'),
                    ('3.01.01', 'Energia Elétrica', 'A'),
                    ('3.01.02', 'Aluguel', 'A')]:
        cx.execute("INSERT INTO conta (codigo,descricao,tipo,ativa) VALUES (?,?,?,1)",
                   (c, d, t))
    for login, nome, papel in [('ana', 'Ana Auxiliar', 'auxiliar'),
                               ('bruno', 'Bruno Contador', 'contador')]:
        usuarios.grava_usuario(cx, {'login': login, 'nome': nome, 'papel': papel,
                            'senha': SENHA, 'senha2': SENHA})
    cx.commit()
    cx.close()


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


def entra(login):
    c = Cliente()
    cod, d = c.pede('api/sessao/entrar', {'login': login, 'senha': SENHA})
    if cod != 200:
        raise SystemExit(f'{login} não entrou: HTTP {cod} {d}')
    return c


if os.path.isdir(LAB):
    shutil.rmtree(LAB)
monta_base(LAB)
srv = sobe(LAB)

try:
    ana, bruno = entra('ana'), entra('bruno')

    print('\n1. A auxiliar digita e só consegue deixar rascunho')
    cod, d = ana.pede('api/lancamento/gravar', {
        'data': '2026-03-10', 'diario': '1',
        'historico': 'Pagamento de energia eletrica de fevereiro',
        'partidas': [{'conta': '3.01.01', 'dc': 'D', 'valor': '400,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '400,00'}]})
    ok(cod == 200, 'ana gravou o rascunho', f'HTTP {cod} {d}')
    lid = d.get('id')

    cod, d = ana.pede('api/lancamento/escriturar', {'id': lid})
    ok(cod != 200, 'ana não escritura -- não tem a permissão', f'HTTP {cod} {d}')

    cod, d = ana.pede('api/lancamento/autorizar', {'id': lid})
    ok(cod != 200, 'ana não autoriza -- auxiliar não tem "autorizar"',
       f'HTTP {cod} {d}')

    print('\n2. A tela sabe o que oferecer')
    cod, d = bruno.pede(f'api/lancamento?id={lid}')
    ok(cod == 200 and d.get('lancamento'), 'o lançamento é lido', f'HTTP {cod}')
    ok(d['lancamento']['estado'] == 'rascunho', 'estado rascunho')
    ok(d['lancamento']['criado_por'] == 'ana', 'e a tela sabe quem digitou',
       d['lancamento']['criado_por'])
    ok(d.get('exige_autorizacao') is True, 'e que a empresa exige autorização')
    ok(d.get('usuario') == 'bruno', 'e quem está olhando', str(d.get('usuario')))

    print('\n3. O contador autoriza o que não digitou')
    cod, d = bruno.pede('api/lancamento/autorizar', {'id': lid})
    ok(cod == 200, 'bruno autorizou', f'HTTP {cod} {d}')
    cod, d = bruno.pede(f'api/lancamento?id={lid}')
    ok(d['lancamento']['estado'] == 'autorizado', 'estado autorizado')
    ok(d['lancamento']['autorizado_por'] == 'bruno', 'guardou quem autorizou')

    cod, d = bruno.pede('api/lancamento/escriturar', {'id': lid})
    ok(cod == 200, 'e escriturou', f'HTTP {cod} {d}')

    print('\n4. O contador não autoriza o próprio lançamento')
    cod, d = bruno.pede('api/lancamento/gravar', {
        'data': '2026-03-11', 'diario': '1',
        'historico': 'Aluguel do mes de marco conforme contrato',
        'partidas': [{'conta': '3.01.02', 'dc': 'D', 'valor': '2500,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '2500,00'}]})
    meu = d.get('id')
    cod, d = bruno.pede('api/lancamento/autorizar', {'id': meu})
    ok(cod != 200 and 'não pode autorizá-lo' in str(d.get('erro', '')),
       'recusado, pelo HTTP, com a razão explicada', f'HTTP {cod} {d}')

    cod, d = bruno.pede('api/lancamento/escriturar', {'id': meu})
    ok(cod != 200 and 'exige autorização' in str(d.get('erro', '')),
       'e ele também não consegue escriturar por cima da regra',
       f'HTTP {cod} {d}')

    print('\n5. A origem do lançamento é conferida, não aceita de fora')
    # 'origem' vem da tela, então é texto de fora. Guardar o que chegar
    # deixaria qualquer cliente escrever o que quisesse nessa coluna.
    cod, d = bruno.pede('api/lancamento/gravar', {
        'data': '2026-03-15', 'diario': '1', 'origem': 'coisa inventada',
        'historico': 'Teste da origem conferida contra a lista',
        'partidas': [{'conta': '3.01.01', 'dc': 'D', 'valor': '7,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '7,00'}]})
    ok(cod == 200, 'o lançamento foi gravado', f'HTTP {cod} {d}')
    cod, v = bruno.pede(f'api/lancamento?id={d.get("id")}')
    ok(v['lancamento']['origem'] == 'manual',
       'e a origem inventada virou "manual"', str(v['lancamento']['origem']))

    cod, d = bruno.pede('api/lancamento/gravar', {
        'data': '2026-03-16', 'diario': '1', 'origem': 'duplicata',
        'historico': 'Teste da origem legitima vinda de uma duplicacao',
        'partidas': [{'conta': '3.01.01', 'dc': 'D', 'valor': '8,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '8,00'}]})
    cod, v = bruno.pede(f'api/lancamento?id={d.get("id")}')
    ok(v['lancamento']['origem'] == 'duplicata',
       'e uma origem da lista é mantida', str(v['lancamento']['origem']))

    print('\n5b. Duplicar')
    cod, d = bruno.pede('api/lancamento/duplicar',
                        {'id': lid, 'data': '2026-04-10'})
    ok(cod == 200, 'duplicou', f'HTTP {cod} {d}')
    copia = d.get('id')
    cod, d = bruno.pede(f'api/lancamento?id={copia}')
    ok(d['lancamento']['estado'] == 'rascunho', 'a cópia é rascunho')
    ok(d['lancamento']['data'] == '2026-04-10', 'com a data pedida')
    ok(d['lancamento']['criado_por'] == 'bruno',
       'e creditada a quem duplicou -- que não pode autorizá-la depois')

    print('\n6. As três formas de retificar, pelo HTTP')
    cod, d = bruno.pede(f'api/lancamento?id={lid}')
    pid = [p['id'] for p in d['partidas'] if p['conta'] == '3.01.01'][0]

    cod, d = bruno.pede('api/lancamento/transferir', {
        'id': lid, 'trocas': [{'partida_id': pid, 'conta': '3.01.02'}],
        'motivo': 'Despesa é de aluguel'})
    ok(cod == 200, 'transferência escriturada', f'HTTP {cod} {d}')
    trans = d.get('id')

    cod, d = bruno.pede('api/lancamento/complementar', {
        'id': lid, 'motivo': 'Lançado a menor',
        'partidas': [{'conta': '3.01.02', 'dc': 'D', 'valor': '60,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '60,00'}]})
    ok(cod == 200, 'complementação escriturada', f'HTTP {cod} {d}')

    cod, d = bruno.pede('api/lancamento/estornar',
                        {'id': lid, 'motivo': 'Lançado em duplicidade'})
    ok(cod == 200, 'estorno escriturado', f'HTTP {cod} {d}')

    cod, d = bruno.pede(f'api/lancamento?id={lid}')
    ok(len(d.get('retificacoes', [])) == 3,
       'e a tela do lançamento mostra as três retificações',
       str(len(d.get('retificacoes', []))))
    formas = {r['retificacao'] for r in d['retificacoes']}
    ok(formas == {'estorno', 'transferencia', 'complementacao'},
       'cada uma identificada pela sua forma', str(sorted(formas)))

    cod, d = bruno.pede(f'api/lancamento?id={trans}')
    ok(d.get('retifica') and d['retifica']['id'] == lid,
       'e a retificação aponta de volta para a origem', str(d.get('retifica')))

    print('\n7. A auxiliar não retifica nada')
    for acao, corpo in (
            ('estornar', {'id': lid}),
            ('transferir', {'id': lid,
                            'trocas': [{'partida_id': pid, 'conta': '3.01.02'}]}),
            ('complementar', {'id': lid, 'partidas': [
                {'conta': '3.01.02', 'dc': 'D', 'valor': '1,00'},
                {'conta': '1.01.01.02', 'dc': 'C', 'valor': '1,00'}]})):
        cod, d = ana.pede(f'api/lancamento/{acao}', corpo)
        ok(cod != 200, f'ana não {acao}', f'HTTP {cod} {d}')

    print('\n8. Toda ação nova está declarada no mapa de permissões')
    import app
    novas = ['lancamento/autorizar', 'lancamento/devolver',
             'lancamento/duplicar', 'lancamento/transferir',
             'lancamento/complementar']
    for a in novas:
        ok(a in app.ACOES, f'{a} existe')
        ok(a in app.PERMISSAO_ACAO, f'{a} exige permissão declarada')
    sem = sorted(set(app.ACOES) - set(app.PERMISSAO_ACAO))
    ok(not sem, 'nenhuma ação ficou sem permissão declarada', str(sem))

    print('\n9. Duplicar, na tela, não grava nada antes da edição')
    html = open(os.path.join(BASE, 'interface.html'), encoding='utf-8').read()
    ok('duplicaLanc(' in html,
       'o botão Duplicar monta a cópia na própria tela')
    ok("painelLanc('duplicar'" not in html,
       'e não passa mais pelo servidor para criar um rascunho antes da hora')
    corpo = html[html.index('async function duplicaLanc'):]
    corpo = corpo[:corpo.index('\n}')]
    ok('id: null' in corpo,
       'a cópia nasce sem id: só vira lançamento quando a pessoa salvar')
    ok("origem: 'duplicata'" in corpo, 'mas guarda que veio de uma duplicação')
    # Este era o defeito: vindo do Diário, a lista de diários nunca tinha
    # sido carregada, codDiario() devolvia o nome em vez do código e a
    # gravação morria com "Diário desconhecido".
    ok(corpo.index('DIARIOS.length') < corpo.index('codDiario(l.diario)'),
       'e carrega os diários ANTES de converter o nome em código')
    for campo in ('conta', 'dc', 'valor', 'texto', 'historico', 'referencia'):
        ok(campo in corpo, f'a cópia leva {campo}')

    print('\n10. Nenhuma classe da folha de estilo é definida duas vezes')
    # Uma regra ".marca" escrita para os campos das notas explicativas vinha
    # depois da ".marca" da barra lateral e vencia no cascata, achatando o
    # nome do sistema sobre o nome da empresa em todas as telas. Ninguém
    # repara enquanto escreve CSS; só aparece na tela, e tarde.
    import re as _re
    from collections import Counter
    html = open(os.path.join(BASE, 'interface.html'), encoding='utf-8').read()
    estilo = _re.search(r'<style>(.*?)</style>', html, _re.S).group(1)
    fora, i = [], 0
    while i < len(estilo):                       # @media pode redefinir
        if estilo.startswith('@media', i):
            k, d = estilo.index('{', i), 0
            while k < len(estilo):
                if estilo[k] == '{':
                    d += 1
                elif estilo[k] == '}':
                    d -= 1
                    if d == 0:
                        break
                k += 1
            i = k + 1
            continue
        fora.append(estilo[i])
        i += 1
    simples = _re.findall(r'(?:^|\})\s*(\.[A-Za-z][\w-]*)\s*\{', ''.join(fora))
    repetidas = {c: n for c, n in Counter(simples).items() if n > 1}
    ok(not repetidas, 'nenhuma classe simples é redefinida', str(repetidas))

finally:
    srv.terminate()
    try:
        srv.wait(timeout=10)
    except Exception:                                         # noqa: BLE001
        srv.kill()
    if os.path.isdir(LAB):
        shutil.rmtree(LAB)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print('  -', f)
    raise SystemExit(1)
print('Todos os testes passaram.')
