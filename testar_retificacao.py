#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Autorização, duplicação e as três formas de retificar da ITG 2000 (R1).

O que estes testes guardam, acima de tudo: que lançamento escriturado não
muda, que quem digitou não autoriza o próprio lançamento, e que a correção
sai com o histórico que o item 32 exige.
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import esquema          # noqa: E402
import empresa          # noqa: E402
import participantes    # noqa: E402
import signatarios      # noqa: E402
import escrituracao as E  # noqa: E402

falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def erro(fn, trecho, m):
    """A operação tem de ser recusada, e a recusa tem de explicar o porquê."""
    try:
        fn()
    except E.ErroEscrituracao as e:
        texto = ' '.join(str(x) for x in e.args)
        ok(trecho.lower() in texto.lower(), m, texto)
        return texto
    ok(False, m, 'não recusou')
    return ''


CONTAS = [('1', 'ATIVO', 'S'), ('1.01', 'CIRCULANTE', 'S'),
          ('1.01.01', 'Caixa e Bancos', 'S'),
          ('1.01.01.01', 'Caixa', 'A'), ('1.01.01.02', 'Banco', 'A'),
          ('3', 'DESPESAS', 'S'), ('3.01', 'Operacionais', 'S'),
          ('3.01.01', 'Energia Elétrica', 'A'), ('3.01.02', 'Aluguel', 'A'),
          ('3.01.03', 'Telefone', 'A')]


def base(usuario='ana', exige=False, encerrado_2025=False):
    caminho = os.path.join(BASE, '_teste_retificacao.db')
    if os.path.exists(caminho):
        os.remove(caminho)
    cx = sqlite3.connect(caminho)
    cx.row_factory = sqlite3.Row
    esquema.cria_tudo(cx)
    empresa.prepara(cx)
    participantes.prepara(cx)
    signatarios.prepara(cx)
    cx.execute("INSERT OR REPLACE INTO config (chave, valor) VALUES ('usuario',?)",
               (usuario,))
    if exige:
        cx.execute("INSERT OR REPLACE INTO config (chave, valor) "
                   "VALUES ('exige_autorizacao','1')")
    cx.execute("""INSERT INTO exercicio (ano, dt_ini, dt_fim, situacao)
                  VALUES (2025,'2025-01-01','2025-12-31',?)""",
               ('encerrado' if encerrado_2025 else 'aberto',))
    cx.execute("""INSERT INTO exercicio (ano, dt_ini, dt_fim, situacao)
                  VALUES (2026,'2026-01-01','2026-12-31','aberto')""")
    cx.execute("INSERT INTO diario (codigo, nome) VALUES ('1','Diário Geral')")
    for cod, desc, tipo in CONTAS:
        cx.execute("INSERT INTO conta (codigo, descricao, tipo, ativa) "
                   "VALUES (?,?,?,1)", (cod, desc, tipo))
    cx.commit()
    return cx


def usuario(cx, login):
    cx.execute("INSERT OR REPLACE INTO config (chave, valor) VALUES ('usuario',?)",
               (login,))


