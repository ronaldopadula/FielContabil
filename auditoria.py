#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trilha de auditoria: imutavel pelo sistema, encadeada por hash.

Duas protecoes diferentes, que vale distinguir com honestidade:

  Imutabilidade pelo sistema -- dois gatilhos no SQLite recusam UPDATE e
  DELETE na tabela. Nenhum caminho do programa, nem um erro de programacao,
  altera ou apaga uma linha da trilha. Isso e garantia forte contra acidente.

  Deteccao de adulteracao -- cada linha guarda o hash da linha anterior, de
  modo que a trilha e uma corrente. Alterar ou remover uma linha quebra a
  corrente a partir dali, e verifica() aponta onde. Isso NAO impede a
  adulteracao: quem tem o arquivo da base pode remover os gatilhos, reescrever
  as linhas e recalcular a corrente inteira. Impedir isso de verdade exigiria
  guardar a trilha fora do alcance de quem a escreve -- um servico de registro
  externo, ou cadeia assinada por chave que o sistema nao possui. O que esta
  aqui detecta o que foi mexido por fora, e e o que um sistema local pode
  oferecer sem prometer o que nao cumpre.

A trilha nao e backup nem substitui o estorno: ela diz quem fez o que e
quando, nao desfaz nada.
"""
import hashlib
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import agora, quem

COLUNAS = ('digest', 'anterior', 'antes')

GATILHOS = """
DROP TRIGGER IF EXISTS auditoria_sem_alteracao;
DROP TRIGGER IF EXISTS auditoria_sem_exclusao;

CREATE TRIGGER auditoria_sem_alteracao BEFORE UPDATE ON auditoria
BEGIN
    SELECT RAISE(ABORT, 'A trilha de auditoria não pode ser alterada.');
END;

CREATE TRIGGER auditoria_sem_exclusao BEFORE DELETE ON auditoria
BEGIN
    SELECT RAISE(ABORT, 'A trilha de auditoria não pode ser excluída.');
