#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes do escritório, e sobretudo do isolamento entre clientes.

A seção 4 é a razão de este arquivo existir. Ela tenta alcançar a
contabilidade de uma empresa por todos os caminhos que me ocorreram, com
usuário sem vínculo, com vínculo retirado, com identificador adulterado e com
caminho de arquivo forjado. Nenhum pode funcionar.
"""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import acesso as AC                                               # noqa: E402
import escritorio as ESC                                          # noqa: E402
import escrituracao as E                                          # noqa: E402
import nova_empresa                                               # noqa: E402
import usuarios as U                                              # noqa: E402

LAB = '/tmp/teste-escritorio'
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def recusa(fn, trecho, msg, tipo=E.ErroEscrituracao):
    try:
        fn()
        ok(False, msg, 'foi aceito')
    except tipo as e:
        ok(trecho.lower() in str(e).lower(), msg, f'mensagem: {e}')


# ------------------------------------------------------------- laboratório
if os.path.exists(LAB):
    shutil.rmtree(LAB)
os.makedirs(os.path.join(LAB, 'empresas'))

print('1. Criar o escritório')
central = ESC.abre(LAB, criar=True)
ok(ESC.existe(LAB), 'a base central foi criada')
ok(central.execute('PRAGMA journal_mode').fetchone()[0].lower() == 'wal',
   'a central já nasce em WAL')
with central:
    ESC.grava_dados(central, {'nome': 'Escritório Contábil Exemplo',
                              'cnpj': '11222333000181',
                              'responsavel': 'Ana Lúcia Ferreira',
                              'crc': 'RJ-098765'})
ok(ESC.dados(central)['nome'] == 'Escritório Contábil Exemplo',
   'cadastro do escritório gravado')
recusa(lambda: ESC.grava_dados(central, {'nome': 'X',
                                         'cnpj': '12345678000100'}),
       'CNPJ', 'recusa CNPJ inválido do escritório')

print('\n2. Duas empresas, três usuários')
with central:
    U.grava_usuario(central, {'login': 'chefe', 'nome': 'Sócio do Escritório',
                              'papel': 'administrador',
                              'senha': 'uma-senha-comprida'}, iteracoes=1000)
    U.grava_usuario(central, {'login': 'ana', 'nome': 'Ana Contadora',
                              'papel': 'contador',
                              'senha': 'uma-senha-comprida'}, iteracoes=1000)
    U.grava_usuario(central, {'login': 'bruno', 'nome': 'Bruno Contador',
                              'papel': 'contador',
                              'senha': 'uma-senha-comprida'}, iteracoes=1000)
    a_id = ESC.grava_empresa(central, {'apelido': 'Padaria Aurora',
                                       'nome': 'PADARIA AURORA LTDA',
                                       'cnpj': '11222333000181',
                                       'arquivo': 'aurora.db'}, usuario='chefe')
    b_id = ESC.grava_empresa(central, {'apelido': 'Metalurgica Beta',
                                       'nome': 'METALURGICA BETA LTDA',
                                       'cnpj': '22333444000181',
                                       'arquivo': 'beta.db'}, usuario='chefe')
    ESC.vincula(central, 'ana', a_id, 'contador')
    ESC.vincula(central, 'bruno', b_id, 'contador')

for apelido, arq in (('Padaria Aurora', 'aurora.db'),
                     ('Metalurgica Beta', 'beta.db')):
    nova_empresa.cria(os.path.join(LAB, 'empresas', arq), 2026)
ok(len(ESC.empresas(central)) == 2, 'duas empresas cadastradas')
ok(len(ESC.empresas_do_usuario(central, 'ana')) == 1,
   'Ana alcança uma empresa')
ok(len(ESC.empresas_do_usuario(central, 'bruno')) == 1,
   'Bruno alcança uma empresa')
ok(len(ESC.empresas_do_usuario(central, 'chefe')) == 2,
   'o administrador do escritório alcança as duas')
ok(ESC.empresas_do_usuario(central, 'ana')[0]['apelido'] == 'Padaria Aurora',
   'e a de Ana é a Aurora')

print('\n3. Escriturar em cada empresa, com dados distintos')
for login, eid, conta_valor in (('ana', a_id, '11.111,11'),
                                ('bruno', b_id, '22.222,22')):
    cx, emp, papel = AC.abre_empresa(central, login, eid, '', LAB)
    with cx:
        for cod, desc, tipo in (('1', 'ATIVO', 'S'), ('1.01', 'CIRC', 'S'),
                                ('1.01.01', 'Caixa', 'A'),
                                ('2', 'PASSIVO', 'S'), ('2.01', 'CIRC', 'S'),
                                ('2.01.01', 'Fornecedores', 'A')):
            E.grava_conta(cx, {'codigo': cod, 'descricao': desc,
                               'tipo': tipo})
        lid, _ = E.grava_lancamento(cx, {
            'data': '2026-05-10', 'diario': 'DIVER',
            'historico': f'Lancamento exclusivo da empresa {emp["apelido"]}',
            'partidas': [{'conta': '1.01.01', 'valor': conta_valor, 'dc': 'D'},
                         {'conta': '2.01.01', 'valor': conta_valor,
                          'dc': 'C'}]})
        E.escritura(cx, lid)
    cx.close()
ok(True, 'cada empresa recebeu a sua escrituração')

# ===========================================================================
print('\n4. O isolamento — tentar alcançar o que não se deve')

print('\n   a) usuário sem vínculo')
recusa(lambda: AC.abre_empresa(central, 'ana', b_id, '', LAB),
       'não tem acesso', 'Ana não abre a empresa de Bruno', AC.SemAcesso)
recusa(lambda: AC.abre_empresa(central, 'bruno', a_id, '', LAB),
       'não tem acesso', 'Bruno não abre a empresa de Ana', AC.SemAcesso)
ok(ESC.papel_na_empresa(central, 'ana', b_id) is None,
   'e o papel dela naquela empresa é nenhum')

print('\n   b) identificador inventado')
for alvo in (999, 0, -1):
    recusa(lambda a=alvo: AC.abre_empresa(central, 'ana', a, '', LAB),
           'não', f'empresa {alvo} não existe e não abre', AC.SemAcesso)

print('\n   b2) o apelido aceita acento, o nome de arquivo não')
# São dois campos com regras diferentes de propósito: apelido é rótulo de
# tela, e no Brasil rótulo tem acento; arquivo vira caminho no disco, e aí a
# restrição protege de verdade. Confundir os dois recusaria "Açaí Comércio"
# sem ganhar segurança nenhuma.
for bom in ('Céu Azul', 'Açaí Comércio', 'São João - Matriz', 'Bênção Ltda'):
    ok(bool(ESC.APELIDO.match(bom)), f'apelido {bom!r} é aceito')
for mau_ap in ('../etc', '<script>', 'empresa/outra', '_oculta', 'A', 'x' * 41):
    ok(not ESC.APELIDO.match(mau_ap), f'apelido {mau_ap[:14]!r} é recusado')
for mau_arq in ('Céu Azul.db', '../fuga.db', 'sem-extensao', 'a/b.db'):
    ok(not ESC.ARQUIVO.match(mau_arq),
       f'arquivo {mau_arq!r} é recusado -- vira caminho no disco')
ok(bool(ESC.ARQUIVO.match('ceu-azul.db')),
   'arquivo ceu-azul.db é aceito')

print('\n   c) caminho forjado no cadastro')
with central:
    mau = ESC.grava_empresa(central, {'apelido': 'Forjada',
                                      'arquivo': 'x.db'}, usuario='chefe')
    # simula adulteração direta da linha, passando por cima da validação
    central.execute("UPDATE empresa_atendida SET arquivo = ? WHERE id = ?",
                    ('../../contabilidade.db', mau))
    ESC.vincula(central, 'ana', mau, 'contador')
recusa(lambda: AC.abre_empresa(central, 'ana', mau, '', LAB),
       'fora da pasta',
       'arquivo apontando para fora da pasta das empresas é recusado',
       AC.SemAcesso)
with central:
    central.execute("UPDATE empresa_atendida SET arquivo = ? WHERE id = ?",
                    ('/etc/passwd', mau))
recusa(lambda: AC.abre_empresa(central, 'ana', mau, '', LAB),
       'fora da pasta', 'caminho absoluto também é recusado', AC.SemAcesso)
with central:
    central.execute('DELETE FROM usuario_empresa WHERE empresa_id = ?',
                    (mau,))
    central.execute('DELETE FROM empresa_atendida WHERE id = ?', (mau,))

print('\n   d) validação impede cadastrar caminho ruim')
for arq in ('../fora.db', '/etc/passwd', 'sem-extensao', 'a b.db'):
    e = ESC.valida_empresa(central, {'apelido': 'Teste', 'arquivo': arq})
    ok(any('arquivo' in x.lower() for x in e),
       f'o cadastro recusa o arquivo {arq!r}', f'{e}')

print('\n   e) vínculo retirado fecha a porta')
with central:
    ESC.vincula(central, 'ana', b_id, 'consulta')
cx, _, papel = AC.abre_empresa(central, 'ana', b_id, '', LAB)
cx.close()
ok(papel == 'consulta', 'com vínculo de consulta, Ana abre a Beta')
ok(not AC.pode(papel, 'lancar'),
   'mas não pode lançar nela — o papel é daquela empresa')
ok(AC.pode('contador', 'lancar'),
   'enquanto na Aurora, como contadora, pode')
with central:
    ESC.desvincula(central, 'ana', b_id)
recusa(lambda: AC.abre_empresa(central, 'ana', b_id, '', LAB),
       'não tem acesso', 'retirado o vínculo, não abre mais', AC.SemAcesso)

print('\n   f) usuário inativo')
with central:
    U.grava_usuario(central, {'login': 'ana', 'nome': 'Ana Contadora',
                              'papel': 'contador', 'ativo': 0}, 'ana',
                    iteracoes=1000)
recusa(lambda: AC.abre_empresa(central, 'ana', a_id, '', LAB),
       'não tem acesso', 'usuário inativo não abre nem a sua empresa',
       AC.SemAcesso)
with central:
    U.grava_usuario(central, {'login': 'ana', 'nome': 'Ana Contadora',
                              'papel': 'contador', 'ativo': 1}, 'ana',
                    iteracoes=1000)

print('\n   g) empresa inativa')
with central:
    ESC.grava_empresa(central, {'apelido': 'Padaria Aurora',
                                'nome': 'PADARIA AURORA LTDA',
                                'cnpj': '11222333000181',
                                'arquivo': 'aurora.db', 'ativa': 0}, a_id)
recusa(lambda: AC.abre_empresa(central, 'ana', a_id, '', LAB),
       'não tem acesso', 'empresa inativa não abre', AC.SemAcesso)
with central:
    ESC.grava_empresa(central, {'apelido': 'Padaria Aurora',
                                'nome': 'PADARIA AURORA LTDA',
                                'cnpj': '11222333000181',
                                'arquivo': 'aurora.db', 'ativa': 1}, a_id)

print('\n   h) os dados de uma não aparecem na outra')
cx_a, _, _ = AC.abre_empresa(central, 'ana', a_id, '', LAB)
cx_b, _, _ = AC.abre_empresa(central, 'bruno', b_id, '', LAB)
hist_a = [r[0] for r in cx_a.execute('SELECT historico FROM lancamento')]
hist_b = [r[0] for r in cx_b.execute('SELECT historico FROM lancamento')]
ok(any('Aurora' in (h or '') for h in hist_a),
   'a Aurora tem o lançamento dela')
ok(not any('Beta' in (h or '') for h in hist_a),
   'e não tem nada da Beta')
ok(any('Beta' in (h or '') for h in hist_b),
   'a Beta tem o lançamento dela')
ok(not any('Aurora' in (h or '') for h in hist_b),
   'e não tem nada da Aurora')
saldo_a = cx_a.execute('SELECT SUM(debito) FROM partida').fetchone()[0]
saldo_b = cx_b.execute('SELECT SUM(debito) FROM partida').fetchone()[0]
ok(abs(saldo_a - 11111.11) < 0.005 and abs(saldo_b - 22222.22) < 0.005,
   'os saldos são os de cada uma', f'{saldo_a} e {saldo_b}')
recusa(lambda: cx_a.execute(
    "SELECT COUNT(*) FROM beta.lancamento").fetchone(),
    'no such table', 'uma conexão não enxerga a tabela da outra',
    sqlite3.OperationalError)
cx_a.close()
cx_b.close()

print('\n   i) a tentativa recusada fica registrada')
n_antes = len(ESC.acessos(central, 1000))
try:
    AC.abre_empresa(central, 'bruno', a_id, '203.0.113.9', LAB)
except AC.SemAcesso:
    pass
ok(len(ESC.acessos(central, 1000)) == n_antes + 1,
   'a tentativa gerou registro')
reg = ESC.acessos(central, 5)
ok(reg and reg[0]['permitido'] == 0 and reg[0]['login'] == 'bruno',
   'marcada como recusada, com quem tentou', f'{reg[:1]}')
ok(reg and reg[0]['origem'] == '203.0.113.9', 'e de onde')

print('\n5. O servidor declara permissão para toda rota do escritório')
import app                                                        # noqa: E402
ok(set(app.ROTAS_ESCRITORIO) | set(app.ACOES_ESCRITORIO)
   <= set(app.PERMISSAO_ESCRITORIO),
   'nenhuma rota de escritório sem permissão declarada')
ok(set(app.ROTAS_ESCRITORIO).isdisjoint(app.ROTAS),
   'as rotas do escritório não colidem com as da contabilidade')
ok(set(app.ACOES_ESCRITORIO).isdisjoint(app.ACOES),
   'nem as ações')
print('\n   A porta é uma só, conferida no código-fonte')
# Não é teste de comportamento, é de arquitetura: se amanhã alguém abrir uma
# base de empresa por outro caminho, a conferência de vínculo não acontece, e
# nenhum teste de comportamento pegaria isso -- só este.
fontes = {n: open(os.path.join(BASE, n + '.py'), encoding='utf-8').read()
          for n in ('app', 'acesso', 'escritorio')}

ok(fontes['app'].count('sqlite3.connect') == 1
   and 'sqlite3.connect(DB,' in fontes['app'],
   'o servidor só conecta direto na base fixa do modo empresa',
   f'{fontes["app"].count("sqlite3.connect")} connect(s)')
ok('AC.abre_empresa' in fontes['app'],
   'e no modo escritório passa por acesso.abre_empresa')
monta = [n for n, f in fontes.items()
         if 'pasta_empresas' in f.replace('os.path.basename(ESC.pasta_empresas',
                                          'basename(')
         and n not in ('escritorio',)]
ok(monta == ['acesso'],
   'só acesso.py monta caminho de arquivo de empresa', f'{monta}')
ok(fontes['acesso'].count('sqlite3.connect') == 1,
   'e abre num único ponto, depois de conferir o vínculo')
# a ordem importa: conferir depois de abrir não serve de nada
i_papel = fontes['acesso'].index('papel_na_empresa')
ok(i_papel < fontes['acesso'].index('sqlite3.connect'),
   'a conferência vem ANTES de abrir o arquivo')

print('\n6. O modo empresa continua funcionando')
ok(not ESC.existe(BASE),
   'a instalação da Companhia não tem escritório, e segue em modo empresa')
ok(app.escritorio_ligado() is False, 'o servidor está em modo empresa')

central.close()
shutil.rmtree(LAB)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
