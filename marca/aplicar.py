#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Leva a marca para dentro da interface.

O mascote, o icone e o favicon ficam embutidos em interface.html -- o sistema
e uma pagina so, servida por um programa sem dependencia nenhuma, e um .svg a
parte seria mais um arquivo para se perder na instalacao.

Embutir a mao, porem, significa que mudar o desenho exige lembrar de tres
lugares. Entao e isto que faz, e falha alto se algum dos tres nao for achado.

    python3 marca/aplicar.py

Roda depois de gerar_wordmark.py e gerar_marca.py, sempre que o desenho mudar.
"""
import os
import re
import sys
import urllib.parse

MARCA = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(MARCA)
ALVO = os.path.join(BASE, 'interface.html')


def enxuga(nome, prefixo=None):
    """Le um SVG nosso e deixa pronto para embutir."""
    with open(os.path.join(MARCA, nome), encoding='utf-8') as fh:
        s = fh.read()
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    # Tira width/height SO da tag <svg>, para a pagina poder dimensionar pelo
    # CSS. Tirar por busca-e-troca no arquivo inteiro apagaria tambem o
    # width/height do <rect> que pinta o fundo do icone -- ja apagou uma vez.
    s = re.sub(r'(<svg\b[^>]*?) width="[\d.]+" height="[\d.]+"', r'\1', s,
               count=1)
    if prefixo:
        # as classes do SVG viram unicas: a pagina ja tem CSS proprio, e uma
        # classe .t solta ali atingiria qualquer coisa
        for c in ('t2', 't', 'pelo-cl', 'pelo', 'escuro'):
            s = s.replace(f'.{c}{{', f'.{prefixo}{c}{{')
            s = s.replace(f'class="{c}"', f'class="{prefixo}{c}"')
        s = re.sub(r'id="([a-z]+)"', rf'id="{prefixo}\1"', s)
        s = re.sub(r'url\(#([a-z]+)\)', rf'url(#{prefixo}\1)', s)
    return re.sub(r'\s+', ' ', s).strip()


def troca(texto, inicio, fim, novo, oque):
    """Substitui o trecho entre duas marcas, e reclama se nao achar."""
    i = texto.find(inicio)
    if i < 0:
        raise SystemExit(f'aplicar: nao encontrei {oque} em interface.html. '
                         'A interface mudou e este script precisa acompanhar.')
    j = texto.index(fim, i + len(inicio))
    return texto[:i] + inicio + novo + texto[j:]


def main():
    with open(ALVO, encoding='utf-8') as fh:
        html = fh.read()

    icone = enxuga('icone.svg', 'nav-')
    mascote = enxuga('mascote-livro.svg', 'p-')

    # 1. o icone na barra lateral
    html = troca(html, '<div class="logo">', '\n      <span>', icone,
                 'o icone da barra lateral')

    # 2. o mascote na tela de entrada
    html = troca(html, 'const MARCA_PORTA = `<div class="porta-marca">',
                 '<span class="nome">', mascote + '\n  ',
                 'o mascote da tela de entrada')

    # 3. o favicon
    bruto = enxuga('icone.svg')
    href = 'data:image/svg+xml,' + urllib.parse.quote(
        bruto, safe="/:=\"'<>?#[]@!$&()*+,;-._~ ")
    novo = re.sub(r'<link rel="icon" href=\'[^\']*\'>',
                  f"<link rel=\"icon\" href='{href}'>", html)
    if novo == html:
        raise SystemExit('aplicar: nao encontrei o favicon em interface.html.')
    html = novo

    with open(ALVO, 'w', encoding='utf-8') as fh:
        fh.write(html)

    print(f'interface.html atualizada')
    print(f'  icone da barra     {len(icone):>6,} bytes'.replace(',', '.'))
    print(f'  mascote da entrada {len(mascote):>6,} bytes'.replace(',', '.'))
    print(f'  favicon            {len(href):>6,} bytes'.replace(',', '.'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
