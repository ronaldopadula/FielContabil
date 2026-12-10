#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Monta as pecas da marca a partir do mascote e do wordmark.

Os dois arquivos de origem -- mascote.svg e wordmark.svg -- sao desenhados uma
vez. Tudo o mais (o conjunto horizontal, o vertical, o icone) e montagem, e
montagem feita por programa nao sai desalinhada nem desatualizada quando o
desenho muda.

    python3 gerar_wordmark.py && python3 gerar_marca.py
"""
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))


def le(nome):
    with open(os.path.join(BASE, nome), encoding='utf-8') as fh:
        return fh.read()


def partes(svg):
    """Devolve (estilo, conteudo, largura, altura) de um SVG nosso."""
    vb = re.search(r'viewBox="([\d.\- ]+)"', svg).group(1).split()
    estilo = re.search(r'<style>.*?</style>', svg, re.S)
    corpo = re.sub(r'<svg[^>]*>|</svg>|<style>.*?</style>', '', svg,
                   flags=re.S).strip()
    return (estilo.group(0) if estilo else '', corpo,
            float(vb[2]), float(vb[3]), float(vb[0]), float(vb[1]))


def grava(nome, largura, altura, corpo, estilo='', rotulo='Fiel Contábil'):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'viewBox="0 0 {largura:.1f} {altura:.1f}" '
           f'width="{largura:.0f}" height="{altura:.0f}" role="img" '
           f'aria-label="{rotulo}">\n{estilo}\n{corpo}\n</svg>\n')
    with open(os.path.join(BASE, nome), 'w', encoding='utf-8') as fh:
        fh.write(svg)
    print(f'{nome:24} {largura:.0f} x {altura:.0f}')


def main():
    est_m, cao, mw, mh, mx, my = partes(le('mascote.svg'))
    _, palavra, ww, wh, wx, wy = partes(le('wordmark.svg'))
    _, assina, aw, ah, ax, ay = partes(le('assinatura.svg'))

    # ---------------------------------------------------- conjunto horizontal
    # Os arquivos de texto vem colados na mancha, entao alinhar e somar: o
    # bloco wordmark + assinatura e centrado na altura do disco.
    alt = 96.0
    esc = alt / mh                              # o disco ocupa toda a altura
    ew = (alt * 0.37) / wh                      # palavra
    ea = (alt * 0.085) / ah                     # assinatura
    entre = alt * 0.105                         # respiro entre as duas
    bloco = wh * ew + entre + ah * ea
    topo = (alt - bloco) / 2
    vao = alt * 0.24
    x = mw * esc + vao
    larg = x + max(ww * ew, aw * ea)
    corpo = (f'<g transform="scale({esc:.4f}) translate({-mx} {-my})">{cao}</g>'
             f'<g transform="translate({x:.2f} {topo:.2f}) '
             f'scale({ew:.4f})">{palavra}</g>'
             f'<g transform="translate({x + 1.5:.2f} '
             f'{topo + wh * ew + entre:.2f}) scale({ea:.4f})">{assina}</g>')
    grava('marca.svg', larg, alt, corpo, est_m)

    # ------------------------------------------------------ conjunto vertical
    alt_d = 120.0
    esc = alt_d / mh
    ew = (alt_d * 0.215) / wh
    ea = (alt_d * 0.052) / ah
    larg = max(mw * esc, ww * ew)
    y1 = alt_d + 16
    y2 = y1 + wh * ew + 10
    altura = y2 + ah * ea
    corpo = (f'<g transform="translate({(larg - mw * esc) / 2:.2f} 0) '
             f'scale({esc:.4f}) translate({-mx} {-my})">{cao}</g>'
             f'<g transform="translate({(larg - ww * ew) / 2:.2f} {y1:.2f}) '
             f'scale({ew:.4f})">{palavra}</g>'
             f'<g transform="translate({(larg - aw * ea) / 2:.2f} {y2:.2f}) '
             f'scale({ea:.4f})">{assina}</g>')
    grava('marca-vertical.svg', larg, altura, corpo, est_m)

    # O icone NAO sai daqui: esta desenhado a mao em icone.svg, porque a 16px
    # o mascote reduzido vira mancha. Ver o comentario naquele arquivo.
    return 0


if __name__ == '__main__':
    sys.exit(main())
