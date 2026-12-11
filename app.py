#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fiel Contabil — servidor
Servidor local do sistema de escrituracao.

Servidor local sem dependencias externas (somente biblioteca padrao do Python).
Uso:  python3 app.py        depois abra  http://127.0.0.1:8765
"""
import json, os, re, sqlite3, sys, threading, unicodedata, webbrowser

# garante que os modulos ao lado deste arquivo sejam encontrados, qualquer que
# seja o diretorio de onde o sistema for iniciado
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acesso as AC                                                  # noqa: E402
import auditoria as AUD                                              # noqa: E402
import demonstracoes as DEM                                          # noqa: E402
import empresa as EMP                                                # noqa: E402
import escritorio as ESC                                             # noqa: E402
import escrituracao as E                                             # noqa: E402
import participantes as PART                                         # noqa: E402
import referencial as REF                                            # noqa: E402
import rotinas as R                                                  # noqa: E402
import signatarios as SIG                                            # noqa: E402
import usuarios as U                                                 # noqa: E402
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# A versao do sistema. Nao confundir com migrar_tudo.VERSAO_ATUAL, que e a
# versao do ESQUEMA da base -- um contador interno de migracoes.
#
# 0.x enquanto duas coisas nao acontecerem: um arquivo gerado por este
# sistema ser aceito pelo PVA da Receita, e um contador que nao seja o autor
# escriturar um exercicio inteiro nele. Ate la, 1.0 prometeria uma maturidade
# que ninguem verificou -- e em software de contabilidade esse numero e lido
# como "pode escriturar meu cliente com isto".
VERSAO = '0.1.0'

CODIGO = os.path.dirname(os.path.abspath(__file__))

# Onde ficam os DADOS: as bases, a pasta das empresas, os arquivos gerados.
# Por padrao ao lado do programa, que e o que se espera numa instalacao de
# mesa. Em servidor convem separar -- com SISTEMA_DADOS apontando para um
# volume proprio, atualizar o programa nao toca na escrituracao, e o backup
# tem um lugar so para olhar.
BASE = os.path.abspath(os.environ.get('SISTEMA_DADOS') or CODIGO)

# Uma base por empresa: o primeiro argumento aponta qual abrir. Sem argumento,
# abre a base na pasta de dados.
#
# "Argumento" aqui quer dizer argumento POSICIONAL. As opcoes comecam com '-'
# e nao contam -- confundir as duas coisas ja custou um modo escritorio que
# nao subia quando se passava --sem-navegador, que e justamente como ele sobe
# num servidor.
_PEDIDO = next((a for a in sys.argv[1:] if not a.startswith('-')), None)

# O argumento pode ser um arquivo de base OU uma pasta. Pasta vale como
# pasta de dados -- e o mesmo que SISTEMA_DADOS, e e o unico jeito de abrir
# um escritorio sem mexer em variavel de ambiente, que no Windows e pedir
# demais de quem so quer ver o sistema funcionando.
if _PEDIDO and os.path.isdir(_PEDIDO):
    BASE = os.path.abspath(_PEDIDO)
    BASE_PEDIDA = None
else:
    BASE_PEDIDA = _PEDIDO
DB = (os.path.abspath(BASE_PEDIDA) if BASE_PEDIDA
      else os.path.join(BASE, 'contabilidade.db'))
SAIDAS = os.path.join(BASE, 'arquivos-gerados')
PORTA = int(os.environ.get('PORTA', '8765'))
# So quando o sistema esta atras de um proxy reverso o cabecalho de origem
# pode ser acreditado; sem proxy, qualquer um o escreveria.
ATRAS_DE_PROXY = os.environ.get('ATRAS_DE_PROXY', '') == '1'

# Dois modos, e quem instala escolhe:
#
#   empresa      uma contabilidade so, nesta pasta -- quem escritura a
#                propria empresa
#   escritorio   varias empresas, um cadastro de usuarios, a contabilidade
#                de cada cliente em arquivo proprio
#
# O modo era decidido por um arquivo existir, o que e detalhe de
# implementacao e nao escolha de ninguem. Agora, numa instalacao nova, a
# primeira tela pergunta -- e por isso isto virou funcao: muda uma vez, no
# instante da escolha, e nunca mais.
def escritorio_ligado():
    return ESC.existe(BASE) and BASE_PEDIDA is None


def modo_indefinido():
    """Instalacao nova: nao ha base de empresa nem escritorio. Ninguem
    escolheu ainda, e e disso que a primeira tela trata."""
    return (BASE_PEDIDA is None and not ESC.existe(BASE)
            and not E.base_pronta(DB))


# ------------------------------------------------------------ demonstracao
# A demonstracao roda numa pasta propria DENTRO da pasta de dados, e nunca
# sobre ela. Duas razoes, e a segunda e a que importa:
#
#   1. a pasta de trabalho continua limpa, entao sair da demonstracao
#      devolve a instalacao ao estado em que estava;
#   2. a ESCOLHA DE MODO NAO E CONSUMIDA. Quem so quis ver o sistema volta a
#      receber a pergunta "como voce vai usar?" intacta. Se a demonstracao
#      gravasse na pasta de dados, ela responderia essa pergunta no lugar da
#      pessoa -- e a pessoa passaria a escriturar de verdade sobre dados
#      ficticios sem nunca ter decidido isso. E o erro que este desenho
#      existe para impedir: ninguem percebe no dia em que o comete, e
#      aparece na ECD, com CNPJ ficticio no 0000 e signatario ficticio no
#      J930.
PASTA_DEMO = 'demonstracao'
BASE_REAL = BASE          # para onde voltar ao sair da demonstracao
EM_DEMONSTRACAO = False


def _aponta(nova_base, demo):
    """Reaponta a instalacao. DB e SAIDAS derivam de BASE e acompanham."""
    global BASE, DB, SAIDAS, EM_DEMONSTRACAO
    BASE = os.path.abspath(nova_base)
    DB = (os.path.abspath(BASE_PEDIDA) if BASE_PEDIDA
          else os.path.join(BASE, 'contabilidade.db'))
    SAIDAS = os.path.join(BASE, 'arquivos-gerados')
    EM_DEMONSTRACAO = demo


def demonstracao_disponivel():
    """So numa instalacao nova, e so se o gerador existir.

    Oferecer "ver a demonstracao" a quem ja escriturou seria convite a
    confusao: a pessoa tem uma contabilidade de verdade nesta pasta.
    """
    if not modo_indefinido():
        return False
    return os.path.exists(os.path.join(CODIGO, 'exemplo_escritorio.py'))

GRUPOS = {'1': 'Ativo', '2': 'Passivo e Patrimonio Liquido',
          '3': 'Resultado', '4': 'Apuracao do Resultado',
          '5': 'Contas de Compensacao'}


# ------------------------------------------------------------------ dados
def sem_acento(s):
    """Texto sem acentos e em minusculas, para comparacao."""
    if not s:
        return ''
    return ''.join(c for c in unicodedata.normalize('NFD', str(s))
                   if unicodedata.category(c) != 'Mn').lower()


def conectar():
    # factory=E.Conexao para a conexao poder carregar quem esta autenticado;
    # e disso que a trilha de auditoria precisa.
    #
    # timeout: com mais de um usuario, a segunda escrita espera a primeira
    # terminar em vez de falhar na hora. Trinta segundos e muito mais do que
    # qualquer lancamento leva, e evita o "database is locked" que o usuario
    # nao tem como entender nem contornar.
    cx = sqlite3.connect(DB, factory=E.Conexao, timeout=30)
    cx.row_factory = sqlite3.Row
    # o LIKE do SQLite distingue acentos; esta funcao permite ignorá-los,
    # de modo que procurar "seminario" encontre "Seminário"
    cx.create_function('sacento', 1, sem_acento, deterministic=True)
    return cx


def intervalo(cx):
    """Primeiro e ultimo dia dos exercicios cadastrados.

    As consultas que nao recebem data partem daqui, e nao de datas escritas
    no codigo: numa base nova os exercicios sao outros.
    """
    ex = EMP.exercicios(cx)
    if ex:
        return ex[0]['dt_ini'], ex[-1]['dt_fim']
    r = cx.execute('SELECT MIN(data), MAX(data) FROM partida').fetchone()
    if r and r[0]:
        return r[0], r[1]
    import datetime
    a = datetime.date.today().year
    return f'{a}-01-01', f'{a}-12-31'


def filtro_prefixo(campo, cod):
    """Clausula que casa a conta e todas as suas subordinadas."""
    return f'({campo} = ? OR {campo} LIKE ?)', [cod, cod + '.%']


def plano(cx):
    return {r['codigo']: dict(r) for r in cx.execute('SELECT * FROM conta')}


def exercicio_aberto(cx):
    r = cx.execute("SELECT valor FROM config WHERE chave='exercicio_aberto'").fetchone()
    return int(r[0]) if r else 9999


def saldos_analiticos(cx, ate, de=None, so_ano=None):
    """Saldo anterior, debitos, creditos e saldo final por conta analitica.

    Rascunho e lancamento cancelado ficam de fora: so a escrituracao definitiva
    compoe saldo.

    O saldo anterior de um exercicio ja aberto vem da tabela de abertura, e
    nao da soma desde o primeiro lancamento: contas de resultado comecam
    zeradas a cada exercicio, e somar tudo arrastaria o resultado do ano
    anterior para dentro do novo.
    """
    de = de or '0000-01-01'
    sql = """
        SELECT p.conta,
               COALESCE(SUM(CASE WHEN p.data < ? THEN p.debito - p.credito END), 0) ant,
               COALESCE(SUM(CASE WHEN p.data >= ? AND p.data <= ? THEN p.debito END), 0) deb,
               COALESCE(SUM(CASE WHEN p.data >= ? AND p.data <= ? THEN p.credito END), 0) cre
        FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
        WHERE p.data <= ? AND l.estado = 'escriturado'
        GROUP BY p.conta
    """
    cur = cx.execute(sql, (de, de, ate, de, ate, ate))
    saldos = {r['conta']: {'ant': r['ant'], 'deb': r['deb'], 'cre': r['cre']} for r in cur}

    # O criterio e existir abertura para o exercicio consultado, e nao ele estar
    # aberto: um exercicio ja encerrado continua partindo da sua propria abertura.
    ano = int((de if de != '0000-01-01' else ate)[:4])
    if cx.execute('SELECT 1 FROM saldo_abertura WHERE exercicio = ?', (ano,)).fetchone():
        corte = f'{ano}-01-01'
        antes = cx.execute("""
            SELECT p.conta, COALESCE(SUM(p.debito - p.credito), 0) v
            FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
            WHERE p.data < ? AND l.estado = 'escriturado' GROUP BY p.conta
        """, (corte,))
        for r in antes:
            if r['conta'] in saldos:
                saldos[r['conta']]['ant'] -= r['v']
        for r in cx.execute('SELECT conta, valor FROM saldo_abertura WHERE exercicio = ?',
                            (ano,)):
            saldos.setdefault(r['conta'], {'ant': 0.0, 'deb': 0.0, 'cre': 0.0})
            saldos[r['conta']]['ant'] += r['valor']

    return saldos


def consolidar(cx, ate, de=None):
    """Agrega os saldos analiticos para toda a arvore do plano de contas."""
    pc = plano(cx)
    base = saldos_analiticos(cx, ate, de)
    acc = {c: {'ant': 0.0, 'deb': 0.0, 'cre': 0.0} for c in pc}
    for cod, v in base.items():
        partes = cod.split('.')
        for i in range(len(partes), 0, -1):
            chave = '.'.join(partes[:i])
            if chave in acc:
                acc[chave]['ant'] += v['ant']
                acc[chave]['deb'] += v['deb']
                acc[chave]['cre'] += v['cre']
    for cod, v in acc.items():
        v['fim'] = v['ant'] + v['deb'] - v['cre']
        v['mov'] = cod in base
    return pc, acc


# ------------------------------------------------------------------ endpoints
def ep_resumo(cx, q):
    """Os exercícios encadeados.

    A contagem sai dos lançamentos, não de um resumo pré-calculado: assim a
    tela funciona em qualquer base, inclusive na que acabou de ser criada.
    """
    emp = EMP.atual(cx) or {}
    exercicios = []
    for x in EMP.exercicios(cx):
        ano, fim = x['ano'], x['dt_fim']

        def credor(pref):
            return cx.execute(
                'SELECT COALESCE(SUM(credito-debito),0) v FROM partida '
                ' WHERE data <= ? AND (conta = ? OR conta LIKE ?)',
                (fim, pref, pref + '.%')).fetchone()['v']

        ativo = cx.execute(
            "SELECT COALESCE(SUM(debito-credito),0) v FROM partida "
            " WHERE data <= ? AND SUBSTR(conta,1,1) = '1'",
            (fim,)).fetchone()['v']
        n = cx.execute(
            "SELECT COUNT(*) l, (SELECT COUNT(*) FROM partida WHERE ano = ?) p,"
            "       (SELECT COALESCE(SUM(debito),0) FROM partida WHERE ano = ?) m"
            "  FROM lancamento WHERE ano = ? AND situacao <> 'Cancelado'",
            (ano, ano, ano)).fetchone()
        exercicios.append({
            'ano': ano, 'nome': emp.get('nome', ''),
            'cnpj': emp.get('cnpj', ''),
            'dt_ini': x['dt_ini'], 'dt_fim': x['dt_fim'],
            'situacao': x['situacao'], 'transmitida': x['transmitida'],
            'lancamentos': n['l'], 'partidas': n['p'],
            'movimento': round(n['m'], 2),
            'ativo': round(ativo, 2),
            'passivo': round(credor('2.01') + credor('2.02'), 2),
            'pl': round(credor('2.03'), 2),
        })
    tot = cx.execute("""SELECT COUNT(*) l, (SELECT COUNT(*) FROM partida) p,
                               (SELECT COUNT(*) FROM conta) c,
                               (SELECT MIN(data) FROM partida) a,
                               (SELECT MAX(data) FROM partida) b
                        FROM lancamento WHERE situacao <> 'Cancelado'""").fetchone()
    diarios = [dict(r) for r in cx.execute("""
        SELECT diario, COUNT(*) n FROM lancamento WHERE situacao <> 'Cancelado'
        GROUP BY diario ORDER BY n DESC""")]
    return {'exercicios': exercicios, 'totais': dict(tot), 'diarios': diarios}


def ep_plano(cx, q):
    ate = q.get('ate', [intervalo(cx)[1]])[0]
    pc, acc = consolidar(cx, ate)
    saida = []
    for cod in sorted(pc, key=lambda c: [int(p) if p.isdigit() else p for p in c.split('.')]):
        c = pc[cod]
        a = acc[cod]
        if q.get('movimentadas', ['0'])[0] == '1' and abs(a['fim']) < 0.005 and not a['deb'] and not a['cre']:
            continue
        saida.append({'codigo': cod, 'descricao': c['descricao'], 'tipo': c['tipo'],
                      'nivel': c['nivel'], 'sup': c['cod_sup'], 'natureza': c['natureza'],
                      'referencial': c['referencial'],
                      'ativa': c['ativa'] if 'ativa' in c.keys() else 1,
                      'observacao': c['observacao'] if 'observacao' in c.keys() else '',
                      'origem': c['origem'] if 'origem' in c.keys() else '',
                      'saldo': round(a['fim'], 2), 'deb': round(a['deb'], 2),
                      'cre': round(a['cre'], 2)})
    return {'ate': ate, 'contas': saida}


def ep_balancete(cx, q):
    de = q.get('de', [intervalo(cx)[0]])[0]
    ate = q.get('ate', [intervalo(cx)[1]])[0]
    nivel = int(q.get('nivel', ['9'])[0])
    so_mov = q.get('movimentadas', ['1'])[0] == '1'
    pc, acc = consolidar(cx, ate, de)
    linhas = []
    for cod in sorted(pc, key=lambda c: [int(p) if p.isdigit() else p for p in c.split('.')]):
        c, a = pc[cod], acc[cod]
        if c['nivel'] > nivel:
            continue
        if so_mov and abs(a['ant']) < 0.005 and abs(a['deb']) < 0.005 and abs(a['cre']) < 0.005:
            continue
        linhas.append({'codigo': cod, 'descricao': c['descricao'], 'tipo': c['tipo'],
                       'nivel': c['nivel'],
                       'ant': round(a['ant'], 2), 'deb': round(a['deb'], 2),
                       'cre': round(a['cre'], 2), 'fim': round(a['fim'], 2)})
    # totais do periodo: somatorio dos grupos de nivel 1, independente dos filtros de exibicao
    raizes = [c for c in acc if pc[c]['nivel'] == 1]
    tot = {k: round(sum(acc[c][k] for c in raizes), 2) for k in ('ant', 'deb', 'cre', 'fim')}
    return {'de': de, 'ate': ate, 'linhas': linhas, 'totais': tot}


def ep_razao(cx, q):
    cod = q.get('conta', [''])[0].strip()
    de = q.get('de', [intervalo(cx)[0]])[0]
    ate = q.get('ate', [intervalo(cx)[1]])[0]
    if not cod:
        return {'erro': 'informe a conta'}
    cl, par = filtro_prefixo('p.conta', cod)
    # havendo abertura para o exercicio, o saldo anterior parte dela, e nao
    # da soma de tudo o que veio antes
    ano = int(de[:4])
    tem_abertura = bool(cx.execute('SELECT 1 FROM saldo_abertura WHERE exercicio = ?',
                                   (ano,)).fetchone())
    corte = f'{ano}-01-01' if tem_abertura else '0000-01-01'
    ant = cx.execute(f"""SELECT COALESCE(SUM(p.debito-p.credito),0) v FROM partida p
                         JOIN lancamento l ON l.id = p.lancamento_id
                         WHERE {cl} AND p.data < ? AND p.data >= ?
                           AND l.estado = 'escriturado'""",
                     par + [de, corte]).fetchone()['v']
    if tem_abertura:
        cl2, par2 = filtro_prefixo('conta', cod)
        ant += cx.execute(f"""SELECT COALESCE(SUM(valor),0) v FROM saldo_abertura
                              WHERE exercicio = ? AND {cl2}""",
                          [ano] + par2).fetchone()['v']
    cur = cx.execute(f"""
        SELECT p.id, p.data, p.conta, c.descricao conta_nome, p.debito, p.credito,
               COALESCE(l.historico,'') historico, p.texto_ecd, p.referencia,
               p.parceiro, p.diario, l.numero, l.num_ecd, l.id lanc_id, l.estado
        FROM partida p
        JOIN lancamento l ON l.id = p.lancamento_id
        LEFT JOIN conta c ON c.codigo = p.conta
        WHERE {cl} AND p.data >= ? AND p.data <= ?
          AND l.estado = 'escriturado'
        ORDER BY p.data, l.num_ecd, p.id
    """, par + [de, ate])
    saldo = ant
    linhas = []
    for r in cur:
        saldo += r['debito'] - r['credito']
        d = dict(r)
        d['saldo'] = round(saldo, 2)
        linhas.append(d)
    info = cx.execute('SELECT * FROM conta WHERE codigo = ?', (cod,)).fetchone()
    return {'conta': dict(info) if info else {'codigo': cod, 'descricao': ''},
            'de': de, 'ate': ate, 'saldo_anterior': round(ant, 2),
            'saldo_final': round(saldo, 2), 'linhas': linhas}


def ep_diario(cx, q):
    de = q.get('de', [intervalo(cx)[0]])[0]
    ate = q.get('ate', [intervalo(cx)[1]])[0]
    diario = q.get('diario', [''])[0]
    conta = q.get('conta', [''])[0].strip()
    texto = q.get('q', [''])[0].strip()
    vmin = q.get('vmin', [''])[0].strip()
    pagina = max(1, int(q.get('pagina', ['1'])[0]))
    por = 60

    cond = ['l.data >= ?', 'l.data <= ?']
    par = [de, ate]
    if diario:
        cond.append('l.diario = ?'); par.append(diario)
    if conta:
        cl, p2 = filtro_prefixo('p2.conta', conta)
        cond.append(f'EXISTS (SELECT 1 FROM partida p2 WHERE p2.lancamento_id = l.id AND {cl})')
        par += p2
    if texto:
        cond.append("""(sacento(l.historico) LIKE ? OR sacento(l.referencia) LIKE ?
                        OR EXISTS (SELECT 1 FROM partida p3 WHERE p3.lancamento_id = l.id
                                   AND (sacento(p3.texto_ecd) LIKE ?
                                        OR sacento(p3.referencia) LIKE ?
                                        OR sacento(p3.parceiro) LIKE ?)))""")
        par += [f'%{sem_acento(texto)}%'] * 5
    if vmin:
        try:
            cond.append('l.valor >= ?'); par.append(float(vmin.replace(',', '.')))
        except ValueError:
            pass
    where = ' AND '.join(cond)
    total = cx.execute(f'SELECT COUNT(*) n FROM lancamento l WHERE {where}', par).fetchone()['n']
    # no modo livro cada lancamento ocupa mais espaco, entao a pagina e menor
    if q.get('vista', ['lista'])[0] == 'livro':
        por = 20
    cur = cx.execute(f"""
        SELECT l.* , (SELECT COUNT(*) FROM partida p WHERE p.lancamento_id = l.id) n_part
        FROM lancamento l WHERE {where}
        ORDER BY l.data, l.num_ecd, l.id LIMIT ? OFFSET ?
    """, par + [por, (pagina - 1) * por])
    itens = [dict(r) for r in cur]

    # o livro diario mostra cada lancamento com as suas partidas
    if q.get('vista', ['lista'])[0] == 'livro' and itens:
        ids = [i['id'] for i in itens]
        marcas = ','.join('?' * len(ids))
        porlanc = {}
        for r in cx.execute(f"""
                SELECT p.lancamento_id, p.conta, p.debito, p.credito, p.texto_ecd,
                       c.descricao conta_nome
                FROM partida p LEFT JOIN conta c ON c.codigo = p.conta
                WHERE p.lancamento_id IN ({marcas})
                ORDER BY p.debito DESC, p.id""", ids):
            porlanc.setdefault(r['lancamento_id'], []).append(dict(r))
        for i in itens:
            i['partidas'] = porlanc.get(i['id'], [])

    return {'total': total, 'pagina': pagina, 'por_pagina': por, 'itens': itens}


def ep_lancamento(cx, q):
    lid = int(q.get('id', ['0'])[0])
    l = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lid,)).fetchone()
    if not l:
        return {'erro': 'lancamento nao encontrado'}
    partidas = [dict(r) for r in cx.execute("""
        SELECT p.*, c.descricao conta_nome FROM partida p
        LEFT JOIN conta c ON c.codigo = p.conta
        WHERE p.lancamento_id = ? ORDER BY p.debito DESC, p.id""", (lid,))]
    # A tela decide quais botões mostrar a partir daqui: o estado, quem
    # digitou (para não oferecer "autorizar" a quem digitou), se a empresa
    # exige autorização, e o que já recaiu sobre o lançamento.
    origem = None
    if l['retifica_id']:
        o = cx.execute('SELECT id, numero, data FROM lancamento WHERE id = ?',
                       (l['retifica_id'],)).fetchone()
        origem = dict(o) if o else None
    return {'lancamento': dict(l), 'partidas': partidas,
            'retificacoes': [dict(r) for r in E.retificacoes(cx, lid)],
            'retifica': origem,
            'exige_autorizacao': E.exige_autorizacao(cx),
            'usuario': E.quem(cx)}


def ep_demonstracao(cx, q):
    """As demonstrações, calculadas da escrituração.

    Antes isto lia a tabela preenchida com o que as ECDs transmitidas
    traziam, e por isso não existia para exercício nenhum que ainda não
    tivesse sido entregue. Agora vem do mesmo motor que alimenta a ECD.
    """
    tipo = q.get('tipo', ['BP'])[0]
    if tipo not in DEM.TIPOS:
        return {'erro': f'demonstração desconhecida: {tipo}'}

    anos = [e['ano'] for e in EMP.exercicios(cx)] or [intervalo(cx)[1][:4]]
    ano = int(q.get('ano', [str(anos[-1])])[0])
    ini, _ = EMP.periodo(cx, ano)
    ps = DEM.periodos(cx, ano)
    fins = [p[1] for p in ps]
    # Sem periodo pedido, o ultimo que TEM movimento -- nao o ultimo do
    # calendario. Num exercicio em andamento, abrir no quarto trimestre
    # mostra um balanco parado e faz quem olha pensar que o sistema nao
    # calculou nada.
    padrao = fins[-1] if fins else ''
    if fins:
        ultimo = cx.execute(
            "SELECT MAX(p.data) d FROM partida p"
            "  JOIN lancamento l ON l.id = p.lancamento_id"
            " WHERE l.estado = ? AND p.ano = ?",
            (E.ESCRITURADO, ano)).fetchone()
        if ultimo and ultimo['d']:
            comuns = [f for f in fins if f >= ultimo['d']]
            padrao = comuns[0] if comuns else fins[-1]
    dt = q.get('periodo', [padrao])[0]
    de = next((p[0] for p in ps if p[1] == dt), ini)
    zerados = q.get('zerados', ['0'])[0] == '1'

    if tipo == 'BP':
        linhas = DEM.balanco(cx, ano, de, dt, zerados=zerados)
    elif tipo == 'DRE':
        linhas = DEM.resultado(cx, ano, de, dt, inicio_exercicio=ini,
                               zerados=zerados)
    else:
        linhas = DEM.mutacoes(cx, ano, de, dt)

    if q.get('movimentadas', ['0'])[0] == '1':
        linhas = [l for l in linhas
                  if abs(l['vl_ini'] or 0) > 0.005
                  or abs(l['vl_fim'] or 0) > 0.005]

    return {'tipo': tipo, 'nome': DEM.TIPOS[tipo], 'ano': ano, 'periodo': dt,
            'de': de, 'periodos': fins, 'anos': anos, 'linhas': linhas,
            'equacao': DEM.confere_equacao(cx, ano, dt),
            'transmitida': bool(cx.execute(
                'SELECT 1 FROM demonstracao WHERE ano = ? AND tipo = ? '
                ' LIMIT 1', (ano, tipo)).fetchone())}


def ep_busca(cx, q):
    termo = q.get('q', [''])[0].strip()
    if len(termo) < 3:
        return {'itens': [], 'total': 0, 'aviso': 'informe ao menos 3 caracteres'}
    termo_fts = ' '.join(f'"{t}"' for t in re.findall(r'\w+', termo))
    if not termo_fts:
        return {'itens': [], 'total': 0}
    total = cx.execute('SELECT COUNT(*) n FROM busca WHERE busca MATCH ?',
                       (termo_fts,)).fetchone()['n']
    cur = cx.execute("""
        SELECT p.id, p.data, p.conta, c.descricao conta_nome, p.debito, p.credito,
               COALESCE(l.historico,'') historico, p.texto_ecd, p.referencia,
               p.parceiro, p.diario, l.numero, l.id lanc_id
        FROM busca b
        JOIN partida p ON p.id = b.partida_id
        JOIN lancamento l ON l.id = p.lancamento_id
        LEFT JOIN conta c ON c.codigo = p.conta
        WHERE busca MATCH ? ORDER BY p.data DESC LIMIT 300
    """, (termo_fts,))
    return {'itens': [dict(r) for r in cur], 'total': total}


def ep_contas_lista(cx, q):
    cur = cx.execute("""
        SELECT c.codigo, c.descricao, c.tipo, c.nivel,
               (SELECT COUNT(*) FROM partida p WHERE p.conta = c.codigo) n
        FROM conta c ORDER BY c.codigo""")
    return {'contas': [dict(r) for r in cur]}


def ep_exportar(cx, q):
    """Devolve CSV (separador ponto-e-virgula, decimal com virgula, Latin-1)."""
    alvo = q.get('tipo', ['balancete'])[0]
    if alvo == 'cadastro':
        import relatorios as REL
        return REL.cadastro_csv(cx, q.get('alvo', ['plano'])[0])
    if alvo == 'balancete':
        d = ep_balancete(cx, q)
        cab = ['Conta', 'Descricao', 'Tipo', 'Saldo anterior', 'Debitos', 'Creditos', 'Saldo final']
        linhas = [[l['codigo'], l['descricao'], l['tipo'], l['ant'], l['deb'], l['cre'], l['fim']]
                  for l in d['linhas']]
    elif alvo == 'razao':
        d = ep_razao(cx, q)
        cab = ['Data', 'Lancamento', 'Conta', 'Descricao', 'Referencia', 'Historico',
               'Debito', 'Credito', 'Saldo']
        linhas = [[l['data'], l['numero'], l['conta'], l['conta_nome'], l['referencia'],
                   l['historico'], l['debito'], l['credito'], l['saldo']]
                  for l in d['linhas']]
    else:
        # O periodo da tela vale aqui tambem. Antes esta consulta nao tinha
        # WHERE nenhum: quem pedia o CSV de um mes recebia a escrituracao
        # inteira da empresa, sem aviso.
        de = q.get('de', [intervalo(cx)[0]])[0]
        ate = q.get('ate', [intervalo(cx)[1]])[0]
        par = [de, ate]
        filtro = 'p.data >= ? AND p.data <= ?'
        conta = q.get('conta', [''])[0].strip()
        if conta:
            cl, p2 = filtro_prefixo('p.conta', conta)
            filtro += f' AND {cl}'
            par += p2
        diario = q.get('diario', [''])[0].strip()
        if diario:
            filtro += ' AND l.diario = ?'
            par.append(diario)
        cur = cx.execute(f"""
            SELECT p.data, l.numero, l.num_ecd, p.conta, c.descricao,
                   p.referencia, COALESCE(l.historico,''), p.texto_ecd,
                   p.parceiro, p.diario, p.debito, p.credito
            FROM partida p JOIN lancamento l ON l.id = p.lancamento_id
            LEFT JOIN conta c ON c.codigo = p.conta
            WHERE {filtro}
            ORDER BY p.data, l.num_ecd, p.id""", par)
        cab = ['Data', 'Lancamento', 'No ECD', 'Conta', 'Descricao', 'Referencia',
               'Historico', 'Texto na ECD', 'Parceiro', 'Diario', 'Debito', 'Credito']
        linhas = [list(r) for r in cur]

    def cel(v):
        if isinstance(v, float):
            return f'{v:.2f}'.replace('.', ',')
        s = '' if v is None else str(v)
        return '"' + s.replace('"', '""') + '"' if (';' in s or '"' in s) else s

    txt = ';'.join(cab) + '\r\n' + '\r\n'.join(';'.join(cel(v) for v in l) for l in linhas)
    return txt


def ep_notas(cx, q):
    """As notas do exercício, com as peças em que podem ser marcadas."""
    import notas as NT
    anos = [e['ano'] for e in EMP.exercicios(cx)]
    ano = int(q.get('exercicio', [str(anos[-1] if anos else 0)])[0] or 0)
    return {'exercicio': ano, 'exercicios': anos, 'pecas': NT.PECAS,
            'notas': NT.lista(cx, ano) if ano else []}


def ep_fluxos(cx, q):
    """A classificação das contas para a DFC, com a sugestão do sistema."""
    import fluxos as FX
    anos = [e['ano'] for e in EMP.exercicios(cx)]
    ano = int(q.get('exercicio', [str(anos[-1] if anos else 0)])[0] or 0)
    de, ate = (EMP.periodo(cx, ano) if ano else (intervalo(cx)))
    return {'classes': FX.CLASSES, 'exercicio': ano, 'exercicios': anos,
            'contas': FX.sugestoes(cx),
            'pendencias': FX.confere(cx, ano, de, ate) if ano else [],
            'fora_do_padrao': FX.fora_do_padrao(cx)}


def ep_relatorios(cx, q):
    """O que pode ser emitido: demonstrações e cada cadastro."""
    import relatorios as REL
    anos = [e['ano'] for e in EMP.exercicios(cx)]
    ano = int(q.get('exercicio', [str(anos[-1] if anos else 0)])[0] or 0)
    return {'exercicios': anos, 'exercicio': ano,
            'pendencias': REL.confere(cx, ano) if ano else
                          ['Nenhum exercício cadastrado.'],
            'cadastros': [{'alvo': k, 'nome': v['nome'],
                           'registros': len(REL._linhas_cadastro(cx, k))}
                          for k, v in REL.CADASTROS.items()]}


def ep_livros(cx, q):
    """O que falta para fechar cada livro, e os que já foram registrados."""
    import livros as LIV
    de = q.get('de', [intervalo(cx)[0]])[0]
    ate = q.get('ate', [intervalo(cx)[1]])[0]
    return {'de': de, 'ate': ate,
            'tipos': [{'tipo': t, 'nome': v['nome'],
                       'proximo': LIV.proximo_numero(cx, t),
                       'pendencias': LIV.confere(cx, t, de, ate)}
                      for t, v in LIV.TIPOS.items()],
            'emitidos': LIV.emitidos(cx)}


def ep_diarios(cx, q):
    return {'diarios': [dict(r) for r in cx.execute(
        'SELECT * FROM diario WHERE ativo = 1 ORDER BY ordem, codigo')]}


def ep_config(cx, q):
    cfg = {r['chave']: r['valor'] for r in cx.execute('SELECT * FROM config')}
    aberto = int(cfg.get('exercicio_aberto', '2026'))
    rasc = cx.execute("SELECT COUNT(*) n FROM lancamento WHERE estado='rascunho'").fetchone()['n']
    ult = cx.execute("""SELECT MAX(data) d FROM lancamento
                        WHERE estado='escriturado' AND ano >= ?""", (aberto,)).fetchone()['d']
    return {'config': cfg, 'exercicio_aberto': aberto, 'rascunhos': rasc,
            'versao': VERSAO,
            'exercicios': EMP.exercicios(cx),
            # só os que podem ser citados hoje, para a lista do lançamento
            'participantes': [
                {'cod_part': p['cod_part'], 'nome': p['nome']}
                for p in PART.lista(cx, so_ativos=True) if p['relacoes']],
            'ultimo_lancamento': ult,
            'contas_abertura': cx.execute(
                'SELECT COUNT(*) n FROM saldo_abertura WHERE exercicio = ?',
                (aberto,)).fetchone()['n']}


def ep_auditoria(cx, q):
    lim = min(int(q.get('limite', ['200'])[0]), 1000)
    return {'itens': AUD.consulta(cx, de=q.get('de', [''])[0],
                                  ate=q.get('ate', [''])[0],
                                  usuario=q.get('usuario', [''])[0],
                                  operacao=q.get('operacao', [''])[0],
                                  limite=lim),
            'resumo': AUD.resumo(cx), 'corrente': AUD.verifica(cx)}


# ------------------------------------------------------- acesso e referencial
def ep_sessao(cx, q):
    """Quem esta na sessao e o que pode. A interface se monta a partir daqui."""
    u = getattr(cx, 'autenticado', None)
    e = EMP.atual(cx) or {}
    return {'instalado': U.instalado(cx), 'usuario': u, 'versao': VERSAO,
            'empresa_cadastrada': EMP.cadastrada(cx),
            'empresa_nome': e.get('nome', ''),
            'tem_plano': bool(cx.execute(
                'SELECT 1 FROM conta LIMIT 1').fetchone()),
            'periodo': dict(zip(('de', 'ate'), intervalo(cx))),
            'permissoes': U.permissoes(u) if u else [],
            'papeis': {k: {'nome': v['nome'], 'descricao': v['descricao'],
                           'permite': sorted(v['permite'])}
                       for k, v in U.PAPEIS.items()},
            'operacoes': U.OPERACOES}


def ep_participantes(cx, q):
    de, ate = intervalo(cx)
    return {'participantes': PART.lista(cx, data=q.get('data', [''])[0]),
            'relacionamentos': [{'codigo': c, 'descricao': d,
                                 'exterior': ex}
                                for c, d, ex in PART.RELACIONAMENTOS],
            'ufs': sorted(EMP.UF_IBGE), 'uf_ibge': EMP.UF_IBGE,
            'brasil': PART.BRASIL,
            'pendencias': PART.confere(cx, de, ate)}


def ep_empresa(cx, q):
    return {'empresa': EMP.atual(cx) or {},
            'exercicios': EMP.exercicios(cx),
            # só os que podem ser citados hoje, para a lista do lançamento
            'participantes': [
                {'cod_part': p['cod_part'], 'nome': p['nome']}
                for p in PART.lista(cx, so_ativos=True) if p['relacoes']],
            # O desempacotamento aqui ja quebrou uma vez, quando INDICADORES
            # ganhou campos: a tela da empresa passou a devolver 500 e a
            # primeira coisa que um usuario novo abre parava de abrir. Por
            # isso os nomes saem da propria tupla, e nao de uma contagem.
            'indicadores': [{'campo': c, 'leiaute': leiaute, 'rotulo': r,
                             'padrao': p,
                             'opcoes': [{'valor': o, 'descricao': d}
                                        for o, d in (opcoes or [])],
                             'ajuda': a}
                            for c, leiaute, r, p, opcoes, a
                            in EMP.INDICADORES],
            'indicadores_exercicio': [
                {'campo': c, 'leiaute': leiaute, 'rotulo': r, 'padrao': p,
                 'opcoes': [{'valor': o, 'descricao': d}
                            for o, d in (opcoes or [])], 'ajuda': a}
                for c, leiaute, r, p, opcoes, a in EMP.IND_EXERCICIO],
            'ufs': sorted(EMP.UF_IBGE), 'uf_ibge': EMP.UF_IBGE,
            'pendencias': EMP.falta(cx)}


def ep_usuarios(cx, q):
    return {'usuarios': U.lista_usuarios(cx),
            'papeis': {k: v['nome'] for k, v in U.PAPEIS.items()}}


def ep_signatarios(cx, q):
    return {'signatarios': SIG.lista(cx),
            'qualificacoes': SIG.qualificacoes(cx),
            'pendencias': SIG.confere(cx), 'ufs': list(SIG.UF)}


def ep_referencial(cx, q):
    """Busca no plano referencial, para o campo de amarracao."""
    conta = q.get('conta', [''])[0]
    grupo = q.get('grupo', [''])[0] or conta[:1]
    return {'perfil': REF.perfil(cx),
            'contas': REF.busca(cx, q.get('termo', [''])[0], grupo,
                                q.get('data', [''])[0],
                                min(int(q.get('limite', ['60'])[0]), 200)),
            'atual': REF.amarracao(cx, conta) if conta else None,
            'historico': REF.historico(cx, conta) if conta else []}


def ep_referencial_conferir(cx, q):
    r = REF.conferir(cx, q.get('data', [''])[0])
    return {**r, 'titulos': REF.TITULOS}


def ep_perfis(cx, q):
    return {'perfis': REF.perfis(cx), 'atual': REF.perfil(cx)}


ROTAS = {'resumo': ep_resumo, 'plano': ep_plano, 'balancete': ep_balancete,
         'razao': ep_razao, 'diario': ep_diario, 'lancamento': ep_lancamento,
         'demonstracao': ep_demonstracao, 'busca': ep_busca, 'contas': ep_contas_lista,
         'diarios': ep_diarios, 'config': ep_config, 'auditoria': ep_auditoria,
         'sessao': ep_sessao, 'usuarios': ep_usuarios, 'empresa': ep_empresa,
         'participantes': ep_participantes,
         'signatarios': ep_signatarios, 'referencial': ep_referencial, 'livros': ep_livros,
         'relatorios': ep_relatorios, 'fluxos': ep_fluxos,
         'notas': ep_notas,
         'referencial/conferir': ep_referencial_conferir,
         'perfis': ep_perfis}


# ------------------------------------------------------------------ escrita
def ac_lanc_gravar(cx, d):
    lid, num = E.grava_lancamento(cx, d, d.get('id'))
    return {'id': lid, 'numero': num,
            'mensagem': f'Lançamento {num} gravado como rascunho.'
                        if d.get('estado') != E.ESCRITURADO
                        else f'Lançamento {num} escriturado.'}


def ac_lanc_escriturar(cx, d):
    num = E.escritura(cx, int(d['id']))
    return {'numero': num, 'mensagem': f'Lançamento {num} escriturado.'}


def ac_lanc_autorizar(cx, d):
    num = E.autoriza(cx, int(d['id']))
    return {'numero': num,
            'mensagem': f'Lançamento {num} autorizado. Pode ser escriturado.'}


def ac_lanc_devolver(cx, d):
    num = E.devolve(cx, int(d['id']), d.get('motivo', ''))
    return {'numero': num,
            'mensagem': f'Lançamento {num} devolvido para correção.'}


def ac_lanc_duplicar(cx, d):
    nid, num = E.duplica(cx, int(d['id']), d.get('data') or None)
    return {'id': nid, 'numero': num,
            'mensagem': f'Rascunho {num} criado a partir do lançamento.'}


def ac_lanc_transferir(cx, d):
    nid, num = E.transfere(cx, int(d['id']), d.get('trocas') or [],
                           d.get('data') or None, d.get('motivo', ''))
    return {'id': nid, 'numero': num,
            'mensagem': f'Transferência {num} escriturada.'}


def ac_lanc_complementar(cx, d):
    nid, num = E.complementa(cx, int(d['id']), d.get('partidas') or [],
                             d.get('data') or None, d.get('motivo', ''))
    return {'id': nid, 'numero': num,
            'mensagem': f'Complementação {num} escriturada.'}


def ac_lanc_estornar(cx, d):
    nid, num = E.estorna(cx, int(d['id']), d.get('data'), d.get('motivo', ''))
    return {'id': nid, 'numero': num, 'mensagem': f'Estorno {num} escriturado.'}


def ac_lanc_excluir(cx, d):
    num = E.exclui_rascunho(cx, int(d['id']))
    return {'mensagem': f'Rascunho {num} excluído.'}


def ac_conta_gravar(cx, d):
    cod = E.grava_conta(cx, d, d.get('codigo_atual'))
    return {'codigo': cod, 'mensagem': f'Conta {cod} gravada.'}


def ac_conta_ativar(cx, d):
    cod = E.inativa_conta(cx, d['codigo'], bool(d.get('ativa')))
    return {'codigo': cod,
            'mensagem': f'Conta {cod} ' + ('reativada.' if d.get('ativa') else 'inativada.')}


def ac_conta_excluir(cx, d):
    cod = E.exclui_conta(cx, d['codigo'])
    return {'mensagem': f'Conta {cod} excluída.'}


def ac_config(cx, d):
    for k, v in (d.get('valores') or {}).items():
        cx.execute('INSERT INTO config (chave,valor) VALUES (?,?) '
                   'ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor', (k, str(v)))
    E.registrar(cx, 'alterar', 'config', ','.join((d.get('valores') or {}).keys()))
    return {'mensagem': 'Configuração salva.'}


def ep_modelos(cx, q):
    ms = [dict(r) for r in cx.execute('SELECT * FROM modelo ORDER BY ativo DESC, nome')]
    for m in ms:
        m['partidas'] = [dict(r) for r in cx.execute(
            'SELECT * FROM modelo_partida WHERE modelo_id=? ORDER BY ordem, id', (m['id'],))]
    return {'modelos': ms}


def ep_encerramento(cx, q):
    ano = int(q.get('exercicio', [str(exercicio_aberto(cx))])[0])
    return R.apura_encerramento(cx, ano)


def ep_conciliacao(cx, q):
    conta = q.get('conta', [''])[0]
    if not conta:
        contas = [dict(r) for r in cx.execute("""
            SELECT DISTINCT e.conta, c.descricao,
                   COUNT(*) n, SUM(CASE WHEN e.partida_id IS NULL THEN 1 ELSE 0 END) pend
            FROM extrato e LEFT JOIN conta c ON c.codigo = e.conta
            GROUP BY e.conta ORDER BY e.conta""")]
        return {'contas': contas}
    aberto = exercicio_aberto(cx)
    return R.sugere_conciliacao(cx, conta,
                                q.get('de', [f'{aberto}-01-01'])[0],
                                q.get('ate', [f'{aberto}-12-31'])[0])


ROTAS.update({'modelos': ep_modelos, 'encerramento': ep_encerramento,
              'conciliacao': ep_conciliacao})


def ac_modelo_gravar(cx, d):
    mid = R.grava_modelo(cx, d, d.get('id'))
    return {'id': mid, 'mensagem': f'Modelo "{d["nome"]}" gravado.'}


def ac_modelo_excluir(cx, d):
    return {'mensagem': f'Modelo "{R.exclui_modelo(cx, int(d["id"]))}" excluído.'}


def ac_modelo_aplicar(cx, d):
    dados = R.aplica_modelo(cx, int(d['modelo_id']), d)
    lid, num = E.grava_lancamento(cx, dados)
    return {'id': lid, 'numero': num,
            'mensagem': f'{num} gerado a partir do modelo.'}


def ac_encerrar(cx, d):
    r = R.encerra_exercicio(cx, int(d['exercicio']), d.get('data'),
                            bool(d.get('simular')))
    if r.get('simulacao'):
        return {**r, 'mensagem': 'Simulação: nada foi gravado.'}
    return {**r, 'mensagem': f'Exercício de {d["exercicio"]} encerrado. '
                             f'Lançamentos {", ".join(r["lancamentos"])}. '
                             f'Abertura de {r["abertura"]["exercicio"]} gerada com '
                             f'{r["abertura"]["contas"]} contas.'}


def ac_extrato_importar(cx, d):
    r = R.importa_extrato(cx, d['conta'], d.get('texto', ''))
    return {**r, 'mensagem': f'{r["importadas"]} linhas importadas '
                             f'({r["de"]} a {r["ate"]}).'}


def ac_conciliar(cx, d):
    n = R.concilia(cx, d.get('pares') or [])
    return {'mensagem': f'{n} linha(s) conciliada(s).'}


def ac_gerar_ecd(cx, d):
    import gerar_ecd
    ano = int(d['exercicio'])
    nome = f'ECD-{ano}-{config_valor(cx, "empresa_cnpj", "")}.txt'
    destino = os.path.join(SAIDAS, nome)
    os.makedirs(SAIDAS, exist_ok=True)
    r = gerar_ecd.gerar(cx, ano, destino)
    r.pop('texto', None)
    return {**r, 'nome': nome,
            'mensagem': f'Arquivo gerado com {r["linhas"]:,} linhas.'.replace(',', '.')}


def config_valor(cx, chave, padrao=''):
    r = cx.execute('SELECT valor FROM config WHERE chave=?', (chave,)).fetchone()
    return r[0] if r else padrao


def ac_usuario_gravar(cx, d):
    login = U.grava_usuario(cx, d, d.get('login_atual'))
    return {'login': login, 'mensagem': f'Usuário {login} gravado.'}


def ac_usuario_excluir(cx, d):
    U.exclui_usuario(cx, d['login'])
    return {'mensagem': f'Usuário {d["login"]} inativado.'}


def ac_signatario_gravar(cx, d):
    id_ = SIG.grava(cx, d, int(d['id']) if d.get('id') else None)
    return {'id': id_, 'mensagem': f'Signatário {d["nome"]} gravado.',
            'pendencias': SIG.confere(cx)}


def ac_signatario_excluir(cx, d):
    SIG.exclui(cx, int(d['id']))
    return {'mensagem': 'Signatário excluído.',
            'pendencias': SIG.confere(cx)}


def ac_conta_amarrar(cx, d):
    conta = d['conta']
    mudou = REF.grava_amarracao(cx, conta, d.get('referencial', ''),
                                d.get('desde') or
                                f'{E.exercicio_aberto(cx)}-01-01')
    return {'conta': conta,
            'mensagem': (f'Conta {conta} amarrada a {d.get("referencial")}.'
                         if mudou else 'A amarração já era essa.'),
            'atual': REF.amarracao(cx, conta)}


def ac_perfil_fiscal(cx, d):
    p = (d.get('perfil') or '').strip()
    if not cx.execute('SELECT 1 FROM referencial_perfil WHERE perfil = ?',
                      (p,)).fetchone():
        raise E.ErroEscrituracao(f'Perfil fiscal desconhecido: {p}')
    amarradas = cx.execute("SELECT COUNT(*) FROM conta_referencial "
                           " WHERE dt_fim = ''").fetchone()[0]
    if amarradas and not d.get('confirmado'):
        raise E.ErroEscrituracao(
            f'Há {amarradas} contas amarradas ao plano do perfil atual. '
            'Trocar o perfil invalida todas elas, porque os códigos de um '
            'plano não existem no outro. Confirme para prosseguir.')
    anterior = E.config(cx, 'perfil_fiscal', '')
    cx.execute('INSERT INTO config (chave, valor) VALUES (?, ?) '
               'ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor',
               ('perfil_fiscal', p))
    E.registrar(cx, 'alterar', 'config', 'perfil_fiscal', p, anterior)
    return {'mensagem': f'Perfil fiscal alterado para {p}.',
            'perfil': REF.perfil(cx)}


def ac_empresa_gravar(cx, d):
    e = EMP.grava(cx, d)
    return {'mensagem': f'Cadastro de {e["nome"]} gravado.',
            'empresa': e, 'pendencias': EMP.falta(cx)}


def ac_exercicio_gravar(cx, d):
    ano = EMP.grava_exercicio(cx, d)
    return {'mensagem': f'Exercício de {ano} gravado.',
            'exercicios': EMP.exercicios(cx)}


def ac_participante_gravar(cx, d):
    cod = PART.grava(cx, d, d.get('cod_part_atual'))
    return {'cod_part': cod, 'mensagem': f'Participante {cod} gravado.'}


def ac_participante_excluir(cx, d):
    PART.exclui(cx, d['cod_part'])
    return {'mensagem': f'Participante {d["cod_part"]} excluído.'}


def ac_relacao_gravar(cx, d):
    PART.grava_relacao(cx, d['cod_part'], d,
                       int(d['id']) if d.get('id') else None)
    return {'mensagem': 'Relacionamento gravado.',
            'relacoes': PART.relacoes(cx, d['cod_part'])}


def ac_relacao_excluir(cx, d):
    PART.exclui_relacao(cx, int(d['id']))
    return {'mensagem': 'Relacionamento excluído.'}


def ac_livro_registrar(cx, d):
    """Guarda o livro emitido: tipo, numero de ordem, periodo e folhas.

    O numero de folhas vem da tela, que o le do proprio documento depois de
    ele se paginar. Nao ha como saber antes: a quebra depende da fonte e da
    largura do papel, e um termo que declara folha a menos e um documento
    errado indo para a Junta.
    """
    import livros as LIV
    LIV.prepara(cx)          # base antiga ainda não tem a tabela
    tipo = (d.get('tipo') or '').strip()
    if tipo not in LIV.TIPOS:
        raise E.ErroEscrituracao(f'Tipo de livro desconhecido: {tipo}.')
    de, ate = (d.get('de') or '').strip(), (d.get('ate') or '').strip()
    faltas = LIV.confere(cx, tipo, de, ate)
    if faltas:
        raise E.ErroEscrituracao(*faltas)
    ordem = int(d.get('numero_ordem') or LIV.proximo_numero(cx, tipo))
    if cx.execute('SELECT 1 FROM livro WHERE tipo = ? AND numero_ordem = ?',
                  (tipo, ordem)).fetchone():
        raise E.ErroEscrituracao(
            f'Já existe {LIV.TIPOS[tipo]["nome"]} com número de ordem '
            f'{ordem}. O número é sequencial e não se repete.')
    folhas = int(d.get('folhas') or 0)
    n = cx.execute(
        "SELECT COUNT(*) n FROM lancamento WHERE estado = 'escriturado'"
        '  AND data >= ? AND data <= ?', (de, ate)).fetchone()['n']
    cx.execute(
        'INSERT INTO livro (tipo, numero_ordem, dt_ini, dt_fim, folhas,'
        ' lancamentos, emitido_em, emitido_por, observacao)'
        ' VALUES (?,?,?,?,?,?,?,?,?)',
        (tipo, ordem, de, ate, folhas, n, E.agora(),
         getattr(cx, 'usuario', '') or '', (d.get('observacao') or '').strip()))
    E.registrar(cx, 'gravar', 'livro', f'{tipo}/{ordem}',
                f'{de} a {ate}, {folhas} folhas, {n} lançamentos')
    return {'mensagem': f'{LIV.TIPOS[tipo]["nome"]} nº {ordem} registrado.',
            'numero_ordem': ordem}


def ac_fluxo_classificar(cx, d):
    """Marca uma conta, ou aplica a sugestão a todas as não marcadas."""
    import fluxos as FX
    if d.get('aplicar_sugestoes'):
        n = FX.aplica_sugestoes(cx, so_vazias=not d.get('inclusive_marcadas'))
        return {'mensagem': f'{n} conta(s) classificadas pela sugestão. '
                            'Confira antes de emitir a demonstração.',
                'contas': n}
    FX.classifica(cx, (d.get('codigo') or '').strip(),
                  (d.get('fluxo') or '').strip(),
                  d.get('sem_caixa'))
    return {'mensagem': f'Conta {d.get("codigo")} classificada.'}


def ac_nota_gravar(cx, d):
    import notas as NT
    r = NT.grava(cx, d, int(d['id']) if d.get('id') else None)
    return {'mensagem': f'Nota {r["numero"]} gravada.', **r}


def ac_nota_excluir(cx, d):
    import notas as NT
    return NT.exclui(cx, int(d['id']))


def ac_nota_mover(cx, d):
    import notas as NT
    r = NT.move(cx, int(d['id']), int(d['para']))
    return {'mensagem': f'Nota movida para a posição {r["numero"]}.', **r}


ACOES = {'lancamento/gravar': ac_lanc_gravar,
         'participante/gravar': ac_participante_gravar,
         'participante/excluir': ac_participante_excluir,
         'relacao/gravar': ac_relacao_gravar,
         'relacao/excluir': ac_relacao_excluir,
         'empresa/gravar': ac_empresa_gravar,
         'exercicio/gravar': ac_exercicio_gravar,
         'usuario/gravar': ac_usuario_gravar,
         'usuario/excluir': ac_usuario_excluir,
         'signatario/gravar': ac_signatario_gravar,
         'signatario/excluir': ac_signatario_excluir,
         'conta/amarrar': ac_conta_amarrar,
         'perfil/fiscal': ac_perfil_fiscal,
         'modelo/gravar': ac_modelo_gravar,
         'modelo/excluir': ac_modelo_excluir,
         'modelo/aplicar': ac_modelo_aplicar,
         'exercicio/encerrar': ac_encerrar,
         'extrato/importar': ac_extrato_importar,
         'extrato/conciliar': ac_conciliar,
         'ecd/gerar': ac_gerar_ecd,
         'lancamento/escriturar': ac_lanc_escriturar,
         'lancamento/autorizar': ac_lanc_autorizar,
         'lancamento/devolver': ac_lanc_devolver,
         'lancamento/duplicar': ac_lanc_duplicar,
         'lancamento/estornar': ac_lanc_estornar,
         'lancamento/transferir': ac_lanc_transferir,
         'lancamento/complementar': ac_lanc_complementar,
         'lancamento/excluir': ac_lanc_excluir,
         'conta/gravar': ac_conta_gravar,
         'conta/ativar': ac_conta_ativar,
         'conta/excluir': ac_conta_excluir,
         'config/salvar': ac_config,
         'livro/registrar': ac_livro_registrar,
         'fluxo/classificar': ac_fluxo_classificar,
         'nota/gravar': ac_nota_gravar,
         'nota/excluir': ac_nota_excluir,
         'nota/mover': ac_nota_mover}

# Acoes que so fazem sentido numa instalacao de empresa unica. No modo
# escritorio o cadastro de usuarios e do escritorio, e gravar na base da
# empresa criaria um usuario que nao entra em lugar nenhum.
SO_MODO_EMPRESA = {'usuario/gravar', 'usuario/excluir'}

# Qual permissao cada acao exige. Uma acao que nao aparece aqui e recusada:
# esquecer de declarar fecha a porta, nao abre.
PERMISSAO_ACAO = {
    'lancamento/gravar': 'lancar',
    'lancamento/excluir': 'lancar',
    'lancamento/escriturar': 'escriturar',
    'lancamento/autorizar': 'autorizar',
    'lancamento/devolver': 'autorizar',
    'lancamento/duplicar': 'lancar',
    'lancamento/estornar': 'estornar',
    'lancamento/transferir': 'estornar',
    'lancamento/complementar': 'estornar',
    'conta/gravar': 'plano',
    'conta/ativar': 'plano',
    'conta/excluir': 'plano',
    'conta/amarrar': 'amarrar',
    'perfil/fiscal': 'configurar',
    'modelo/gravar': 'modelo',
    'modelo/excluir': 'modelo',
    'modelo/aplicar': 'lancar',
    'exercicio/encerrar': 'encerrar',
    'extrato/importar': 'conciliar',
    'extrato/conciliar': 'conciliar',
    'ecd/gerar': 'gerar',
    'config/salvar': 'configurar',
    'empresa/gravar': 'configurar',
    'participante/gravar': 'configurar',
    'participante/excluir': 'configurar',
    'relacao/gravar': 'configurar',
    'relacao/excluir': 'configurar',
    'exercicio/gravar': 'configurar',
    'livro/registrar': 'gerar',
    'fluxo/classificar': 'plano',
    'nota/gravar': 'gerar',
    'nota/excluir': 'gerar',
    'nota/mover': 'gerar',
    'usuario/gravar': 'usuario',
    'usuario/excluir': 'usuario',
    'signatario/gravar': 'signatario',
    'signatario/excluir': 'signatario',
}

# As consultas pedem 'consultar', fora destas, que servem a propria tela de
# acesso e so revelam o que o usuario ja sabe de si.
PERMISSAO_ROTA = {
    'sessao': None,
    'usuarios': 'usuario',
    'livros': 'consultar',
    'relatorios': 'consultar',
    'fluxos': 'consultar',
    'notas': 'consultar',
    'signatarios': 'signatario',
    'auditoria': 'configurar',
    'referencial': 'consultar',
    'referencial/conferir': 'consultar',
    'perfis': 'consultar',
    'empresa': 'consultar',
    'participantes': 'consultar',
}


# ----------------------------------------------------- rotas do escritorio
# Estas nao tocam a contabilidade de empresa nenhuma: respondem sobre o
# escritorio, os usuarios e quem alcanca o que. Por isso vivem fora do
# caminho que abre base de empresa.
ROTAS_ESCRITORIO = {'escritorio', 'escritorio/empresas',
                    'escritorio/usuarios', 'escritorio/acessos'}
ACOES_ESCRITORIO = {'escritorio/dados', 'escritorio/empresa',
                    'escritorio/usuario', 'escritorio/vincular',
                    'escritorio/desvincular', 'escritorio/abrir',
                    'escritorio/fechar', 'escritorio/modo',
                    'escritorio/sair-demonstracao'}

# O que cada uma exige do papel NO ESCRITORIO (nao numa empresa).
PERMISSAO_ESCRITORIO = {
    'escritorio': None,                  # quem sou eu e o que alcanco
    'escritorio/abrir': None,            # abrir e conferido em acesso.py
    'escritorio/fechar': None,           # fechar nao precisa de permissao
    'escritorio/modo': None,             # a escolha vem antes de haver usuario
    'escritorio/sair-demonstracao': None,   # sair nao exige estar dentro
    'escritorio/empresas': 'usuario',
    'escritorio/usuarios': 'usuario',
    'escritorio/acessos': 'usuario',
    'escritorio/dados': 'usuario',
    'escritorio/empresa': 'usuario',
    'escritorio/usuario': 'usuario',
    'escritorio/vincular': 'usuario',
    'escritorio/desvincular': 'usuario',
}


# ------------------------------------------------------------------ servidor
COOKIE = 'escrituracao'


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------------------- sessao
    def _token(self):
        bruto = self.headers.get('Cookie') or ''
        ck = SimpleCookie()
        try:
            ck.load(bruto)
        except Exception:                                 # noqa: BLE001
            return ''
        m = ck.get(COOKIE)
        return m.value if m else ''

    def _autentica(self, cx):
        """Carrega a sessao na conexao. Devolve o usuario, ou None."""
        u = U.sessao(cx, self._token())
        cx.autenticado = u
        return u

    def _origem(self):
        """De onde veio a requisicao, para o limite de tentativas.

        Atras de um proxy reverso o endereco real vem no cabecalho; sem proxy,
        ele nao existe e vale o da conexao. CONFIAR no cabecalho sem proxy
        seria entregar o limite ao atacante, que o escolheria a cada tentativa
        -- por isso ele so e lido quando a configuracao diz que ha um proxy.
        """
        if ATRAS_DE_PROXY:
            frente = (self.headers.get('X-Forwarded-For') or '').split(',')
            if frente and frente[0].strip():
                return frente[0].strip()[:120]
        return (self.client_address[0] if self.client_address else '')[:120]

    def _contexto(self):
        """A conexao com que esta requisicao trabalha, e com que permissao.

        No modo empresa devolve (None, base, usuario, papel_do_usuario).
        No modo escritorio devolve (central, base_da_empresa, usuario, papel
        NAQUELA empresa) -- e o papel vem de acesso.abre_empresa, que e quem
        confere o vinculo. Nenhum outro caminho do servidor abre uma base de
        empresa.
        """
        if not escritorio_ligado():
            cx = conectar()
            u = self._autentica(cx)
            return None, cx, u, (u or {}).get('papel')

        central = ESC.abre(BASE)
        u = U.sessao(central, self._token())
        central.autenticado = u
        if not u:
            return central, None, None, None
        emp_id = ESC.empresa_da_sessao(central, self._token())
        if not emp_id:
            return central, None, u, None
        try:
            cx, emp, papel = AC.abre_empresa(central, u['login'], emp_id,
                                             self._origem(), BASE)
        except E.ErroEscrituracao:
            # vinculo retirado enquanto a sessao estava aberta
            with central:
                ESC.define_empresa(central, self._token(), None)
            return central, None, u, None
        cx.autenticado = u
        cx.empresa_aberta = emp
        # o papel NAQUELA empresa, que e o que vale para permissao: quem e
        # contador no escritorio pode ser apenas consulta nesta empresa
        cx.papel_aqui = papel
        return central, cx, u, papel

    def _nega(self, mensagem, codigo=401):
        return self._envia(json.dumps({'erro': mensagem, 'autenticar': True},
                                      ensure_ascii=False), codigo=codigo)

    def _envia(self, corpo, tipo='application/json; charset=utf-8', codigo=200, extra=None):
        if isinstance(corpo, str):
            corpo = corpo.encode('utf-8')
        self.send_response(codigo)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(corpo)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)
        # Devolve True de proposito. Quem monta uma resposta de recusa e a
        # passa adiante como valor -- _central faz isso -- precisa que ela
        # seja verdadeira: com None, o 'if erro:' de quem chama nao dispara e
        # a requisicao segue depois de ja ter sido respondida.
        return True

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        rota = u.path.strip('/')

        if rota in ('', 'index.html'):
            with open(os.path.join(CODIGO, 'interface.html'),
                      encoding='utf-8') as fh:
                return self._envia(fh.read(), 'text/html; charset=utf-8')

        if rota.startswith('arquivos/'):
            nome = os.path.basename(rota[9:])
            caminho = os.path.join(SAIDAS, nome)
            if not os.path.isfile(caminho):
                return self._envia('arquivo não encontrado', 'text/plain; charset=utf-8', 404)
            with open(caminho, 'rb') as fh:
                return self._envia(fh.read(), 'text/plain; charset=iso-8859-1',
                                   extra={'Content-Disposition':
                                          f'attachment; filename="{nome}"'})

        if rota == 'api/livro':
            # Devolve o documento inteiro, em HTML, para abrir numa aba e
            # imprimir ou salvar em PDF. Nao e JSON porque nao e dado: e o
            # instrumento fechado que vai assinado para a Junta.
            central, cx, u, papel = self._contexto()
            try:
                if not u or cx is None or not AC.pode(papel, 'consultar'):
                    return self._nega('Entre no sistema para gerar o livro.')
                import livros as LIV
                tipo = q.get('tipo', ['diario'])[0]
                de = q.get('de', [intervalo(cx)[0]])[0]
                ate = q.get('ate', [intervalo(cx)[1]])[0]
                faltas = LIV.confere(cx, tipo, de, ate)
                if faltas:
                    return self._envia(
                        json.dumps({'erro': 'O livro ainda não pode ser '
                                            'fechado.', 'erros': faltas},
                                   ensure_ascii=False), codigo=422)
                ordem = q.get('ordem', [''])[0]
                html, _ = LIV.monta(cx, tipo, de, ate,
                                    int(ordem) if ordem.isdigit() else None)
            except E.ErroEscrituracao as e:
                return self._envia(json.dumps({'erro': str(e),
                                               'erros': e.erros},
                                              ensure_ascii=False), codigo=422)
            finally:
                if cx is not None:
                    cx.close()
                if central is not None:
                    central.close()
            return self._envia(html.encode('utf-8'),
                               'text/html; charset=utf-8')

        if rota == 'api/documento':
            # Demonstrações e relatórios de cadastro, no mesmo papel dos
            # livros. Devolve HTML porque é documento, não dado.
            central, cx, u, papel = self._contexto()
            try:
                if not u or cx is None or not AC.pode(papel, 'consultar'):
                    return self._nega('Entre no sistema para gerar o '
                                      'documento.')
                import relatorios as REL
                doc = q.get('doc', ['cadastro'])[0]
                if doc == 'demonstracoes':
                    ano = int(q.get('exercicio',
                                    [str(intervalo(cx)[1][:4])])[0])
                    faltas = REL.confere(cx, ano)
                    if faltas:
                        return self._envia(json.dumps(
                            {'erro': 'As demonstrações ainda não podem ser '
                                     'emitidas.', 'erros': faltas},
                            ensure_ascii=False), codigo=422)
                    html, _ = REL.demonstracoes(
                        cx, ano, q.get('notas', [''])[0])
                else:
                    html, _ = REL.cadastro(cx, q.get('alvo', ['plano'])[0])
            except E.ErroEscrituracao as e:
                return self._envia(json.dumps({'erro': str(e),
                                               'erros': e.erros},
                                              ensure_ascii=False), codigo=422)
            finally:
                if cx is not None:
                    cx.close()
                if central is not None:
                    central.close()
            return self._envia(html.encode('utf-8'),
                               'text/html; charset=utf-8')

        if rota == 'api/exportar':
            central, cx, u, papel = self._contexto()
            try:
                if not u or cx is None or not AC.pode(papel, 'consultar'):
                    return self._nega('Entre no sistema para exportar.')
                csv = ep_exportar(cx, q)
            finally:
                if cx is not None:
                    cx.close()
                if central is not None:
                    central.close()
            nome = q.get('tipo', ['dados'])[0]
            return self._envia(csv.encode('latin-1', 'replace'), 'text/csv; charset=iso-8859-1',
                               extra={'Content-Disposition': f'attachment; filename="{nome}.csv"'})

        if rota.startswith('api/'):
            alvo = rota[4:]
            if alvo in ROTAS_ESCRITORIO:
                return self._escritorio_get(alvo, q)
            fn = ROTAS.get(alvo)
            if not fn:
                return self._envia(json.dumps({'erro': 'rota desconhecida'}), codigo=404)
            central, cx, u, papel = self._contexto()
            try:
                # rota declarada com None e publica; qualquer outra precisa de
                # sessao e da permissao declarada, 'consultar' por omissao
                precisa = PERMISSAO_ROTA.get(alvo, 'consultar')
                if precisa is not None:
                    if not u:
                        return self._nega('Entre no sistema para continuar.')
                    if cx is None:
                        return self._nega('Escolha a empresa.', 409)
                    if not AC.pode(papel, precisa):
                        return self._nega(
                            f'O papel {U.PAPEIS[papel]["nome"]} não '
                            f'permite: {U.OPERACOES[precisa].lower()}.', 403)
                if cx is None:
                    return self._nega('Escolha a empresa.', 409)
                dados = fn(cx, q)
            except E.ErroEscrituracao as e:
                dados = {'erro': str(e), 'erros': e.erros}
            except Exception as e:                       # noqa: BLE001
                dados = {'erro': f'{type(e).__name__}: {e}'}
            finally:
                if cx is not None:
                    cx.close()
                if central is not None:
                    central.close()
            return self._envia(json.dumps(dados, ensure_ascii=False, default=float))

        return self._envia('nao encontrado', 'text/plain; charset=utf-8', 404)

    def do_POST(self):
        """Toda escrita passa por aqui, em transacao: ou grava tudo, ou nada."""
        rota = urlparse(self.path).path.strip('/')
        if not rota.startswith('api/'):
            return self._envia(json.dumps({'erro': 'rota desconhecida'}), codigo=404)
        alvo = rota[4:]

        try:
            tam = int(self.headers.get('Content-Length') or 0)
            dados = json.loads(self.rfile.read(tam) or b'{}')
        except (ValueError, json.JSONDecodeError):
            return self._envia(json.dumps({'erro': 'dados inválidos'}), codigo=400)

        if alvo in ('sessao/entrar', 'sessao/sair', 'sessao/instalar'):
            return self._acesso(alvo, dados)

        if alvo in ACOES_ESCRITORIO:
            return self._escritorio_post(alvo, dados)

        fn = ACOES.get(alvo)
        if not fn:
            return self._envia(json.dumps({'erro': 'ação desconhecida'}), codigo=404)

        # No modo escritorio quem entra no sistema e conferido contra a base
        # central, nao contra a base da empresa. Um usuario gravado aqui
        # ficaria na base da empresa sem conseguir entrar nunca, e quem o
        # criou concluiria que errou a senha. A acao e recusada dizendo onde
        # se faz -- na interface e aqui, porque a interface nao e a regra.
        if escritorio_ligado() and alvo in SO_MODO_EMPRESA:
            return self._nega(
                'Neste sistema os usuários são do escritório, e é lá que se '
                'cadastram: Escritório, aba Usuários. Um usuário criado na '
                'empresa não conseguiria entrar.', 409)

        central, cx, u, papel = self._contexto()
        try:
            if not u:
                return self._nega('Entre no sistema para continuar.')
            if cx is None:
                return self._nega('Escolha a empresa.', 409)
            precisa = PERMISSAO_ACAO.get(alvo)
            if precisa is None:
                # acao sem permissao declarada nao passa: a omissao fecha
                return self._nega('Esta ação não tem permissão declarada e '
                                  'por isso foi recusada.', 403)
            AC.exige(papel, precisa,
                     (getattr(cx, 'empresa_aberta', None) or {}).get('apelido', ''))
            cx.execute('BEGIN IMMEDIATE')
            r = fn(cx, dados)
            cx.commit()
            return self._envia(json.dumps(r, ensure_ascii=False, default=float))
        except E.ErroEscrituracao as e:
            if cx is not None:
                cx.rollback()
            codigo = 403 if isinstance(e, AC.SemAcesso) else 422
            return self._envia(json.dumps({'erro': str(e), 'erros': e.erros},
                                          ensure_ascii=False), codigo=codigo)
        except Exception as e:                            # noqa: BLE001
            if cx is not None:
                cx.rollback()
            return self._envia(json.dumps({'erro': f'{type(e).__name__}: {e}'},
                                          ensure_ascii=False), codigo=500)
        finally:
            if cx is not None:
                cx.close()
            if central is not None:
                central.close()

    def _central(self, alvo):
        """Abre a central e confere a permissao de escritorio. (cx, usuario)."""
        central = ESC.abre(BASE)
        u = U.sessao(central, self._token())
        central.autenticado = u
        precisa = PERMISSAO_ESCRITORIO.get(alvo, 'usuario')
        if precisa is not None:
            if not u:
                central.close()
                return None, None, self._nega('Entre no sistema para continuar.')
            if not U.pode(u, precisa):
                central.close()
                return None, None, self._nega(
                    'Somente o administrador do escritório pode fazer isso.',
                    403)
        return central, u, None

    def _escritorio_get(self, alvo, q):
        if not escritorio_ligado():
            # A tela pergunta por aqui em que modo o sistema esta; responder
            # com erro deixaria a duvida parecendo falha. As demais rotas do
            # escritorio simplesmente nao existem neste modo.
            if alvo == 'escritorio':
                return self._envia(json.dumps(
                    {'modo': 'indefinido' if modo_indefinido() else 'empresa',
                     'pode_demonstrar': demonstracao_disponivel()}))
            return self._envia(json.dumps(
                {'erro': 'Esta instalação não atende várias empresas.'}),
                codigo=404)
        central, u, erro = self._central(alvo)
        if erro or central is None:      # a recusa ja foi respondida
            return erro
        try:
            if alvo == 'escritorio':
                emp_id = (ESC.empresa_da_sessao(central, self._token())
                          if u else None)
                aberta = ESC.empresa(central, emp_id) if emp_id else None
                papel_emp = (ESC.papel_na_empresa(central, u['login'], emp_id)
                             if u and emp_id else None)
                d = {'escritorio': ESC.dados(central),
                     'instalado': ESC.instalado(central),
                     # a interface mostra faixa permanente com isto: quem
                     # abrir o sistema dias depois precisa ver na primeira
                     # olhada que aquilo nao e a contabilidade dele
                     'demonstracao': EM_DEMONSTRACAO,
                     'usuario': u,
                     'minhas_empresas': (ESC.empresas_do_usuario(
                         central, u['login']) if u else []),
                     'empresa_aberta': aberta, 'papel_empresa': papel_emp,
                     'permissoes': (U.permissoes({'papel': papel_emp})
                                    if papel_emp else []),
                     'papeis': {k: {'nome': v['nome'],
                                    'descricao': v['descricao'],
                                    'permite': sorted(v['permite'])}
                                for k, v in U.PAPEIS.items()},
                     'operacoes': U.OPERACOES,
                     'administra': bool(u and U.pode(u, 'usuario'))}
            elif alvo == 'escritorio/empresas':
                d = {'empresas': [dict(e, usuarios=len(ESC.vinculos(
                        central, empresa_id=e['id'])))
                        for e in ESC.empresas(central)],
                     'pasta': os.path.basename(ESC.pasta_empresas(BASE))}
            elif alvo == 'escritorio/usuarios':
                d = {'usuarios': [dict(x, empresas=ESC.empresas_do_usuario(
                        central, x['login']))
                        for x in U.lista_usuarios(central)],
                     'papeis': {k: v['nome'] for k, v in U.PAPEIS.items()},
                     'vinculos': ESC.vinculos(central)}
            else:
                d = {'acessos': ESC.acessos(
                    central, min(int(q.get('limite', ['200'])[0]), 1000))}
        except E.ErroEscrituracao as e:
            d = {'erro': str(e), 'erros': e.erros}
        except Exception as e:                            # noqa: BLE001
            d = {'erro': f'{type(e).__name__}: {e}'}
        finally:
            central.close()
        return self._envia(json.dumps(d, ensure_ascii=False, default=float))

    def _escritorio_post(self, alvo, d):
        if alvo == 'escritorio/sair-demonstracao':
            # Volta a pasta de trabalho, que continua como estava: a
            # pergunta do modo reaparece inteira. A pasta da demonstracao
            # fica no disco de proposito -- apagar dado e irreversivel, e
            # nenhum clique de "sair" deveria fazer isso por conta propria.
            if not EM_DEMONSTRACAO:
                return self._nega('Não há demonstração aberta.', 409)
            _aponta(BASE_REAL, demo=False)
            return self._envia(json.dumps(
                {'modo': 'indefinido',
                 'mensagem': 'Demonstração encerrada. A pasta '
                             f'{PASTA_DEMO}/ continua no disco; apague-a '
                             'quando quiser.'}, ensure_ascii=False),
                extra={'Set-Cookie': f'{COOKIE}=; Path=/; HttpOnly; '
                                     'SameSite=Strict; Max-Age=0'})

        if alvo == 'escritorio/modo' and modo_indefinido():
            try:
                if d.get('modo') == 'demonstracao':
                    if not demonstracao_disponivel():
                        return self._nega(
                            'A demonstração não está disponível nesta '
                            'instalação.', 404)
                    import exemplo_escritorio as DEMO
                    pasta = os.path.join(BASE_REAL, PASTA_DEMO)
                    if not ESC.existe(pasta):
                        DEMO.cria(pasta, forcar=True)
                    _aponta(pasta, demo=True)
                    r = {'modo': 'escritorio', 'demonstracao': True,
                         'entrar': [{'login': u[0], 'nome': u[1],
                                     'papel': u[2], 'alcance': u[3]}
                                    for u in DEMO.USUARIOS],
                         'senha': DEMO.SENHA,
                         'mensagem': 'Demonstração pronta.'}
                elif d.get('modo') == 'escritorio':
                    ESC.abre(BASE, criar=True).close()
                    r = {'modo': 'escritorio', 'mensagem': 'Escritório criado.'}
                else:
                    import nova_empresa
                    nova_empresa.cria(DB)
                    r = {'modo': 'empresa', 'mensagem': 'Base criada.'}
            except Exception as e:                        # noqa: BLE001
                return self._envia(json.dumps(
                    {'erro': f'{type(e).__name__}: {e}'},
                    ensure_ascii=False), codigo=500)
            return self._envia(json.dumps(r, ensure_ascii=False))
        if not escritorio_ligado():
            return self._envia(json.dumps(
                {'erro': 'Esta instalação não atende várias empresas.'}),
                codigo=404)
        central, u, erro = self._central(alvo)
        if erro or central is None:      # a recusa ja foi respondida
            return erro
        try:
            central.execute('BEGIN IMMEDIATE')
            if alvo == 'escritorio/abrir':
                if not u:
                    raise E.ErroEscrituracao('Entre no sistema para continuar.')
                emp_id = int(d.get('empresa_id') or 0)
                # a conferencia esta aqui, e e a unica que importa
                cx, emp, papel = AC.abre_empresa(
                    central, u['login'], emp_id, self._origem(), BASE)
                cx.close()
                ESC.define_empresa(central, self._token(), emp_id)
                ESC.registra_acesso(central, u['login'], emp_id,
                                    self._origem(), True,
                                    'abriu a contabilidade')
                r = {'mensagem': f'{emp["apelido"]} aberta.',
                     'empresa': emp, 'papel': papel,
                     'permissoes': U.permissoes({'papel': papel})}
            elif alvo == 'escritorio/fechar':
                # Largar a empresa aberta nao e "abrir a empresa zero": e
                # acao propria, e sem ela trocar de cliente significaria
                # pedir uma abertura que vai ser recusada.
                if not u:
                    raise E.ErroEscrituracao('Entre no sistema para continuar.')
                ESC.define_empresa(central, self._token(), None)
                r = {'mensagem': 'Empresa fechada.'}
            elif alvo == 'escritorio/dados':
                ESC.grava_dados(central, d)
                r = {'mensagem': 'Cadastro do escritório gravado.'}
            elif alvo == 'escritorio/empresa':
                eid = ESC.grava_empresa(central, d,
                                        int(d['id']) if d.get('id') else None,
                                        u['login'] if u else '')
                central.commit()      # a base nova demora; nao segurar
                _, nova = AC.prepara_empresa(central, eid, BASE)
                central.execute('BEGIN IMMEDIATE')
                r = {'id': eid,
                     'mensagem': f'Empresa {d["apelido"]} gravada'
                                 + (' e base criada.' if nova else '.')}
            elif alvo == 'escritorio/usuario':
                login = U.grava_usuario(central, d, d.get('login_atual'))
                r = {'login': login, 'mensagem': f'Usuário {login} gravado.'}
            elif alvo == 'escritorio/vincular':
                ESC.vincula(central, d['login'], int(d['empresa_id']),
                            d['papel'])
                r = {'mensagem': 'Vínculo gravado.'}
            else:
                ESC.desvincula(central, d['login'], int(d['empresa_id']))
                r = {'mensagem': 'Vínculo removido.'}
            central.commit()
            return self._envia(json.dumps(r, ensure_ascii=False, default=float))
        except E.ErroEscrituracao as e:
            central.rollback()
            codigo = 403 if isinstance(e, AC.SemAcesso) else 422
            return self._envia(json.dumps({'erro': str(e), 'erros': e.erros},
                                          ensure_ascii=False), codigo=codigo)
        except Exception as e:                            # noqa: BLE001
            central.rollback()
            return self._envia(json.dumps({'erro': f'{type(e).__name__}: {e}'},
                                          ensure_ascii=False), codigo=500)
        finally:
            central.close()

    def _acesso(self, alvo, d):
        """Entrar, sair e primeiro acesso -- as unicas acoes sem sessao."""
        # Antes de o modo ser escolhido nao ha onde gravar usuario. Recusar
        # aqui, antes de conectar: conectar criaria o arquivo vazio, e o
        # arquivo vazio tranca a instalacao fora da tela de escolha.
        if modo_indefinido():
            return self._nega('Escolha primeiro como o sistema vai ser '
                              'usado: empresa única ou escritório.', 409)
        cx = ESC.abre(BASE) if escritorio_ligado() else conectar()
        try:
            if alvo == 'sessao/sair':
                cx.execute('BEGIN IMMEDIATE')
                U.encerra_sessao(cx, self._token())
                cx.commit()
                return self._envia(
                    json.dumps({'mensagem': 'Sessão encerrada.'}),
                    extra={'Set-Cookie': f'{COOKIE}=; Path=/; HttpOnly; '
                                         'SameSite=Strict; Max-Age=0'})

            if alvo == 'sessao/instalar':
                # so funciona enquanto nao houver usuario: fechada a porta,
                # fica fechada
                if U.instalado(cx):
                    return self._nega('O sistema já tem usuário cadastrado.',
                                      403)
                if escritorio_ligado():
                    cx.executescript(ESC.DDL)
                cx.execute('BEGIN IMMEDIATE')
                d = dict(d, papel='administrador')
                login = U.grava_usuario(cx, d)
                token = U.autentica(cx, login, d.get('senha', ''),
                                    self._origem())
                cx.commit()
                return self._envia(
                    json.dumps({'mensagem': f'Usuário {login} criado como '
                                            'administrador.',
                                'usuario': U.sessao(cx, token)},
                               ensure_ascii=False),
                    extra={'Set-Cookie': self._cookie(token)})

            cx.execute('BEGIN IMMEDIATE')
            token = U.autentica(cx, d.get('login', ''), d.get('senha', ''),
                                self._origem())
            cx.commit()
            u = U.sessao(cx, token)
            return self._envia(
                json.dumps({'usuario': u, 'permissoes': U.permissoes(u)},
                           ensure_ascii=False),
                extra={'Set-Cookie': self._cookie(token)})
        except E.ErroEscrituracao as e:
            cx.rollback()
            return self._envia(json.dumps({'erro': str(e), 'erros': e.erros},
                                          ensure_ascii=False), codigo=422)
        except Exception as e:                            # noqa: BLE001
            cx.rollback()
            return self._envia(json.dumps({'erro': f'{type(e).__name__}: {e}'},
                                          ensure_ascii=False), codigo=500)
        finally:
            cx.close()

    @staticmethod
    def _cookie(token):
        # HttpOnly para o script da pagina nao poder ler o token; sem Secure
        # porque o servidor e local e nao tem HTTPS
        return (f'{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; '
                f'Max-Age={U.VALIDADE_HORAS * 3600}')


def abertura_escritorio():
    """O que mostrar ao subir em modo escritorio.

    Nao ha base de empresa para abrir aqui: a empresa e escolhida depois de
    entrar, e e so a partir dai que uma base e aberta. Por isso este caminho
    nao toca em nenhum arquivo de empresa -- nem para contar partidas.
    """
    cx = ESC.abre(BASE)
    try:
        d = ESC.dados(cx)
        empresas = ESC.empresas(cx)
        usuarios = cx.execute('SELECT COUNT(*) FROM usuario '
                              ' WHERE ativo = 1').fetchone()[0]
        instalado = ESC.instalado(cx)
    finally:
        cx.close()
    linhas = [f'  Modo:       escritorio ({os.path.basename(BASE)})',
              f'  Empresas:   {len(empresas)}'
              + (f' ({sum(1 for e in empresas if not e["ativa"])} inativa(s))'
                 if any(not e['ativa'] for e in empresas) else ''),
              f'  Usuarios:   {usuarios}']
    if not instalado:
        linhas.append('\n  Primeiro acesso: a tela pede a criacao do '
                      'administrador do escritorio.')
    elif not empresas:
        linhas.append('\n  Nenhuma empresa cadastrada ainda. Cadastre em '
                      'Escritorio > Empresas.')
    return ((d.get('nome') or '').strip() or 'Escritorio ainda nao cadastrado',
            linhas)


def abertura_empresa():
    cx = conectar()
    try:
        n = cx.execute('SELECT COUNT(*) FROM partida').fetchone()[0]
        anos = [str(r[0]) for r in
                cx.execute('SELECT DISTINCT ano FROM partida ORDER BY ano')]
        emp = EMP.atual(cx) or {}
        falta_cadastro = EMP.falta(cx)
        sem_usuario = not U.instalado(cx)
    finally:
        cx.close()
    linhas = [f'  Base:       {os.path.basename(DB)}',
              f'  Exercicios: {", ".join(anos) or "(nenhum escriturado)"}',
              f'  Partidas:   {n:,}'.replace(',', '.')]
    if sem_usuario:
        linhas.append('\n  Primeiro acesso: a tela pede a criacao do '
                      'administrador,')
        linhas.append('  depois o cadastro da empresa e o plano de contas.')
        linhas.append('\n  Para ver o sistema com uma empresa de exemplo ja '
                      'escriturada:')
        linhas.append('    python3 exemplo.py && python3 app.py exemplo.db')
    elif falta_cadastro:
        linhas.append('\n  Falta cadastrar:')
        linhas += [f'    - {f}' for f in falta_cadastro[:3]]
    return ((emp.get('nome') or '').strip() or 'Empresa ainda nao cadastrada',
            linhas)


def primeira_vez():
    """Cria a base na primeira vez, sem exigir nada de quem instalou.

    Quem baixa o sistema e da dois cliques no iniciador nao tem por que
    receber uma janela preta com instrucoes para digitar comandos. Nao ha
    decisao a tomar aqui: uma instalacao sem base so pode querer uma base. A
    tela seguinte e que pede o administrador, a empresa e o plano de contas,
    que e onde as decisoes de fato estao.
    """
    print('Primeira vez: criando a base da escrituracao...\n')
    import nova_empresa
    r = nova_empresa.cria(DB)
    print(f'  Base criada               {os.path.basename(DB)}')
    print(f'  Exercicio aberto          {r["exercicio"]}')
    print(f'  Planos referenciais       {r["referenciais"]:,} contas '
          f'em {r["perfis"]} perfis'.replace(',', '.'))
    print()


def main():
    if modo_indefinido():
        titulo = 'Instalacao nova'
        linhas = ['  Nenhuma contabilidade nesta pasta ainda.',
                  '',
                  '  A primeira tela pergunta como o sistema vai ser usado:',
                  '    empresa unica  — uma contabilidade so, nesta pasta',
                  '    escritorio     — varias empresas, um cadastro de'
                  ' usuarios']
    elif escritorio_ligado():
        titulo, linhas = abertura_escritorio()
    else:
        if not os.path.exists(DB):
            if BASE_PEDIDA:
                # Pediram um arquivo pelo nome e ele nao existe. Isso e erro
                # de digitacao com muito mais frequencia do que e pedido de
                # base nova, entao aqui nao se cria nada por conta propria.
                sys.exit(
                    f'Base nao encontrada: {DB}\n\n'
                    'Confira o caminho. Se for mesmo uma empresa nova:\n'
                    f'  python3 nova_empresa.py {DB}')
            primeira_vez()
        titulo, linhas = abertura_empresa()

    srv = None
    for porta in range(PORTA, PORTA + 20):
        try:
            srv = ThreadingHTTPServer(('127.0.0.1', porta), Handler)
            break
        except OSError:
            continue
    if srv is None:
        sys.exit(f'Nenhuma porta livre entre {PORTA} e {PORTA + 19}.')

    url = f'http://127.0.0.1:{srv.server_port}'
    print('=' * 58)
    print(f'  FIEL CONTABIL {VERSAO} — {titulo}')
    print('=' * 58)
    for linha in linhas:
        print(linha)
    # Aviso legal da AGPL: a licenca exige que o programa o exiba a quem o
    # opera, e num programa de terminal o lugar disso e aqui.
    print('\n  Fiel Contabil — software livre sob a AGPL-3.0, sem garantia.')
    print('  O codigo-fonte acompanha o programa, nesta mesma pasta.')
    print(f'\n  Abra no navegador:  {url}')
    print('  Para encerrar, pressione Ctrl+C\n')

    # num servidor sem interface grafica, abrir o navegador nao faz sentido
    if '--sem-navegador' not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\n  Encerrado.')
        srv.server_close()


if __name__ == '__main__':
    main()
