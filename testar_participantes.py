#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes dos participantes e dos indicadores do 0000 por exercício."""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import base_teste
import empresa as EMP                                             # noqa: E402
import escrituracao as E                                          # noqa: E402
import gerar_ecd                                                  # noqa: E402
import participantes as P                                         # noqa: E402

COPIA = '/tmp/teste-participantes.db'
shutil.copy(base_teste.garante(), COPIA)
cx = sqlite3.connect(COPIA, factory=E.Conexao)
cx.row_factory = sqlite3.Row
falhas = []

# Um fornecedor inventado, como tudo o mais nesta suíte.
FORNECEDOR = {'cod_part': 'FORNECEDOR',
              'nome': 'MADEIRAS BOA VISTA LTDA.',
              'cnpj': '22333444000181', 'uf': 'SP', 'cod_mun': '3550308'}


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


print('1. Tabela de relacionamentos, do manual')
ok(len(P.RELACIONAMENTOS) == 11, 'os onze códigos da tabela do Sped')
ok(P.COD_REL['04'] == 'Controladora', 'código 04 é Controladora')
ok(P.COD_REL['06'] == 'Subsidiária integral', 'código 06 é Subsidiária integral')
ok(P.SO_EXTERIOR == {'01', '02', '11'},
   'matriz, filial no exterior e país com tributação favorecida pressupõem '
   'o exterior', f'{P.SO_EXTERIOR}')

print('\n2. Cadastro do participante')
cx.execute('BEGIN')
P.grava(cx, FORNECEDOR)
ok(len(P.lista(cx)) == 1, 'participante gravado')
recusa(lambda: P.grava(cx, FORNECEDOR), 'já existe', 'recusa código repetido')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'X', 'cnpj': '123'}),
       'CNPJ', 'recusa CNPJ inválido')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'X', 'cnpj': '',
                            'cpf': '12345678901'}),
       'CPF', 'recusa CPF inválido')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'X',
                            'cpf': '11144477735'}),
       'não os dois', 'recusa CNPJ e CPF ao mesmo tempo')
recusa(lambda: P.grava(cx, {'cod_part': 'X', 'nome': 'Y'}),
       'CNPJ ou CPF', 'participante no Brasil precisa de documento')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'X', 'uf': 'RJ'}),
       'não é de RJ', 'município de SP declarado no RJ é recusado')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'X', 'ie': 'abc-123'}),
       'letras e números', 'inscrição estadual com símbolo é recusada')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'com espaço'}),
       'código do participante', 'código com espaço é recusado')

# exterior: UF e município não se preenchem
P.grava(cx, {'cod_part': 'MATRIZ', 'nome': 'HOLDING LTD',
             'cod_pais': '02321'})
P.grava_relacao(cx, 'MATRIZ', {'cod_rel': '01', 'dt_ini': '2026-02-01'})
ok(True, 'participante no exterior dispensa CNPJ e CPF')
ok(not P.valida(cx, {'cod_part': 'MATRIZ', 'nome': 'HOLDING LTD',
                     'cod_pais': '02321'}, 'MATRIZ'),
   'e o cadastro dele fica completo')
recusa(lambda: P.grava(cx, {'cod_part': 'EXT2', 'nome': 'Y',
                            'cod_pais': '02321', 'uf': 'RJ'}),
       'no Brasil', 'UF no participante do exterior é recusada')

print('\n3. Relacionamentos')
P.grava_relacao(cx, 'FORNECEDOR', {'cod_rel': '04', 'dt_ini': '2022-06-15'})
ok(P.relacoes(cx, 'FORNECEDOR')[0]['descricao'] == 'Controladora',
   'relacionamento gravado com a descrição da tabela')
recusa(lambda: P.grava_relacao(cx, 'FORNECEDOR',
                               {'cod_rel': '04', 'dt_ini': '2023-01-01'}),
       'já existe', 'recusa dois vínculos iguais sobrepostos')
recusa(lambda: P.grava_relacao(cx, 'FORNECEDOR',
                               {'cod_rel': '99', 'dt_ini': '2023-01-01'}),
       'onze códigos', 'recusa código fora da tabela')
