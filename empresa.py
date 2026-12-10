#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cadastro da empresa e dos exercícios.

Uma base, uma empresa. Duas escriturações nunca se misturam, o backup é um
arquivo por empresa, e não existe consulta que possa vazar lançamento de uma
para outra. Em troca, trabalhar com várias empresas é abrir uma base de cada
vez -- o que, para quem cuida de poucas, é mais simples do que administrar
permissões cruzadas.

A primeira ação depois de instalar é cadastrar a empresa. Sem ela, a ECD não
sai: o registro 0000 pede nome, CNPJ, UF e código do município, e a ECF pede
ainda endereço, natureza jurídica e CNAE.

OS INDICADORES DO REGISTRO 0000
------------------------------
Os nomes dos campos, os valores válidos e as descrições abaixo foram
transcritos do Manual de Orientação da ECD. O manual é a fonte: quando a
Receita publica leiaute novo, é ele que diz o que mudou.

Uma parte deles é da EMPRESA e não muda de ano para ano; outra parte é de cada
EXERCÍCIO. O ano de abertura mostra a diferença: ele leva
IND_SIT_INI_PER = 1 (Abertura), e os anos seguintes levam 0 (Normal).
Guardar isso na empresa daria o mesmo valor para todos os anos, e o PVA
recusaria.
"""
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import ErroEscrituracao, agora, config, registrar

# Código do IBGE de cada UF: são os dois primeiros dígitos do código do
# município, o que permite conferir se o município informado é mesmo do estado.
UF_IBGE = {
    'RO': '11', 'AC': '12', 'AM': '13', 'RR': '14', 'PA': '15', 'AP': '16',
    'TO': '17', 'MA': '21', 'PI': '22', 'CE': '23', 'RN': '24', 'PB': '25',
    'PE': '26', 'AL': '27', 'SE': '28', 'BA': '29', 'MG': '31', 'ES': '32',
    'RJ': '33', 'SP': '35', 'PR': '41', 'SC': '42', 'RS': '43', 'MS': '50',
    'MT': '51', 'GO': '52', 'DF': '53',
}

# Indicadores do 0000 que são da EMPRESA: valem para todos os exercícios.
# (campo, nome no leiaute, rótulo, padrão, opções, ajuda)
INDICADORES = [
    ('ind_nire', 'IND_NIRE', 'NIRE', '0',
     [('0', 'Não possui registro na Junta Comercial'),
      ('1', 'Possui registro na Junta Comercial')], ''),
    ('ind_grande_porte', 'IND_GRANDE_PORTE', 'Auditoria independente', '0',
     [('0', 'Não é entidade sujeita a auditoria independente'),
      ('1', 'É entidade sujeita a auditoria independente')],
     'Ativo total acima de R$ 240 milhões ou receita bruta anual acima de '
     'R$ 300 milhões.'),
    ('tip_ecd', 'TIP_ECD', 'Tipo de ECD', '0',
     [('0', 'Empresa não participante de SCP como sócio ostensivo'),
      ('1', 'Empresa participante de SCP como sócio ostensivo'),
      ('2', 'ECD da própria SCP')], ''),
    ('cod_scp', 'COD_SCP', 'CNPJ da SCP', '', None,
     'Só quando a escrituração é de uma SCP.'),
    ('ident_mf', 'IDENT_MF', 'Moeda funcional', 'N',
     [('N', 'Não'), ('S', 'Sim')],
     'S quando a escrituração abrange valores com base em moeda funcional.'),
    ('ind_esc_cons', 'IND_ESC_CONS', 'Escrituração consolidada', 'N',
     [('N', 'Não'), ('S', 'Sim')],
     'Preenchido pela controladora obrigada a demonstrações consolidadas.'),
    ('ind_centralizada', 'IND_CENTRALIZADA', 'Modalidade', '0',
     [('0', 'Escrituração centralizada'),
      ('1', 'Escrituração descentralizada')], ''),
    ('cod_plan_ref', 'COD_PLAN_REF', 'Plano referencial', '1',
     [('', 'Não faz mapeamento referencial na ECD'),
      ('1', 'PJ em Geral — Lucro Real'),
      ('2', 'PJ em Geral — Lucro Presumido'),
      ('3', 'Financeiras — Lucro Real'),
      ('4', 'Seguradoras — Lucro Real'),
      ('5', 'Imunes e Isentas em Geral'),
      ('6', 'Imunes e Isentas — Financeiras'),
      ('7', 'Imunes e Isentas — Seguradoras'),
      ('8', 'Entidades Fechadas de Previdência Complementar'),
      ('9', 'Partidos Políticos'),
      ('10', 'Financeiras — Lucro Presumido')],
     'Tem de corresponder ao perfil fiscal escolhido no plano referencial.'),
]

# Indicadores do 0000 que são de cada EXERCÍCIO.
IND_EXERCICIO = [
    ('ind_sit_esp', 'IND_SIT_ESP', 'Situação especial', '',
     [('', 'Nenhuma'), ('1', 'Cisão'), ('2', 'Fusão'),
      ('3', 'Incorporação'), ('4', 'Extinção')], ''),
    ('ind_sit_ini_per', 'IND_SIT_INI_PER', 'Início do período', '0',
     [('0', 'Normal — início no primeiro dia do ano ou do mês'),
      ('1', 'Abertura'),
      ('2', 'Resultante de cisão/fusão, remanescente de cisão, '
            'ou realizou incorporação'),
      ('3', 'Início da obrigatoriedade no curso do ano-calendário')], ''),
    ('ind_fin_esc', 'IND_FIN_ESC', 'Finalidade', '0',
     [('0', 'Original'), ('1', 'Substituta')], ''),
    ('cod_hash_sub', 'COD_HASH_SUB', 'Hash da substituída', '', None,
     'Só na escrituração substituta: o hash da que está sendo substituída.'),
    ('ind_mudanc_pc', 'IND_MUDANC_PC', 'Mudança de plano de contas', '0',
     [('0', 'Não houve mudança no plano de contas'),
      ('1', 'Houve mudança no plano de contas')], ''),
]

# Qual plano referencial corresponde a cada perfil fiscal, para que o
# COD_PLAN_REF do 0000 não contrarie a amarração das contas.
PLAN_REF_PERFIL = {
    '1': 'lucro-real-geral', '2': 'presumido-geral',
    '3': 'lucro-real-financeira', '4': 'lucro-real-seguradora',
    '5': 'imune-isenta-geral', '6': 'imune-isenta-ape',
    '7': 'imune-isenta-eapc', '8': 'imune-isenta-efpc',
    '9': 'imune-isenta-partido', '10': 'presumido-financeira',
}

CAMPOS = [
    'cnpj', 'nome', 'nome_fantasia', 'nire', 'natureza_juridica',
    'natureza_juridica_desc', 'cnae_fiscal', 'inscricao_estadual',
    'inscricao_municipal', 'logradouro', 'numero', 'complemento', 'bairro',
    'municipio', 'cod_municipio', 'uf', 'cep', 'email', 'telefone',
    'num_arquivamento', 'data_arquivamento',
] + [c for c, _, _, _, _, _ in INDICADORES]

CAMPOS_EXERCICIO = [c for c, _, _, _, _, _ in IND_EXERCICIO]

DDL = """
CREATE TABLE IF NOT EXISTS empresa (
    id INTEGER PRIMARY KEY CHECK (id = 1),   -- uma base, uma empresa
    cnpj                   TEXT NOT NULL DEFAULT '',
    nome                   TEXT NOT NULL DEFAULT '',
    nome_fantasia          TEXT NOT NULL DEFAULT '',
    nire                   TEXT NOT NULL DEFAULT '',
    natureza_juridica      TEXT NOT NULL DEFAULT '',
    natureza_juridica_desc TEXT NOT NULL DEFAULT '',
    cnae_fiscal            TEXT NOT NULL DEFAULT '',
    inscricao_estadual     TEXT NOT NULL DEFAULT '',
    inscricao_municipal    TEXT NOT NULL DEFAULT '',
    logradouro             TEXT NOT NULL DEFAULT '',
    numero                 TEXT NOT NULL DEFAULT '',
    complemento            TEXT NOT NULL DEFAULT '',
    bairro                 TEXT NOT NULL DEFAULT '',
    municipio              TEXT NOT NULL DEFAULT '',
    cod_municipio          TEXT NOT NULL DEFAULT '',
    uf                     TEXT NOT NULL DEFAULT '',
    cep                    TEXT NOT NULL DEFAULT '',
    email                  TEXT NOT NULL DEFAULT '',
    telefone               TEXT NOT NULL DEFAULT '',
    ind_nire               TEXT NOT NULL DEFAULT '0',
    ind_grande_porte       TEXT NOT NULL DEFAULT '0',
    tip_ecd                TEXT NOT NULL DEFAULT '0',
    cod_scp                TEXT NOT NULL DEFAULT '',
    ident_mf               TEXT NOT NULL DEFAULT 'N',
    ind_esc_cons           TEXT NOT NULL DEFAULT 'N',
    ind_centralizada       TEXT NOT NULL DEFAULT '0',
    cod_plan_ref           TEXT NOT NULL DEFAULT '1',
    -- O termo de abertura do livro pede o numero e a data do arquivamento
    -- dos atos constitutivos na Junta (IN DREI 82/2021, art. 5o, I, f). O
    -- NIRE nao supre: e o numero de identificacao do registro, nao o do
    -- arquivamento do ato.
    num_arquivamento       TEXT NOT NULL DEFAULT '',
    data_arquivamento      TEXT NOT NULL DEFAULT '',
    atualizado_em          TEXT NOT NULL DEFAULT '',
    atualizado_por         TEXT NOT NULL DEFAULT ''
);

