#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A única porta para a contabilidade de uma empresa.

Todo o isolamento entre clientes depende deste arquivo, e é curto de
propósito: é mais fácil conferir trinta linhas do que confiar que nenhuma das
centenas de consultas do sistema esqueceu um filtro.

A regra, em uma frase: NENHUMA base de empresa é aberta sem que o vínculo do
usuário com aquela empresa tenha sido conferido na base central.

Três coisas garantem isso:

  1. abre_empresa() é a única função que constrói o caminho de um arquivo de
     empresa. Nenhum outro ponto do sistema monta esse caminho.

  2. O caminho é montado a partir do ID da empresa no cadastro, nunca de
     texto vindo da requisição. O nome do arquivo sai do banco, e ainda assim
     é conferido contra a pasta das empresas -- uma linha adulterada no
     cadastro não leva a abrir /etc/passwd.

  3. A tentativa recusada é registrada. Num sistema que guarda contabilidade
     de terceiros, saber que alguém tentou abrir o que não devia vale tanto
     quanto impedir.
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import escritorio as ESC
from escrituracao import Conexao, ErroEscrituracao


class SemAcesso(ErroEscrituracao):
    """O usuário não alcança esta empresa. Não é erro de digitação."""


def caminho_da_empresa(cx_central, empresa_id, base=None):
    """O caminho do arquivo, conferido contra a pasta das empresas.

    O nome vem do cadastro, mas é tratado como se viesse de fora: resolvido
    para absoluto e conferido estar dentro da pasta. Um '../' numa linha do
    cadastro não abre arquivo nenhum fora dali.
    """
    e = ESC.empresa(cx_central, empresa_id)
    if not e:
        raise SemAcesso('Empresa não encontrada.')
    pasta = os.path.abspath(ESC.pasta_empresas(base))
    alvo = os.path.abspath(os.path.join(pasta, e['arquivo']))
    if os.path.commonpath([pasta, alvo]) != pasta:
        raise SemAcesso(
            f'O arquivo cadastrado para {e["apelido"]} aponta para fora da '
            'pasta das empresas. Corrija o cadastro.')
    return alvo


def prepara_empresa(cx_central, empresa_id, base=None):
    """Garante que a empresa cadastrada tenha a base no disco.

    Cadastrar sem criar a base deixa o escritório apontando para um arquivo
    que não existe, e quem abrir a empresa recebe um erro que não tem como
    resolver sozinho. As duas coisas andam juntas, na tela e na linha de
    comando. Devolve (caminho, criada_agora).
    """
    alvo = caminho_da_empresa(cx_central, empresa_id, base)
    if os.path.exists(alvo):
        return alvo, False
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    import nova_empresa
    nova_empresa.cria(alvo)
    return alvo, True


def abre_empresa(cx_central, login, empresa_id, origem='', base=None):
    """Abre a contabilidade de uma empresa, para um usuário.

    Devolve (conexão, empresa, papel). Levanta SemAcesso se o usuário não
    alcança a empresa -- e registra a tentativa de qualquer modo.
    """
    papel = ESC.papel_na_empresa(cx_central, login, empresa_id)
    if not papel:
        e = ESC.empresa(cx_central, empresa_id)
        with cx_central:
            ESC.registra_acesso(
                cx_central, login, empresa_id, origem, permitido=False,
                detalhe='sem vínculo com a empresa')
        raise SemAcesso(
            f'Você não tem acesso à empresa {e["apelido"] if e else empresa_id}.')

    caminho = caminho_da_empresa(cx_central, empresa_id, base)
    if not os.path.exists(caminho):
        e = ESC.empresa(cx_central, empresa_id)
        raise ErroEscrituracao(
            f'A base de {e["apelido"]} não foi encontrada em '
            f'{os.path.basename(caminho)}. Crie-a com nova_empresa.py ou '
            'corrija o cadastro.')

    cx = sqlite3.connect(caminho, factory=Conexao, timeout=30)
    cx.row_factory = sqlite3.Row
    return cx, ESC.empresa(cx_central, empresa_id), papel


def pode(papel, operacao):
    """A permissão vale no papel DAQUELA empresa, não no papel do escritório."""
    import usuarios as U
    return U.pode({'papel': papel}, operacao)


def exige(papel, operacao, apelido=''):
    import usuarios as U
    if not pode(papel, operacao):
        nome = U.PAPEIS.get(papel, {}).get('nome', 'sem acesso')
        onde = f' em {apelido}' if apelido else ''
        raise ErroEscrituracao(
            f'O papel {nome}{onde} não permite esta operação: '
            f'{U.OPERACOES.get(operacao, operacao).lower()}.')
    return True


def registra_abertura(cx_central, login, empresa_id, origem=''):
    with cx_central:
        ESC.registra_acesso(cx_central, login, empresa_id, origem,
                            permitido=True, detalhe='abriu a contabilidade')
