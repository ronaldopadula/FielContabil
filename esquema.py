#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O esquema da base: a forma que toda empresa tem.

Até aqui isto morava dentro do ETL que reconstruiu a escrituração de uma
empresa específica, e os acréscimos moravam repetidos em dois lugares. Era o
bastante enquanto havia uma base só. Com uma base por empresa e o sistema
publicado, o esquema precisa de um lugar próprio -- e de um lugar só, porque
esquema duplicado diverge, e esquema que diverge só aparece quando a migração
de alguém falha a quilômetros daqui.

Duas partes, e a divisão é histórica, não conceitual:

  BASE        as tabelas que vieram da leitura dos arquivos SPED
  ACRESCIMOS  o que a escrituração pelo sistema exigiu depois

Quem cria uma base nova aplica as duas (nova_empresa.py). Quem tem uma base
antiga recebe só os ACRESCIMOS, pela migração 1 (migrar_tudo.py). Por isso
ACRESCIMOS tem de ser idempotente: roda em base nova e em base velha.
"""

BASE = """
PRAGMA journal_mode=WAL;

-- Retrato do que cada arquivo trouxe, por exercício. Não é o cadastro da
-- empresa (tabela 'empresa', criada por empresa.py) nem o dos exercícios.
CREATE TABLE IF NOT EXISTS resumo_exercicio (
    ano INTEGER PRIMARY KEY, uf TEXT, nome TEXT, dt_ini TEXT, dt_fim TEXT,
    qtd_lancamentos INTEGER, qtd_partidas INTEGER, movimento REAL
);

