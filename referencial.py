#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Plano de contas referencial da Receita Federal: consulta, amarracao e conferencia.

A empresa tem o seu plano de contas; a Receita publica o dela. A ECD (I051) e a
ECF (J051) exigem que cada conta analitica da empresa aponte para uma conta do
plano referencial do seu perfil fiscal. Este modulo guarda esse vinculo, com
vigencia, e recusa as amarracoes que o PVA recusaria -- de preferencia no
cadastro da conta, meses antes da entrega.

As seis regras, cada uma vinda de um erro real de validacao:

  1. a conta referencial tem de ser ANALITICA  (o PVA da ECF recusa sintetica)
  2. toda conta ANALITICA da empresa precisa de referencial   (erro J051)
  3. a natureza tem de ser compativel  (ativo com ativo, resultado com resultado)
  4. a conta referencial tem de estar VIGENTE na data do exercicio
  5. conta SINTETICA da empresa nao leva referencial
  6. N contas da empresa para 1 referencial e normal; o inverso, nao

As cinco familias de plano -- lucro real, lucro presumido, imunes e isentas,
entidades do futebol, e os segmentos de cada uma -- estao todas carregadas. O
perfil fiscal da empresa, em config.perfil_fiscal, decide quais ficam visiveis.
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import ErroEscrituracao, agora, config, registrar

# Natureza que o referencial admite para cada grupo do plano da empresa.
# Grupo 1 sempre aponta para conta de ativo, o grupo 2 para passivo ou
# patrimonio liquido (2.03), e os grupos 3 e 4 para conta de resultado. E a
# correspondencia que o referencial da Receita impoe; quem amarra fora dela
# recebe recusa do PVA.
NATUREZA_REF = {
    '1': ('01',),              # ativo
    '2': ('02', '03'),         # passivo e patrimonio liquido
    '3': ('04',),              # resultado
    '4': ('04',),              # apuracao do resultado
    '5': (),                   # compensacao -- nao tem referencial
}

# O I051 mapeia as contas analiticas de ativo, passivo, patrimonio liquido,
# receitas e despesas (Manual da ECD, leiaute 9, registro I051). A apuracao do
# resultado nao esta nessa lista: gerar_ecd lhe atribui COD_NAT 09, e o plano
# referencial nao tem nenhuma linha de natureza 09 para onde aponta-la. Falta
# de amarracao ali nao e erro, e acusa-la como erro desacredita o relatorio
# inteiro. O mapeamento segue permitido: a tabela L300B, das financeiras, tem
# linhas de apuracao de resultado, e quem as tiver pode amarrar a conta.
GRUPO_APURACAO = '4'

NOME_NATUREZA = {'01': 'ativo', '02': 'passivo',
                 '03': 'patrimônio líquido', '04': 'resultado'}


# ------------------------------------------------------------------- consulta
def perfil(cx):
    """Perfil fiscal da empresa e as duas tabelas referenciais dele."""
    p = config(cx, 'perfil_fiscal', 'lucro-real-geral')
    r = cx.execute('SELECT perfil, regime, segmento, tab_patrimonial, '
                   '       tab_resultado FROM referencial_perfil '
                   ' WHERE perfil = ?', (p,)).fetchone()
    if not r:
        raise ErroEscrituracao(
            f'O perfil fiscal "{p}" não existe. Verifique a configuração.')
    return {'perfil': r[0], 'regime': r[1], 'segmento': r[2],
            'tabelas': (r[3], r[4])}


def perfis(cx):
    """Todos os perfis disponiveis, para a tela de configuracao."""
    return [{'perfil': r[0], 'regime': r[1], 'segmento': r[2],
             'tabelas': (r[3], r[4]), 'contas': r[5]}
            for r in cx.execute(
                "SELECT rp.perfil, rp.regime, rp.segmento, "
                "       rp.tab_patrimonial, rp.tab_resultado, "
                "       (SELECT COUNT(*) FROM plano_referencial pr "
                "         WHERE pr.tabela IN (rp.tab_patrimonial, "
                "                             rp.tab_resultado) "
                "           AND pr.dt_fim = '') "
                "  FROM referencial_perfil rp ORDER BY rp.rowid")]


def conta_ref(cx, tabela, codigo):
    r = cx.execute('SELECT tabela, codigo, descricao, tipo, nivel, superior, '
                   '       natureza, dt_ini, dt_fim, orientacao '
                   '  FROM plano_referencial '
                   ' WHERE tabela = ? AND codigo = ? '
                   ' ORDER BY dt_ini DESC LIMIT 1', (tabela, codigo)).fetchone()
    if not r:
        return None
    return dict(zip(('tabela', 'codigo', 'descricao', 'tipo', 'nivel',
                     'superior', 'natureza', 'dt_ini', 'dt_fim',
                     'orientacao'), r))


