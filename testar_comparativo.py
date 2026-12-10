#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A coluna do exercício anterior — art. 176, § 1º, da Lei 6.404/1976.

    "§ 1º As demonstrações de cada exercício serão publicadas com a
     indicação dos valores correspondentes das demonstrações do exercício
     anterior."

O defeito que estes testes guardam: a DRE publicada reaproveitava a função
escrita para o registro J150 da ECD, onde "anterior" quer dizer o período
de apuração imediatamente anterior -- que pode ser um trimestre do mesmo
ano. A coluna saía rotulada "Exercício anterior" e trazia outro número.
"""
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import esquema          # noqa: E402
import empresa          # noqa: E402
import participantes    # noqa: E402
import signatarios      # noqa: E402
import escrituracao as E    # noqa: E402
import demonstracoes as DEM  # noqa: E402
import relatorios as REL     # noqa: E402

falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


CONTAS = [('1', 'ATIVO', 'S'), ('1.01', 'ATIVO CIRCULANTE', 'S'),
          ('1.01.01', 'Disponibilidades', 'S'),
          ('1.01.01.01', 'Caixa', 'A'), ('1.01.01.02', 'Banco', 'A'),
          ('2', 'PASSIVO', 'S'), ('2.01', 'PASSIVO CIRCULANTE', 'S'),
          ('2.01.01', 'Fornecedores', 'A'),
          ('2.03', 'PATRIMÔNIO LÍQUIDO', 'S'),
          ('2.03.01', 'Capital Social', 'S'),
          ('2.03.01.01', 'Capital Subscrito', 'A'),
          ('2.03.04', 'Lucros Acumulados', 'S'),
          ('2.03.04.01', 'Lucros Acumulados', 'A'),
          ('3', 'RESULTADO', 'S'), ('3.01', 'RECEITA', 'S'),
          ('3.01.01', 'Receita de Vendas', 'A'),
          ('3.04', 'DESPESAS OPERACIONAIS', 'S'),
          ('3.04.01', 'Aluguéis', 'A'),
          ('3.04.02', 'Energia Elétrica', 'A'),
          ('3.04.03', 'Brindes de Natal', 'A')]


def base(anos=(2025, 2026)):
    caminho = os.path.join(BASE, '_teste_comparativo.db')
    for suf in ('', '-wal', '-shm'):
        if os.path.exists(caminho + suf):
            os.remove(caminho + suf)
    cx = sqlite3.connect(caminho, factory=E.Conexao)
    cx.row_factory = sqlite3.Row
    cx.autenticado = {'login': 'ana'}
    esquema.cria_tudo(cx)
    empresa.prepara(cx)
    participantes.prepara(cx)
    signatarios.prepara(cx)
    cx.execute("INSERT OR REPLACE INTO config (chave,valor) "
               "VALUES ('empresa_nome','EMPRESA DE TESTE LTDA')")
    cx.execute("INSERT OR REPLACE INTO config (chave,valor) "
               "VALUES ('conta_resultado_acumulado','2.03.04.01')")
    for a in anos:
        cx.execute("INSERT INTO exercicio (ano,dt_ini,dt_fim,situacao) "
                   "VALUES (?,?,?,'aberto')",
                   (a, f'{a}-01-01', f'{a}-12-31'))
    cx.execute("INSERT INTO diario (codigo,nome) VALUES ('1','Diário Geral')")
    for c, d, t in CONTAS:
        cx.execute("INSERT INTO conta (codigo,descricao,tipo,ativa) "
                   "VALUES (?,?,?,1)", (c, d, t))
    cx.commit()
    return cx


def lanca(cx, ano, conta, valor, contra='1.01.01.02', dc='D', mes='06'):
    cx.execute("INSERT OR REPLACE INTO config (chave,valor) "
               "VALUES ('exercicio_aberto',?)", (str(ano),))
    outro = 'C' if dc == 'D' else 'D'
    return E.grava_lancamento(cx, {
        'data': f'{ano}-{mes}-10', 'diario': '1',
        'historico': f'Movimento de teste em {conta} no exercicio {ano}',
        'partidas': [{'conta': conta, 'dc': dc, 'valor': valor},
                     {'conta': contra, 'dc': outro, 'valor': valor}],
        'estado': 'escriturado'})


def celulas(html):
    """As linhas da tabela, já sem marcação."""
    linhas = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S):
        cel = [' '.join(re.sub(r'<[^>]+>', ' ', c).split())
               for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S)]
        if cel:
            linhas.append(cel)
    return linhas


def acha(html, conta):
    for l in celulas(html):
        if l and l[0] == conta:
            return l
    return None


# ============================================ 1. a DRE compara o exercício
print('\n1. A DRE compara com o EXERCÍCIO anterior, não com outro período')
cx = base()
lanca(cx, 2025, '3.01.01', '1.468.000,00', dc='C')
lanca(cx, 2025, '3.04.01', '62.400,00')
lanca(cx, 2026, '3.01.01', '321.000,00', dc='C')
lanca(cx, 2026, '3.04.01', '15.600,00')
cx.commit()

ini, fim = empresa.periodo(cx, 2026)
b = REL._bloco_resultado(cx, 2026, ini, fim, ini)
cab = re.findall(r'<th[^>]*>([^<]*)</th>', b['html'])
ok('2025' in cab and '2026' in cab,
   'o cabeçalho traz os anos, não "anterior" e "atual"', str(cab))
ok('Exercício anterior' not in cab,
   'o rótulo genérico saiu de cena')

linha = acha(b['html'], '3.01.01')
ok(linha is not None, 'a receita está na demonstração')
if linha:
    ok('1.468.000,00' in ' '.join(linha),
       'e a coluna de 2025 traz a receita REAL de 2025', ' | '.join(linha))
    ok('321.000,00' in ' '.join(linha),
       'com a de 2026 ao lado', ' | '.join(linha))

ok('§ 1º' in b['nota'], 'a peça cita o dispositivo que cumpre', b['nota'])

# ====================================== 2. conta que só existiu no anterior
print('\n2. A conta que sumiu continua aparecendo, com zero')
# Brindes de Natal: houve em 2025, não houve em 2026. Omiti-la esconderia
# justamente a variação que a comparação existe para mostrar.
lanca(cx, 2025, '3.04.03', '9.000,00', mes='12')
cx.commit()
b = REL._bloco_resultado(cx, 2026, ini, fim, ini)
linha = acha(b['html'], '3.04.03')
ok(linha is not None,
   'a despesa que existiu só em 2025 aparece na demonstração de 2026',
   str([l[:2] for l in celulas(b['html'])][:12]))
if linha:
    ok('9.000,00' in ' '.join(linha), 'com o valor de 2025', ' | '.join(linha))
    ok('0,00' in ' '.join(linha) or '—' in ' '.join(linha),
       'e zero no exercício corrente', ' | '.join(linha))

# ============================================= 3. todas as peças comparam
print('\n3. Todas as peças trazem o exercício anterior')
lanca(cx, 2025, '2.03.01.01', '300.000,00', contra='1.01.01.02', dc='C')
cx.commit()

b = REL._bloco_balanco(cx, 2026, ini, fim)
cab = re.findall(r'<th[^>]*>([^<]*)</th>', b['html'])
ok('2025' in cab and '2026' in cab, 'Balanço Patrimonial', str(cab))

b = REL._bloco_abrangente(cx, 2026, ini, fim, ini)
cab = re.findall(r'<th[^>]*>([^<]*)</th>', b['html'])
ok('2025' in cab and '2026' in cab, 'Resultado Abrangente', str(cab))

b = REL._bloco_mutacoes(cx, 2026, ini, fim)
ok('Exercício de 2025' in b['html'] and 'Exercício de 2026' in b['html'],
   'DMPL — dois blocos, um por exercício')

b = REL._bloco_dlpa(cx, 2026, ini, fim)
ok('Exercício de 2025' in b['html'] or '2025' in b['nota'],
   'DLPA — bloco do exercício anterior')

# ============================================ 4. o primeiro exercício
print('\n4. No primeiro exercício a coluna sai vazia, não zerada')
# Zero afirma que não houve movimento. Travessão diz que não há com o que
# comparar. São coisas diferentes, e a diferença importa a quem lê.
cx2 = base(anos=(2026,))
lanca(cx2, 2026, '3.01.01', '50.000,00', dc='C')
cx2.commit()
ok(DEM.exercicio_anterior(cx2, 2026) is None,
   'não há exercício anterior cadastrado')

i2, f2 = empresa.periodo(cx2, 2026)
b = REL._bloco_resultado(cx2, 2026, i2, f2, i2)
linha = acha(b['html'], '3.01.01')
ok(linha is not None and '—' in ' '.join(linha),
   'a coluna de comparação traz travessão',
   ' | '.join(linha) if linha else 'linha ausente')
ok('primeiro' in b['nota'].lower(),
   'e a peça explica por quê, em vez de calar', b['nota'])

b = REL._bloco_balanco(cx2, 2026, i2, f2)
ok('—' in b['html'], 'o Balanço também')
b = REL._bloco_mutacoes(cx2, 2026, i2, f2)
ok('Exercício de 2025' not in b['html'],
   'a DMPL não inventa um bloco de exercício que não existe')

# ====================================== 5. a ECD não foi afetada
print('\n5. A função da ECD continua intocada')
# resultado() serve ao registro J150, onde "anterior" é o período
# imediatamente anterior. Está certa para a ECD e não podia mudar.
cx3 = base()
lanca(cx3, 2025, '3.01.01', '100.000,00', dc='C')
lanca(cx3, 2026, '3.01.01', '200.000,00', dc='C')
cx3.commit()
i3, f3 = empresa.periodo(cx3, 2026)
linhas = DEM.resultado(cx3, 2026, i3, f3, inicio_exercicio=i3)
r = [l for l in linhas if l['cod_agl'] == '3.01.01']
ok(bool(r), 'resultado() continua respondendo')
ok('vl_ini' in (r[0] if r else {}),
   'e continua entregando vl_ini, que é o campo do J150')
ok(DEM.exercicio_anterior(cx3, 2026)['ano'] == 2025,
   'enquanto exercicio_anterior() responde pelo exercício social',
   str(DEM.exercicio_anterior(cx3, 2026)))
ok(DEM.exercicio_anterior(cx3, 2025) is None,
   'e devolve None quando não há anterior')

print('\n6. A peça publicável é alcançável de onde se procura por ela')
# Há duas telas de demonstrações: a de conferência, no menu, período a
# período; e o documento do exercício, em Rotinas, que é o que se publica e
# o único com a coluna do exercício anterior. Quem clica em "Demonstrações"
# no menu e não acha o caminho para o documento conclui que o sistema não o
# tem -- foi o que aconteceu na primeira vez que alguém de fora usou.
with open(os.path.join(BASE, 'interface.html'), encoding='utf-8') as f:
    html = f.read()
tela = html[html.index('<h1>Demonstrações</h1>'):]
tela = tela[:tela.index('</script>')] if '</script>' in tela else tela
tela = tela[:6000]
ok("doc=demonstracoes" in tela,
   'a tela de Demonstrações leva ao documento completo do exercício')
ok('176' in tela,
   'e diz por que o documento existe, citando o dispositivo')

for f in ('_teste_comparativo.db', '_teste_comparativo.db-wal',
          '_teste_comparativo.db-shm'):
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
