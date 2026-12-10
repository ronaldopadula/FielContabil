#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A base que os testes usam.

Durante o desenvolvimento os testes rodavam contra a base de uma empresa
real, que estava ali ao lado. Funciona para quem tem a base; não funciona
para mais ninguém -- e suíte que só roda na máquina de quem a escreveu não
é suíte, é cerimônia.

Agora todos usam a base de demonstração, que o próprio repositório sabe
construir. Quem clonar roda os testes no primeiro minuto.

    from base_teste import copia
    cx = sqlite3.connect(copia('meu-teste.db'))

Cada teste recebe uma CÓPIA: eles escrevem, e um teste que estraga a base
do seguinte é pior do que teste nenhum.
"""
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(BASE, 'exemplo.db')


def garante():
    """Constrói a base de demonstração se ela ainda não existir."""
    if os.path.exists(DEMO):
        return DEMO
    print('Construindo a base de demonstração (exemplo.py)...')
    r = subprocess.run([sys.executable, os.path.join(BASE, 'exemplo.py')],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(DEMO):
        raise SystemExit('Não foi possível construir a base de '
                         'demonstração:\n' + (r.stderr or r.stdout))
    return DEMO


def copia(nome='teste.db', pasta='/tmp'):
    """Uma cópia limpa da base de demonstração, só para este teste."""
    garante()
    alvo = os.path.join(pasta, nome)
    for sufixo in ('', '-wal', '-shm'):
        try:
            os.remove(alvo + sufixo)
        except OSError:
            pass
    shutil.copy(DEMO, alvo)
    return alvo


# A empresa da base de demonstração, para os testes que precisam conferir
# cadastro. Se exemplo.py mudar, muda aqui também -- e os testes avisam.
EMPRESA = {
    'nome': 'MARCENARIA AURORA LTDA.',
    'cnpj': '11222333000181',
    'uf': 'SP',
    'cod_municipio': '3550308',
    'natureza_juridica': '2062',
    'cnae_fiscal': '3101200',
}
PRIMEIRO_EXERCICIO = 2025
EXERCICIO_ABERTO = 2026

# As contas que os testes usam saem do plano da base de demonstração, não de
# um plano específico escrito aqui. Se exemplo.py mudar o plano, o teste
# acompanha.
CONTA_BANCO = '1.01.01.02'          # Banco Conta Movimento
CONTA_FORNECEDOR = '2.01.01.01'     # Fornecedores Nacionais
CONTA_RECEITA = '3.01.01'           # Receita de Vendas
CONTA_DESPESA = '3.04.02.01'        # Aluguéis
DIARIO_GERAL = 'DIVER'

