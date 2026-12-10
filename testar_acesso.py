#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes de usuarios, permissoes, signatarios e trilha de auditoria."""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste
import auditoria as A                                              # noqa: E402
import escrituracao as E                                           # noqa: E402
import signatarios as S                                            # noqa: E402
import usuarios as U                                               # noqa: E402

COPIA = '/tmp/teste-acesso.db'
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA, factory=E.Conexao)
cx.row_factory = sqlite3.Row if not hasattr(cx, 'row_factory') else cx.row_factory

# Este teste é do ciclo de vida do usuário, do zero: cria o primeiro
# administrador, confere que o sistema não aceita ficar sem nenhum. A base de
# demonstração já vem com um usuário, então ele sai antes de começar.
with cx:
    cx.execute('DELETE FROM usuario')
    cx.execute('DELETE FROM sessao')
cx.row_factory = sqlite3.Row
falhas = []
RAPIDO = 1000          # iteracoes de PBKDF2 nos testes; em producao sao 480 mil


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def recusa(fn, trecho, msg):
    try:
        fn()
        ok(False, msg, 'foi aceito')
    except E.ErroEscrituracao as e:
        ok(trecho.lower() in str(e).lower(), msg, f'mensagem: {e}')


def cria(login, papel, senha='uma-senha-comprida', **extra):
    return U.grava_usuario(cx, dict({'login': login, 'nome': login.title(),
                                     'papel': papel, 'senha': senha}, **extra),
                           iteracoes=RAPIDO)


print('1. Senha')
h = U.cifra('uma-senha-comprida', RAPIDO)
ok(h.startswith('pbkdf2$'), 'guardada como pbkdf2, nunca em claro')
ok('uma-senha-comprida' not in h, 'a senha não aparece no que é gravado')
ok(U.confere('uma-senha-comprida', h), 'confere a senha certa')
ok(not U.confere('uma-senha-compridX', h), 'recusa a senha errada')
ok(U.cifra('x', RAPIDO) != U.cifra('x', RAPIDO),
   'salt diferente a cada vez — senhas iguais não geram o mesmo registro')
ok(not U.confere('x', ''), 'registro vazio não autentica ninguém')
ok(not U.confere('x', 'qualquer-lixo'), 'registro corrompido não autentica')
ok(len(U.valida_senha('curta')) > 0, 'recusa senha curta')
ok(len(U.valida_senha('carla123456', 'carla')) > 0,
   'recusa senha que contém o nome de usuário')
ok(not U.valida_senha('abacaxi-com-hortela'), 'aceita frase longa')

print('\n2. CPF')
for c, esperado in (('111.444.777-35', True), ('11144477735', True),
                    ('12345678901', False), ('11111111111', False),
                    ('123', False), ('', False)):
    ok(U.cpf_valido(c) == esperado, f'CPF {c or "(vazio)"} -> {esperado}')

print('\n3. Cadastro de usuário')
cx.execute('BEGIN')
cria('carla', 'administrador', cpf='111.444.777-35')
ok(U.usuario(cx, 'carla')['papel'] == 'administrador', 'administrador criado')
ok(U.instalado(cx), 'o sistema passa a constar instalado')
recusa(lambda: cria('carla', 'contador'), 'já existe',
       'recusa login repetido')
recusa(lambda: cria('A B', 'contador'), 'nome de usuário',
       'recusa login com espaço e maiúscula')
recusa(lambda: cria('contador2', 'chefe'), 'papel',
       'recusa papel inexistente')
recusa(lambda: cria('contador3', 'contador', cpf='12345678901'), 'CPF',
       'recusa CPF inválido')
recusa(lambda: cria('contador4', 'contador', senha='123'), 'senha',
       'recusa senha curta')
cria('maria', 'contador')
cria('jose', 'auxiliar')
cria('fiscal', 'consulta')
ok(len(U.lista_usuarios(cx)) == 4, 'quatro usuários cadastrados')

