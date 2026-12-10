#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes do cadastro da empresa, dos exercícios e da base nova."""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste
import empresa as EMP                                             # noqa: E402
import escrituracao as E                                          # noqa: E402

COPIA = '/tmp/teste-empresa.db'
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA, factory=E.Conexao)
cx.row_factory = sqlite3.Row
falhas = []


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


print('1. CNPJ')
for c, esperado in (('11.222.333/0001-81', True), ('11222333000181', True),
                    ('11222333000181', True), ('12345678000100', False),
                    ('11111111111111', False), ('123', False), ('', False)):
    ok(EMP.cnpj_valido(c) == esperado,
       f'CNPJ {c or "(vazio)"} -> {esperado}')

print('\n2. Validação do cadastro')
base = {'cnpj': '11222333000181', 'nome': 'X', 'uf': 'SP',
        'cod_municipio': '3550308'}
ok(not EMP.valida(base), 'cadastro mínimo passa', f'{EMP.valida(base)}')
ok(any('CNPJ' in x for x in EMP.valida({**base, 'cnpj': '12345678000100'})),
   'recusa CNPJ inválido')
ok(any('UF' in x for x in EMP.valida({**base, 'uf': 'ZZ'})),
   'recusa UF inexistente')
e = EMP.valida({**base, 'uf': 'RJ'})
ok(any('não é de RJ' in x for x in e),
   'recusa município de SP declarado no RJ', f'{e}')
ok(any('sete dígitos' in x for x in EMP.valida({**base,
                                                'cod_municipio': '330270'})),
   'recusa município com menos de sete dígitos')
ok(any('CEP' in x for x in EMP.valida({**base, 'cep': '2490'})),
   'recusa CEP curto')
ok(any('natureza' in x.lower() for x in EMP.valida({**base,
                                                    'natureza_juridica': '20'})),
   'recusa natureza jurídica fora de quatro dígitos')
ok(any('CNAE' in x for x in EMP.valida({**base, 'cnae_fiscal': '721'})),
   'recusa CNAE fora de sete dígitos')
ok(any('e-mail' in x.lower() for x in EMP.valida({**base, 'email': 'x@y'})),
   'recusa e-mail malformado')
ok(any('IDENT_MF' in x for x in EMP.valida({**base, 'ident_mf': 'X'})),
   'moeda funcional só aceita S ou N')
ok(any('COD_PLAN_REF' in x
       for x in EMP.valida({**base, 'cod_plan_ref': '77'})),
   'plano referencial fora da tabela do manual é recusado')
ok(not EMP.valida({'cnpj': ''}, parcial=True),
   'a validação parcial não cobra o que ainda falta')

print('\n3. Cadastro da empresa')
e = EMP.atual(cx)
ok(e and e['cnpj'] == base_teste.EMPRESA['cnpj'], 'CNPJ da empresa')
ok(e['uf'] == base_teste.EMPRESA['uf']
   and e['cod_municipio'] == base_teste.EMPRESA['cod_municipio'],
   'UF e município')
ok(e['natureza_juridica'] == base_teste.EMPRESA['natureza_juridica'],
   'natureza jurídica')
ok(e['cnae_fiscal'] == base_teste.EMPRESA['cnae_fiscal'], 'CNAE fiscal')
ok(e['logradouro'] and e['bairro'], 'endereço cadastrado')
ok(EMP.cadastrada(cx), 'o cadastro atende ao que a ECD exige')
ok(not EMP.falta(cx), 'nenhuma pendência', f'{EMP.falta(cx)}')

print('\n4. Exercícios')
ex = EMP.exercicios(cx)
ok(len(ex) == 2, 'dois exercícios, 2025 e 2026', f'tem {len(ex)}')
# O exercício de abertura que começa no meio do ano é regra do leiaute, não
# fato desta empresa: o teste cria um para conferir, em vez de depender de
# uma base que por acaso tenha um.
EMP.grava_exercicio(cx, {'ano': 2024, 'dt_ini': '2024-06-15',  # 1 = abertura
                         'dt_fim': '2024-12-31', 'ind_sit_ini_per': '1'})
cx.commit()          # fecha a transação implícita antes do BEGIN lá embaixo
ok(EMP.periodo(cx, 2024) == ('2024-06-15', '2024-12-31'),
   'o exercício de abertura pode começar no meio do ano',
   f'{EMP.periodo(cx, 2024)}')