def vigente(ref, data):
    """A conta referencial estava vigente nesta data?"""
    if not ref or not data:
        return bool(ref)
    if ref['dt_ini'] and data < ref['dt_ini']:
        return False
    if ref['dt_fim'] and data > ref['dt_fim']:
        return False
    return True


def busca(cx, termo='', grupo='', data='', limite=60):
    """Procura no referencial do perfil, para a tela de amarracao.

    Filtra pela natureza admitida para o grupo da conta, mostra so as
    analiticas vigentes e devolve a orientacao da Receita -- que e o que
    permite ao contador escolher sabendo o que a conta comporta.
    """
    tabelas = perfil(cx)['tabelas']
    sql = ["SELECT tabela, codigo, descricao, tipo, natureza, dt_ini, "
           "       dt_fim, orientacao "
           "  FROM plano_referencial "
           f" WHERE tabela IN ({','.join('?' * len(tabelas))}) "
           "   AND tipo = 'A'"]
    arg = list(tabelas)

    naturezas = NATUREZA_REF.get((grupo or '')[:1], None)
    if naturezas:
        sql.append(f" AND natureza IN ({','.join('?' * len(naturezas))})")
        arg += list(naturezas)

    if data:
        sql.append(" AND dt_ini <= ? AND (dt_fim = '' OR dt_fim >= ?)")
        arg += [data, data]
    else:
        sql.append(" AND dt_fim = ''")

    termo = (termo or '').strip()
    if termo:
        # procura no codigo, na descricao e na propria orientacao da Receita
        sql.append(' AND (codigo LIKE ? OR descricao LIKE ? '
                   '      OR orientacao LIKE ?)')
        arg += [f'%{termo}%', f'%{termo}%', f'%{termo}%']

    sql.append(' ORDER BY codigo LIMIT ?')
    arg.append(int(limite))

    return [dict(zip(('tabela', 'codigo', 'descricao', 'tipo', 'natureza',
                      'dt_ini', 'dt_fim', 'orientacao'), r))
            for r in cx.execute(''.join(sql), arg)]


def amarracao(cx, conta, data=''):
    """O vinculo da conta vigente na data -- ou o atual, se a data for omitida."""
    if data:
        r = cx.execute("SELECT tabela, referencial, dt_ini, dt_fim "
                       "  FROM conta_referencial "
                       " WHERE conta = ? AND dt_ini <= ? "
                       "   AND (dt_fim = '' OR dt_fim >= ?) "
                       " ORDER BY dt_ini DESC LIMIT 1",
                       (conta, data, data)).fetchone()
    else:
        r = cx.execute("SELECT tabela, referencial, dt_ini, dt_fim "
                       "  FROM conta_referencial "
                       " WHERE conta = ? AND dt_fim = '' "
                       " ORDER BY dt_ini DESC LIMIT 1", (conta,)).fetchone()
    if not r:
        return None
    d = dict(zip(('tabela', 'referencial', 'dt_ini', 'dt_fim'), r))
    d['ref'] = conta_ref(cx, d['tabela'], d['referencial'])
    return d


def historico(cx, conta):
    """Toda a historia da amarracao desta conta, da mais recente para tras."""
    return [dict(zip(('tabela', 'referencial', 'dt_ini', 'dt_fim',
                      'criado_em', 'criado_por'), r))
            for r in cx.execute(
                'SELECT tabela, referencial, dt_ini, dt_fim, criado_em, '
                '       criado_por FROM conta_referencial '
                ' WHERE conta = ? ORDER BY dt_ini DESC', (conta,))]


