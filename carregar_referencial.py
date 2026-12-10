#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Carrega os planos de contas referenciais da Receita Federal na base.

Le tabelas/plano-referencial.csv e tabelas/referencial-perfil.csv -- gerados
por extrair_referencial.py a partir das Tabelas Dinamicas da ECF -- e cria:

    referencial_perfil   os onze perfis fiscais e as duas tabelas de cada um
    plano_referencial    as contas do referencial, com vigencia
    conta_referencial    o vinculo entre a conta da empresa e a referencial

Usa somente a biblioteca padrao. Pode ser executado de novo sem risco: a carga
substitui o referencial e preserva os vinculos.

    python3 carregar_referencial.py
"""
import csv
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

DDL = """
CREATE TABLE IF NOT EXISTS referencial_perfil (
    perfil          TEXT PRIMARY KEY,
    regime          TEXT NOT NULL,
    segmento        TEXT NOT NULL,
    tab_patrimonial TEXT NOT NULL,
    tab_resultado   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plano_referencial (
    tabela     TEXT NOT NULL,
    codigo     TEXT NOT NULL,
    descricao  TEXT NOT NULL,
    tipo       TEXT NOT NULL,              -- A analitica | S sintetica
    nivel      INTEGER NOT NULL,
    superior   TEXT NOT NULL DEFAULT '',
    natureza   TEXT NOT NULL,              -- 01 ativo 02 passivo 03 PL 04 result
    dt_ini     TEXT NOT NULL,
    dt_fim     TEXT NOT NULL DEFAULT '',   -- em branco = vigente
    orientacao TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (tabela, codigo, dt_ini)
);

CREATE INDEX IF NOT EXISTS ix_ref_tabela   ON plano_referencial (tabela, tipo);
CREATE INDEX IF NOT EXISTS ix_ref_superior ON plano_referencial (tabela, superior);

-- O vinculo tem vigencia propria: quando a Receita extingue uma conta
-- referencial, a amarracao muda a partir de uma data e as escrituracoes
-- anteriores precisam continuar reproduziveis com a amarracao da epoca.
CREATE TABLE IF NOT EXISTS conta_referencial (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    conta       TEXT NOT NULL,
    tabela      TEXT NOT NULL,
    referencial TEXT NOT NULL,
    dt_ini      TEXT NOT NULL,
    dt_fim      TEXT NOT NULL DEFAULT '',
    criado_em   TEXT NOT NULL DEFAULT '',
    criado_por  TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_cref_conta ON conta_referencial (conta);
CREATE INDEX IF NOT EXISTS ix_cref_ref   ON conta_referencial (tabela, referencial);
"""


def le_csv(caminho):
    with open(caminho, encoding='utf-8-sig', newline='') as fh:
        return list(csv.DictReader(fh, delimiter=';'))


def carrega(cx, pasta=None):
    pasta = pasta or os.path.join(BASE, 'tabelas')
    arq_plano = os.path.join(pasta, 'plano-referencial.csv')
    arq_perfil = os.path.join(pasta, 'referencial-perfil.csv')
    for a in (arq_plano, arq_perfil):
        if not os.path.exists(a):
            raise FileNotFoundError(
                f'{os.path.basename(a)} nao encontrado em {pasta}. '
                'Rode extrair_referencial.py primeiro.')

    cx.executescript(DDL)

    perfis = le_csv(arq_perfil)
    cx.execute('DELETE FROM referencial_perfil')
    cx.executemany(
        'INSERT INTO referencial_perfil '
        '(perfil, regime, segmento, tab_patrimonial, tab_resultado) '
        'VALUES (?, ?, ?, ?, ?)',
        [(p['perfil'], p['regime'], p['segmento'],
          p['tab_patrimonial'], p['tab_resultado']) for p in perfis])

    plano = le_csv(arq_plano)
    cx.execute('DELETE FROM plano_referencial')
    cx.executemany(
        'INSERT INTO plano_referencial '
        '(tabela, codigo, descricao, tipo, nivel, superior, natureza, '
        ' dt_ini, dt_fim, orientacao) '
        'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        [(r['tabela'], r['codigo'], r['descricao'], r['tipo'],
          int(r['nivel'] or 0), r['superior'], r['natureza'],
          r['dt_ini'], r['dt_fim'], r['orientacao']) for r in plano])

    return len(plano), len(perfis)


def main():
    db = os.path.join(BASE, 'contabilidade.db')
    if not os.path.exists(db):
        print(f'Base nao encontrada: {db}')
        return 1
    cx = sqlite3.connect(db)
    try:
        with cx:
            n, p = carrega(cx)
        print(f'{n} contas referenciais em {p} perfis fiscais.\n')
        for r in cx.execute(
                'SELECT rp.regime, rp.segmento, rp.tab_patrimonial, '
                '       rp.tab_resultado, '
                '       (SELECT COUNT(*) FROM plano_referencial pr '
                '         WHERE pr.tabela IN (rp.tab_patrimonial, '
                '                             rp.tab_resultado) '
                '           AND pr.dt_fim = \'\') '
                '  FROM referencial_perfil rp ORDER BY rp.rowid'):
            print(f'  {r[0]:22} {r[1][:46]:46} '
                  f'{r[2]}+{r[3]:6} {r[4]:5} vigentes')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