ok(EMP.periodo(cx, 2025) == ('2025-01-01', '2025-12-31'),
   'exercício cheio vai de 1º de janeiro a 31 de dezembro')
ok(EMP.periodo(cx, 2099) == ('2099-01-01', '2099-12-31'),
   'exercício não cadastrado cai no ano cheio')
cx.execute('BEGIN')
recusa(lambda: EMP.grava_exercicio(cx, {'ano': 2030, 'dt_ini': '2029-01-01'}),
       'não é do exercício', 'recusa data de outro ano')
recusa(lambda: EMP.grava_exercicio(cx, {'ano': 2030, 'dt_ini': '2030-12-31',
                                        'dt_fim': '2030-01-01'}),
       'antes da final', 'recusa data inicial depois da final')
recusa(lambda: EMP.grava_exercicio(cx, {'ano': 2030, 'dt_ini': '31/12/2030'}),
       'AAAA-MM-DD', 'recusa data fora do formato')
recusa(lambda: EMP.grava_exercicio(cx, {'ano': 0}), 'ano do exercício',
       'recusa ano inválido')
EMP.grava_exercicio(cx, {'ano': 2027, 'dt_ini': '2027-01-01',
                         'dt_fim': '2027-06-30', 'situacao': 'aberto'})
ok(EMP.periodo(cx, 2027) == ('2027-01-01', '2027-06-30'),
   'exercício parcial é aceito — cisão, fusão e encerramento encurtam o ano')
cx.execute('ROLLBACK')

print('\n5. A ECD usa o cadastro')
import gerar_ecd                                                  # noqa: E402

for ano, esperado in (('2025', '01012025'),):
    gerar_ecd.gerar(cx, ano, f'/tmp/teste-0000-{ano}.txt')
    linha = open(f'/tmp/teste-0000-{ano}.txt',
                 encoding='latin-1').readline().strip()
    campos = linha.split('|')
    ok(len(campos) == 25, f'{ano}: registro 0000 com 23 campos',
       f'deu {len(campos) - 2}')
    ok(campos[3] == esperado, f'{ano}: data inicial {esperado}',
       f'deu {campos[3]}')
    ok(campos[7] == base_teste.EMPRESA['uf']
       and campos[9] == base_teste.EMPRESA['cod_municipio'],
       f'{ano}: UF e município vindos do cadastro')

# O confronto do 0000 gerado contra o arquivo que a Receita de fato aceitou
# mora noutro projeto: ele precisa de um arquivo transmitido, e isso
# e fato de uma empresa, nao do sistema. Aqui o que se confere e que o
# registro sai com os 23 campos e com o que o cadastro diz -- acima.

print('\n6. A ECD exige o cadastro')
cx.execute('BEGIN')
cx.execute("UPDATE empresa SET cnpj = '' WHERE id = 1")
recusa(lambda: gerar_ecd.gerar(cx, '2025', '/tmp/teste-sem.txt'),
       'cadastrada', 'sem cadastro, a ECD não é gerada')
cx.execute('ROLLBACK')

print('\n7. Gravação')
cx.execute('BEGIN')
antes = EMP.atual(cx)
d = dict(antes)
d['cnpj'] = '11.222.333/0001-81'
d['telefone'] = '(11) 95555-0100'
d['uf'] = 'sp'          # minúscula de propósito: o teste é da normalização
r = EMP.grava(cx, d)
ok(r['cnpj'] == '11222333000181', 'o CNPJ é guardado só com dígitos')
ok(r['telefone'] == '11955550100', 'o telefone também')
ok(r['uf'] == 'SP', 'a UF é guardada em maiúsculas')
ok(E.config(cx, 'empresa_nome') == r['nome'],
   'a configuração segue espelhada, para o que ainda a lê')
n = cx.execute("SELECT COUNT(*) FROM auditoria WHERE entidade = 'empresa'"
               ).fetchone()[0]
ok(n > 0, 'a alteração ficou na trilha de auditoria')
cx.execute('ROLLBACK')

print('\n8. Base nova para outra empresa')
import nova_empresa                                               # noqa: E402

novo = '/tmp/teste-nova-empresa.db'
if os.path.exists(novo):
    os.remove(novo)
