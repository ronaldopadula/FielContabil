#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Notas explicativas, numeradas e marcadas nas demonstrações.

A NOTA É REDAÇÃO, O MARCADOR É AMARRAÇÃO
----------------------------------------
O texto de uma nota é do contabilista: o sistema não o escreve, não o
sugere e não o completa. O que ele faz é o trabalho que a mão erra --
numerar as notas em sequência e pôr o número na linha da demonstração a
que cada uma se refere, para que a peça e a nota se encontrem.

É por isso que o marcador existe. Uma demonstração que diz "Imobilizado
120.000" sem apontar para a nota que explica os 120.000 obriga quem lê a
procurar; e uma nota 5 que vira 6 porque alguém apagou a 4 deixa a
demonstração apontando para a nota errada. As duas coisas são evitadas
aqui: o número é único dentro do exercício e a renumeração arrasta os
marcadores junto.

ONDE SE MARCA
-------------
  peça inteira   conta vazia -- a nota vale para toda a demonstração
  uma linha      o código da conta daquela linha

As peças são as do conjunto: BP, DRE, DRA, DMPL, DLPA e DFC.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from escrituracao import ErroEscrituracao, agora, registrar        # noqa: E402

PECAS = {
    'BP': 'Balanço Patrimonial',
    'DRE': 'Demonstração do Resultado do Exercício',
    'DRA': 'Demonstração do Resultado Abrangente',
    'DMPL': 'Demonstração das Mutações do Patrimônio Líquido',
    'DLPA': 'Demonstração de Lucros ou Prejuízos Acumulados',
    'DFC': 'Demonstração dos Fluxos de Caixa',
}


def tem_tabela(cx):
    return bool(cx.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' "
        " AND name = 'nota'").fetchone())


def prepara(cx):
    cx.executescript("""
        CREATE TABLE IF NOT EXISTS nota (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exercicio INTEGER NOT NULL, numero INTEGER NOT NULL,
            titulo TEXT NOT NULL DEFAULT '', texto TEXT NOT NULL DEFAULT '',
            criada_em TEXT NOT NULL DEFAULT '',
            criada_por TEXT NOT NULL DEFAULT '',
            alterada_em TEXT NOT NULL DEFAULT '',
            alterada_por TEXT NOT NULL DEFAULT ''
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ix_nota_num
            ON nota(exercicio, numero);
        CREATE TABLE IF NOT EXISTS nota_marca (
            nota_id INTEGER NOT NULL, peca TEXT NOT NULL,
            conta TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (nota_id, peca, conta)
        );
    """)


def lista(cx, exercicio):
    """As notas do exercício, em ordem, com os seus marcadores."""
    if not tem_tabela(cx):
        return []
    notas = [dict(r) for r in cx.execute(
        'SELECT * FROM nota WHERE exercicio = ? ORDER BY numero',
        (int(exercicio),))]
    for n in notas:
        n['marcas'] = [dict(m) for m in cx.execute(
            'SELECT peca, conta FROM nota_marca WHERE nota_id = ?'
            '  ORDER BY peca, conta', (n['id'],))]
    return notas


def marcadores(cx, exercicio):
    """De cada linha para o número da nota: {(peça, conta): [números]}.

    É isto que o documento consulta ao montar cada peça. A chave com conta
    vazia vale para a peça inteira.
    """
    saida = {}
    for n in lista(cx, exercicio):
        for m in n['marcas']:
            saida.setdefault((m['peca'], m['conta']), []).append(n['numero'])
    return saida


def valida(cx, dados, id_atual=None):
    erros = []
    titulo = (dados.get('titulo') or '').strip()
    if len(titulo) < 3:
        erros.append('A nota precisa de um título com ao menos 3 caracteres.')
    if not (dados.get('texto') or '').strip():
        erros.append('A nota precisa de texto. Ela existe para explicar; '
                     'uma nota vazia aponta para o nada.')
    try:
        ex = int(dados.get('exercicio') or 0)
    except (TypeError, ValueError):
        ex = 0
    if not ex:
        erros.append('Informe o exercício a que a nota se refere.')
    for m in dados.get('marcas') or []:
        peca = (m.get('peca') or '').strip()
        if peca not in PECAS:
            erros.append(f'Peça desconhecida: {peca}.')
        conta = (m.get('conta') or '').strip()
        if conta and not cx.execute(
                'SELECT 1 FROM conta WHERE codigo = ?', (conta,)).fetchone():
            erros.append(f'A conta {conta}, marcada na {peca}, não existe '
                         'no plano.')
    return erros


