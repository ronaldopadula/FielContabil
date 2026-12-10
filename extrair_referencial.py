#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extrai os planos de contas referenciais das Tabelas Dinamicas da ECF.

Le o arquivo .xlsx publicado pela Receita Federal junto ao leiaute do SPED ECF
e grava tabelas/plano-referencial.csv, ja normalizado.

Este e o unico passo que depende de biblioteca externa (pandas/openpyxl), e so
roda quando a Receita publica um leiaute novo. O sistema em si le o CSV com a
biblioteca padrao do Python -- veja carregar_referencial.py.

    python3 extrair_referencial.py Tabelas_Dinamicas_ECF_....xlsx
"""
import csv
import os
import re
import sys

# Cada perfil fiscal tem um plano patrimonial e um plano de resultado.
# Os rotulos vem do indice do proprio arquivo da Receita.
PERFIS = [
    ('lucro-real-geral',        'Lucro Real',           'PJ em Geral',
     'L100A', 'L300A'),
    ('lucro-real-financeira',   'Lucro Real',           'Financeiras',
     'L100B', 'L300B'),
    ('lucro-real-seguradora',   'Lucro Real',
     'Seguradoras ou Entidades Abertas de Previdencia Complementar',
     'L100C', 'L300C'),
    ('presumido-geral',         'Lucro Presumido',      'PJ em Geral',
     'P100A', 'P150A'),
    ('presumido-financeira',    'Lucro Presumido',      'Financeiras',
     'P100B', 'P150B'),
    ('imune-isenta-geral',      'Imunes e Isentas',     'PJ em Geral',
     'U100A', 'U150A'),
    ('imune-isenta-ape',        'Imunes e Isentas',
     'Associacao de Poupanca e Emprestimo',               'U100B', 'U150B'),
    ('imune-isenta-eapc',       'Imunes e Isentas',
     'Entidades Abertas de Previdencia Complementar (Sem Fins Lucrativos)',
     'U100C', 'U150C'),
    ('imune-isenta-efpc',       'Imunes e Isentas',
     'Entidades Fechadas de Previdencia Complementar',    'U100D', 'U150D'),
    ('imune-isenta-partido',    'Imunes e Isentas',     'Partidos Politicos',
     'U100E', 'U150E'),
    ('futebol-saf',             'Entidades do Futebol',
     'Entidades do Futebol / Sociedade Anonima de Futebol', 'S100', 'S150'),
]

COLUNAS = ('tabela', 'codigo', 'descricao', 'tipo', 'nivel', 'superior',
           'natureza', 'dt_ini', 'dt_fim', 'orientacao')


def data_rfb(valor, fim=False):
    """Converte DDMMAAAA para AAAA-MM-DD.

    O Excel le 01012015 como o numero 1012015, perdendo o zero a esquerda;
    por isso o zfill. Celula vazia devolve string vazia.

    Em DT_FIM a Receita e inconsistente: nos planos de PJ em geral deixa a
    celula vazia para a conta vigente, e nos planos de financeiras usa a
    sentinela 31/12/9999 (as vezes 30/12/9999). As duas coisas querem dizer o
    mesmo, e aqui ambas viram string vazia -- assim o sistema tem um unico
    critério: dt_fim em branco e conta vigente.
    """
    s = re.sub(r'\D', '', str(valor or '').strip())
    if not s or s == 'nan':
        return ''
    s = s.zfill(8)
    if len(s) != 8:
        return ''
    dia, mes, ano = s[:2], s[2:4], s[4:]
    if fim and ano == '9999':
        return ''
    return f'{ano}-{mes}-{dia}'


def texto(valor):
    s = str(valor if valor is not None else '').strip()
    if s.lower() == 'nan':
        return ''
    # travessao e espaco inseparavel atrapalham o SPED e a comparacao
    s = s.replace('–', '-').replace('—', '-').replace(' ', ' ')
    return re.sub(r'\s+', ' ', s)


def natureza(valor):
    """Normaliza para o codigo de dois digitos do SPED: 01 a 04."""
    s = re.sub(r'\D', '', str(valor or '').strip())
    return s.zfill(2) if s else ''


def extrai(caminho):
    import pandas as pd

    xl = pd.ExcelFile(caminho)
    linhas, resumo = [], []
    for perfil, regime, segmento, patrim, result in PERFIS:
        for tabela in (patrim, result):
            if tabela not in xl.sheet_names:
                print(f'  AVISO: planilha {tabela} ausente no arquivo')
                continue
            df = xl.parse(tabela)
            df.columns = [texto(c).upper() for c in df.columns]
            n = 0
            for _, r in df.iterrows():
                codigo = texto(r.get('CODIGO') or r.get('CÓDIGO'))
                if not codigo:
                    continue
                nivel = texto(r.get('NIVEL') or r.get('NÍVEL'))
                linhas.append({
                    'tabela': tabela,
                    'codigo': codigo,
                    'descricao': texto(r.get('DESCRICAO') or r.get('DESCRIÇÃO')),
                    'tipo': (texto(r.get('TIPO')) or 'A')[:1].upper(),
                    'nivel': nivel if nivel.isdigit() else
                             str(codigo.count('.') + 1),
                    'superior': texto(r.get('CONTA SUPERIOR')),
                    'natureza': natureza(r.get('NATUREZA')),
                    'dt_ini': data_rfb(r.get('DT_INI')),
                    'dt_fim': data_rfb(r.get('DT_FIM'), fim=True),
                    'orientacao': texto(r.get('ORIENTACOES')
                                        or r.get('ORIENTAÇÕES')),
                })
                n += 1
            resumo.append((tabela, n))
    return linhas, resumo


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    caminho = sys.argv[1]
    if not os.path.exists(caminho):
        print(f'Arquivo nao encontrado: {caminho}')
        return 1

    base = os.path.dirname(os.path.abspath(__file__))
    destino = os.path.join(base, 'tabelas')
    os.makedirs(destino, exist_ok=True)

    print(f'Lendo {os.path.basename(caminho)}')
    linhas, resumo = extrai(caminho)

    # o CSV sai em UTF-8 com BOM para abrir direto no Excel sem embaralhar
    alvo = os.path.join(destino, 'plano-referencial.csv')
    with open(alvo, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=COLUNAS, delimiter=';')
        w.writeheader()
        w.writerows(linhas)

    perfis = os.path.join(destino, 'referencial-perfil.csv')
    with open(perfis, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(('perfil', 'regime', 'segmento', 'tab_patrimonial',
                    'tab_resultado'))
        w.writerows(PERFIS)

    print()
    for tabela, n in resumo:
        print(f'  {tabela:7} {n:5} contas')
    print(f'\n  {len(linhas)} contas em {len(resumo)} planos, '
          f'{len(PERFIS)} perfis fiscais')
    print(f'\nGravado em tabelas/plano-referencial.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