-- Um registro por exercício social: as datas, a situação e o que foi
-- escriturado nele. O 0000 da ECD leva DT_INI e DT_FIM daqui, e não do
-- primeiro de janeiro presumido: o exercício de abertura começa na data de
-- início das atividades, que raramente é 1º de janeiro.
CREATE TABLE IF NOT EXISTS exercicio (
    ano         INTEGER PRIMARY KEY,
    dt_ini      TEXT NOT NULL,
    dt_fim      TEXT NOT NULL,
    situacao    TEXT NOT NULL DEFAULT 'aberto',   -- aberto | encerrado
    transmitida TEXT NOT NULL DEFAULT '',         -- data da entrega da ECD
    recibo      TEXT NOT NULL DEFAULT '',
    observacao  TEXT NOT NULL DEFAULT '',
    -- indicadores do 0000 que mudam de um exercício para outro
    ind_sit_esp     TEXT NOT NULL DEFAULT '',
    ind_sit_ini_per TEXT NOT NULL DEFAULT '0',
    ind_fin_esc     TEXT NOT NULL DEFAULT '0',
    cod_hash_sub    TEXT NOT NULL DEFAULT '',
    ind_mudanc_pc   TEXT NOT NULL DEFAULT '0'
);
"""


# ------------------------------------------------------------------ validacao
def so_digitos(s):
    return re.sub(r'\D', '', s or '')


def cnpj_valido(cnpj):
    """Dígitos verificadores do CNPJ. Erro aqui só apareceria no PVA."""
    c = so_digitos(cnpj)
    if len(c) != 14 or c == c[0] * 14:
        return False
    for corte, pesos in ((12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
                         (13, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])):
        soma = sum(int(c[i]) * pesos[i] for i in range(corte))
        d = soma % 11
        d = 0 if d < 2 else 11 - d
        if d != int(c[corte]):
            return False
    return True


def valida(dados, parcial=False):
    """Confere o cadastro. parcial=True aceita o que ainda falta preencher."""
    erros = []

    cnpj = so_digitos(dados.get('cnpj'))
    if not cnpj:
        if not parcial:
            erros.append('Informe o CNPJ.')
    elif not cnpj_valido(cnpj):
        erros.append('O CNPJ informado não é válido.')

    if not (dados.get('nome') or '').strip() and not parcial:
        erros.append('Informe a razão social.')

    uf = (dados.get('uf') or '').strip().upper()
    if uf and uf not in UF_IBGE:
        erros.append(f'UF inválida: {uf}.')
    elif not uf and not parcial:
        erros.append('Informe a UF.')

    mun = so_digitos(dados.get('cod_municipio'))
    if mun:
        if len(mun) != 7:
            erros.append('O código do município (IBGE) tem sete dígitos, '
                         'como 3550308 para São Paulo.')
        elif uf and uf in UF_IBGE and not mun.startswith(UF_IBGE[uf]):
            erros.append(
                f'O código do município {mun} não é de {uf}: os municípios '
                f'de {uf} começam com {UF_IBGE[uf]}.')
    elif not parcial:
        erros.append('Informe o código do município no IBGE.')

    cep = so_digitos(dados.get('cep'))
    if cep and len(cep) != 8:
        erros.append('O CEP tem oito dígitos.')

    nat = so_digitos(dados.get('natureza_juridica'))
    if nat and len(nat) != 4:
        erros.append('O código da natureza jurídica tem quatro dígitos, '
                     'como 2062.')

    cnae = so_digitos(dados.get('cnae_fiscal'))
    if cnae and len(cnae) != 7:
        erros.append('O CNAE fiscal tem sete dígitos, como 3101200.')

    email = (dados.get('email') or '').strip()
    if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        erros.append('O e-mail informado não parece válido.')

    # os indicadores só aceitam os valores da tabela do manual
    for campo, leiaute, rotulo, padrao, opcoes, _ in INDICADORES:
        if not opcoes:
            continue
        v = str(dados.get(campo, padrao) or '')
        if campo in ('ident_mf', 'ind_esc_cons'):
            v = v.upper()
        if v not in {o for o, _ in opcoes}:
            validos = ', '.join(o or '(vazio)' for o, _ in opcoes)
            erros.append(f'{rotulo} ({leiaute}) só aceita: {validos}.')
    return erros


def valida_plano_referencial(cx, cod_plan_ref):
    """O COD_PLAN_REF do 0000 tem de corresponder ao perfil fiscal.

    Declarar lucro real no 0000 e amarrar as contas no plano do presumido
    produz um arquivo que se contradiz.
    """
    cod = str(cod_plan_ref or '').strip()
    if not cod:
        return []
    esperado = PLAN_REF_PERFIL.get(cod)
    perfil = config(cx, 'perfil_fiscal', '')
    if not esperado or not perfil or esperado == perfil:
        return []
    r = cx.execute('SELECT regime, segmento FROM referencial_perfil '
                   ' WHERE perfil = ?', (perfil,)).fetchone()
    atual = f'{r[0]} — {r[1]}' if r else perfil
    return [f'O plano referencial {cod} do registro 0000 não corresponde ao '
            f'perfil fiscal das contas, que é {atual}. Acerte um dos dois.']


# ------------------------------------------------------------------- cadastro
# Colunas que entraram depois. CREATE TABLE IF NOT EXISTS nao acrescenta
# coluna em tabela que ja existe, entao a base de quem ja usava o sistema
# precisa disto.
COLUNAS_NOVAS = [
    ('num_arquivamento', "TEXT NOT NULL DEFAULT ''"),
    ('data_arquivamento', "TEXT NOT NULL DEFAULT ''"),
]


def prepara(cx):
    cx.executescript(DDL)
    tem = {r[1] for r in cx.execute('PRAGMA table_info(empresa)')}
    for coluna, tipo in COLUNAS_NOVAS:
        if coluna not in tem:
            cx.execute(f'ALTER TABLE empresa ADD COLUMN {coluna} {tipo}')
    if not cx.execute('SELECT 1 FROM empresa WHERE id = 1').fetchone():
        cx.execute('INSERT INTO empresa (id) VALUES (1)')


def atual(cx):
    """O cadastro da empresa, ou None se a base ainda não o tem."""
    if not cx.execute("SELECT name FROM sqlite_master WHERE type='table' "
                      " AND name='empresa'").fetchone():
        return None
    cols = [r[1] for r in cx.execute('PRAGMA table_info(empresa)')]
    if 'cnpj' not in cols:
        return None
    r = cx.execute(f'SELECT {", ".join(cols)} FROM empresa '
                   ' WHERE id = 1').fetchone()
    return dict(zip(cols, r)) if r else None


def cadastrada(cx):
    """O mínimo que a ECD exige já está preenchido?"""
    e = atual(cx)
    return bool(e and not valida(e))


def grava(cx, dados):
    erros = valida(dados)
    if erros:
        raise ErroEscrituracao(*erros)

    antes = atual(cx) or {}
    limpos = {}
    for c in CAMPOS:
        v = dados.get(c, antes.get(c, ''))
        v = ('' if v is None else str(v)).strip()
        if c in ('cnpj', 'cod_municipio', 'cep', 'natureza_juridica',
                 'cnae_fiscal', 'telefone'):
            v = so_digitos(v)
        if c in ('uf', 'ident_mf', 'ind_esc_cons'):
            v = v.upper()
        limpos[c] = v

    mudou = [c for c in CAMPOS if limpos[c] != (antes.get(c) or '')]
    cx.execute(
        'UPDATE empresa SET '
        + ', '.join(f'{c} = ?' for c in CAMPOS)
        + ', atualizado_em = ?, atualizado_por = ? WHERE id = 1',
        [limpos[c] for c in CAMPOS] + [agora(), config(cx, 'usuario', '')])

    # a configuração guardava nome e CNPJ soltos; segue espelhada para o que
    # ainda a lê
    for chave, campo in (('empresa_nome', 'nome'), ('empresa_cnpj', 'cnpj')):
        cx.execute('INSERT INTO config (chave, valor) VALUES (?, ?) '
                   'ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor',
                   (chave, limpos[campo]))

    if mudou:
        registrar(cx, 'alterar', 'empresa', limpos['nome'],
                  ', '.join(mudou[:8]) + ('…' if len(mudou) > 8 else ''))
    return limpos


# ----------------------------------------------------------------- exercicios
def _br(iso):
    return f'{iso[8:10]}/{iso[5:7]}/{iso[:4]}' if iso and len(iso) >= 10 else iso


def coerencia_periodo(ini, fim, ind):
    """As regras que o manual impõe entre as datas e os indicadores.

    REGRA_INICIO_PERIODO: a data inicial só é o primeiro dia do mês quando o
    indicador de início do período é zero. O exercício de abertura começa na
    data de início das atividades, em qualquer dia do mês, e por isso leva o
    indicador 1 (Abertura) -- com zero, o PVA recusaria.

    REGRA_FIM_PERIODO: sem situação especial, a data final tem de ser o
    último dia do mês.
    """
    import calendar
    import datetime
    erros = []
    try:
        d_ini = datetime.date.fromisoformat(ini)
        d_fim = datetime.date.fromisoformat(fim)
    except ValueError:
        return erros

    sit_ini = str(ind.get('ind_sit_ini_per', '0') or '0')
    if d_ini.day != 1 and sit_ini == '0':
        erros.append(
            f'A escrituração começa em {_br(ini)}, que não é o primeiro dia '
            'do mês, mas o início do período está marcado como Normal. '
            'Quando o exercício começa no meio do mês — abertura, cisão, '
            'fusão — o indicador tem de dizer qual é o caso.')
    if d_ini.day == 1 and d_ini.month == 1 and sit_ini not in ('0', '1',
                                                               '2', '3'):
        erros.append('Início do período com valor fora da tabela.')

    ultimo = calendar.monthrange(d_fim.year, d_fim.month)[1]
    if d_fim.day != ultimo and not str(ind.get('ind_sit_esp', '') or ''):
        erros.append(
            f'A escrituração termina em {_br(fim)}, que não é o último dia '
            'do mês, e não há situação especial informada. Cisão, fusão, '
            'incorporação ou extinção precisam ser declaradas.')
    return erros


def exercicios(cx):
    if not cx.execute("SELECT name FROM sqlite_master WHERE type='table' "
                      " AND name='exercicio'").fetchone():
        return []
    campos = ('ano', 'dt_ini', 'dt_fim', 'situacao', 'transmitida',
              'recibo', 'observacao') + tuple(CAMPOS_EXERCICIO)
    return [dict(zip(campos, r)) for r in cx.execute(
        f'SELECT {", ".join(campos)} FROM exercicio ORDER BY ano')]


def exercicio(cx, ano):
    for e in exercicios(cx):
        if e['ano'] == int(ano):
            return e
    return None


def grava_exercicio(cx, dados):
    ano = int(dados.get('ano') or 0)
    if not 1900 < ano < 2200:
        raise ErroEscrituracao('Informe o ano do exercício.')
    ini = (dados.get('dt_ini') or f'{ano}-01-01').strip()
    fim = (dados.get('dt_fim') or f'{ano}-12-31').strip()
    for d, nome in ((ini, 'inicial'), (fim, 'final')):
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', d):
            raise ErroEscrituracao(f'A data {nome} deve ser AAAA-MM-DD.')
        if int(d[:4]) != ano:
            raise ErroEscrituracao(
                f'A data {nome} {d} não é do exercício de {ano}.')
    if ini >= fim:
        raise ErroEscrituracao('A data inicial deve vir antes da final.')

    situacao = (dados.get('situacao') or 'aberto').strip()
    if situacao not in ('aberto', 'encerrado'):
        raise ErroEscrituracao('A situação é aberto ou encerrado.')

    atual = exercicio(cx, ano) or {}
    ind = {}
    for campo, leiaute, rotulo, padrao, opcoes, _ in IND_EXERCICIO:
        v = str(dados.get(campo, atual.get(campo, padrao)) or '').strip()
        if opcoes and v not in {o for o, _ in opcoes}:
            validos = ', '.join(o or '(vazio)' for o, _ in opcoes)
            raise ErroEscrituracao(
                f'{rotulo} ({leiaute}) só aceita: {validos}.')
        ind[campo] = v

    for e in coerencia_periodo(ini, fim, ind):
        raise ErroEscrituracao(e)

    colunas = ('ano', 'dt_ini', 'dt_fim', 'situacao', 'transmitida',
               'recibo', 'observacao') + tuple(CAMPOS_EXERCICIO)
    valores = (ano, ini, fim, situacao,
               (dados.get('transmitida') or '').strip(),
               (dados.get('recibo') or '').strip(),
               (dados.get('observacao') or '').strip()
               ) + tuple(ind[c] for c in CAMPOS_EXERCICIO)
    cx.execute(
        f'INSERT INTO exercicio ({", ".join(colunas)}) '
        f'VALUES ({", ".join("?" * len(colunas))}) '
        'ON CONFLICT(ano) DO UPDATE SET '
        + ', '.join(f'{c} = excluded.{c}' for c in colunas[1:]), valores)
    registrar(cx, 'alterar', 'exercicio', str(ano),
              f'{ini} a {fim}, {situacao}')
    return ano


def periodo(cx, ano):
    """As datas do exercício, caindo no ano cheio quando não houver cadastro.

    Importa: o exercício de abertura não começa em 1º de janeiro, e sim na
    data de início das atividades -- é essa data que o 0000 tem de levar.
    O mesmo vale para o exercício de encerramento, cisão, fusão ou
    incorporação, que termina antes de 31 de dezembro.
    """
    e = exercicio(cx, ano)
    if e:
        return e['dt_ini'], e['dt_fim']
    return f'{ano}-01-01', f'{ano}-12-31'


# ------------------------------------------------------------------- relatorio
def falta(cx):
    """O que ainda impede gerar a ECD, em linguagem de gente."""
    pendencias = []
    e = atual(cx)
    if not e or not e.get('cnpj'):
        pendencias.append('A empresa ainda não foi cadastrada.')
        return pendencias
    pendencias += valida(e)
    if not exercicios(cx):
        pendencias.append('Nenhum exercício social cadastrado.')
    return pendencias


def main():
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    try:
        e = atual(cx)
        if not e or not e.get('cnpj'):
            print('Empresa ainda não cadastrada.')
            print('Abra o sistema e preencha a tela de cadastro.')
            return 0
        c = e['cnpj']
        print(f'{e["nome"]}')
        if e['nome_fantasia']:
            print(f'  {e["nome_fantasia"]}')
        print(f'  CNPJ {c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}')
        if e['natureza_juridica']:
            print(f'  Natureza jurídica {e["natureza_juridica"]}'
                  + (f' — {e["natureza_juridica_desc"]}'
                     if e['natureza_juridica_desc'] else ''))
        if e['cnae_fiscal']:
            print(f'  CNAE {e["cnae_fiscal"]}')
        end = ', '.join(x for x in (e['logradouro'], e['numero'],
                                    e['bairro']) if x)
        if end:
            print(f'  {end}')
        print(f'  {e["municipio"] or "(município)"} / {e["uf"]} '
              f'— IBGE {e["cod_municipio"]}')
        if e['email']:
            print(f'  {e["email"]}')
        print()
        ex = exercicios(cx)
        if ex:
            print('Exercícios:')
            for x in ex:
                marca = ('  transmitida em ' + x['transmitida']
                         if x['transmitida'] else '')
                print(f'  {x["ano"]}  {x["dt_ini"]} a {x["dt_fim"]}  '
                      f'{x["situacao"]}{marca}')
        p = falta(cx)
        if p:
            print('\nPendências:')
            for x in p:
                print(f'  - {x}')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