# ----------------------------------------------------------------- validacao
def valida_amarracao(cx, conta, referencial, dt_ini='', tabela='',
                     tipo_conta=''):
    """As regras 1, 3, 4 e 5. Devolve a lista de impedimentos.

    tipo_conta permite validar antes de a conta existir -- no proprio
    formulario de cadastro, que e onde o erro custa menos para corrigir.
    """
    erros = []
    if not tipo_conta:
        c = cx.execute('SELECT tipo FROM conta WHERE codigo = ?',
                       (conta,)).fetchone()
        if not c:
            return [f'A conta {conta} não existe.']
        tipo_conta = c[0]

    referencial = (referencial or '').strip()

    # regra 5 -- conta sintetica da empresa nao leva referencial
    if tipo_conta == 'S':
        if referencial:
            erros.append(
                f'A conta {conta} é sintética e não leva conta referencial; '
                'o referencial é das contas analíticas.')
        return erros

    if not referencial:
        # a regra 2 vale na conferencia e na geracao, nao aqui: a conta pode
        # ser cadastrada e amarrada depois
        return erros

    p = perfil(cx)
    tabelas = (tabela,) if tabela else p['tabelas']
    achado = None
    for t in tabelas:
        achado = conta_ref(cx, t, referencial)
        if achado:
            break

    if not achado:
        erros.append(
            f'A conta referencial {referencial} não existe no plano '
            f'{p["regime"]} — {p["segmento"]} '
            f'({" + ".join(p["tabelas"])}).')
        return erros

    # regra 1 -- a conta referencial tem de ser analitica
    if achado['tipo'] != 'A':
        erros.append(
            f'A conta referencial {referencial} — {achado["descricao"]} — é '
            'sintética. A ECF recusa (erro J051): aponte para uma das contas '
            'analíticas abaixo dela.')

    # regra 3 -- natureza compativel
    grupo = conta[:1]
    admitidas = NATUREZA_REF.get(grupo, ())
    if admitidas and achado['natureza'] not in admitidas:
        esperado = ' ou '.join(NOME_NATUREZA.get(n, n) for n in admitidas)
        tem = NOME_NATUREZA.get(achado['natureza'], achado['natureza'])
        erros.append(
            f'Natureza incompatível: a conta {conta} é do grupo {grupo}, que '
            f'exige referencial de {esperado}, mas {referencial} é conta de '
            f'{tem}.')
    elif not admitidas:
        erros.append(
            f'A conta {conta} é do grupo {grupo}, que não tem conta '
            'referencial na ECD nem na ECF.')

    # regra 4 -- vigencia
    if dt_ini and not vigente(achado, dt_ini):
        if achado['dt_fim'] and dt_ini > achado['dt_fim']:
            erros.append(
                f'A conta referencial {referencial} foi extinta em '
                f'{_br(achado["dt_fim"])} e não pode ser usada a partir de '
                f'{_br(dt_ini)}.')
        else:
            erros.append(
                f'A conta referencial {referencial} só passou a existir em '
                f'{_br(achado["dt_ini"])}; não pode ser usada em '
                f'{_br(dt_ini)}.')
    return erros


def _br(iso):
    return f'{iso[8:10]}/{iso[5:7]}/{iso[:4]}' if iso and len(iso) >= 10 else iso


# ------------------------------------------------------------------ gravacao
def grava_amarracao(cx, conta, referencial, dt_ini, tabela=''):
    """Amarra a conta ao referencial a partir de dt_ini.

    Nao sobrescreve o passado: o vinculo que estava em vigor e encerrado no dia
    anterior, de modo que a ECD e a ECF de exercicios ja entregues continuem
    reproduziveis com a amarracao da epoca.
    """
    if not dt_ini or len(dt_ini) != 10:
        raise ErroEscrituracao('Informe a data a partir da qual o vínculo vale.')

    erros = valida_amarracao(cx, conta, referencial, dt_ini, tabela)
    if erros:
        raise ErroEscrituracao(*erros)

    referencial = (referencial or '').strip()
    if not tabela and referencial:
        for t in perfil(cx)['tabelas']:
            if conta_ref(cx, t, referencial):
                tabela = t
                break

    import datetime
    anterior = (datetime.date.fromisoformat(dt_ini)
                - datetime.timedelta(days=1)).isoformat()

    atual = cx.execute("SELECT id, referencial, dt_ini FROM conta_referencial "
                       " WHERE conta = ? AND dt_fim = '' "
                       " ORDER BY dt_ini DESC LIMIT 1", (conta,)).fetchone()
    if atual:
        if atual[1] == referencial:
            return False                      # nada mudou
        if atual[2] >= dt_ini:
            # vinculo comecou na mesma data ou depois: substitui, nao versiona
            cx.execute('DELETE FROM conta_referencial WHERE id = ?',
                       (atual[0],))
        else:
            cx.execute('UPDATE conta_referencial SET dt_fim = ? WHERE id = ?',
                       (anterior, atual[0]))

    if referencial:
        cx.execute('INSERT INTO conta_referencial '
                   '(conta, tabela, referencial, dt_ini, dt_fim, '
                   ' criado_em, criado_por) VALUES (?, ?, ?, ?, \'\', ?, ?)',
                   (conta, tabela, referencial, dt_ini, agora(),
                    config(cx, 'usuario', '')))
    # a coluna antiga segue espelhada, para o que ainda a le
    cx.execute('UPDATE conta SET referencial = ? WHERE codigo = ?',
               (referencial, conta))
    registrar(cx, 'amarrar', 'conta', conta,
              f'{referencial or "(removido)"} desde {_br(dt_ini)}')
    return True


