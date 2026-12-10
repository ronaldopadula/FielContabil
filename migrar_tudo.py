#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prepara a base, da versão em que ela estiver até a versão atual.

Até aqui cada mudança de esquema virava um script próprio, e alguém precisava
saber quais rodar e em que ordem. Isso funciona enquanto há uma base só e quem a mantém escreveu os
scripts. Não funciona quando outra pessoa instala o sistema, nem quando há
uma base por empresa e elas estão em versões diferentes.

Agora a base registra em que versão está, e este programa aplica o que
falta, na ordem, uma vez cada. Rodá-lo de novo não faz mal: ele não repete
o que já aplicou.

    python3 migrar_tudo.py              mostra o que falta
    python3 migrar_tudo.py --aplicar    aplica
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

CONTROLE = """
CREATE TABLE IF NOT EXISTS migracao (
    versao    INTEGER PRIMARY KEY,
    nome      TEXT NOT NULL,
    aplicada  TEXT NOT NULL
);
"""


# ----------------------------------------------------------------- migrações
# Cada uma recebe a conexão e faz o seu trabalho. Precisam ser idempotentes:
# uma base restaurada de backup antigo pode ter parte do esquema já criada.

def m01_escrituracao(cx):
    """Tabelas e colunas da escrituração: config, diários, modelos, extrato."""
    import esquema
    esquema.aplica_acrescimos(cx)


def m02_referencial(cx):
    """Planos de contas referenciais da Receita e a amarração com vigência."""
    import carregar_referencial
    carregar_referencial.carrega(cx)


def m03_acesso(cx):
    """Usuários, sessões, signatários e a trilha de auditoria encadeada."""
    import auditoria
    import signatarios
    import usuarios
    usuarios.prepara(cx)
    signatarios.prepara(cx)
    auditoria.prepara(cx)


def m04_empresa(cx):
    """Cadastro da empresa e dos exercícios sociais."""
    import empresa
    empresa.prepara(cx)


def m05_participantes(cx):
    """Partes relacionadas: registros 0150 e 0180, e o participante na partida."""
    import participantes
    participantes.prepara(cx)


def m06_concorrencia(cx):
    """O que o sistema precisa para aguentar mais de um usuário ao mesmo tempo.

    O índice único no número do lançamento é a última linha de defesa: mesmo
    que uma falha de programação gere dois números iguais, o banco recusa. Um
    livro diário com dois lançamentos de mesmo número não é um livro diário.

    O WAL é aplicado fora da transação, em fora_de_transacao() -- o SQLite não
    permite trocar o modo de journal com uma transação aberta.
    """
    duplicados = cx.execute(
        'SELECT numero, COUNT(*) FROM lancamento '
        " WHERE numero <> '' GROUP BY numero HAVING COUNT(*) > 1").fetchall()
    if duplicados:
        raise SystemExit(
            'Há números de lançamento repetidos na base, e o índice único '
            'não pode ser criado antes de resolvê-los:\n  '
            + '\n  '.join(f'{n} aparece {q} vezes' for n, q in duplicados[:8]))
    cx.execute('DROP INDEX IF EXISTS ix_lanc_num')
    cx.execute('CREATE UNIQUE INDEX IF NOT EXISTS ix_lanc_num_unico '
               '  ON lancamento (numero)')


def m07_tentativas(cx):
    """Registro de tentativas de entrada, para travar quem fica adivinhando."""
    cx.executescript("""
        CREATE TABLE IF NOT EXISTS tentativa (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            login   TEXT NOT NULL,
            origem  TEXT NOT NULL DEFAULT '',
            quando  TEXT NOT NULL,
            sucesso INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS ix_tentativa_login
            ON tentativa (login, quando);
        CREATE INDEX IF NOT EXISTS ix_tentativa_origem
            ON tentativa (origem, quando);
    """)


def fora_de_transacao(cx):
    """O que precisa rodar sem transação aberta, depois das migrações.

    PRAGMA journal_mode é o caso: o SQLite recusa trocá-lo dentro de uma
    transação, e trocá-lo é permanente -- fica gravado no arquivo.
    """
    atual = cx.execute('PRAGMA journal_mode').fetchone()[0]
    if atual.lower() != 'wal':
        novo = cx.execute('PRAGMA journal_mode = WAL').fetchone()[0]
        return f'journal passou de {atual} para {novo}'
    return ''