print('\n4. O sistema não fica sem administrador')
recusa(lambda: U.grava_usuario(cx, {'login': 'carla', 'nome': 'R',
                                    'papel': 'contador'}, 'carla',
                               iteracoes=RAPIDO),
       'único administrador', 'recusa rebaixar o único administrador')
recusa(lambda: U.exclui_usuario(cx, 'carla'), 'único administrador',
       'recusa inativar o único administrador')
cria('segundo', 'administrador')
U.exclui_usuario(cx, 'carla')
ok(not U.usuario(cx, 'carla')['ativo'],
   'com outro administrador, a inativação passa')
U.grava_usuario(cx, {'login': 'carla', 'nome': 'Carla Nogueira',
                     'papel': 'administrador', 'ativo': 1}, 'carla',
                iteracoes=RAPIDO)

print('\n5. Autenticação')
tok = U.autentica(cx, 'maria', 'uma-senha-comprida')
s = U.sessao(cx, tok)
ok(s and s['login'] == 'maria', 'entra com a senha certa')
recusa(lambda: U.autentica(cx, 'maria', 'errada'), 'incorretos',
       'recusa a senha errada')
recusa(lambda: U.autentica(cx, 'ninguem', 'x'), 'incorretos',
       'recusa login inexistente')
try:
    U.autentica(cx, 'ninguem', 'x')
except E.ErroEscrituracao as e1:
    try:
        U.autentica(cx, 'maria', 'errada')
    except E.ErroEscrituracao as e2:
        ok(str(e1) == str(e2),
           'a mensagem não revela se o login existe')
ok(U.sessao(cx, 'token-inventado') is None, 'token inventado não vale')
ok(U.sessao(cx, '') is None, 'token vazio não vale')
cx.execute("UPDATE sessao SET expira = '2020-01-01 00:00:00' WHERE token = ?",
           (tok,))
ok(U.sessao(cx, tok) is None, 'sessão expirada não vale')
tok = U.autentica(cx, 'maria', 'uma-senha-comprida')
U.grava_usuario(cx, {'login': 'maria', 'nome': 'Maria', 'papel': 'contador',
                     'senha': 'outra-senha-comprida'}, 'maria',
                iteracoes=RAPIDO)
ok(U.sessao(cx, tok) is None, 'trocar a senha encerra as sessões abertas')
tok = U.autentica(cx, 'maria', 'outra-senha-comprida')
U.exclui_usuario(cx, 'maria')
ok(U.sessao(cx, tok) is None, 'inativar o usuário encerra a sessão')
U.grava_usuario(cx, {'login': 'maria', 'nome': 'Maria', 'papel': 'contador',
                     'ativo': 1}, 'maria', iteracoes=RAPIDO)

print('\n6. Permissões por papel')
casos = [
    ('administrador', 'usuario', True), ('administrador', 'encerrar', True),
    ('contador', 'escriturar', True), ('contador', 'encerrar', True),
    ('contador', 'gerar', True), ('contador', 'usuario', False),
    ('contador', 'configurar', False),
    ('auxiliar', 'lancar', True), ('auxiliar', 'consultar', True),
    ('auxiliar', 'escriturar', False), ('auxiliar', 'estornar', False),
    ('auxiliar', 'plano', False), ('auxiliar', 'encerrar', False),
    ('auxiliar', 'gerar', False),
    ('consulta', 'consultar', True), ('consulta', 'lancar', False),
    ('consulta', 'escriturar', False),
]
for papel, op, esperado in casos:
    ok(U.pode({'papel': papel}, op) == esperado,
       f'{papel} {"pode" if esperado else "não pode"} {op}')
ok(not U.pode(None, 'consultar'), 'sem usuário não pode nem consultar')
ok(not U.pode({'papel': 'inventado'}, 'consultar'),
   'papel inexistente não pode nada')
ok(not U.pode({'papel': 'auxiliar'}, 'operacao-que-nao-existe'),
   'operação inexistente nunca é permitida')