def lanca(cx, estado=E.ESCRITURADO, data='2026-03-10', conta='3.01.01',
          valor='100,00', hist='Pagamento de energia eletrica do mes'):
    return E.grava_lancamento(cx, {
        'data': data, 'diario': '1', 'historico': hist,
        'partidas': [{'conta': conta, 'dc': 'D', 'valor': valor},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': valor}],
        'estado': estado})


def saldo(cx, conta):
    r = cx.execute("""SELECT COALESCE(SUM(p.debito),0) - COALESCE(SUM(p.credito),0)
                      FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
                      WHERE p.conta = ? AND l.estado = 'escriturado'""",
                   (conta,)).fetchone()
    return round(r[0], 2)


# ======================================================== 1. o que não muda
print('\n1. Lançamento escriturado não se altera')
cx = base()
i, n = lanca(cx)
ok(n.startswith('1/2026/03/'), 'escriturou o lançamento de origem', n)

erro(lambda: E.grava_lancamento(cx, {
        'data': '2026-03-10', 'diario': '1', 'historico': 'tentativa de alterar',
        'partidas': [{'conta': '3.01.02', 'dc': 'D', 'valor': '500,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '500,00'}]}, i),
     'não pode ser alterado', 'altera escriturado: recusado')

erro(lambda: E.exclui_rascunho(cx, i),
     'Só rascunho pode ser excluído', 'exclui escriturado: recusado')

ok(saldo(cx, '3.01.01') == 100.00, 'o saldo da conta original ficou intacto',
   str(saldo(cx, '3.01.01')))

# ===================================================== 2. autorização
print('\n2. Autorização: quem digitou não autoriza')
cx = base(usuario='ana', exige=True)
i, n = lanca(cx, estado=E.RASCUNHO)
ok(cx.execute('SELECT estado FROM lancamento WHERE id=?', (i,)).fetchone()[0]
   == E.RASCUNHO, 'o auxiliar deixou em rascunho')

erro(lambda: E.autoriza(cx, i), 'não pode autorizá-lo',
     'ana autorizando o próprio lançamento: recusado')

erro(lambda: E.escritura(cx, i), 'exige autorização',
     'escriturar sem autorização, com a exigência ligada: recusado')

usuario(cx, 'bruno')
ok(E.autoriza(cx, i) == n, 'bruno autorizou')
r = cx.execute('SELECT * FROM lancamento WHERE id=?', (i,)).fetchone()
ok(r['estado'] == E.AUTORIZADO, 'o estado passou a autorizado', r['estado'])
ok(r['autorizado_por'] == 'bruno', 'guardou quem autorizou', r['autorizado_por'])
ok(r['criado_por'] == 'ana', 'e guardou, separado, quem digitou', r['criado_por'])

erro(lambda: E.autoriza(cx, i), 'já autorizado', 'autorizar duas vezes: recusado')

print('\n   alterar o autorizado derruba a autorização')
E.grava_lancamento(cx, {
    'data': '2026-03-10', 'diario': '1',
    'historico': 'Pagamento de energia eletrica do mes, valor corrigido',
    'partidas': [{'conta': '3.01.01', 'dc': 'D', 'valor': '150,00'},
                 {'conta': '1.01.01.02', 'dc': 'C', 'valor': '150,00'}]}, i)
r = cx.execute('SELECT * FROM lancamento WHERE id=?', (i,)).fetchone()
ok(r['estado'] == E.RASCUNHO, 'voltou a rascunho depois da alteração', r['estado'])
ok(r['autorizado_por'] == '', 'e a autorização anterior foi apagada',
   repr(r['autorizado_por']))

usuario(cx, 'bruno')
E.autoriza(cx, i)
ok(E.devolve(cx, i, 'conta errada') == n, 'bruno devolveu o lançamento')
r = cx.execute('SELECT * FROM lancamento WHERE id=?', (i,)).fetchone()
ok(r['estado'] == E.RASCUNHO, 'devolvido volta a rascunho', r['estado'])

E.autoriza(cx, i)
ok(E.escritura(cx, i) == n, 'autorizado, escritura')

print('\n   sem a exigência ligada, nada muda para quem trabalha sozinho')
cx2 = base(usuario='ana', exige=False)
j, _ = lanca(cx2, estado=E.RASCUNHO)
ok(bool(E.escritura(cx2, j)), 'ana digita e escritura, sem autorização')

# ======================================================== 3. duplicação
print('\n3. Duplicação')
cx = base()
i, n = lanca(cx, valor='250,00')
novo, num = E.duplica(cx, i, data='2026-04-10')
d = cx.execute('SELECT * FROM lancamento WHERE id=?', (novo,)).fetchone()
ok(d['estado'] == E.RASCUNHO, 'a cópia nasce rascunho', d['estado'])
ok(d['data'] == '2026-04-10', 'com a data pedida', d['data'])
ok(num != n, 'e com número próprio', f'{n} -> {num}')
ok(d['origem'] == 'duplicata', 'marcada como duplicata', d['origem'])
ok(d['retifica_id'] is None, 'sem herdar vínculo de retificação')
ok(round(d['valor'], 2) == 250.00, 'mesmo valor', str(d['valor']))
pa = list(cx.execute('SELECT * FROM partida WHERE lancamento_id=? ORDER BY id', (novo,)))
ok(len(pa) == 2, 'as duas partidas vieram', str(len(pa)))
ok(pa[0]['conta'] == '3.01.01' and pa[0]['debito'] == 250.00,
   'a partida copiada manteve conta, valor e lado')
ok(saldo(cx, '3.01.01') == 250.00,
   'e a cópia, por ser rascunho, não compôs saldo', str(saldo(cx, '3.01.01')))

# ======================================================= 4. estorno
print('\n4. Estorno (ITG 2000, item 33)')
cx = base()
i, n = lanca(cx)
novo, num = E.estorna(cx, i, motivo='Lançado em duplicidade')
e = cx.execute('SELECT * FROM lancamento WHERE id=?', (novo,)).fetchone()
ok(saldo(cx, '3.01.01') == 0.00, 'o estorno zerou a conta', str(saldo(cx, '3.01.01')))
ok(n in e['historico'], 'o histórico aponta o lançamento de origem', e['historico'])
ok('10/03/2026' in e['historico'], 'e informa a data do original', e['historico'])
ok('Lançado em duplicidade' in e['historico'], 'e o motivo')
ok(e['retificacao'] == E.ESTORNO, 'marcado como estorno', e['retificacao'])
ok(e['retifica_id'] == i, 'amarrado ao original')
erro(lambda: E.estorna(cx, i), 'já foi estornado', 'estornar duas vezes: recusado')

# =================================================== 5. transferência
print('\n5. Transferência (item 34) — conta indevida')
cx = base()
i, n = lanca(cx, conta='3.01.01', valor='400,00')   # foi para Energia, era Aluguel
p = cx.execute("SELECT id FROM partida WHERE lancamento_id=? AND conta='3.01.01'",
               (i,)).fetchone()['id']
novo, num = E.transfere(cx, i, [{'partida_id': p, 'conta': '3.01.02'}],
                        motivo='Despesa é de aluguel, não de energia')
ok(saldo(cx, '3.01.01') == 0.00, 'a conta indevida zerou', str(saldo(cx, '3.01.01')))
ok(saldo(cx, '3.01.02') == 400.00, 'e a conta certa recebeu o valor',
   str(saldo(cx, '3.01.02')))
ok(saldo(cx, '1.01.01.02') == -400.00,
   'o banco não foi tocado pela transferência', str(saldo(cx, '1.01.01.02')))
t = cx.execute('SELECT * FROM lancamento WHERE id=?', (novo,)).fetchone()
ok(t['retificacao'] == E.TRANSFERENCIA, 'marcada como transferência')
ok('Transferência' in t['historico'] and n in t['historico'],
   'com o histórico do item 32', t['historico'])

erro(lambda: E.transfere(cx, i, [{'partida_id': p, 'conta': '3.01.01'}]),
     'mesma que já está', 'transferir para a mesma conta: recusado')
erro(lambda: E.transfere(cx, i, [{'partida_id': p, 'conta': '3.01'}]),
     'sintética', 'transferir para conta sintética: recusado')
erro(lambda: E.transfere(cx, i, [{'partida_id': 9999, 'conta': '3.01.02'}]),
     'não é deste lançamento', 'transferir partida de outro lançamento: recusado')
erro(lambda: E.transfere(cx, i, []), 'ao menos uma conta',
     'transferir sem informar nada: recusado')

print('\n   o lado da partida é respeitado: credita a indevida, debita a certa')
pt = list(cx.execute('SELECT * FROM partida WHERE lancamento_id=? ORDER BY id', (novo,)))
indevida = [x for x in pt if x['conta'] == '3.01.01'][0]
certa = [x for x in pt if x['conta'] == '3.01.02'][0]
ok(indevida['credito'] == 400.00 and indevida['debito'] == 0,
   'a conta indevida foi creditada')
ok(certa['debito'] == 400.00 and certa['credito'] == 0,
   'a conta certa foi debitada')

# ================================================= 6. complementação
print('\n6. Complementação (item 35) — valor a menor')
cx = base()
i, n = lanca(cx, valor='100,00')
novo, num = E.complementa(cx, i, [
    {'conta': '3.01.01', 'dc': 'D', 'valor': '40,00'},
    {'conta': '1.01.01.02', 'dc': 'C', 'valor': '40,00'}],
    motivo='Lançado a menor; nota era de 140,00')
ok(saldo(cx, '3.01.01') == 140.00, 'a conta ficou com o valor correto',
   str(saldo(cx, '3.01.01')))
c = cx.execute('SELECT * FROM lancamento WHERE id=?', (novo,)).fetchone()
ok(c['retificacao'] == E.COMPLEMENTACAO, 'marcada como complementação')
ok('a menor' in c['historico'] and n in c['historico'],
   'com motivo e origem no histórico', c['historico'])
erro(lambda: E.complementa(cx, i, []), 'Informe as partidas',
     'complementar sem partidas: recusado')
erro(lambda: E.complementa(cx, i, [{'conta': '3.01.01', 'dc': 'D', 'valor': '40,00'}]),
     'não fecha', 'complementação que não fecha: recusada')

# =============================================== 7. extemporâneo (tipo X)
print('\n7. Lançamento extemporâneo marca tipo X na ECD')
cx = base()
i, n = lanca(cx, data='2026-03-10')
novo, _ = E.estorna(cx, i, data_estorno='2026-05-20', motivo='no mesmo exercício')
ok(cx.execute('SELECT ind_lcto FROM lancamento WHERE id=?',
              (novo,)).fetchone()[0] == E.NORMAL,
   'dentro do mesmo exercício aberto: tipo N')

cx = base()
cx.execute("INSERT OR REPLACE INTO config (chave,valor) VALUES ('exercicio_aberto','2025')")
i, n = lanca(cx, data='2025-06-10')          # lança com 2025 ainda aberto
cx.execute("UPDATE exercicio SET situacao='encerrado' WHERE ano=2025")
cx.execute("INSERT OR REPLACE INTO config (chave,valor) VALUES ('exercicio_aberto','2026')")
ok(E.tipo_retificacao(cx, '2025-06-10', '2026-02-10') == E.EXTEMPORANEO,
   'corrigindo em 2026 um lançamento de 2025: tipo X')
novo, _ = E.complementa(cx, i, [
    {'conta': '3.01.01', 'dc': 'D', 'valor': '10,00'},
    {'conta': '1.01.01.02', 'dc': 'C', 'valor': '10,00'}],
    data='2026-02-10', motivo='Nota recebida fora do prazo')
x = cx.execute('SELECT * FROM lancamento WHERE id=?', (novo,)).fetchone()
ok(x['ind_lcto'] == E.EXTEMPORANEO, 'e a ECD leva o lançamento como X',
   x['ind_lcto'])

# ================================================== 8. só escriturado
print('\n8. Retificação só alcança lançamento escriturado')
cx = base()
i, _ = lanca(cx, estado=E.RASCUNHO)
for nome, fn in (('estorno', lambda: E.estorna(cx, i)),
                 ('transferência', lambda: E.transfere(
                     cx, i, [{'partida_id': 1, 'conta': '3.01.02'}])),
                 ('complementação', lambda: E.complementa(cx, i, [
                     {'conta': '3.01.01', 'dc': 'D', 'valor': '1,00'},
                     {'conta': '1.01.01.02', 'dc': 'C', 'valor': '1,00'}]))):
    erro(fn, 'Só lançamento escriturado se retifica',
         f'{nome} sobre rascunho: recusado')

# ================================================== 9. a lista de retificações
print('\n9. A tela consegue mostrar o que recaiu sobre o lançamento')
cx = base()
i, n = lanca(cx, valor='100,00')
E.complementa(cx, i, [{'conta': '3.01.01', 'dc': 'D', 'valor': '5,00'},
                      {'conta': '1.01.01.02', 'dc': 'C', 'valor': '5,00'}],
              motivo='ajuste')
rs = E.retificacoes(cx, i)
ok(len(rs) == 1, 'uma retificação listada', str(len(rs)))
ok(rs[0]['retificacao'] == E.COMPLEMENTACAO, 'com a forma identificada')

# ====================================================== 10. trilha
print('\n10. Tudo isso ficou na trilha de auditoria')
# cada forma de retificar entra com o seu próprio verbo, e não com um
# "retificar" genérico: quem consulta a trilha por "estornar", como sempre
# se consultou, continua achando os estornos.
cx = base()
i, _ = lanca(cx, conta='3.01.01', valor='100,00')
p = cx.execute("SELECT id FROM partida WHERE lancamento_id=? AND conta='3.01.01'",
               (i,)).fetchone()['id']
E.transfere(cx, i, [{'partida_id': p, 'conta': '3.01.02'}], motivo='conta errada')
E.complementa(cx, i, [{'conta': '3.01.02', 'dc': 'D', 'valor': '5,00'},
                      {'conta': '1.01.01.02', 'dc': 'C', 'valor': '5,00'}],
              motivo='faltou')
E.estorna(cx, i, motivo='duplicidade')
ops = {r[0] for r in cx.execute('SELECT operacao FROM auditoria')}
for o in ('criar', 'estornar', 'transferir', 'complementar'):
    ok(o in ops, f'a trilha registrou "{o}"', str(sorted(ops)))
ok('retificar' not in ops,
   'e nenhuma delas virou um verbo genérico', str(sorted(ops)))

cx = base(usuario='ana')
i, _ = lanca(cx, estado=E.RASCUNHO)
usuario(cx, 'bruno')
E.autoriza(cx, i)
E.duplica(cx, i)
ops = {r[0] for r in cx.execute('SELECT operacao FROM auditoria')}
for o in ('autorizar', 'duplicar'):
    ok(o in ops, f'a trilha registrou "{o}"', str(sorted(ops)))
a = cx.execute("SELECT * FROM auditoria WHERE operacao='autorizar'").fetchone()
ok('ana' in (a['detalhe'] or ''),
   'e a autorização guarda quem havia digitado', a['detalhe'])

for f in ('_teste_retificacao.db',):
    p = os.path.join(BASE, f)
    if os.path.exists(p):
        os.remove(p)

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print('  -', f)
    raise SystemExit(1)
print('Todos os testes passaram.')