recusa(lambda: P.grava_relacao(cx, 'FORNECEDOR', {'cod_rel': '04'}),
       'data de início', 'exige a data de início')
recusa(lambda: P.grava_relacao(cx, 'FORNECEDOR',
                               {'cod_rel': '03', 'dt_ini': '2024-01-01',
                                'dt_fim': '2023-01-01'}),
       'antes da de término', 'recusa início depois do término')
recusa(lambda: P.grava_relacao(cx, 'FORNECEDOR',
                               {'cod_rel': '01', 'dt_ini': '2023-01-01'}),
       'exterior', 'matriz no exterior é recusada para empresa no Brasil')
# um segundo vínculo em outro período é aceito
P.grava_relacao(cx, 'FORNECEDOR', {'cod_rel': '03', 'dt_ini': '2020-01-01',
                                'dt_fim': '2022-06-14'})
ok(len(P.relacoes(cx, 'FORNECEDOR')) == 2,
   'o mesmo participante pode ter vínculos sucessivos')

print('\n4. Vigência')
ok(P.vigente({'dt_ini': '2022-06-15', 'dt_fim': ''}, '2026-01-01'),
   'vínculo sem término vale depois do início')
ok(not P.vigente({'dt_ini': '2022-06-15', 'dt_fim': ''}, '2022-01-01'),
   'não vale antes do início')
ok(not P.vigente({'dt_ini': '2020-01-01', 'dt_fim': '2022-06-14'},
                 '2026-01-01'), 'vínculo encerrado não vale depois')
ok(not P.pode_usar(cx, 'FORNECEDOR', '2026-04-10'),
   'o fornecedor pode ser citado em 2026')
ok(any('não tem relacionamento vigente' in x
       for x in P.pode_usar(cx, 'FORNECEDOR', '2019-01-01')),
   'não pode ser citado antes do vínculo mais antigo')
ok(any('não existe' in x for x in P.pode_usar(cx, 'FANTASMA', '2026-01-01')),
   'participante inexistente é recusado')

print('\n5. O lançamento confere o participante')
bom = {'data': '2026-04-10', 'diario': 'DIVER',
       'historico': 'Aporte de capital recebido da controladora',
       'partidas': [{'conta': '1.01.01.02', 'valor': '500.000,00',
                     'dc': 'D', 'cod_part': 'FORNECEDOR'},
                    {'conta': '2.03.01.01', 'valor': '500.000,00',
                     'dc': 'C', 'cod_part': 'FORNECEDOR'}]}
lid, num = E.grava_lancamento(cx, bom)
E.escritura(cx, lid)
ok(cx.execute("SELECT COUNT(*) FROM partida WHERE cod_part = 'FORNECEDOR'"
              ).fetchone()[0] == 2, 'o participante foi gravado nas partidas')
recusa(lambda: E.grava_lancamento(cx, {**bom, 'partidas': [
    dict(bom['partidas'][0], cod_part='FANTASMA'), bom['partidas'][1]]}),
       'não existe', 'recusa partida com participante inexistente')
ruim = {**bom, 'data': '2026-01-05', 'partidas': [
    dict(p, cod_part='MATRIZ') for p in bom['partidas']]}
recusa(lambda: E.grava_lancamento(cx, ruim), 'relacionamento vigente',
       'recusa participante antes do início do vínculo')

print('\n6. O participante vai para a ECD')
gerar_ecd.gerar(cx, '2026', '/tmp/teste-ecd-part.txt')
L = [x.rstrip() for x in open('/tmp/teste-ecd-part.txt', encoding='latin-1')]
r0150 = [x for x in L if x.startswith('|0150|')]
r0180 = [x for x in L if x.startswith('|0180|')]
ok(len(r0150) == 1, 'um 0150 — só quem é citado em partida do exercício',
   f'deu {len(r0150)}')
ok(r0150[0].split('|')[2] == 'FORNECEDOR', 'o código do participante')
ok(r0150[0].split('|')[4] == '01058', 'o código do Brasil')
ok(r0150[0].split('|')[5] == FORNECEDOR['cnpj'], 'o CNPJ')
ok(r0150[0].split('|')[8] == FORNECEDOR['uf'],
   'a UF como sigla, não como número')