recusa(lambda: U.exige({'papel': 'auxiliar'}, 'encerrar'), 'não permite',
       'exige() recusa e explica')
ok(set(U.permissoes({'papel': 'consulta'})) == {'consultar'},
   'a lista de permissões do papel consulta tem só consultar')
cx.execute('ROLLBACK')

print('\n7. Toda operação do sistema está coberta por algum papel')
cobertas = set()
for p in U.PAPEIS.values():
    cobertas |= p['permite']
ok(cobertas == set(U.OPERACOES),
   'nenhuma operação ficou fora de todos os papéis',
   f'sobrando: {cobertas ^ set(U.OPERACOES)}')
ok(U.PAPEIS['administrador']['permite'] == set(U.OPERACOES),
   'o administrador alcança todas as operações')

print('\n8. O servidor declara permissão para cada ação')
import app                                                         # noqa: E402
ok(set(app.ACOES) == set(app.PERMISSAO_ACAO),
   'toda ação de escrita tem permissão declarada',
   f'diferença: {set(app.ACOES) ^ set(app.PERMISSAO_ACAO)}')
ok(set(app.PERMISSAO_ACAO.values()) <= set(U.OPERACOES),
   'as permissões declaradas existem de verdade')
ok(set(app.PERMISSAO_ROTA) <= set(app.ROTAS),
   'as rotas com permissão declarada existem')

print('\n9. Signatários')
cx.execute('BEGIN')
ok(len(S.qualificacoes(cx)) >= 19, 'tabela de qualificação carregada')
conferidos = [q['codigo'] for q in S.qualificacoes(cx) if q['conferido']]
ok(set(conferidos) == {'001', '900'},
   'só 900 e 001 constam conferidos em fonte própria',
   f'deu {conferidos}')
recusa(lambda: S.grava(cx, {'nome': 'X', 'cod_assin': '900',
                            'documento': '11144477735'}),
       'CRC', 'contador sem CRC é recusado')
recusa(lambda: S.grava(cx, {'nome': 'X', 'cod_assin': '900', 'crc': '1',
                            'crc_uf': 'ZZ', 'documento': '11144477735'}),
       'UF', 'UF inválida é recusada')
recusa(lambda: S.grava(cx, {'nome': 'X', 'cod_assin': '900', 'crc': '1',
                            'crc_uf': 'RJ', 'documento': '12345678901'}),
       'CPF', 'CPF inválido é recusado')
recusa(lambda: S.grava(cx, {'nome': 'X', 'cod_assin': '777',
                            'documento': '11144477735'}),
       'qualificação', 'código de qualificação fora da tabela é recusado')
recusa(lambda: S.grava(cx, {'nome': '', 'cod_assin': '001',
                            'documento': '11222333000181'}),
       'nome', 'signatário sem nome é recusado')

# A base de demonstração já vem com os signatários da empresa fictícia. Este
# bloco precisa partir do zero para contar o que ele mesmo cadastra -- e está
# dentro de uma transação revertida ao final, então a base não muda.
for s_ in S.lista(cx):
    S.exclui(cx, s_['id'])
ok(not S.lista(cx), 'cadastro de signatários vazio para este bloco')

S.grava(cx, {'nome': 'HELENA MARQUES TEIXEIRA', 'cod_assin': '900',
             'qualificacao': 'Contabilista', 'documento': '111.444.777-35',
             'crc': '123456', 'crc_uf': 'RJ', 'crc_data': '2015-03-10'})
p = S.confere(cx)
ok(any('responsável legal' in x for x in p),
   'aponta a falta do responsável legal')
S.grava(cx, {'nome': 'MARCENARIA AURORA LTDA', 'cod_assin': '001',
             'qualificacao': 'Pessoa Jurídica (e-CNPJ ou e-PJ)',
             'documento': '11222333000181', 'resp_legal': True})
ok(not S.confere(cx), 'com contador e responsável legal, não há pendência',
   f'{S.confere(cx)}')