def grava(cx, dados, id_atual=None):
    """Cria ou altera uma nota, com os seus marcadores."""
    prepara(cx)
    erros = valida(cx, dados, id_atual)
    if erros:
        raise ErroEscrituracao(*erros)
    ex = int(dados['exercicio'])
    titulo = dados['titulo'].strip()
    texto = dados['texto'].strip()
    quem = getattr(cx, 'usuario', '') or ''

    if id_atual:
        atual = cx.execute('SELECT * FROM nota WHERE id = ?',
                           (id_atual,)).fetchone()
        if not atual:
            raise ErroEscrituracao('Esta nota não existe mais.')
        cx.execute('UPDATE nota SET titulo = ?, texto = ?,'
                   ' alterada_em = ?, alterada_por = ? WHERE id = ?',
                   (titulo, texto, agora(), quem, id_atual))
        nid = id_atual
        operacao = 'alterar'
    else:
        r = cx.execute('SELECT MAX(numero) m FROM nota WHERE exercicio = ?',
                       (ex,)).fetchone()
        numero = (r['m'] or 0) + 1
        cur = cx.execute(
            'INSERT INTO nota (exercicio, numero, titulo, texto,'
            ' criada_em, criada_por) VALUES (?,?,?,?,?,?)',
            (ex, numero, titulo, texto, agora(), quem))
        nid = cur.lastrowid
        operacao = 'gravar'

    cx.execute('DELETE FROM nota_marca WHERE nota_id = ?', (nid,))
    for m in dados.get('marcas') or []:
        cx.execute('INSERT OR IGNORE INTO nota_marca (nota_id, peca, conta)'
                   ' VALUES (?,?,?)',
                   (nid, m['peca'].strip(), (m.get('conta') or '').strip()))
    n = cx.execute('SELECT numero FROM nota WHERE id = ?', (nid,)).fetchone()
    registrar(cx, operacao, 'nota', f'{ex}/{n["numero"]}', titulo[:60])
    return {'id': nid, 'numero': n['numero']}


def exclui(cx, nota_id):
    """Apaga a nota e RENUMERA as seguintes.

    Renumerar é obrigatório: deixar um buraco faria a demonstração apontar
    para uma nota que não existe, e deixar os números como estão faria a
    nota 6 ser lida como a quinta da lista.
    """
    prepara(cx)
    r = cx.execute('SELECT exercicio, numero, titulo FROM nota WHERE id = ?',
                   (nota_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Esta nota não existe.')
    cx.execute('DELETE FROM nota_marca WHERE nota_id = ?', (nota_id,))
    cx.execute('DELETE FROM nota WHERE id = ?', (nota_id,))
    cx.execute('UPDATE nota SET numero = numero - 1'
               ' WHERE exercicio = ? AND numero > ?',
               (r['exercicio'], r['numero']))
    registrar(cx, 'excluir', 'nota', f'{r["exercicio"]}/{r["numero"]}',
              f'{r["titulo"][:50]} — notas seguintes renumeradas')
    return {'mensagem': f'Nota {r["numero"]} excluída. As seguintes foram '
                        'renumeradas, e os marcadores acompanharam.'}


def move(cx, nota_id, para):
    """Troca a nota de posição, levando o marcador junto."""
    prepara(cx)
    r = cx.execute('SELECT exercicio, numero FROM nota WHERE id = ?',
                   (nota_id,)).fetchone()
    if not r:
        raise ErroEscrituracao('Esta nota não existe.')
    ex, de = r['exercicio'], r['numero']
    total = cx.execute('SELECT COUNT(*) n FROM nota WHERE exercicio = ?',
                       (ex,)).fetchone()['n']
    para = max(1, min(int(para), total))
    if para == de:
        return {'numero': de}
    # abre espaço sem violar o índice único: sai da sequência e volta
    cx.execute('UPDATE nota SET numero = -1 WHERE id = ?', (nota_id,))
    if para < de:
        cx.execute('UPDATE nota SET numero = numero + 1 WHERE exercicio = ?'
                   '  AND numero >= ? AND numero < ?', (ex, para, de))
    else:
        cx.execute('UPDATE nota SET numero = numero - 1 WHERE exercicio = ?'
                   '  AND numero > ? AND numero <= ?', (ex, de, para))
    cx.execute('UPDATE nota SET numero = ? WHERE id = ?', (para, nota_id))
    registrar(cx, 'alterar', 'nota', f'{ex}/{para}',
              f'movida da posição {de} para {para}')
    return {'numero': para}