ok(len(r0150[0].split('|')) == 15, 'o 0150 tem treze campos',
   f'deu {len(r0150[0].split("|")) - 2}')
ok(len(r0180) == 1, 'um 0180 — só o vínculo vigente no exercício',
   f'deu {len(r0180)}')
ok(r0180[0] == '|0180|04|15062022||', 'o vínculo de controladora',
   f'deu {r0180[0]}')
i250 = [x for x in L if x.startswith('|I250|') and 'FORNECEDOR' in x]
ok(len(i250) == 2, 'as duas partidas levam o participante no I250')
ok(i250[0].split('|')[-2] == 'FORNECEDOR', 'no campo 09 do I250')

n0990 = int([x for x in L if x.startswith('|0990|')][0].split('|')[2])
bloco0 = len([x for x in L if x.startswith('|0')])
ok(n0990 == bloco0, 'o 0990 conta as linhas do bloco 0',
   f'0990 diz {n0990}, há {bloco0}')
for reg in ('0150', '0180'):
    c = [x for x in L if x.startswith(f'|9900|{reg}|')]
    ok(len(c) == 1 and int(c[0].split('|')[3]) == 1,
       f'o bloco 9 conta o registro {reg}')
cx.execute('ROLLBACK')

print('\n7. Sem participante, a ECD sai como antes')
gerar_ecd.gerar(cx, '2025', '/tmp/teste-ecd-sem.txt')
L = [x.rstrip() for x in open('/tmp/teste-ecd-sem.txt', encoding='latin-1')]
ok(not [x for x in L if x.startswith(('|0150|', '|0180|'))],
   'nenhum registro de participante')
ok([x for x in L if x.startswith('|0990|')][0] == '|0990|4|',
   'o bloco 0 volta a ter quatro linhas')

print('\n8. Indicadores do 0000 por exercício')
# Os indicadores por exercício são regra do leiaute, não história de uma
# empresa: o teste cria um exercício de abertura substituta e exige que o
# 0000 o reproduza. Antes isso dependia de a base ter, por acaso, um.
cx.execute('BEGIN')
EMP.grava_exercicio(cx, {'ano': 2025, 'dt_ini': '2025-01-01',
                         'dt_fim': '2025-12-31', 'ind_sit_ini_per': '1',
                         'ind_fin_esc': '1', 'cod_hash_sub': 'a' * 40})
e25 = EMP.exercicio(cx, 2025)
ok(e25['ind_sit_ini_per'] == '1', 'o indicador de abertura foi guardado')
ok(e25['ind_fin_esc'] == '1' and e25['cod_hash_sub'],
   'escrituração substituta guarda o hash da anterior')
ok('ind_sit_ini_per' not in (EMP.atual(cx) or {}),
   'o indicador saiu da empresa — ele é de cada exercício')
cx.commit()

gerar_ecd.gerar(cx, '2025', '/tmp/teste-0000-2025.txt')
campos = open('/tmp/teste-0000-2025.txt',
              encoding='latin-1').readline().strip().split('|')
ok(campos[12] == '1', 'o 0000 leva o indicador do exercício',
   f'deu {campos[12]}')

cx.execute('BEGIN')
EMP.grava_exercicio(cx, {'ano': 2025, 'dt_ini': '2025-01-01',
                         'dt_fim': '2025-12-31', 'ind_sit_ini_per': '0',
                         'ind_fin_esc': '0', 'cod_hash_sub': ''})
cx.commit()
gerar_ecd.gerar(cx, '2025', '/tmp/teste-0000-2025.txt')
campos = open('/tmp/teste-0000-2025.txt',
              encoding='latin-1').readline().strip().split('|')
ok(campos[12] == '0', 'e o indicador normal também')

# O confronto do 0000 contra arquivos realmente transmitidos mora em
# outro projeto: exige um arquivo transmitido, que é fato de uma
# empresa e não do sistema.

