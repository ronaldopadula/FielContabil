#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Signatarios da escrituracao -- o registro J930 da ECD.

Quem assina o livro nao e quem opera o sistema. O contador responsavel tecnico
pode nunca ter aberto esta tela, e o representante legal da empresa quase nunca
abre. Por isso signatario e cadastro proprio, com vinculo opcional a um
usuario.

O J930 leva onze campos, nesta ordem:

    nome, CPF, qualificacao em texto, codigo da qualificacao, numero do CRC,
    e-mail, telefone, UF do CRC, sequencial do CRC, data do CRC,
    indicador de responsavel legal

Sobre a tabela de qualificacao (COD_ASSIN): os codigos 900 (contador) e 001
(pessoa juridica) estao confirmados contra arquivos que o PVA aceitou. Os
demais vieram de fonte secundaria e estao marcados "a conferir" em
tabelas/qualificacao-assinante.csv. Antes de usar um deles, confira no manual
da ECD em sped.rfb.gov.br -- o sistema nao os apresenta como oficiais.
"""
import csv
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import ErroEscrituracao, agora, config, registrar
from usuarios import cpf_valido

DDL = """
CREATE TABLE IF NOT EXISTS signatario (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT NOT NULL,
    documento   TEXT NOT NULL DEFAULT '',   -- CPF, ou CNPJ na pessoa juridica
    qualificacao TEXT NOT NULL DEFAULT '',  -- o cargo, em texto
    cod_assin   TEXT NOT NULL,              -- codigo da tabela da ECD
    crc         TEXT NOT NULL DEFAULT '',
    crc_uf      TEXT NOT NULL DEFAULT '',
    crc_seq     TEXT NOT NULL DEFAULT '',
    crc_data    TEXT NOT NULL DEFAULT '',
    email       TEXT NOT NULL DEFAULT '',
    fone        TEXT NOT NULL DEFAULT '',
    resp_legal  INTEGER NOT NULL DEFAULT 0, -- vira S ou N no J930
    usuario     TEXT NOT NULL DEFAULT '',   -- vinculo opcional
    ordem       INTEGER NOT NULL DEFAULT 0,
    ativo       INTEGER NOT NULL DEFAULT 1,
    criado_em   TEXT NOT NULL DEFAULT '',
    criado_por  TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS qualificacao_assinante (
    codigo    TEXT PRIMARY KEY,
    descricao TEXT NOT NULL,
    origem    TEXT NOT NULL DEFAULT ''      -- transmitido | a conferir
);
"""

# Codigos que exigem CRC: o profissional contabil assina como tal.
EXIGE_CRC = ('900',)
UF = ('AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR '
      'RS SC SE SP TO').split()


def prepara(cx):
    cx.executescript(DDL)
    arq = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'tabelas', 'qualificacao-assinante.csv')
    if os.path.exists(arq):
        with open(arq, encoding='utf-8-sig', newline='') as fh:
            linhas = [(r['codigo'].strip(), r['descricao'].strip(),
                       r.get('origem', '').strip())
                      for r in csv.DictReader(fh, delimiter=';')
                      if r.get('codigo', '').strip()]
        cx.executemany('INSERT OR REPLACE INTO qualificacao_assinante '
                       '(codigo, descricao, origem) VALUES (?, ?, ?)', linhas)


def qualificacoes(cx):
    return [{'codigo': r[0], 'descricao': r[1], 'origem': r[2],
             'conferido': r[2] == 'transmitido'}
            for r in cx.execute('SELECT codigo, descricao, origem '
                                '  FROM qualificacao_assinante '
                                ' ORDER BY codigo')]


def valida(cx, dados, id_atual=None):
    erros = []
    if not (dados.get('nome') or '').strip():
        erros.append('Informe o nome do signatário.')

    cod = (dados.get('cod_assin') or '').strip()
    if not re.fullmatch(r'\d{3}', cod):
        erros.append('O código da qualificação tem três dígitos, '
                     'como 900 para o contador.')
    elif not cx.execute('SELECT 1 FROM qualificacao_assinante '
                        ' WHERE codigo = ?', (cod,)).fetchone():
        erros.append(f'O código {cod} não está na tabela de qualificação. '
                     'Confira no manual da ECD.')

    doc = re.sub(r'\D', '', dados.get('documento') or '')
    if not doc:
        erros.append('Informe o CPF do signatário, ou o CNPJ se for '
                     'a pessoa jurídica.')
    elif len(doc) == 11:
        if not cpf_valido(doc):
            erros.append('O CPF informado não é válido.')
    elif len(doc) != 14:
        erros.append('O documento deve ter 11 dígitos (CPF) '
                     'ou 14 (CNPJ).')

    if cod in EXIGE_CRC:
        if not (dados.get('crc') or '').strip():
            erros.append('O contador assina com o número do CRC.')
        uf = (dados.get('crc_uf') or '').strip().upper()
        if not uf:
            erros.append('Informe a UF do CRC.')
        elif uf not in UF:
            erros.append(f'UF do CRC inválida: {uf}.')

    data = (dados.get('crc_data') or '').strip()
    if data and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', data):
        erros.append('A data do CRC deve estar no formato AAAA-MM-DD.')

    email = (dados.get('email') or '').strip()
    if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        erros.append('O e-mail informado não parece válido.')
    return erros


def grava(cx, dados, id_atual=None):
    erros = valida(cx, dados, id_atual)
    if erros:
        raise ErroEscrituracao(*erros)

    campos = (
        dados['nome'].strip(),
        re.sub(r'\D', '', dados.get('documento') or ''),
        (dados.get('qualificacao') or '').strip(),
        dados['cod_assin'].strip(),
        (dados.get('crc') or '').strip(),
        (dados.get('crc_uf') or '').strip().upper(),
        (dados.get('crc_seq') or '').strip(),
        (dados.get('crc_data') or '').strip(),
        (dados.get('email') or '').strip(),
        re.sub(r'\D', '', dados.get('fone') or ''),
        1 if dados.get('resp_legal') else 0,
        (dados.get('usuario') or '').strip(),
        int(dados.get('ordem') or 0),
        1 if dados.get('ativo', 1) else 0,
    )
    if id_atual:
        cx.execute('UPDATE signatario SET nome=?, documento=?, '
                   ' qualificacao=?, cod_assin=?, crc=?, crc_uf=?, crc_seq=?, '
                   ' crc_data=?, email=?, fone=?, resp_legal=?, usuario=?, '
                   ' ordem=?, ativo=? WHERE id=?', campos + (id_atual,))
        registrar(cx, 'alterar', 'signatario', dados['nome'].strip())
        return id_atual
    cur = cx.execute(
        'INSERT INTO signatario (nome, documento, qualificacao, cod_assin, '
        ' crc, crc_uf, crc_seq, crc_data, email, fone, resp_legal, usuario, '
        ' ordem, ativo, criado_em, criado_por) '
        ' VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        campos + (agora(), config(cx, 'usuario', '')))
    registrar(cx, 'criar', 'signatario', dados['nome'].strip(),
              f'qualificação {dados["cod_assin"]}')
    return cur.lastrowid


def lista(cx, so_ativos=False):
    sql = ('SELECT id, nome, documento, qualificacao, cod_assin, crc, crc_uf, '
           '       crc_seq, crc_data, email, fone, resp_legal, usuario, '
           '       ordem, ativo FROM signatario')
    if so_ativos:
        sql += ' WHERE ativo = 1'
    sql += ' ORDER BY ativo DESC, ordem, id'
    campos = ('id', 'nome', 'documento', 'qualificacao', 'cod_assin', 'crc',
              'crc_uf', 'crc_seq', 'crc_data', 'email', 'fone', 'resp_legal',
              'usuario', 'ordem', 'ativo')
    return [dict(zip(campos, r)) for r in cx.execute(sql)]


def exclui(cx, id_):
    r = cx.execute('SELECT nome FROM signatario WHERE id = ?',
                   (id_,)).fetchone()
    if not r:
        raise ErroEscrituracao('Signatário não encontrado.')
    cx.execute('DELETE FROM signatario WHERE id = ?', (id_,))
    registrar(cx, 'excluir', 'signatario', r[0])
    return True


def para_j930(cx):
    """Os onze campos do J930, na ordem do leiaute, para cada signatario ativo."""
    def ddmmaaaa(iso):
        # o SPED escreve data como DDMMAAAA; a base guarda AAAA-MM-DD
        return f'{iso[8:10]}{iso[5:7]}{iso[:4]}' if len(iso or '') == 10 else ''

    assinantes = []
    for s in lista(cx, so_ativos=True):
        assinantes.append((
            s['nome'], s['documento'], s['qualificacao'], s['cod_assin'],
            s['crc'], s['email'], s['fone'], s['crc_uf'], s['crc_seq'],
            ddmmaaaa(s['crc_data']),
            'S' if s['resp_legal'] else 'N'))
    return assinantes


def confere(cx):
    """O que falta para a ECD poder ser assinada."""
    ativos = lista(cx, so_ativos=True)
    problemas = []
    if not ativos:
        problemas.append('Nenhum signatário cadastrado. A ECD exige ao menos '
                         'o contador e o representante legal da empresa.')
        return problemas
    contadores = [s for s in ativos if s['cod_assin'] in EXIGE_CRC]
    if not contadores:
        problemas.append('Nenhum contador entre os signatários. A ECD exige a '
                         'assinatura do profissional contábil (código 900).')
    if not any(s['resp_legal'] for s in ativos):
        problemas.append('Nenhum signatário marcado como responsável legal.')
    for s in ativos:
        for e in valida(cx, s, s['id']):
            problemas.append(f'{s["nome"]}: {e}')
    avisos = [q['codigo'] for q in qualificacoes(cx)
              if not q['conferido']
              and q['codigo'] in {s['cod_assin'] for s in ativos}]
    for cod in avisos:
        problemas.append(
            f'O código de qualificação {cod} não foi conferido em fonte '
            'oficial — confira no manual da ECD antes de transmitir.')
    return problemas


def main():
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    try:
        with cx:
            prepara(cx)
        s = lista(cx)
        if not s:
            print('Nenhum signatário cadastrado.\n')
            print('A ECD exige ao menos dois: o contador (código 900, com '
                  'CRC) e\no representante legal da empresa (responsável '
                  'legal marcado).')
            print('\nCadastre na tela Configuração do sistema.')
        else:
            print(f'{len(s)} signatário(s):\n')
            for x in s:
                marca = '' if x['ativo'] else '  (inativo)'
                resp = ' — responsável legal' if x['resp_legal'] else ''
                crc = f'  CRC {x["crc_uf"]} {x["crc"]}' if x['crc'] else ''
                print(f'  [{x["cod_assin"]}] {x["nome"][:38]:38}'
                      f'{crc}{resp}{marca}')
        print()
        p = confere(cx)
        if p:
            print('Pendências:')
            for x in p:
                print(f'  - {x}')
        else:
            print('Os signatários estão completos para a assinatura da ECD.')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