CREATE TABLE IF NOT EXISTS conta (
    codigo TEXT PRIMARY KEY, descricao TEXT, tipo TEXT, nivel INTEGER,
    cod_sup TEXT, natureza TEXT, referencial TEXT, bloco TEXT, grupo TEXT,
    fluxo TEXT NOT NULL DEFAULT '', sem_caixa INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_conta_sup ON conta(cod_sup);
CREATE INDEX IF NOT EXISTS ix_conta_grupo ON conta(grupo);

CREATE TABLE IF NOT EXISTS lancamento (
    id INTEGER PRIMARY KEY, ano INTEGER, num_ecd INTEGER, data TEXT,
    valor REAL, ind_lcto TEXT, numero TEXT, diario TEXT,
    parceiro TEXT, referencia TEXT, historico TEXT, situacao TEXT
);
CREATE INDEX IF NOT EXISTS ix_lanc_ano ON lancamento(ano);
CREATE INDEX IF NOT EXISTS ix_lanc_data ON lancamento(data);
CREATE INDEX IF NOT EXISTS ix_lanc_num ON lancamento(numero);

CREATE TABLE IF NOT EXISTS partida (
    id INTEGER PRIMARY KEY, lancamento_id INTEGER, ano INTEGER, data TEXT,
    conta TEXT, valor REAL, dc TEXT, debito REAL, credito REAL,
    texto_ecd TEXT, cod_hist_pad TEXT, referencia TEXT, parceiro TEXT,
    diario TEXT,
    FOREIGN KEY(lancamento_id) REFERENCES lancamento(id)
);
CREATE INDEX IF NOT EXISTS ix_part_conta ON partida(conta);
CREATE INDEX IF NOT EXISTS ix_part_data ON partida(data);
CREATE INDEX IF NOT EXISTS ix_part_ano ON partida(ano);
CREATE INDEX IF NOT EXISTS ix_part_lanc ON partida(lancamento_id);

CREATE TABLE IF NOT EXISTS historico_padrao (
    ano INTEGER, codigo TEXT, descricao TEXT
);

-- Saldos como o arquivo transmitido os declarou. Servem de conferência
-- contra o que o sistema recalcula: divergir aqui é sinal, não detalhe.
CREATE TABLE IF NOT EXISTS saldo_ecd (
    ano INTEGER, conta TEXT, dt_ini TEXT, dt_fim TEXT,
    sld_ini REAL, dc_ini TEXT, debitos REAL, creditos REAL,
    sld_fim REAL, dc_fim TEXT
);
CREATE INDEX IF NOT EXISTS ix_saldo ON saldo_ecd(ano, conta);

CREATE TABLE IF NOT EXISTS demonstracao (
    ano INTEGER, tipo TEXT, dt_ini TEXT, dt_fim TEXT,
    ordem INTEGER, cod_agl TEXT, ind_cod_agl TEXT,
    nivel INTEGER, cod_agl_sup TEXT, grupo TEXT, descricao TEXT,
    vl_ini REAL, dc_ini TEXT, vl_fim REAL, dc_fim TEXT
);
CREATE INDEX IF NOT EXISTS ix_dem ON demonstracao(ano, tipo, dt_fim);

CREATE VIRTUAL TABLE IF NOT EXISTS busca USING fts5(
    partida_id UNINDEXED, historico, referencia, texto_ecd, parceiro,
    conta, conta_nome,
    tokenize="unicode61 remove_diacritics 2"
);
"""

# O que a escrituração pelo sistema exigiu além do que os arquivos traziam.
# IDEMPOTENTE: roda em base nova, onde nada existe, e em base antiga, onde
# parte já existe. Daí o IF NOT EXISTS em tudo e o ALTER TABLE protegido.
ACRESCIMOS = """
CREATE TABLE IF NOT EXISTS config (chave TEXT PRIMARY KEY, valor TEXT);

CREATE TABLE IF NOT EXISTS diario (
    codigo TEXT PRIMARY KEY, nome TEXT, tipo TEXT, conta_padrao TEXT,
    ativo INTEGER DEFAULT 1, ordem INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS saldo_abertura (
    exercicio INTEGER, conta TEXT, valor REAL,
    PRIMARY KEY (exercicio, conta)
);

CREATE TABLE IF NOT EXISTS modelo (
    id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT, diario TEXT,
    referencia TEXT, historico TEXT, ativo INTEGER DEFAULT 1,
    criado_em TEXT, criado_por TEXT
);

CREATE TABLE IF NOT EXISTS modelo_partida (
    id INTEGER PRIMARY KEY AUTOINCREMENT, modelo_id INTEGER, ordem INTEGER,
    conta TEXT, dc TEXT, formula TEXT, texto TEXT
);

CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT, usuario TEXT,
    operacao TEXT, entidade TEXT, referencia TEXT, detalhe TEXT
);
CREATE INDEX IF NOT EXISTS ix_aud_quando ON auditoria(quando);
CREATE INDEX IF NOT EXISTS ix_aud_ref ON auditoria(entidade, referencia);

CREATE TABLE IF NOT EXISTS extrato (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conta TEXT, data TEXT,
    documento TEXT, descricao TEXT, valor REAL, importado_em TEXT,
    partida_id INTEGER, conciliado_em TEXT
);
CREATE INDEX IF NOT EXISTS ix_ext_conta ON extrato(conta, data);
CREATE INDEX IF NOT EXISTS ix_ext_part ON extrato(partida_id);

-- Cada livro emitido para autenticacao. O numero de ordem tem de ser
-- sequencial por tipo de livro e nao pode se repetir -- a IN DREI 82/2021
-- o exige no termo de abertura e no de encerramento (art. 5o, I, b e II,
-- b). Guardar aqui e o que permite propor o proximo numero e provar depois
-- qual periodo cada livro cobriu.
CREATE TABLE IF NOT EXISTS livro (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,                -- diario | razao
    numero_ordem INTEGER NOT NULL,
    dt_ini TEXT NOT NULL, dt_fim TEXT NOT NULL,
    folhas INTEGER NOT NULL DEFAULT 0,
    lancamentos INTEGER NOT NULL DEFAULT 0,
    emitido_em TEXT NOT NULL DEFAULT '',
    emitido_por TEXT NOT NULL DEFAULT '',
    observacao TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_livro_ordem
    ON livro(tipo, numero_ordem);

-- Notas explicativas, por exercicio. O numero e o que aparece como
-- marcador nas demonstracoes, e por isso e sequencial e unico dentro do
-- exercicio: uma nota 5 que vira 6 sozinha deixa a demonstracao apontando
-- para a nota errada.
CREATE TABLE IF NOT EXISTS nota (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exercicio INTEGER NOT NULL,
    numero INTEGER NOT NULL,
    titulo TEXT NOT NULL DEFAULT '',
    texto TEXT NOT NULL DEFAULT '',
    criada_em TEXT NOT NULL DEFAULT '',
    criada_por TEXT NOT NULL DEFAULT '',
    alterada_em TEXT NOT NULL DEFAULT '',
    alterada_por TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_nota_num
    ON nota(exercicio, numero);

-- Onde cada nota e marcada. Uma nota pode marcar a peca inteira (conta
-- vazia) ou uma linha dela.
CREATE TABLE IF NOT EXISTS nota_marca (
    nota_id INTEGER NOT NULL,
    peca TEXT NOT NULL,              -- BP | DRE | DRA | DMPL | DLPA | DFC
    conta TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (nota_id, peca, conta)
);
"""

# Colunas novas em tabelas que já existiam. O SQLite não tem
# "ALTER TABLE ADD COLUMN IF NOT EXISTS", então a repetição é tratada aqui.
COLUNAS = [
    ('lancamento', 'estado', "TEXT NOT NULL DEFAULT 'escriturado'"),
    ('lancamento', 'origem', "TEXT NOT NULL DEFAULT ''"),
    ('lancamento', 'modelo_id', 'INTEGER'),
    ('lancamento', 'estorna_id', 'INTEGER'),
    ('lancamento', 'criado_em', "TEXT NOT NULL DEFAULT ''"),
    ('lancamento', 'criado_por', "TEXT NOT NULL DEFAULT ''"),
    ('lancamento', 'alterado_em', "TEXT NOT NULL DEFAULT ''"),
    ('lancamento', 'alterado_por', "TEXT NOT NULL DEFAULT ''"),
    # Autorização: quem revisou, que não pode ser quem digitou.
    ('lancamento', 'autorizado_em', "TEXT NOT NULL DEFAULT ''"),
    ('lancamento', 'autorizado_por', "TEXT NOT NULL DEFAULT ''"),
    # Retificação (ITG 2000 (R1), itens 31 a 36): a qual lançamento esta
    # retificação se refere e por qual das três formas.
    ('lancamento', 'retifica_id', 'INTEGER'),
    ('lancamento', 'retificacao', "TEXT NOT NULL DEFAULT ''"),
    ('conta', 'ativa', 'INTEGER NOT NULL DEFAULT 1'),
    ('conta', 'origem', "TEXT NOT NULL DEFAULT ''"),
    ('conta', 'criada_em', "TEXT NOT NULL DEFAULT ''"),
    ('conta', 'criada_por', "TEXT NOT NULL DEFAULT ''"),
    ('conta', 'observacao', "TEXT NOT NULL DEFAULT ''"),
    ('partida', 'extrato_id', 'INTEGER'),
    # A DFC precisa saber, de cada conta, em que atividade o dinheiro que
    # passou por ela se enquadra -- e quais itens de resultado não afetam
    # caixa. Isso não se deduz do codigo da conta com seguranca: deduzir
    # daria uma demonstracao verossimil e errada. O sistema SUGERE e quem
    # escritura confirma.
    #   fluxo:     C caixa e equivalentes | O operacional
    #              I investimento | F financiamento | '' nao classificada
    #   sem_caixa: 1 para depreciacao, amortizacao, provisao e afins --
    #              os ajustes da conciliacao do item 20A do CPC 03
    ('conta', 'fluxo', "TEXT NOT NULL DEFAULT ''"),
    ('conta', 'sem_caixa', 'INTEGER NOT NULL DEFAULT 0'),
]


def aplica_acrescimos(cx):
    """Aplica ACRESCIMOS e as colunas que faltarem. Pode rodar duas vezes."""
    cx.executescript(ACRESCIMOS)
    for tabela, coluna, tipo in COLUNAS:
        tem = {r[1] for r in cx.execute(f'PRAGMA table_info({tabela})')}
        if coluna not in tem:
            cx.execute(f'ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}')


def cria_tudo(cx):
    """Base nova: o esquema inteiro, do zero."""
    cx.executescript(BASE)
    aplica_acrescimos(cx)
