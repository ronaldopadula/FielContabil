#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Confere os manuais: imagens que existem, links que chegam a algum lugar.

Um manual com imagem quebrada ou link morto é pior do que nenhum, porque o
leitor confia nele e o autor não repara — ninguém relê um manual pronto.
Então quem relê é isto, a cada vez que a suíte roda.
"""
import os
import re
import sys
import unicodedata

BASE = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(BASE, 'docs')
MANUAIS = ('instalacao.md', 'manual.md')

falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def ancora(titulo):
    """O identificador que o GitHub dá a um título.

    Minúsculas, acentos preservados, pontuação fora, espaço vira hífen.
    """
    t = titulo.strip().lower()
    t = re.sub(r'`([^`]*)`', r'\1', t)
    t = re.sub(r'\*\*?([^*]*)\*\*?', r'\1', t)
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    saida = []
    for c in t:
        if c.isalnum() or c == '-' or unicodedata.combining(c):
            saida.append(c)
        elif c == ' ':
            saida.append('-')
    return ''.join(saida)


def ancoras(texto):
    achadas = set()
    for linha in texto.split('\n'):
        if linha.startswith('#'):
            titulo = linha.lstrip('#').strip()
            if titulo:
                achadas.add(ancora(titulo))
    return achadas


def links(texto):
    """Os links do arquivo, fora dos blocos de código."""
    fora, em_codigo = [], False
    for linha in texto.split('\n'):
        if linha.strip().startswith('```'):
            em_codigo = not em_codigo
            continue
        if not em_codigo:
            fora.append(linha)
    return re.findall(r'(?<!\!)\[([^\]]*)\]\(([^)]+)\)', '\n'.join(fora))


def imagens(texto):
    return re.findall(r'!\[([^\]]*)\]\(([^)]+)\)', texto)


# --------------------------------------------------------- 1. os dois existem
print('\n1. Os manuais estão lá')
textos = {}
for nome in MANUAIS:
    caminho = os.path.join(PASTA, nome)
    existe = os.path.exists(caminho)
    ok(existe, f'docs/{nome} existe')
    if existe:
        with open(caminho, encoding='utf-8') as f:
            textos[nome] = f.read()

if len(textos) < len(MANUAIS):
    print('\nSem os manuais, o resto não tem o que conferir.')
    sys.exit(1)

for nome, t in textos.items():
    ok(len(t) > 3000, f'{nome} tem conteúdo', f'{len(t)} caracteres')

titulos = {n: ancoras(t) for n, t in textos.items()}

# ------------------------------------------------------------- 2. as imagens
print('\n2. Toda imagem citada existe, não está vazia e tem descrição')
total_img = 0
for nome, texto in textos.items():
    for alt, alvo in imagens(texto):
        total_img += 1
        caminho = os.path.join(PASTA, alvo)
        ok(os.path.exists(caminho), f'{nome}: a tela {alvo} existe')
        if os.path.exists(caminho):
            ok(os.path.getsize(caminho) > 0, f'{nome}: {alvo} não está vazia')
        ok(bool(alt.strip()),
           f'{nome}: {alvo} tem descrição para leitor de tela')
ok(total_img >= 30, 'os manuais ilustram o caminho inteiro',
   f'{total_img} telas')

# --------------------------------------------------------------- 3. os links
print('\n3. Todo link chega a algum lugar')
for nome, texto in textos.items():
    for rotulo, alvo in links(texto):
        if alvo.startswith(('http://', 'https://', 'mailto:')):
            continue

        arquivo, _, marca = alvo.partition('#')

        if not arquivo:
            ok(marca in titulos[nome],
               f'{nome}: o link "{rotulo}" acha a seção #{marca}')
            continue

        destino = os.path.normpath(os.path.join(PASTA, arquivo))
        achou = os.path.exists(destino)
        ok(achou, f'{nome}: o link "{rotulo}" acha o arquivo {arquivo}')
        if achou and marca:
            base = os.path.basename(destino)
            if base in titulos:
                conhecidas = titulos[base]
            else:
                with open(destino, encoding='utf-8') as f:
                    conhecidas = ancoras(f.read())
            ok(marca in conhecidas,
               f'{nome}: o link "{rotulo}" acha {arquivo}#{marca}')

# --------------------------------------------------------------- 4. o índice
print('\n4. O índice alcança todas as seções')
texto = textos['manual.md']
citadas = {a.lstrip('#') for _, a in links(texto) if a.startswith('#')}
secoes = [ancora(l.lstrip('#').strip())
          for l in texto.split('\n') if l.startswith('## ')]
for s in secoes:
    if s != 'índice':
        ok(s in citadas, f'manual.md: a seção "{s}" está no índice')
ok(len(secoes) >= 15, 'o manual cobre o sistema inteiro',
   f'{len(secoes)} seções')

# ---------------------------------------------------------------- 5. o README
print('\n5. O README leva aos manuais')
leiame = os.path.join(BASE, 'README.md')
if os.path.exists(leiame):
    with open(leiame, encoding='utf-8') as f:
        rt = f.read()
    for nome in MANUAIS:
        ok('docs/' + nome in rt, f'o README aponta para docs/{nome}')
else:
    ok(False, 'o README existe')

# ------------------------------------------------------- 6. nenhum dado real
print('\n6. Nada de dado real nos manuais')
for nome, texto in textos.items():
    for suspeito in ('CODEMAR', 'Maricá', 'Marica'):
        ok(suspeito not in texto, f'{nome} não menciona {suspeito}')
ok('Aurora' in textos['manual.md'],
   'o manual usa a empresa de demonstração')

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print(f'  - {f}')
    sys.exit(1)
print('Todos os testes passaram.')
