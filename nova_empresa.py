#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cria uma base vazia para uma empresa nova.

Uma base por empresa. Esta cria o arquivo com o esquema completo e o plano
referencial da Receita carregado, mas sem conta, sem lançamento e sem usuário:
a empresa, o administrador e o plano de contas entram pela tela do sistema, na
primeira vez que ele abre.

    python3 nova_empresa.py ../contabilidade-fulana.db

Depois, para trabalhar com ela, aponte o sistema para o arquivo:

    python3 app.py ../contabilidade-fulana.db

Nenhuma consulta alcança duas bases. É o que garante, sem depender de
permissão nenhuma, que a escrituração de uma empresa não apareça na de outra.
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import auditoria                                                   # noqa: E402
import carregar_referencial                                        # noqa: E402
import empresa as EMP                                              # noqa: E402
import signatarios                                                 # noqa: E402
import usuarios                                                    # noqa: E402

import esquema                                                     # noqa: E402

# Diários mínimos. Sem nenhum, o primeiro lançamento não teria onde entrar;
# com estes três, dá para começar e renomear depois.
DIARIOS = [
    ('DIVER', 'Operações Diversas', 'geral', '', 1, 10),
    ('CAIXA', 'Caixa e Bancos', 'banco', '', 1, 20),
    ('DRE', 'Apuração de Resultado', 'encerramento', '', 1, 90),
]


def cria(caminho, exercicio=None, forcar=False):
    caminho = os.path.abspath(caminho)
    if os.path.exists(caminho) and not forcar:
        raise SystemExit(
            f'Já existe um arquivo em {caminho}.\n'
            'Escolha outro nome — criar por cima apagaria a escrituração '
            'que está lá.')
    pasta = os.path.dirname(caminho)
    if pasta and not os.path.isdir(pasta):
        raise SystemExit(f'A pasta não existe: {pasta}')

    import datetime
    ano = int(exercicio or datetime.date.today().year)

    cx = sqlite3.connect(caminho)
    try:
        with cx:
            esquema.cria_tudo(cx)                 # escrituração
            EMP.prepara(cx)                       # cadastro da empresa
            usuarios.prepara(cx)
            signatarios.prepara(cx)
            auditoria.prepara(cx)

            cx.executemany(
                'INSERT INTO diario (codigo, nome, tipo, conta_padrao, '
                ' ativo, ordem) VALUES (?,?,?,?,?,?)', DIARIOS)
            for chave, valor in (('exercicio_aberto', str(ano)),
                                 ('usuario', ''),
                                 ('conta_apuracao', ''),
                                 ('conta_resultado_acumulado', ''),
                                 ('perfil_fiscal', 'lucro-real-geral')):
                cx.execute('INSERT INTO config (chave, valor) VALUES (?, ?)',
                           (chave, valor))
            EMP.grava_exercicio(cx, {'ano': ano})
            n, p = carregar_referencial.carrega(cx)

        # a base nasce na versao atual do esquema, sem precisar migrar depois
        import migrar_tudo
        with cx:
            migrar_tudo.adota(cx)
        migrar_tudo.aplica(cx)
        return {'arquivo': caminho, 'exercicio': ano,
                'referenciais': n, 'perfis': p,
                'versao': migrar_tudo.versao(cx)}
    finally:
        cx.close()




def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    alvo = sys.argv[1]
    ano = None
    for a in sys.argv[2:]:
        if a.isdigit():
            ano = int(a)
    r = cria(alvo, ano, forcar='--forcar' in sys.argv)

    print(f'Base criada: {r["arquivo"]}\n')
    print(f'  exercício aberto          {r["exercicio"]}')
    print(f'  planos referenciais       {r["referenciais"]:,} contas '
          f'em {r["perfis"]} perfis'.replace(',', '.'))
    print(f'  diários                   {len(DIARIOS)}')
    print(f'  esquema                   versão {r["versao"]}')
    print('  contas, lançamentos       nenhum')
    print('  usuários                  nenhum\n')
    print('Para abrir:\n')
    print(f'  python3 app.py {alvo}\n')
    print('Na primeira vez, o sistema pede, nesta ordem: o usuário\n'
          'administrador, o cadastro da empresa e o plano de contas.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
