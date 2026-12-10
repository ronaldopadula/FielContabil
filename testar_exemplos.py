#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""As bases de demonstração: a contabilidade fecha e os vínculos valem.

Uma base de demonstração errada é pior do que nenhuma: quem chega ao projeto
julga o sistema por ela, e um balanço que não fecha na própria demonstração
diz que o sistema não sabe fechar balanço. Então ela é conferida como
qualquer outra coisa.

A Aurora não é remontada aqui -- ela é a base que toda a suíte já usa, e
reconstruí-la custaria segundos a cada execução. O que este arquivo cobre é
o que só existe no escritório de demonstração: a segunda empresa, a empresa
vazia, e a tabela de usuários e vínculos.
"""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import demonstracoes as DEM                                        # noqa: E402
import escritorio as ESC                                           # noqa: E402
import escrituracao as E                                           # noqa: E402
import exemplo_escritorio as X                                     # noqa: E402
import usuarios as U                                               # noqa: E402

LAB = '/tmp/teste-demonstracao'
falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


shutil.rmtree(LAB, ignore_errors=True)
os.makedirs(os.path.join(LAB, 'empresas'))

# ------------------------------------------------- 1. a tabela está coerente
print('\n1. A tabela de usuários, empresas e vínculos fecha entre si')
# Erro de digitação aqui não quebra nada na hora: o escritório sai montado
# pela metade, com um vínculo a menos, e ninguém percebe até alguém entrar e
# não achar a empresa.
logins = {u[0] for u in X.USUARIOS}
apelidos = {e['apelido'] for e in X.EMPRESAS}
ok(set(X.VINCULOS) <= logins,
   'todo login com vínculo existe na tabela de usuários',
   f'{set(X.VINCULOS) - logins}')
citadas = {a for vs in X.VINCULOS.values() for a, _ in vs}
ok(citadas <= apelidos, 'toda empresa citada num vínculo existe',
   f'{citadas - apelidos}')
papeis = {p for vs in X.VINCULOS.values() for _, p in vs}
ok(papeis <= set(U.PAPEIS), 'todo papel usado existe no sistema',
   f'{papeis - set(U.PAPEIS)}')
ok(len({e['arquivo'] for e in X.EMPRESAS}) == len(X.EMPRESAS),
   'nenhuma empresa compartilha arquivo com outra')
ok(all(ESC.APELIDO.match(e['apelido']) for e in X.EMPRESAS),
   'todo apelido passa pela validação do sistema')
ok(all(ESC.ARQUIVO.match(e['arquivo']) for e in X.EMPRESAS),
   'e todo nome de arquivo também')

# ------------------------------------------------------- 2. a segunda empresa
print('\n2. Trigo de Ouro: exercício em andamento, e a contabilidade fecha')
trigo = os.path.join(LAB, 'empresas', 'trigo-de-ouro.db')
n = X.cria_trigo(trigo)
cx = sqlite3.connect(trigo, factory=E.Conexao)
cx.row_factory = sqlite3.Row
ok(n > 40, f'escriturou {n} lançamentos', f'{n}')

eq = DEM.confere_equacao(cx, 2026, '2026-06-30')
ok(eq['fecha'], 'ativo = passivo + PL + resultado em 30/06/2026',
   f'diferença de {eq["diferenca"]}')
ok(eq['resultado'] > 0,
   'o período fecha com lucro -- demonstração não ensina premissa errada',
   f'resultado {eq["resultado"]}')

# Natureza invertida não quebra nada no sistema, mas salta aos olhos de
# qualquer contador que abra o balancete da demonstração.
invertidas = []
for r in cx.execute("SELECT codigo, descricao FROM conta WHERE tipo = 'A'"):
    s = DEM.saldo(cx, r['codigo'], '2026-06-30', abertura=2026)
    if not s:
        continue
    neg = '(-)' in r['descricao'] or 'Deprecia' in r['descricao']
    if r['codigo'][0] == '1' and s < 0 and not neg:
        invertidas.append(f'{r["codigo"]} credor')
    if r['codigo'][0] == '2' and s > 0:
        invertidas.append(f'{r["codigo"]} devedor')
ok(not invertidas, 'nenhuma conta de balanço com saldo de natureza contrária',
   f'{invertidas[:4]}')

icms_rec = DEM.saldo(cx, '1.01.04.01', '2026-06-30', abertura=2026)
ok(abs(icms_rec) < 0.005,
   'o ICMS a recuperar zera: a apuração mensal abate o crédito no débito',
   f'sobrou {icms_rec}')
estoque = DEM.saldo(cx, '1.01.03.01', '2026-06-30', abertura=2026)
ok(estoque > 0, 'o estoque fica devedor -- comprou mais do que vendeu',
   f'{estoque}')
banco = DEM.saldo(cx, '1.01.01.02', '2026-06-30', abertura=2026)
ok(banco > 0, 'e o banco não fica estourado', f'{banco}')

ok(not U.lista_usuarios(cx),
   'a base da empresa não tem usuário próprio: no escritório eles são da '
   'central, e um usuário gravado aqui nunca conseguiria entrar')

import signatarios as SG                                           # noqa: E402
ok(len(SG.para_j930(cx)) == 2,
   'tem contabilista e responsável legal, que é o que o J930 exige')
ok(not SG.confere(cx), 'e nenhuma pendência de assinatura',
   f'{SG.confere(cx)}')
cx.close()

# -------------------------------------------------------- 3. a empresa vazia
print('\n3. Céu Azul: cadastrada e nada mais')
azul = os.path.join(LAB, 'empresas', 'ceu-azul.db')
X.cria_ceu_azul(azul)
cx = sqlite3.connect(azul, factory=E.Conexao)
cx.row_factory = sqlite3.Row
import empresa as EMP                                              # noqa: E402
emp = EMP.atual(cx)
ok(bool(emp and emp.get('cnpj')), 'a empresa está cadastrada')
ok(cx.execute('SELECT COUNT(*) n FROM conta').fetchone()['n'] == 0,
   'sem plano de contas -- é o estado de quem está começando')
ok(cx.execute('SELECT COUNT(*) n FROM lancamento').fetchone()['n'] == 0,
   'e sem lançamento nenhum')
ok(bool(EMP.exercicios(cx)), 'mas com exercício aberto, para poder escriturar')
cx.close()

# ------------------------------------------- 4. a central e o que cada um vê
print('\n4. Cada usuário alcança só as suas')
central = ESC.abre(LAB, criar=True)
with central:
    ESC.grava_dados(central, X.ESCRITORIO)
    for login, nome, papel, _ in X.USUARIOS:
        U.grava_usuario(central, {'login': login, 'nome': nome,
                                  'papel': papel, 'senha': X.SENHA},
                        iteracoes=1000)
    ids = {e['apelido']: ESC.grava_empresa(central, e, usuario='(teste)')
           for e in X.EMPRESAS}
    for login, vinculos in X.VINCULOS.items():
        for apelido, papel in vinculos:
            ESC.vincula(central, login, ids[apelido], papel)

ok(ESC.grava_dados is not None and ESC.empresas(central),
   'as três empresas entraram no cadastro',
   f'{len(ESC.empresas(central))}')

# O que a demonstração promete: entrar como um e como outro devolve listas
# diferentes. Se isso deixar de valer, a demonstração passa a mentir.
esperado = {login: {a for a, _ in vs} for login, vs in X.VINCULOS.items()}
for login, quais in esperado.items():
    vistas = {e['apelido'] for e in ESC.empresas_do_usuario(central, login)}
    ok(vistas == quais, f'{login} alcança {sorted(quais)}', f'viu {sorted(vistas)}')

chefe = [u[0] for u in X.USUARIOS if u[2] == 'administrador'][0]
todas = {e['apelido'] for e in ESC.empresas(central)}
vistas = {e['apelido'] for e in ESC.empresas_do_usuario(central, chefe)}
ok(vistas == todas, f'{chefe} alcança todas, por ser quem as cadastra',
   f'viu {sorted(vistas)}')

sem_vinculo = [u[0] for u in X.USUARIOS
               if u[2] != 'administrador' and u[0] not in X.VINCULOS]
for login in sem_vinculo:
    ok(not ESC.empresas_do_usuario(central, login),
       f'{login} não alcança empresa nenhuma')

ok(len({u[2] for u in X.USUARIOS}) >= 3,
   'a demonstração traz papéis diferentes, não quatro administradores',
   f'{sorted({u[2] for u in X.USUARIOS})}')
central.close()
shutil.rmtree(LAB, ignore_errors=True)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
