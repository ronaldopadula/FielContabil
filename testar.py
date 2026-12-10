#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Roda a suíte inteira.

    python3 testar.py           tudo
    python3 testar.py acesso    só os que casam com "acesso"
    python3 testar.py -v        mostrando cada verificação

Cada arquivo também roda sozinho (`python3 testar_acesso.py`) e diz o que
conferiu. Não há framework: a suíte é o que está escrito nos arquivos.

Todos trabalham sobre uma CÓPIA da base de demonstração, que o próprio
repositório constrói na primeira vez. Nenhum toca em base de empresa.
"""
import os
import re
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))


def arquivos(filtro=''):
    todos = sorted(f for f in os.listdir(BASE)
                   if f.startswith('testar_') and f.endswith('.py'))
    return [f for f in todos if not filtro or filtro in f]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    verboso = '-v' in sys.argv or '--verbose' in sys.argv
    alvos = arquivos(args[0] if args else '')
    if not alvos:
        print(f'Nenhum teste casa com {args[0]!r}.')
        return 1

    import base_teste
    base_teste.garante()

    largura = max(len(f) for f in alvos)
    total_ok = total_falha = 0
    falhou = []
    t0 = time.time()

    for f in alvos:
        print(f'{f[:-3]:<{largura}} ', end='', flush=True)
        t = time.time()
        r = subprocess.run([sys.executable, os.path.join(BASE, f)],
                           capture_output=True, text=True)
        saida = r.stdout + r.stderr
        n_ok = saida.count('[OK ]')
        n_falha = saida.count('[FALHA]')
        total_ok += n_ok
        total_falha += n_falha
        quebrou = r.returncode != 0 and n_falha == 0

        if n_falha or quebrou:
            falhou.append(f)
            marca = 'QUEBROU' if quebrou else f'{n_falha} FALHA(S)'
            print(f'{n_ok:>4} ok   {marca}   {time.time() - t:4.1f}s')
            for linha in saida.splitlines():
                if '[FALHA]' in linha:
                    print(f'      {linha.strip()}')
            if quebrou:
                print('      ' + '\n      '.join(saida.strip().splitlines()[-6:]))
        else:
            print(f'{n_ok:>4} ok{"":<16}{time.time() - t:4.1f}s')
        if verboso:
            for linha in saida.splitlines():
                if '[OK ]' in linha:
                    print(f'      {linha.strip()}')

    print('─' * (largura + 32))
    print(f'{"TOTAL":<{largura}} {total_ok:>4} verificações'
          f'{"":<6}{time.time() - t0:4.1f}s')
    if falhou:
        print(f'\n{total_falha} falha(s) em: {", ".join(falhou)}')
        return 1
    print('\nTudo passou.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