r = nova_empresa.cria(novo, 2030)
ok(os.path.exists(novo), 'o arquivo foi criado')
nx = sqlite3.connect(novo, factory=E.Conexao)
nx.row_factory = sqlite3.Row
ok(r['referenciais'] == 22462, 'plano referencial carregado na base nova')
ok(nx.execute('SELECT COUNT(*) FROM conta').fetchone()[0] == 0,
   'nenhuma conta — o plano é da empresa, não vem pronto')
ok(nx.execute('SELECT COUNT(*) FROM lancamento').fetchone()[0] == 0,
   'nenhum lançamento')
ok(nx.execute('SELECT COUNT(*) FROM usuario').fetchone()[0] == 0,
   'nenhum usuário — o primeiro é criado na tela')
ok(nx.execute('SELECT COUNT(*) FROM diario').fetchone()[0] == 3,
   'três diários para começar')
ok(not EMP.cadastrada(nx), 'a empresa ainda não está cadastrada')
ok(EMP.periodo(nx, 2030) == ('2030-01-01', '2030-12-31'),
   'o exercício pedido foi criado')
ok(any('empresa' in x.lower() for x in EMP.falta(nx)),
   'e o sistema diz que falta cadastrá-la')

# a base nova aceita um cadastro e a escrituração
with nx:
    EMP.grava(nx, {'cnpj': '11222333000181', 'nome': 'PADARIA DO BAIRRO LTDA',
                   'uf': 'SP', 'cod_municipio': '3550308',
                   'municipio': 'São Paulo'})
ok(EMP.cadastrada(nx), 'depois de cadastrada, não falta mais nada')
with nx:
    E.grava_conta(nx, {'codigo': '1', 'descricao': 'ATIVO', 'tipo': 'S'})
    E.grava_conta(nx, {'codigo': '1.01', 'descricao': 'CIRCULANTE',
                       'tipo': 'S'})
    E.grava_conta(nx, {'codigo': '1.01.01', 'descricao': 'Caixa',
                       'tipo': 'A', 'referencial': '1.01.01.01.01',
                       'referencial_desde': '2030-01-01'})
    E.grava_conta(nx, {'codigo': '2', 'descricao': 'PASSIVO', 'tipo': 'S'})
    E.grava_conta(nx, {'codigo': '2.01', 'descricao': 'CIRCULANTE',
                       'tipo': 'S'})
    E.grava_conta(nx, {'codigo': '2.01.01', 'descricao': 'Fornecedores',
                       'tipo': 'A', 'referencial': '2.01.01.01.01',
                       'referencial_desde': '2030-01-01'})
    lid, num = E.grava_lancamento(nx, {
        'data': '2030-03-15', 'diario': 'DIVER',
        'historico': 'Primeiro lançamento da empresa nova',
        'partidas': [{'conta': '1.01.01', 'valor': '1.500,00', 'dc': 'D'},
                     {'conta': '2.01.01', 'valor': '1.500,00', 'dc': 'C'}]})
    E.escritura(nx, lid)
ok(num.startswith('DIVER/2030/03/'), 'a numeração segue o padrão',
   f'deu {num}')
saldo = nx.execute("SELECT SUM(debito-credito) FROM partida "
                   " WHERE conta = '1.01.01'").fetchone()[0]
ok(saldo == 1500.0, 'o lançamento compôs saldo', f'deu {saldo}')

import referencial as R                                           # noqa: E402
conf = R.conferir(nx, '2030-12-31')
ok(conf['problemas'] == 0,
   'o plano novo passa nas seis regras do referencial',
   f'{[(k, v) for k, v in conf["achados"].items() if v]}')
nx.close()
os.remove(novo)

print('\n9. A base nova não se mistura com a de origem')
ok(EMP.atual(cx)['cnpj'] == '11222333000181',
   'a base de origem continua intacta depois de tudo isso')
for ano in ('2022', '2023', '2024', '2025'):
    orig = sqlite3.connect(base_teste.garante())
    q = ("SELECT COUNT(*) FROM lancamento WHERE substr(data,1,4) = ? "
         "   AND estado = 'escriturado'")
    ok(cx.execute(q, (ano,)).fetchone()[0]
       == orig.execute(q, (ano,)).fetchone()[0], f'{ano} sem alteração')
    orig.close()

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