print('\n10. Coerência entre datas e indicadores')
cx.execute('BEGIN')
recusa(lambda: EMP.grava_exercicio(cx, {
    'ano': 2040, 'dt_ini': '2040-06-15', 'dt_fim': '2040-12-31',
    'ind_sit_ini_per': '0'}),
       'não é o primeiro dia do mês',
       'exercício que começa no meio do mês não pode ser Normal')
EMP.grava_exercicio(cx, {'ano': 2040, 'dt_ini': '2040-06-15',
                         'dt_fim': '2040-12-31', 'ind_sit_ini_per': '1'})
ok(EMP.exercicio(cx, 2040)['ind_sit_ini_per'] == '1',
   'com Abertura, o mesmo exercício passa')
recusa(lambda: EMP.grava_exercicio(cx, {
    'ano': 2041, 'dt_ini': '2041-01-01', 'dt_fim': '2041-07-15'}),
       'situação especial',
       'exercício que termina no meio do mês exige situação especial')
EMP.grava_exercicio(cx, {'ano': 2041, 'dt_ini': '2041-01-01',
                         'dt_fim': '2041-07-15', 'ind_sit_esp': '3'})
ok(EMP.exercicio(cx, 2041)['ind_sit_esp'] == '3',
   'com Incorporação declarada, passa')
recusa(lambda: EMP.grava_exercicio(cx, {'ano': 2042,
                                        'ind_sit_ini_per': '7'}),
       'só aceita', 'indicador fora da tabela é recusado')
cx.execute('ROLLBACK')

print('\n11. Plano referencial x perfil fiscal')
ok(not EMP.valida_plano_referencial(cx, '1'),
   'plano 1 combina com lucro real, PJ em geral')
e = EMP.valida_plano_referencial(cx, '2')
ok(any('não corresponde' in x for x in e),
   'plano 2 (presumido) contraria o perfil das contas', f'{e}')
ok(not EMP.valida_plano_referencial(cx, ''),
   'em branco é válido — quem não mapeia deixa vazio')
cx.execute('BEGIN')
cx.execute("UPDATE empresa SET cod_plan_ref = '3' WHERE id = 1")
recusa(lambda: gerar_ecd.gerar(cx, '2025', '/tmp/x.txt'),
       'não corresponde', 'a ECD recusa o plano referencial incoerente')
cx.execute('ROLLBACK')

print('\n12. Exclusão e inativação')
cx.execute('BEGIN')
P.grava(cx, FORNECEDOR)
P.grava_relacao(cx, 'FORNECEDOR', {'cod_rel': '04', 'dt_ini': '2022-06-15'})
lid, _ = E.grava_lancamento(cx, bom)
E.escritura(cx, lid)
recusa(lambda: P.exclui(cx, 'FORNECEDOR'), 'não pode ser excluído',
       'participante citado em partida não é excluído')
recusa(lambda: P.grava(cx, {**FORNECEDOR, 'cod_part': 'OUTRO'}, 'FORNECEDOR'),
       'não pode mudar', 'nem muda de código')
cx.execute('ROLLBACK')
cx.execute('BEGIN')
P.grava(cx, {'cod_part': 'SOZINHO', 'nome': 'Teste', 'cnpj': '11222333000181'})
P.exclui(cx, 'SOZINHO')
ok(not [p for p in P.lista(cx) if p['cod_part'] == 'SOZINHO'],
   'participante sem uso é excluído')
cx.execute('ROLLBACK')

print('\n13. Conferência antes de gerar')
cx.execute('BEGIN')
P.grava(cx, {'cod_part': 'SEMREL', 'nome': 'Sem Vínculo',
             'cnpj': '11222333000181'})
ok(any('sem relacionamento' in x for x in P.confere(cx)),
   'aponta participante sem relacionamento — o 0180 é obrigatório')
cx.execute('ROLLBACK')
ok(not P.confere(cx), 'sem participantes, nada a apontar')

print('\n14. Os exercícios fechados seguem intactos')
orig = sqlite3.connect(base_teste.garante())
for ano in ('2022', '2023', '2024', '2025'):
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