j = S.para_j930(cx)
ok(len(j) == 2, 'dois signatários no J930')
ok(all(len(x) == 11 for x in j), 'cada um com os onze campos do leiaute')
ok(j[0][3] == '900' and j[0][7] == 'RJ', 'código e UF no lugar certo')
ok(j[0][9] == '10032015', 'a data do CRC vira DDMMAAAA', f'deu {j[0][9]}')
ok(j[1][10] == 'S', 'o responsável legal sai marcado com S')
ok(j[0][10] == 'N', 'o contador sai marcado com N')
ok(j[0][1] == '11144477735', 'o CPF sai só com dígitos')

import gerar_ecd                                                   # noqa: E402
a = gerar_ecd.assinantes_de(cx, {})
ok(a == j, 'o gerador da ECD usa o cadastro, não a configuração')
cx.execute('ROLLBACK')
ok(gerar_ecd.assinantes_de(cx, {'empresa_nome': 'X'})
   != [], 'sem cadastro, o gerador ainda produz o antigo padrão')

print('\n10. Trilha de auditoria')
ok(A.imutavel(cx), 'os dois gatilhos estão instalados')
cx.execute('BEGIN')
cria('trilha', 'auxiliar')
n = cx.execute('SELECT COUNT(*) FROM auditoria').fetchone()[0]
ok(n > 0, 'a criação de usuário foi registrada')
v = A.verifica(cx)
ok(v['intacta'], 'a corrente fecha')

for sql, oque in (("UPDATE auditoria SET usuario = 'outro'", 'alterar'),
                  ('DELETE FROM auditoria', 'excluir')):
    try:
        cx.execute(sql)
        ok(False, f'a trilha recusa {oque}', 'foi aceito')
    except sqlite3.IntegrityError as e:
        ok('auditoria' in str(e).lower(), f'a trilha recusa {oque}', str(e))

# adulteracao por fora: removendo os gatilhos, a corrente tem de acusar
cx.execute('DROP TRIGGER auditoria_sem_alteracao')
alvo = cx.execute('SELECT id FROM auditoria ORDER BY id LIMIT 1').fetchone()[0]
cx.execute("UPDATE auditoria SET usuario = 'impostor' WHERE id = ?", (alvo,))
v = A.verifica(cx)
ok(not v['intacta'], 'alterar a linha por fora quebra a corrente')
ok(v['quebra'] == alvo, 'a verificação aponta a linha exata',
   f'apontou {v["quebra"]}')
ok('alterada' in (v.get('motivo') or ''), 'e diz que a linha foi alterada')
cx.execute('ROLLBACK')
A.prepara(cx)
ok(A.imutavel(cx), 'os gatilhos voltam ao lugar')

print('\n11. Quem a trilha registra como autor')
cx.execute('BEGIN')
cx.autenticado = {'login': 'maria', 'nome': 'Maria'}
E.registrar(cx, 'teste', 'coisa', 'ref')
r = cx.execute('SELECT usuario FROM auditoria ORDER BY id DESC '
               ' LIMIT 1').fetchone()[0]
ok(r == 'maria', 'registra o login da sessão, não o nome da configuração',
   f'registrou {r}')
cx.autenticado = None
E.registrar(cx, 'teste', 'coisa', 'ref')
r = cx.execute('SELECT usuario FROM auditoria ORDER BY id DESC '
               ' LIMIT 1').fetchone()[0]
ok(r == E.config(cx, 'usuario', ''),
   'sem sessão, cai no nome da configuração — o melhor disponível')
cx.execute('ROLLBACK')

print('\n12. Os exercícios fechados seguem intactos')
orig = sqlite3.connect(base_teste.garante())
for ano in ('2022', '2023', '2024', '2025'):
    q = ("SELECT COUNT(*) FROM lancamento WHERE substr(data,1,4) = ? "
         "   AND estado = 'escriturado'")
    ok(cx.execute(q, (ano,)).fetchone()[0]
       == orig.execute(q, (ano,)).fetchone()[0],
       f'{ano} sem alteração')
orig.close()

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
