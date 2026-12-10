#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Converte o wordmark em contornos.

Uma marca nao pode depender da fonte instalada na maquina de quem olha: se a
fonte faltar, o logotipo sai diferente, e um logotipo que sai diferente nao e
um logotipo. Entao as letras viram caminhos aqui, uma vez, e o resultado e um
SVG que se desenha igual em qualquer lugar -- inclusive onde nao ha fonte
nenhuma instalada.

A Inter esta sob a SIL Open Font License, que permite expressamente embutir e
converter os glifos desta forma.

    python3 gerar_wordmark.py

Roda so quando o desenho da marca muda.
"""
import os
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

BASE = os.path.dirname(os.path.abspath(__file__))
FONTES = '/usr/share/fonts/opentype/inter'

TINTA = '#16233A'       # azul-ardosia: a tinta do sistema
VERDE = '#5E8F38'       # verde da viseira, herdeiro do #669900 do Fiel


def contornos(texto, arquivo, tamanho, tracking=0.0, x=0.0, y=0.0):
    """Devolve (caminhos, largura total) do texto ja em coordenadas do SVG.

    tracking vai em fracao do tamanho, como o letter-spacing do CSS.
    """
    fonte = TTFont(os.path.join(FONTES, arquivo))
    upem = fonte['head'].unitsPerEm
    esc = tamanho / upem
    gs = fonte.getGlyphSet()
    cmap = fonte.getBestCmap()
    hmtx = fonte['hmtx']

    partes, cursor = [], x
    # a mancha real, para o viewBox nao cortar o acento do CONTABIL: a altura
    # de maiuscula nao basta, o agudo passa dela
    topo, base = None, None
    for ch in texto:
        if ch == ' ':
            cursor += tamanho * 0.3 + tracking * tamanho
            continue
        nome = cmap.get(ord(ch))
        if nome is None:
            raise SystemExit(f'A fonte {arquivo} nao tem o caractere {ch!r}.')
        caneta = SVGPathPen(gs)
        gs[nome].draw(caneta)
        d = caneta.getCommands()
        if d:
            # o SVG cresce para baixo e a fonte para cima: espelha o y
            partes.append(f'<path transform="translate({cursor:.2f} {y:.2f}) '
                          f'scale({esc:.5f} {-esc:.5f})" d="{d}"/>')
            cx = BoundsPen(gs)
            gs[nome].draw(cx)
            if cx.bounds:
                _, y0, _, y1 = cx.bounds
                alto, baixo = y - y1 * esc, y - y0 * esc
                topo = alto if topo is None else min(topo, alto)
                base = baixo if base is None else max(base, baixo)
        cursor += hmtx[nome][0] * esc + tracking * tamanho
    cursor -= tracking * tamanho          # o tracking do ultimo nao conta
    return partes, cursor - x, (topo or y, base or y)


def wordmark(tamanho=48, cor_fiel=TINTA, cor_contabil=VERDE):
    """FIEL espacado em tinta, CONTÁBIL justo em verde -- a estrutura do Fiel.

    O espacamento largo do FIEL e a troca de cor no meio da palavra sao o que
    se reconhece na marca de longe; o que muda e o desenho das letras, a
    profundidade das cores e o encaixe entre as duas palavras.
    """
    tk = 0.18                       # o tracking que da o ar de placa gravada
    vao = tamanho * 0.30
    p1, l1, c1 = contornos('FIEL', 'Inter-SemiBold.otf', tamanho, tk, 0,
                           tamanho)
    p2, l2, c2 = contornos('CONTÁBIL', 'Inter-SemiBold.otf', tamanho, 0.01,
                           l1 + vao, tamanho)
    return (f'<g fill="{cor_fiel}">' + ''.join(p1) + '</g>'
            f'<g fill="{cor_contabil}">' + ''.join(p2) + '</g>',
            l1 + vao + l2, (min(c1[0], c2[0]), max(c1[1], c2[1])))


def escreve(nome, corpo, larg, caixa, folga=0.0):
    """Grava com o viewBox colado na mancha.

    Sem folga de proposito: quem monta a marca alinha pelo proprio arquivo, e
    uma folga invisivel no SVG vira desalinhamento no conjunto."""
    topo, base = caixa[0] - folga, caixa[1] + folga
    alt = base - topo
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'viewBox="0 0 {larg + 2 * folga:.2f} {alt:.2f}" '
           f'width="{larg + 2 * folga:.0f}" height="{alt:.0f}" role="img" '
           f'aria-label="Fiel Contábil">\n'
           f'<g transform="translate({folga:.2f} {-topo:.2f})">{corpo}</g>\n'
           f'</svg>\n')
    with open(os.path.join(BASE, nome), 'w', encoding='utf-8') as fh:
        fh.write(svg)
    print(f'{nome:20} {larg + 2 * folga:.0f} x {alt:.0f}')


def main():
    tam = 48
    escreve('wordmark.svg', *wordmark(tam))

    # versao de uma cor so, para fundo escuro e para impressao em preto
    corpo, larg, caixa = wordmark(tam, '#FFFFFF', '#FFFFFF')
    escreve('wordmark-branco.svg', corpo, larg, caixa)

    # a assinatura, para ficar sob a marca
    p, l, c = contornos('CONTABILIDADE LIVRE', 'Inter-Medium.otf', 12, 0.22,
                        0, 12)
    escreve('assinatura.svg',
            f'<g fill="{TINTA}" opacity=".6">' + ''.join(p) + '</g>', l, c)
    return 0


if __name__ == '__main__':
    sys.exit(main())