# ---------------------------------------------------------------- conferencia
def conferir(cx, data=''):
    """Passa as seis regras por todo o plano de contas.

    Devolve os problemas agrupados. E o que roda antes de gerar a ECD ou a ECF:
    cada item desta lista e um erro que o PVA apontaria depois.
    """
    p = perfil(cx)
    data = data or f'{config(cx, "exercicio_aberto", "2026")}-12-31'
    achados = {'sem_referencial': [], 'sintetica_com_referencial': [],
               'referencial_sintetico': [], 'natureza_incompativel': [],
               'fora_de_vigencia': [], 'inexistente': []}
    apuracao = []

    contas = cx.execute(
        'SELECT codigo, descricao, tipo FROM conta ORDER BY codigo').fetchall()
    for codigo, descricao, tipo in contas:
        v = amarracao(cx, codigo, data)
        ref = (v or {}).get('ref')

        # regra 5
        if tipo == 'S':
            if v and v['referencial']:
                achados['sintetica_com_referencial'].append(
                    (codigo, descricao, v['referencial']))
            continue

        # regra 2 -- contas do grupo 5 nao tem referencial, e esta certo
        if not NATUREZA_REF.get(codigo[:1], ()):
            continue
        if not v or not v['referencial']:
            if codigo[:1] == GRUPO_APURACAO:
                apuracao.append((codigo, descricao, 'não há linha a apontar'))
            else:
                achados['sem_referencial'].append((codigo, descricao, ''))
            continue
        if not ref:
            achados['inexistente'].append(
                (codigo, descricao, v['referencial']))
            continue
        # regra 1
        if ref['tipo'] != 'A':
            achados['referencial_sintetico'].append(
                (codigo, descricao, v['referencial']))
        # regra 3
        admitidas = NATUREZA_REF.get(codigo[:1], ())
        if ref['natureza'] not in admitidas:
            achados['natureza_incompativel'].append(
                (codigo, descricao,
                 f'{v["referencial"]} é de '
                 f'{NOME_NATUREZA.get(ref["natureza"], ref["natureza"])}'))
        # regra 4
        if not vigente(ref, data):
            achados['fora_de_vigencia'].append(
                (codigo, descricao,
                 f'{v["referencial"]} vigente de {_br(ref["dt_ini"])} '
                 f'a {_br(ref["dt_fim"]) or "hoje"}'))

    # regra 6 -- N contas para 1 referencial e normal; registramos para a tela
    compartilhados = [
        (r[0], r[1]) for r in cx.execute(
            "SELECT referencial, COUNT(*) FROM conta_referencial "
            " WHERE dt_fim = '' AND referencial <> '' "
            " GROUP BY referencial HAVING COUNT(*) > 1 "
            " ORDER BY COUNT(*) DESC, referencial")]

    total = sum(len(v) for v in achados.values())
    return {'perfil': p, 'data': data, 'achados': achados,
            'problemas': total, 'compartilhados': compartilhados,
            'apuracao': apuracao, 'contas': len(contas)}


TITULOS = {
    'sem_referencial': 'Conta analítica sem conta referencial (erro J051)',
    'sintetica_com_referencial': 'Conta sintética com conta referencial',
    'referencial_sintetico': 'Aponta para conta referencial sintética',
    'natureza_incompativel': 'Natureza incompatível',
    'fora_de_vigencia': 'Conta referencial fora de vigência',
    'inexistente': 'Conta referencial inexistente no plano do perfil',
}


def main():
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    data = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        r = conferir(cx, data)
        p = r['perfil']
        print(f'Perfil  : {p["regime"]} — {p["segmento"]} '
              f'({" + ".join(p["tabelas"])})')
        print(f'Em      : {_br(r["data"])}')
        print(f'Contas  : {r["contas"]}')
        print()
        if not r['problemas']:
            print('Nenhum problema de amarração. '
                  'As seis regras passam em todo o plano.')
        else:
            for chave, itens in r['achados'].items():
                if not itens:
                    continue
                print(f'{TITULOS[chave]} — {len(itens)}:')
                for cod, desc, obs in itens[:15]:
                    print(f'  {cod:18} {desc[:40]:40} {obs}')
                if len(itens) > 15:
                    print(f'  ... e mais {len(itens) - 15}')
                print()
        if r['apuracao']:
            print(f'Apuração do resultado, sem amarração e sem erro: '
                  f'{len(r["apuracao"])}')
            for cod, desc, _obs in r['apuracao']:
                print(f'  {cod:18} {desc[:40]}')
            print()
        if r['compartilhados']:
            print(f'Referenciais usados por mais de uma conta: '
                  f'{len(r["compartilhados"])} '
                  f'(normal — a ECD admite)')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