END;
"""


def prepara(cx):
    """Acrescenta as colunas da corrente e instala os gatilhos."""
    tem = {r[1] for r in cx.execute('PRAGMA table_info(auditoria)')}
    # o gatilho de UPDATE nao impede ALTER TABLE, mas por clareza as colunas
    # entram antes de os gatilhos existirem
    cx.executescript('DROP TRIGGER IF EXISTS auditoria_sem_alteracao;'
                     'DROP TRIGGER IF EXISTS auditoria_sem_exclusao;')
    for col in COLUNAS:
        if col not in tem:
            cx.execute(f"ALTER TABLE auditoria ADD COLUMN {col} TEXT "
                       f"NOT NULL DEFAULT ''")
    cx.execute('CREATE INDEX IF NOT EXISTS ix_auditoria_quando '
               '  ON auditoria (quando)')
    cx.executescript(GATILHOS)


def _digest(anterior, linha):
    """Hash da linha, amarrado ao hash da linha anterior."""
    texto = '\x1f'.join(str(x or '') for x in linha)
    return hashlib.sha256(
        (anterior + '\x1e' + texto).encode('utf-8')).hexdigest()


def registrar(cx, operacao, entidade, referencia, detalhe='', antes=''):
    """Grava uma linha na trilha, ligada à anterior.

    Levanta sqlite3.OperationalError se a base ainda nao tem as colunas da
    corrente -- quem chama cai no caminho antigo.
    """
    r = cx.execute('SELECT digest FROM auditoria ORDER BY id DESC '
                   ' LIMIT 1').fetchone()
    anterior = (r[0] if r else '') or ''
    linha = (agora(), quem(cx), operacao, entidade, referencia, detalhe,
             antes)
    cx.execute('INSERT INTO auditoria (quando, usuario, operacao, entidade, '
               ' referencia, detalhe, antes, anterior, digest) '
               ' VALUES (?,?,?,?,?,?,?,?,?)',
               linha + (anterior, _digest(anterior, linha)))


def verifica(cx):
    """Refaz a corrente e aponta a primeira linha que nao confere."""
    tem = {r[1] for r in cx.execute('PRAGMA table_info(auditoria)')}
    if 'digest' not in tem:
        return {'preparada': False, 'linhas': 0, 'intacta': None,
                'quebra': None}
    anterior = ''
    n = 0
    for r in cx.execute('SELECT id, quando, usuario, operacao, entidade, '
                        '       referencia, detalhe, antes, anterior, digest '
                        '  FROM auditoria ORDER BY id'):
        n += 1
        if (r[8] or '') != anterior:
            return {'preparada': True, 'linhas': n, 'intacta': False,
                    'quebra': r[0],
                    'motivo': 'a linha não aponta para a anterior — '
                              'alguma linha foi removida ou reordenada'}
        esperado = _digest(anterior, r[1:8])
        if r[9] != esperado:
            return {'preparada': True, 'linhas': n, 'intacta': False,
                    'quebra': r[0],
                    'motivo': 'o conteúdo da linha não corresponde ao seu '
                              'próprio resumo — a linha foi alterada'}
        anterior = r[9]
    return {'preparada': True, 'linhas': n, 'intacta': True, 'quebra': None}


def imutavel(cx):
    """Os dois gatilhos estao instalados?"""
    t = {r[0] for r in cx.execute(
        "SELECT name FROM sqlite_master WHERE type = 'trigger' "
        "   AND tbl_name = 'auditoria'")}
    return {'auditoria_sem_alteracao', 'auditoria_sem_exclusao'} <= t


def consulta(cx, de='', ate='', usuario='', operacao='', entidade='',
             limite=300):
    sql = ['SELECT id, quando, usuario, operacao, entidade, referencia, '
           '       detalhe, antes FROM auditoria WHERE 1 = 1']
    arg = []
    for campo, valor in (('quando', None), ('usuario', usuario),
                         ('operacao', operacao), ('entidade', entidade)):
        if valor:
            sql.append(f' AND {campo} = ?')
            arg.append(valor)
    if de:
        sql.append(' AND quando >= ?')
        arg.append(de)
    if ate:
        sql.append(' AND quando <= ?')
        arg.append(ate + ' 23:59:59' if len(ate) == 10 else ate)
    sql.append(' ORDER BY id DESC LIMIT ?')
    arg.append(int(limite))
    campos = ('id', 'quando', 'usuario', 'operacao', 'entidade',
              'referencia', 'detalhe', 'antes')
    return [dict(zip(campos, r)) for r in cx.execute(''.join(sql), arg)]


def resumo(cx):
    return {
        'linhas': cx.execute('SELECT COUNT(*) FROM auditoria').fetchone()[0],
        'operacoes': [dict(zip(('operacao', 'n'), r)) for r in cx.execute(
            'SELECT operacao, COUNT(*) FROM auditoria '
            ' GROUP BY operacao ORDER BY COUNT(*) DESC')],
        'usuarios': [dict(zip(('usuario', 'n'), r)) for r in cx.execute(
            "SELECT usuario, COUNT(*) FROM auditoria WHERE usuario <> '' "
            " GROUP BY usuario ORDER BY COUNT(*) DESC")],
        'primeira': (cx.execute('SELECT MIN(quando) FROM auditoria'
                                ).fetchone()[0] or ''),
        'ultima': (cx.execute('SELECT MAX(quando) FROM auditoria'
                              ).fetchone()[0] or ''),
        'imutavel': imutavel(cx),
    }


def main():
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    try:
        r = resumo(cx)
        v = verifica(cx)
        print(f'Linhas na trilha : {r["linhas"]}')
        if r['linhas']:
            print(f'De               : {r["primeira"]}')
            print(f'Até              : {r["ultima"]}')
        print(f'Gatilhos         : '
              f'{"instalados" if r["imutavel"] else "AUSENTES"}')
        if not v['preparada']:
            print('Corrente         : não preparada — rode migrar_acesso.py')
        elif v['intacta']:
            print(f'Corrente         : intacta nas {v["linhas"]} linhas')
        else:
            print(f'Corrente         : QUEBRADA na linha {v["quebra"]}')
            print(f'                   {v["motivo"]}')
        if r['operacoes']:
            print('\nPor operação:')
            for o in r['operacoes']:
                print(f'  {o["operacao"]:14} {o["n"]:6}')
        if r['usuarios']:
            print('\nPor usuário:')
            for u in r['usuarios']:
                print(f'  {u["usuario"][:30]:30} {u["n"]:6}')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