MIGRACOES = [
    (1, 'Escrituração: config, diários, modelos, extrato', m01_escrituracao),
    (2, 'Plano referencial da Receita', m02_referencial),
    (3, 'Usuários, signatários e auditoria', m03_acesso),
    (4, 'Cadastro da empresa e exercícios', m04_empresa),
    (5, 'Participantes — partes relacionadas', m05_participantes),
    (6, 'Concorrência: WAL e número de lançamento único', m06_concorrencia),
    (7, 'Limite de tentativas de entrada', m07_tentativas),
]

VERSAO_ATUAL = max(v for v, _, _ in MIGRACOES)


# ------------------------------------------------------------------ controle
def versao(cx):
    """Em que versão esta base está."""
    cx.executescript(CONTROLE)
    r = cx.execute('SELECT COALESCE(MAX(versao), 0) FROM migracao').fetchone()
    return r[0]


def pendentes(cx):
    atual = versao(cx)
    return [(v, n, f) for v, n, f in MIGRACOES if v > atual]


def aplica(cx, ate=None):
    """Aplica o que falta. Cada migração é uma transação."""
    from escrituracao import agora
    feitas = []
    for v, nome, fn in pendentes(cx):
        if ate is not None and v > ate:
            break
        cx.execute('BEGIN IMMEDIATE')
        try:
            fn(cx)
            cx.execute('INSERT INTO migracao (versao, nome, aplicada) '
                       ' VALUES (?, ?, ?)', (v, nome, agora()))
            cx.commit()
            feitas.append((v, nome))
        except Exception:
            cx.rollback()
            raise
    aviso = fora_de_transacao(cx)
    if aviso:
        feitas.append((None, aviso))
    return feitas


def adota(cx):
    """Marca como aplicadas as migrações cujo efeito a base já tem.

    A base da Companhia foi migrada a mão, script por script, antes de este
    controle existir. Sem isto, ela tentaria aplicar tudo de novo.
    """
    tem = {r[0] for r in cx.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    from escrituracao import agora
    ja = []
    checagens = [
        (1, 'config' in tem and 'diario' in tem),
        (2, 'plano_referencial' in tem),
        (3, 'usuario' in tem and 'signatario' in tem),
        (4, 'exercicio' in tem),
        (5, 'participante' in tem),
        (6, bool(cx.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'index' "
            "   AND name = 'ix_lanc_num_unico'").fetchone())
            and cx.execute('PRAGMA journal_mode').fetchone()[0].lower() == 'wal'),
        (7, 'tentativa' in tem),
    ]
    atual = versao(cx)
    for v, presente in checagens:
        if v > atual and presente:
            nome = next(n for x, n, _ in MIGRACOES if x == v)
            cx.execute('INSERT OR IGNORE INTO migracao '
                       '(versao, nome, aplicada) VALUES (?, ?, ?)',
                       (v, nome + ' (já presente)', agora()))
            ja.append((v, nome))
        elif v > atual:
            break           # a partir da primeira que falta, nada mais é adotado
    return ja


def main():
    aplicar = '--aplicar' in sys.argv
    alvo = None
    for a in sys.argv[1:]:
        if a.isdigit():
            alvo = int(a)

    db = next((a for a in sys.argv[1:]
               if a.endswith('.db')), os.path.join(BASE, 'contabilidade.db'))
    if not os.path.exists(db):
        print(f'Base não encontrada: {db}')
        return 1

    cx = sqlite3.connect(db, timeout=30)
    try:
        if aplicar:
            with cx:
                ja = adota(cx)
            for v, n in ja:
                print(f'  = {v:2}  {n}  (efeito já presente)')
            feitas = aplica(cx, alvo)
            for v, n in feitas:
                print(f'  + {v:2}  {n}' if v else f'  + ..  {n}')
            if not ja and not feitas:
                print('Nada a aplicar: a base já está na versão '
                      f'{versao(cx)} de {VERSAO_ATUAL}.')
            else:
                print(f'\nBase na versão {versao(cx)} de {VERSAO_ATUAL}.')
        else:
            print(f'Base    : {os.path.basename(db)}')
            print(f'Versão  : {versao(cx)} de {VERSAO_ATUAL}\n')
            p = pendentes(cx)
            if not p:
                print('Nada a aplicar.')
            else:
                print('Faltam:')
                for v, n, _ in p:
                    print(f'  {v:2}  {n}')
                print('\nUse --aplicar para aplicar.')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
