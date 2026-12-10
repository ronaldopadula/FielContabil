#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nucleo da escrituracao: validacao e gravacao de lancamentos e contas.

Separado do servidor de proposito: aqui fica a regra contabil, que precisa
valer independentemente de quem chama — tela, importacao ou rotina.

Os valores circulam internamente em CENTAVOS (inteiros). Partida dobrada
comparada em ponto flutuante acusa diferenca onde nao ha, e a soma de muitos
centavos acumula erro; com inteiros o fechamento e exato.
"""
import os
import re, sqlite3
from datetime import datetime

# estados possiveis de um lancamento
RASCUNHO, ESCRITURADO, CANCELADO = 'rascunho', 'escriturado', 'cancelado'

# Estado intermediário, usado só quando a empresa liga a autorização.
# O lançamento foi conferido por quem não o digitou e espera escrituração.
AUTORIZADO = 'autorizado'

EDITAVEIS = (RASCUNHO, AUTORIZADO)

# As três formas de retificar da ITG 2000 (R1), item 31.
ESTORNO, TRANSFERENCIA, COMPLEMENTACAO = ('estorno', 'transferencia',
                                          'complementacao')

# Indicador do lançamento na ECD: 'N' normal, 'X' extemporâneo.
NORMAL, EXTEMPORANEO = 'N', 'X'

# De onde veio o lançamento. A tela manda este campo, então ele é texto de
# fora: vale só o que está nesta lista, e o que não estiver vira 'manual'.
ORIGENS = {'manual', 'modelo', 'duplicata', 'importacao', 'abertura',
           'encerramento', 'estorno', 'transferencia', 'complementacao'}


class ErroEscrituracao(Exception):
    """Falha de validacao, com a lista do que impede a gravacao."""

    def __init__(self, *erros):
        self.erros = [e for e in erros if e]
        super().__init__(' / '.join(self.erros))


# ----------------------------------------------------------------- utilidades



class ErroEscrituracao(Exception):
    """Falha de validacao, com a lista do que impede a gravacao."""

    def __init__(self, *erros):
        self.erros = [e for e in erros if e]
        super().__init__(' / '.join(self.erros))


# ----------------------------------------------------------------- utilidades
def cent(v):
    """Converte para centavos inteiros, aceitando '1.234,56', '1234.56' ou numero."""
    if v is None or v == '':
        return 0
    if isinstance(v, int) and not isinstance(v, bool):
        return v * 100 if abs(v) < 1e7 else v
    if isinstance(v, float):
        return int(round(v * 100))
    s = str(v).strip().replace(' ', '')
    if not s:
        return 0
    if ',' in s:                       # formato brasileiro
        s = s.replace('.', '').replace(',', '.')
    try:
        return int(round(float(s) * 100))
    except ValueError:
        raise ErroEscrituracao(f'Valor inválido: {v}')


def reais(c):
    return round((c or 0) / 100, 2)


def brl(c):
    """Centavos no formato brasileiro: 123456 -> '1.234,56'."""
    s = f'{abs(c or 0) / 100:,.2f}'          # 1,234.56
    s = s.replace(',', '\x00').replace('.', ',').replace('\x00', '.')
    return ('-' if (c or 0) < 0 else '') + s


def agora():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def config(cx, chave, padrao=None):
    """Le uma configuracao, ou o padrao.

    Tolera base sem a tabela: a base central do escritorio nao tem config --
    ela nao guarda escrituracao -- e ainda assim passa por aqui quando grava
    usuario, porque quem() procura o nome de quem esta operando.
    """
    try:
        r = cx.execute('SELECT valor FROM config WHERE chave = ?',
                       (chave,)).fetchone()
    except sqlite3.OperationalError:
        return padrao
    return r[0] if r else padrao


class Conexao(sqlite3.Connection):
    """Conexao que sabe quem esta autenticado.

    A trilha de auditoria precisa do usuario da sessao, nao do nome guardado na
    configuracao -- esse qualquer um edita. O servidor define cx.autenticado a
    cada requisicao; scripts de linha de comando nao definem, e caem no nome da
    configuracao, que e o melhor disponivel ali.
    """
    autenticado = None


def quem(cx):
    u = getattr(cx, 'autenticado', None)
    if isinstance(u, dict):
        return u.get('login') or u.get('nome') or ''
    return u or config(cx, 'usuario', '')


def registrar(cx, operacao, entidade, referencia, detalhe='', antes=''):
    """Grava na trilha. Encadeada por hash, quando a base ja tem as colunas."""
    try:
        import auditoria
        return auditoria.registrar(cx, operacao, entidade, referencia,
                                   detalhe, antes)
    except (ImportError, sqlite3.OperationalError):
        cx.execute('INSERT INTO auditoria (quando, usuario, operacao, '
                   ' entidade, referencia, detalhe) VALUES (?,?,?,?,?,?)',
                   (agora(), quem(cx), operacao, entidade, referencia,
                    detalhe))


# ----------------------------------------------------------------- validacao
DATA_ISO = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def exercicio_aberto(cx):
    return int(config(cx, 'exercicio_aberto', '2026'))


def valida_data(cx, data):
    """A data existe, esta bem formada e cai em exercicio que pode ser escriturado."""
    if not data or not DATA_ISO.match(str(data)):
        return 'Informe a data no formato dia/mês/ano.'
    try:
        d = datetime.strptime(data, '%Y-%m-%d').date()
    except ValueError:
        return f'Data inexistente no calendário: {data}.'
    aberto = exercicio_aberto(cx)
    if d.year < aberto:
        return (f'O exercício de {d.year} está encerrado e a ECD foi transmitida. '
                f'A escrituração só é permitida a partir de {aberto}.')
    return None


def conta_valida(cx, codigo):
    """Devolve (erro, conta) — a conta precisa existir, ser analitica e estar ativa."""
    if not codigo:
        return 'Informe a conta.', None
    r = cx.execute('SELECT * FROM conta WHERE codigo = ?', (codigo,)).fetchone()
    if not r:
        return f'A conta {codigo} não existe no plano.', None
    c = dict(r)
    if c['tipo'] != 'A':
        return f'A conta {codigo} é sintética e não recebe lançamento.', None
    if not c.get('ativa', 1):
        return f'A conta {codigo} está inativa.', None
    return None, c


def valida_lancamento(cx, dados):
    """Confere o lancamento inteiro e devolve a lista de erros."""
    erros = []

    e = valida_data(cx, dados.get('data'))
    if e:
        erros.append(e)

    diario = (dados.get('diario') or '').strip()
    if not diario:
        erros.append('Escolha o diário.')
    elif not cx.execute('SELECT 1 FROM diario WHERE codigo = ? AND ativo = 1',
                        (diario,)).fetchone():
        erros.append(f'Diário desconhecido: {diario}.')

    # o historico e o que da sentido ao lancamento no livro diario
    historico = (dados.get('historico') or '').strip()
    if len(historico) < 10:
        erros.append('Escreva o histórico do lançamento, com ao menos 10 caracteres.')

    partidas = dados.get('partidas') or []
    uteis = [p for p in partidas
             if (p.get('conta') or '').strip() and cent(p.get('valor')) != 0]
    if len(uteis) < 2:
        erros.append('O lançamento precisa de ao menos duas partidas com conta e valor.')

    deb = cre = 0
    for i, p in enumerate(uteis, 1):
        ec, _ = conta_valida(cx, (p.get('conta') or '').strip())
        if ec:
            erros.append(f'Partida {i}: {ec}')
        v = cent(p.get('valor'))
        if v < 0:
            erros.append(f'Partida {i}: o valor não pode ser negativo.')
        dc = (p.get('dc') or '').upper()
        if dc not in ('D', 'C'):
            erros.append(f'Partida {i}: indique se é débito (D) ou crédito (C).')
        elif dc == 'D':
            deb += v
        else:
            cre += v

        # participante: só pode ser citado quem tem relacionamento vigente
        # na data da partida, que é o que o PVA confere no I250
        cod_part = (p.get('cod_part') or '').strip()
        if cod_part:
            try:
                import participantes
                if participantes.instalado(cx):
                    quando = (dados.get('data') or '').strip()
                    for x in participantes.pode_usar(cx, cod_part, quando):
                        erros.append(f'Partida {i}: {x}')
            except ImportError:
                pass

    if uteis and deb != cre:
        erros.append(f'O lançamento não fecha: débitos de R$ {brl(deb)} '
                     f'contra créditos de R$ {brl(cre)} — '
                     f'faltam R$ {brl(abs(deb - cre))}.')
    return erros


# ----------------------------------------------------------------- numeracao
def proximo_numero(cx, diario, data):
    """Numera no padrao do Odoo: DIARIO/AAAA/MM/NNNN, sequencial dentro do mes."""
    prefixo = f'{diario}/{data[:4]}/{data[5:7]}/'
    r = cx.execute("""SELECT numero FROM lancamento WHERE numero LIKE ?
                      ORDER BY numero DESC LIMIT 1""", (prefixo + '%',)).fetchone()
    seq = int(r[0][len(prefixo):]) + 1 if r else 1
    return f'{prefixo}{seq:04d}'


# ----------------------------------------------------------------- gravacao
def grava_lancamento(cx, dados, lanc_id=None):
    """Cria ou altera um lancamento. So rascunho pode ser alterado."""
    erros = valida_lancamento(cx, dados)
    if erros:
        raise ErroEscrituracao(*erros)

    data = dados['data']
    diario = dados['diario'].strip()
    estado = dados.get('estado', RASCUNHO)
    if estado not in (RASCUNHO, AUTORIZADO, ESCRITURADO):
        raise ErroEscrituracao(f'Estado inválido: {estado}')

    partidas = [p for p in dados['partidas']
                if (p.get('conta') or '').strip() and cent(p.get('valor')) != 0]
    total = reais(sum(cent(p['valor']) for p in partidas if p['dc'].upper() == 'D'))
    usuario = quem(cx)
    nome_diario = cx.execute('SELECT nome FROM diario WHERE codigo = ?', (diario,)).fetchone()[0]

    if lanc_id:                                   # ---------- alteracao
        atual = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
        if not atual:
            raise ErroEscrituracao('Lançamento não encontrado.')
        if atual['estado'] not in EDITAVEIS:
            raise ErroEscrituracao(
                'Lançamento já escriturado não pode ser alterado. '
                'Use estorno, transferência ou complementação.')
        # Quem altera um lançamento já autorizado derruba a autorização: ela
        # valia para o conteúdo anterior, não para este. Tem de ser conferido
        # outra vez -- senão a revisão passa a aprovar o que ninguém leu.
        if atual['estado'] == AUTORIZADO and estado != ESCRITURADO:
            estado = RASCUNHO
        numero = atual['numero']
        cx.execute("""UPDATE lancamento SET ano=?, data=?, valor=?, numero=?, diario=?,
                      referencia=?, historico=?, estado=?, alterado_em=?, alterado_por=?,
                      autorizado_em='', autorizado_por=''
                      WHERE id=?""",
                   (int(data[:4]), data, total, numero, nome_diario,
                    (dados.get('referencia') or '').strip(), dados['historico'].strip(),
                    estado, agora(), usuario, lanc_id))
        cx.execute('DELETE FROM partida WHERE lancamento_id = ?', (lanc_id,))
        operacao = 'escriturar' if estado == ESCRITURADO else 'alterar'
    else:                                          # ---------- inclusao
        numero = proximo_numero(cx, diario, data)
        cur = cx.execute("""INSERT INTO lancamento
            (ano, num_ecd, data, valor, ind_lcto, numero, diario, parceiro,
             referencia, historico, situacao, estado, origem, modelo_id,
             retifica_id, retificacao, criado_em, criado_por)
            VALUES (?,NULL,?,?,?,?,?,'',?,?,'Lançado',?,?,?,?,?,?,?)""",
            (int(data[:4]), data, total, dados.get('ind_lcto') or NORMAL,
             numero, nome_diario,
             (dados.get('referencia') or '').strip(), dados['historico'].strip(),
             estado, (dados.get('origem') if dados.get('origem') in ORIGENS
                      else 'manual'), dados.get('modelo_id'),
             dados.get('retifica_id'), dados.get('retificacao', ''),
             agora(), usuario))
        lanc_id = cur.lastrowid
        operacao = 'criar'

    tem_cod_part = 'cod_part' in {
        r[1] for r in cx.execute('PRAGMA table_info(partida)')}

    for ordem, p in enumerate(partidas, 1):
        v = reais(cent(p['valor']))
        d = p['dc'].upper() == 'D'
        colunas = ('lancamento_id, ano, data, conta, valor, dc, debito, '
                   'credito, texto_ecd, cod_hist_pad, referencia, parceiro, '
                   'diario')
        valores = (lanc_id, int(data[:4]), data, p['conta'].strip(), v,
                   'D' if d else 'C', v if d else 0.0, 0.0 if d else v,
                   (p.get('texto') or dados['historico']).strip(),
                   (dados.get('referencia') or '').strip(), nome_diario)
        marcas = "?,?,?,?,?,?,?,?,?,'',?,'',?"
        # o participante só existe depois que a base é preparada para eles
        if tem_cod_part:
            colunas += ', cod_part'
            marcas += ',?'
            valores += ((p.get('cod_part') or '').strip(),)
        cx.execute(f'INSERT INTO partida ({colunas}) VALUES ({marcas})',
                   valores)

    registrar(cx, operacao, 'lancamento', numero,
              f'{len(partidas)} partidas, R$ {total:,.2f}')
    return lanc_id, numero


def exige_autorizacao(cx):
    """A empresa exige que outra pessoa autorize antes de escriturar?

    Desligado por padrão. Num escritório de uma pessoa só a regra de que
    quem digitou não autoriza travaria o trabalho inteiro; quem tem auxiliar
    liga, e aí a revisão passa a ser obrigatória e fica registrada.
    """
    return (config(cx, 'exige_autorizacao', '0') or '0').strip() in ('1', 'sim', 'true')


def _reconfere(cx, lanc_id, r):
    """Confere o lançamento outra vez, contra o plano de hoje.

    O rascunho pode ter sido gravado antes de alguém inativar uma conta.
    """
    partidas = [{'conta': p['conta'],
                 'valor': p['debito'] or p['credito'],
                 'dc': p['dc']}
                for p in cx.execute('SELECT * FROM partida WHERE lancamento_id = ?',
                                    (lanc_id,))]
    erros = valida_lancamento(cx, {'data': r['data'],
                                   'diario': codigo_diario(cx, r['diario']),
                                   'historico': r['historico'],
                                   'partidas': partidas})
    if erros:
        raise ErroEscrituracao(*erros)
    return partidas


def autoriza(cx, lanc_id):
    """Marca o rascunho como conferido por quem não o digitou.

    Esta é a função inteira do controle: se quem digitou pudesse autorizar o
    próprio lançamento, a autorização seria um carimbo -- e pior que um
    carimbo, porque deixaria no sistema a evidência de uma revisão que não
    houve.
    """
    r = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Lançamento não encontrado.')
    if r['estado'] == AUTORIZADO:
        raise ErroEscrituracao(
            f'Lançamento já autorizado por {r["autorizado_por"]}.')
    if r['estado'] != RASCUNHO:
        raise ErroEscrituracao('Só rascunho pode ser autorizado.')

    usuario = quem(cx)
    if usuario and r['criado_por'] and usuario == r['criado_por']:
        raise ErroEscrituracao(
            'Quem digitou o lançamento não pode autorizá-lo. '
            'A autorização é a conferência de outra pessoa.')

    _reconfere(cx, lanc_id, r)
    cx.execute("""UPDATE lancamento SET estado=?, autorizado_em=?, autorizado_por=?
                  WHERE id=?""", (AUTORIZADO, agora(), usuario, lanc_id))
    registrar(cx, 'autorizar', 'lancamento', r['numero'],
              f'digitado por {r["criado_por"] or "?"}')
    return r['numero']


def devolve(cx, lanc_id, motivo=''):
    """Devolve o lançamento autorizado à condição de rascunho.

    Sem isto, um lançamento autorizado por engano ficaria preso: não pode
    ser alterado sem perder a autorização e não deveria ser escriturado.
    """
    r = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Lançamento não encontrado.')
    if r['estado'] != AUTORIZADO:
        raise ErroEscrituracao('Só lançamento autorizado pode ser devolvido.')
    cx.execute("""UPDATE lancamento SET estado=?, autorizado_em='', autorizado_por='',
                  alterado_em=?, alterado_por=? WHERE id=?""",
               (RASCUNHO, agora(), quem(cx), lanc_id))
    registrar(cx, 'devolver', 'lancamento', r['numero'], motivo.strip())
    return r['numero']


def escritura(cx, lanc_id):
    """Passa o rascunho a definitivo."""
    r = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Lançamento não encontrado.')
    if r['estado'] == ESCRITURADO:
        raise ErroEscrituracao('Lançamento já escriturado.')
    if r['estado'] == CANCELADO:
        raise ErroEscrituracao('Lançamento cancelado não pode ser escriturado.')
    if r['estado'] == RASCUNHO and exige_autorizacao(cx):
        raise ErroEscrituracao(
            'Esta empresa exige autorização antes da escrituração. '
            'O lançamento precisa ser autorizado por quem não o digitou.')

    _reconfere(cx, lanc_id, r)

    cx.execute("""UPDATE lancamento SET estado=?, alterado_em=?, alterado_por=? WHERE id=?""",
               (ESCRITURADO, agora(), quem(cx), lanc_id))
    detalhe = (f'autorizado por {r["autorizado_por"]}'
               if r['estado'] == AUTORIZADO and r['autorizado_por'] else '')
    registrar(cx, 'escriturar', 'lancamento', r['numero'], detalhe)
    return r['numero']


def duplica(cx, lanc_id, data=None):
    """Cria um rascunho novo com os dados de um lançamento que já existe.

    Nada do original é tocado, e o que não se copia importa tanto quanto o
    que se copia: estado, número da ECD, vínculo de retificação e marca de
    extemporâneo ficam de fora. A cópia nasce rascunho e passa pela
    validação como qualquer outro lançamento.
    """
    r = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Lançamento não encontrado.')

    partidas = [{'conta': p['conta'], 'valor': p['debito'] or p['credito'],
                 'dc': p['dc'], 'texto': p['texto_ecd'],
                 'cod_part': (p['cod_part'] if 'cod_part' in p.keys() else '')}
                for p in cx.execute(
                    'SELECT * FROM partida WHERE lancamento_id = ? ORDER BY id',
                    (lanc_id,))]
    if not partidas:
        raise ErroEscrituracao('Lançamento sem partidas não pode ser duplicado.')

    novo_id, numero = grava_lancamento(cx, {
        'data': data or r['data'],
        'diario': codigo_diario(cx, r['diario']),
        'referencia': r['referencia'],
        'historico': r['historico'],
        'partidas': partidas,
        'estado': RASCUNHO,
        'origem': 'duplicata'})
    registrar(cx, 'duplicar', 'lancamento', numero, f'cópia de {r["numero"]}')
    return novo_id, numero


def codigo_diario(cx, nome):
    r = cx.execute('SELECT codigo FROM diario WHERE nome = ?', (nome,)).fetchone()
    return r[0] if r else nome


# --------------------------------------------------------------- retificação
#
# A ITG 2000 (R1) dá três caminhos para corrigir lançamento já escriturado
# (item 31): estorno, transferência e complementação. O sistema não altera o
# lançamento errado em nenhum deles -- ele continua no Diário, e a correção
# entra como lançamento próprio.
#
# O item 32 manda que o histórico da retificação informe o motivo, a data e a
# localização do lançamento de origem. É o tipo de coisa que a mão esquece,
# então o sistema monta esse histórico sozinho, a partir do motivo que o
# contador escreve.

FORMAS = {
    ESTORNO: 'Estorno',
    TRANSFERENCIA: 'Transferência',
    COMPLEMENTACAO: 'Complementação',
}

# O verbo que vai para a trilha. Cada forma tem o seu, em vez de um
# "retificar" genérico: a trilha de bases antigas já diz "estornar", e quem
# consulta por esse verbo continua achando o que achava.
VERBOS = {
    ESTORNO: 'estornar',
    TRANSFERENCIA: 'transferir',
    COMPLEMENTACAO: 'complementar',
}


def _exercicio_de(cx, data):
    return cx.execute(
        'SELECT * FROM exercicio WHERE dt_ini <= ? AND dt_fim >= ?',
        (data, data)).fetchone()


def tipo_retificacao(cx, origem_data, data):
    """'X' quando a retificação é extemporânea, 'N' quando não é.

    O sistema marca 'X' se a correção cai em exercício diferente do
    lançamento de origem, ou se o exercício de origem já foi encerrado. Fora
    disso marca 'N'. Quem quiser decidir diferente pode informar o tipo.
    """
    eo = _exercicio_de(cx, origem_data)
    ed = _exercicio_de(cx, data)
    if eo and ed and eo['ano'] != ed['ano']:
        return EXTEMPORANEO
    if eo and (eo['situacao'] or '').strip().lower() == 'encerrado':
        return EXTEMPORANEO
    return NORMAL


def _historico_retificacao(forma, r, motivo):
    """O histórico que o item 32 da ITG 2000 (R1) exige."""
    partes = [f'{FORMAS[forma]} do lançamento {r["numero"]}, '
              f'de {_data_br(r["data"])}']
    if motivo.strip():
        partes.append(motivo.strip())
    partes.append(f'Histórico original: {r["historico"]}')
    return '. '.join(partes)


def _data_br(iso):   # local: documento.py tem a sua, e os dois módulos não se cruzam
    try:
        a, m, d = iso[:10].split('-')
        return f'{d}/{m}/{a}'
    except ValueError:
        return iso


def _origem_retificavel(cx, lanc_id):
    r = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Lançamento não encontrado.')
    if r['estado'] != ESCRITURADO:
        raise ErroEscrituracao(
            'Só lançamento escriturado se retifica. '
            'Rascunho é alterado, e rascunho autorizado é devolvido.')
    return r


def _grava_retificacao(cx, r, forma, data, partidas, motivo, ind_lcto=None):
    e = valida_data(cx, data)
    if e:
        raise ErroEscrituracao(e)
    tipo = ind_lcto or tipo_retificacao(cx, r['data'], data)
    novo_id, numero = grava_lancamento(cx, {
        'data': data,
        'diario': codigo_diario(cx, r['diario']),
        'referencia': f'{FORMAS[forma]} - {r["referencia"]}'.strip(' -'),
        'historico': _historico_retificacao(forma, r, motivo),
        'partidas': partidas,
        'estado': ESCRITURADO,
        'origem': forma,
        'ind_lcto': tipo,
        'retifica_id': r['id'],
        'retificacao': forma})
    registrar(cx, VERBOS[forma], 'lancamento', r['numero'],
              f'{FORMAS[forma].lower()} por {numero}'
              + (' (extemporâneo)' if tipo == EXTEMPORANEO else ''))
    return novo_id, numero


def estorna(cx, lanc_id, data_estorno=None, motivo=''):
    """Lançamento inverso que anula o original por inteiro (item 33).

    O original permanece no Diário. É o que a norma manda e o que um auditor
    espera encontrar.
    """
    r = _origem_retificavel(cx, lanc_id)
    ja = cx.execute('SELECT numero FROM lancamento WHERE estorna_id = ?',
                    (lanc_id,)).fetchone()
    if ja:
        raise ErroEscrituracao(f'Este lançamento já foi estornado por {ja[0]}.')

    partidas = [{'conta': p['conta'], 'valor': p['credito'] or p['debito'],
                 'dc': 'D' if p['credito'] else 'C'}
                for p in cx.execute(
                    'SELECT * FROM partida WHERE lancamento_id = ? ORDER BY id',
                    (lanc_id,))]

    novo_id, numero = _grava_retificacao(
        cx, r, ESTORNO, data_estorno or r['data'], partidas, motivo)
    cx.execute('UPDATE lancamento SET estorna_id = ? WHERE id = ?',
               (lanc_id, novo_id))
    return novo_id, numero


def transfere(cx, lanc_id, trocas, data=None, motivo=''):
    """Leva para a conta certa o valor lançado em conta indevida (item 34).

    `trocas` é uma lista de {'partida_id': n, 'conta': 'código novo'}. O
    sistema lê a partida errada, vê o valor e o lado, e monta o par: credita
    o que estava debitado na conta indevida e debita a conta certa, ou o
    contrário. Quem usa não precisa pensar em qual lado vai cada perna --
    que é justamente onde se erra ao fazer isso na mão.
    """
    r = _origem_retificavel(cx, lanc_id)
    if not trocas:
        raise ErroEscrituracao('Informe ao menos uma conta a transferir.')

    partidas, erros, vistas = [], [], set()
    for t in trocas:
        pid = t.get('partida_id')
        nova = (t.get('conta') or '').strip()
        p = cx.execute(
            'SELECT * FROM partida WHERE id = ? AND lancamento_id = ?',
            (pid, lanc_id)).fetchone()
        if not p:
            erros.append(f'Partida {pid} não é deste lançamento.')
            continue
        if pid in vistas:
            erros.append(f'A partida {pid} foi informada duas vezes.')
            continue
        vistas.add(pid)
        if nova == p['conta']:
            erros.append(f'A conta {nova} é a mesma que já está na partida.')
            continue
        e, _conta = conta_valida(cx, nova)
        if e:
            erros.append(e)
            continue
        valor = p['debito'] or p['credito']
        era_debito = bool(p['debito'])
        # desfaz na conta indevida, refaz na conta certa, pelo mesmo valor
        partidas.append({'conta': p['conta'], 'valor': valor,
                         'dc': 'C' if era_debito else 'D'})
        partidas.append({'conta': nova, 'valor': valor,
                         'dc': 'D' if era_debito else 'C'})
    if erros:
        raise ErroEscrituracao(*erros)

    return _grava_retificacao(cx, r, TRANSFERENCIA, data or r['data'],
                              partidas, motivo)


def complementa(cx, lanc_id, partidas, data=None, motivo=''):
    """Lançamento posterior que aumenta ou diminui o valor registrado (item 35).

    As partidas são do contador: só ele sabe se o que faltou foram cem reais
    de energia ou mil de aluguel. O sistema confere o fechamento, monta o
    histórico do item 32 e amarra a complementação ao lançamento de origem.
    """
    r = _origem_retificavel(cx, lanc_id)
    uteis = [p for p in (partidas or [])
             if (p.get('conta') or '').strip() and cent(p.get('valor')) != 0]
    if not uteis:
        raise ErroEscrituracao('Informe as partidas da complementação.')

    return _grava_retificacao(cx, r, COMPLEMENTACAO, data or r['data'],
                              uteis, motivo)


def retificacoes(cx, lanc_id):
    """As retificações que já recaíram sobre um lançamento."""
    return list(cx.execute(
        """SELECT id, numero, data, retificacao, ind_lcto, historico
           FROM lancamento WHERE retifica_id = ? OR estorna_id = ?
           ORDER BY data, id""", (lanc_id, lanc_id)))


def exclui_rascunho(cx, lanc_id):
    r = cx.execute('SELECT * FROM lancamento WHERE id = ?', (lanc_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Lançamento não encontrado.')
    if r['estado'] != RASCUNHO:
        raise ErroEscrituracao('Só rascunho pode ser excluído. Lançamento escriturado se estorna.')
    cx.execute('DELETE FROM partida WHERE lancamento_id = ?', (lanc_id,))
    cx.execute('DELETE FROM lancamento WHERE id = ?', (lanc_id,))
    registrar(cx, 'excluir', 'lancamento', r['numero'])
    return r['numero']


# ----------------------------------------------------------------- plano de contas
CODIGO = re.compile(r'^\d+(\.\d+)*$')


def valida_conta(cx, dados, codigo_atual=None):
    erros = []
    cod = (dados.get('codigo') or '').strip()
    if not CODIGO.match(cod):
        erros.append('O código deve ter apenas números separados por ponto, como 1.01.02.03.')
        return erros
    if cod != codigo_atual and cx.execute('SELECT 1 FROM conta WHERE codigo = ?',
                                          (cod,)).fetchone():
        erros.append(f'Já existe a conta {cod}.')
    if not (dados.get('descricao') or '').strip():
        erros.append('Informe a descrição da conta.')

    partes = cod.split('.')
    if len(partes) > 1:
        sup = '.'.join(partes[:-1])
        r = cx.execute('SELECT tipo FROM conta WHERE codigo = ?', (sup,)).fetchone()
        if not r:
            erros.append(f'A conta superior {sup} precisa existir antes.')
        elif r[0] != 'S':
            erros.append(f'A conta superior {sup} é analítica; '
                         'uma conta analítica não pode ter contas abaixo dela.')
    elif partes[0] not in ('1', '2', '3', '4', '5'):
        erros.append('O primeiro nível deve ser 1 ativo, 2 passivo, 3 resultado, '
                     '4 apuração ou 5 compensação.')

    if (dados.get('tipo') or 'A').upper() not in ('A', 'S'):
        erros.append('O tipo deve ser A analítica ou S sintética.')

    # amarracao ao plano referencial da Receita. Importado aqui, e nao no topo,
    # porque referencial.py importa deste modulo.
    if not erros:
        try:
            import referencial
            if cx.execute("SELECT name FROM sqlite_master "
                          " WHERE type='table' AND name='plano_referencial'"
                          ).fetchone():
                erros += referencial.valida_amarracao(
                    cx, codigo_atual or cod,
                    dados.get('referencial', ''),
                    dados.get('referencial_desde', ''),
                    tipo_conta=(dados.get('tipo') or 'A').upper())
        except ImportError:
            pass
    return erros


def grava_conta(cx, dados, codigo_atual=None):
    erros = valida_conta(cx, dados, codigo_atual)
    if erros:
        raise ErroEscrituracao(*erros)

    cod = dados['codigo'].strip()
    tipo = (dados.get('tipo') or 'A').upper()
    partes = cod.split('.')
    sup = '.'.join(partes[:-1]) if len(partes) > 1 else ''
    usuario = quem(cx)

    if codigo_atual:
        atual = cx.execute('SELECT * FROM conta WHERE codigo = ?', (codigo_atual,)).fetchone()
        if not atual:
            raise ErroEscrituracao('Conta não encontrada.')
        usada = cx.execute('SELECT COUNT(*) FROM partida WHERE conta = ?',
                           (codigo_atual,)).fetchone()[0]
        if usada and cod != codigo_atual:
            raise ErroEscrituracao(
                f'A conta {codigo_atual} tem {usada} lançamentos; o código não pode mudar.')
        if usada and tipo == 'S':
            raise ErroEscrituracao(
                f'A conta {codigo_atual} tem {usada} lançamentos e não pode virar sintética.')
        cx.execute("""UPDATE conta SET codigo=?, descricao=?, tipo=?, nivel=?, cod_sup=?,
                      natureza=?, referencial=?, ativa=?, observacao=? WHERE codigo=?""",
                   (cod, dados['descricao'].strip(), tipo, len(partes), sup,
                    (dados.get('natureza') or partes[0]).strip(),
                    (dados.get('referencial') or '').strip(),
                    1 if dados.get('ativa', 1) else 0,
                    (dados.get('observacao') or '').strip(), codigo_atual))
        if cod != codigo_atual:
            cx.execute('UPDATE conta SET cod_sup = ? WHERE cod_sup = ?', (cod, codigo_atual))
        registrar(cx, 'alterar', 'conta', cod)
    else:
        cx.execute("""INSERT INTO conta
            (codigo, descricao, tipo, nivel, cod_sup, natureza, referencial, bloco,
             grupo, ativa, origem, criada_em, criada_por, observacao)
            VALUES (?,?,?,?,?,?,?,'I',?,1,'manual',?,?,?)""",
            (cod, dados['descricao'].strip(), tipo, len(partes), sup,
             (dados.get('natureza') or partes[0]).strip(),
             (dados.get('referencial') or '').strip(), partes[0],
             agora(), usuario, (dados.get('observacao') or '').strip()))
        registrar(cx, 'criar', 'conta', cod, dados['descricao'].strip())

    # amarracao ao plano referencial, com vigencia. A coluna conta.referencial
    # segue espelhada; a fonte da verdade e a tabela conta_referencial.
    try:
        import referencial
        if cx.execute("SELECT name FROM sqlite_master "
                      " WHERE type='table' AND name='conta_referencial'"
                      ).fetchone():
            desde = (dados.get('referencial_desde') or '').strip()
            if not desde:
                desde = f'{config(cx, "exercicio_aberto", "2026")}-01-01'
            if tipo == 'A':
                referencial.grava_amarracao(
                    cx, cod, (dados.get('referencial') or '').strip(), desde)
            else:
                cx.execute('UPDATE conta_referencial SET dt_fim = ? '
                           " WHERE conta = ? AND dt_fim = ''",
                           (desde, cod))
    except ImportError:
        pass
    return cod


def inativa_conta(cx, codigo, ativa=False):
    r = cx.execute('SELECT * FROM conta WHERE codigo = ?', (codigo,)).fetchone()
    if not r:
        raise ErroEscrituracao('Conta não encontrada.')
    cx.execute('UPDATE conta SET ativa = ? WHERE codigo = ?', (1 if ativa else 0, codigo))
    registrar(cx, 'alterar', 'conta', codigo, 'reativada' if ativa else 'inativada')
    return codigo


def exclui_conta(cx, codigo):
    """So e possivel excluir conta que nunca recebeu lancamento e nao tem filhas."""
    r = cx.execute('SELECT * FROM conta WHERE codigo = ?', (codigo,)).fetchone()
    if not r:
        raise ErroEscrituracao('Conta não encontrada.')
    n = cx.execute('SELECT COUNT(*) FROM partida WHERE conta = ?', (codigo,)).fetchone()[0]
    if n:
        raise ErroEscrituracao(
            f'A conta {codigo} tem {n} lançamentos e não pode ser excluída. Inative-a.')
    f = cx.execute('SELECT COUNT(*) FROM conta WHERE cod_sup = ?', (codigo,)).fetchone()[0]
    if f:
        raise ErroEscrituracao(f'A conta {codigo} tem {f} contas abaixo dela.')
    if cx.execute('SELECT 1 FROM saldo_abertura WHERE conta = ?', (codigo,)).fetchone():
        raise ErroEscrituracao(f'A conta {codigo} tem saldo de abertura e não pode ser excluída.')
    cx.execute('DELETE FROM conta WHERE codigo = ?', (codigo,))
    registrar(cx, 'excluir', 'conta', codigo, r['descricao'])
    return codigo


def base_pronta(caminho):
    """O arquivo existe e tem a contabilidade dentro?

    Existir nao basta: abrir uma conexao SQLite cria o arquivo vazio, de 0
    byte, e um arquivo vazio passaria por instalacao feita. A instalacao
    ficaria sem saida -- a tela de escolha nao volta, e tabela nenhuma
    existe. Quem decide e a tabela, nao o arquivo.
    """
    if not os.path.exists(caminho):
        return False
    try:
        cx = sqlite3.connect(f'file:{caminho}?mode=ro', uri=True, timeout=5)
        try:
            return bool(cx.execute(
                "SELECT 1 FROM sqlite_master "
                " WHERE type = 'table' AND name = 'conta'").fetchone())
        finally:
            cx.close()
    except sqlite3.Error:
        return False
