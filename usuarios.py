#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Usuarios, papeis, permissoes e sessao.

Por que um sistema contabil local precisa de usuario e senha: sem isso, a
trilha de auditoria e decorativa. Dizer que o lancamento foi feito pela
contadora nao significa nada se qualquer um pode digitar esse nome na
configuracao. A responsabilidade tecnica do contador que assina a escrituracao
exige saber quem escriturou o que, e isso exige autenticacao de verdade.

O desenho:

  usuario    quem entra no sistema, com papel e senha
  sessao     token no banco, com expiracao -- revogavel, sem chave secreta
  permissao  matriz declarada abaixo, por operacao e nao por tela

A permissao e por OPERACAO, de proposito. Permissao por tela se contorna
chamando a acao direto; permissao por operacao e verificada no unico lugar por
onde a operacao passa.

Senha com PBKDF2-HMAC-SHA256 e custo alto deliberado: a base fica num arquivo
que pode ser copiado, e o custo e o que impede testar milhoes de senhas em
cima da copia. So biblioteca padrao.
"""
import datetime
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import ErroEscrituracao, agora, config, registrar

ITERACOES = 480_000
VALIDADE_HORAS = 12
MIN_SENHA = 10

# ------------------------------------------------------------------- permissoes
# Cada operacao e um verbo que muda ou revela a escrituracao. A matriz abaixo e
# a regra inteira: nao ha permissao implicita em lugar nenhum do sistema.
OPERACOES = {
    'consultar':   'Ver razão, balancete, diário e demonstrações',
    'lancar':      'Criar, alterar e excluir rascunho de lançamento',
    'escriturar':  'Passar o rascunho a definitivo',
    'autorizar':   'Autorizar o lançamento de outra pessoa, antes de escriturar',
    'estornar':    'Retificar lançamento escriturado (estorno, transferência '
                   'ou complementação)',
    'plano':       'Incluir, alterar e inativar conta do plano',
    'amarrar':     'Amarrar conta ao plano referencial da Receita',
    'modelo':      'Criar e alterar modelos de lançamento',
    'conciliar':   'Importar extrato e conciliar',
    'encerrar':    'Encerrar exercício',
    'gerar':       'Gerar o arquivo da ECD',
    'signatario':  'Administrar os signatários da escrituração',
    'configurar':  'Alterar a configuração da empresa',
    'usuario':     'Administrar usuários',
}

PAPEIS = {
    'administrador': {
        'nome': 'Administrador',
        'descricao': 'Tudo, inclusive usuários e configuração da empresa.',
        'permite': set(OPERACOES),
    },
    'contador': {
        'nome': 'Contador',
        'descricao': 'A escrituração inteira: lança, escritura, estorna, '
                     'encerra e gera a ECD. Não administra usuários.',
        'permite': {'consultar', 'lancar', 'escriturar', 'autorizar', 'estornar', 'plano',
                    'amarrar', 'modelo', 'conciliar', 'encerrar', 'gerar',
                    'signatario'},
    },
    'auxiliar': {
        'nome': 'Auxiliar',
        'descricao': 'Digita o lançamento e deixa em rascunho, para o contador '
                     'conferir e escriturar. Não altera o plano de contas.',
        'permite': {'consultar', 'lancar', 'modelo', 'conciliar'},
    },
    'consulta': {
        'nome': 'Consulta',
        'descricao': 'Somente leitura. Serve para o conselho fiscal, a '
                     'auditoria e o controle interno.',
        'permite': {'consultar'},
    },
}

DDL = """
CREATE TABLE IF NOT EXISTS usuario (
    login      TEXT PRIMARY KEY,
    nome       TEXT NOT NULL,
    papel      TEXT NOT NULL,
    cpf        TEXT NOT NULL DEFAULT '',
    crc        TEXT NOT NULL DEFAULT '',
    email      TEXT NOT NULL DEFAULT '',
    senha      TEXT NOT NULL DEFAULT '',      -- pbkdf2$iter$salt$hash
    ativo      INTEGER NOT NULL DEFAULT 1,
    criado_em  TEXT NOT NULL DEFAULT '',
    criado_por TEXT NOT NULL DEFAULT '',
    ultimo_acesso TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS sessao (
    token    TEXT PRIMARY KEY,
    login    TEXT NOT NULL,
    criada   TEXT NOT NULL,
    expira   TEXT NOT NULL,
    origem   TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_sessao_login ON sessao (login);
"""

LOGIN = re.compile(r'^[a-z0-9][a-z0-9._-]{2,31}$')


def prepara(cx):
    cx.executescript(DDL)


def instalado(cx):
    """Ja existe algum usuario ativo? Se nao, o sistema esta em primeiro acesso."""
    if not cx.execute("SELECT name FROM sqlite_master WHERE type='table' "
                      " AND name='usuario'").fetchone():
        return False
    return bool(cx.execute('SELECT 1 FROM usuario WHERE ativo = 1'
                           ' LIMIT 1').fetchone())


# ------------------------------------------------------------------------ senha
def cifra(senha, iteracoes=ITERACOES, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac('sha256', senha.encode('utf-8'),
                            salt.encode('ascii'), iteracoes)
    return f'pbkdf2${iteracoes}${salt}${h.hex()}'


def confere(senha, guardada):
    """Compara em tempo constante, para a resposta nao vazar a senha."""
    try:
        alg, it, salt, h = (guardada or '').split('$')
        if alg != 'pbkdf2':
            return False
    except ValueError:
        return False
    novo = hashlib.pbkdf2_hmac('sha256', senha.encode('utf-8'),
                               salt.encode('ascii'), int(it))
    return hmac.compare_digest(novo.hex(), h)


def valida_senha(senha, login='', nome=''):
    s = senha or ''
    erros = []
    if len(s) < MIN_SENHA:
        erros.append(f'A senha precisa de ao menos {MIN_SENHA} caracteres.')
    if s and s.lower() in ('senha', '1234567890', 'contabilidade'):
        erros.append('Essa senha é previsível demais.')
    if login and login.lower() in s.lower():
        erros.append('A senha não pode conter o nome de usuário.')
    # exigir maiuscula, numero e simbolo produz senha curta e anotada no papel;
    # o comprimento minimo e a medida que de fato ajuda
    return erros


# --------------------------------------------------------------------- usuarios
def valida_usuario(cx, dados, login_atual=None):
    erros = []
    login = (dados.get('login') or '').strip().lower()
    if not LOGIN.match(login):
        erros.append('O nome de usuário deve ter de 3 a 32 caracteres, só '
                     'letras minúsculas, números, ponto, hífen ou sublinhado.')
    elif login != login_atual and cx.execute(
            'SELECT 1 FROM usuario WHERE login = ?', (login,)).fetchone():
        erros.append(f'Já existe o usuário {login}.')

    if not (dados.get('nome') or '').strip():
        erros.append('Informe o nome completo.')

    papel = (dados.get('papel') or '').strip()
    if papel not in PAPEIS:
        erros.append('Escolha um papel: '
                     + ', '.join(PAPEIS[p]['nome'] for p in PAPEIS) + '.')

    cpf = re.sub(r'\D', '', dados.get('cpf') or '')
    if cpf and not cpf_valido(cpf):
        erros.append('O CPF informado não é válido.')

    senha = dados.get('senha') or ''
    if senha:
        erros += valida_senha(senha, login, dados.get('nome', ''))
    elif not login_atual:
        erros.append('Informe a senha.')
    return erros


def cpf_valido(cpf):
    """Digitos verificadores do CPF. Evita erro de digitacao no J930."""
    c = re.sub(r'\D', '', cpf or '')
    if len(c) != 11 or c == c[0] * 11:
        return False
    for corte in (9, 10):
        soma = sum(int(c[i]) * (corte + 1 - i) for i in range(corte))
        d = (soma * 10) % 11
        if d == 10:
            d = 0
        if d != int(c[corte]):
            return False
    return True


def grava_usuario(cx, dados, login_atual=None, iteracoes=ITERACOES):
    erros = valida_usuario(cx, dados, login_atual)
    if erros:
        raise ErroEscrituracao(*erros)

    login = dados['login'].strip().lower()
    senha = dados.get('senha') or ''
    cpf = re.sub(r'\D', '', dados.get('cpf') or '')
    campos = (dados['nome'].strip(), dados['papel'].strip(), cpf,
              (dados.get('crc') or '').strip(),
              (dados.get('email') or '').strip(),
              1 if dados.get('ativo', 1) else 0)

    if login_atual:
        atual = cx.execute('SELECT papel, ativo FROM usuario WHERE login = ?',
                           (login_atual,)).fetchone()
        if not atual:
            raise ErroEscrituracao('Usuário não encontrado.')
        # nao deixar o sistema sem ninguem que administre usuarios
        if (atual[0] == 'administrador'
                and (dados['papel'] != 'administrador'
                     or not dados.get('ativo', 1))):
            outros = cx.execute(
                "SELECT COUNT(*) FROM usuario WHERE papel = 'administrador' "
                "   AND ativo = 1 AND login <> ?", (login_atual,)).fetchone()[0]
            if not outros:
                raise ErroEscrituracao(
                    'Este é o único administrador ativo. Promova outro usuário '
                    'antes de mudar o papel ou inativar este.')
        cx.execute('UPDATE usuario SET login=?, nome=?, papel=?, cpf=?, '
                   '       crc=?, email=?, ativo=? WHERE login=?',
                   (login,) + campos + (login_atual,))
        if senha:
            cx.execute('UPDATE usuario SET senha = ? WHERE login = ?',
                       (cifra(senha, iteracoes), login))
            # trocar a senha encerra as sessoes abertas daquele usuario
            cx.execute('DELETE FROM sessao WHERE login = ?', (login,))
        if login != login_atual:
            cx.execute('UPDATE sessao SET login = ? WHERE login = ?',
                       (login, login_atual))
        registrar(cx, 'alterar', 'usuario', login,
                  f'papel {dados["papel"]}' + (', senha trocada' if senha
                                               else ''))
    else:
        cx.execute('INSERT INTO usuario (login, nome, papel, cpf, crc, email, '
                   ' ativo, senha, criado_em, criado_por) '
                   ' VALUES (?,?,?,?,?,?,?,?,?,?)',
                   (login,) + campos + (cifra(senha, iteracoes), agora(),
                                        config(cx, 'usuario', '')))
        registrar(cx, 'criar', 'usuario', login,
                  f'{dados["nome"].strip()} — {PAPEIS[dados["papel"]]["nome"]}')
    return login


def lista_usuarios(cx, incluir_inativos=True):
    sql = ('SELECT login, nome, papel, cpf, crc, email, ativo, criado_em, '
           '       ultimo_acesso FROM usuario')
    if not incluir_inativos:
        sql += ' WHERE ativo = 1'
    sql += ' ORDER BY ativo DESC, nome'
    return [dict(zip(('login', 'nome', 'papel', 'cpf', 'crc', 'email',
                      'ativo', 'criado_em', 'ultimo_acesso'), r))
            for r in cx.execute(sql)]


def usuario(cx, login):
    r = cx.execute('SELECT login, nome, papel, cpf, crc, email, ativo, '
                   '       criado_em, ultimo_acesso FROM usuario '
                   ' WHERE login = ?', (login,)).fetchone()
    if not r:
        return None
    return dict(zip(('login', 'nome', 'papel', 'cpf', 'crc', 'email', 'ativo',
                     'criado_em', 'ultimo_acesso'), r))


def exclui_usuario(cx, login):
    """Inativa, nao apaga: a trilha de auditoria referencia o login."""
    u = usuario(cx, login)
    if not u:
        raise ErroEscrituracao('Usuário não encontrado.')
    if u['papel'] == 'administrador':
        outros = cx.execute(
            "SELECT COUNT(*) FROM usuario WHERE papel = 'administrador' "
            "   AND ativo = 1 AND login <> ?", (login,)).fetchone()[0]
        if not outros:
            raise ErroEscrituracao(
                'Este é o único administrador ativo e não pode ser inativado.')
    cx.execute('UPDATE usuario SET ativo = 0 WHERE login = ?', (login,))
    cx.execute('DELETE FROM sessao WHERE login = ?', (login,))
    registrar(cx, 'inativar', 'usuario', login)
    return True


# ---------------------------------------------------------------------- sessao
# Quantas tentativas erradas cabem numa janela, e por quanto tempo a entrada
# fica travada depois disso. Travar o login tem um efeito colateral conhecido:
# quem souber o nome de usuario de alguem pode tranca-lo de fora de proposito.
# Por isso a trava e por TEMPO e curta, nao ate um administrador destravar.
TENTATIVAS = 5
JANELA_MIN = 15
TRAVA_MIN = 15


def tem_tentativas(cx):
    return bool(cx.execute("SELECT name FROM sqlite_master "
                           " WHERE type='table' AND name='tentativa'"
                           ).fetchone())


def _desde(minutos):
    return (datetime.datetime.now()
            - datetime.timedelta(minutes=minutos)).strftime('%Y-%m-%d %H:%M:%S')


def travado(cx, login, origem=''):
    """Quantos minutos faltam para esta entrada destravar, ou zero.

    Conta as tentativas erradas da janela, tanto por login quanto por origem:
    quem varre uma lista de nomes a partir do mesmo lugar e barrado pela
    origem, mesmo errando logins diferentes.
    """
    if not tem_tentativas(cx):
        return 0
    desde = _desde(JANELA_MIN)
    for campo, valor in (('login', (login or '').strip().lower()),
                         ('origem', (origem or '')[:120])):
        if not valor:
            continue
        r = cx.execute(
            f'SELECT COUNT(*), MAX(quando) FROM tentativa '
            f' WHERE {campo} = ? AND sucesso = 0 AND quando >= ?',
            (valor, desde)).fetchone()
        if r[0] >= TENTATIVAS:
            ultima = datetime.datetime.strptime(r[1], '%Y-%m-%d %H:%M:%S')
            fim = ultima + datetime.timedelta(minutes=TRAVA_MIN)
            falta = (fim - datetime.datetime.now()).total_seconds() / 60
            if falta > 0:
                return max(1, int(falta + 0.5))
    return 0


def anota_tentativa(cx, login, origem, sucesso):
    """Registra a tentativa, e CONFIRMA na hora.

    O commit aqui não é descuido. A tentativa errada é seguida de uma
    exceção, e a exceção desfaz a transação -- o registro iria embora junto
    com ela, e o limite nunca contaria nada. O registro de quem tentou
    entrar precisa sobreviver ao fracasso da tentativa; é justamente dele
    que se trata.
    """
    if not tem_tentativas(cx):
        return
    cx.execute('INSERT INTO tentativa (login, origem, quando, sucesso) '
               ' VALUES (?, ?, ?, ?)',
               ((login or '').strip().lower(), (origem or '')[:120],
                agora(), 1 if sucesso else 0))
    # a tabela nao precisa guardar historia: ela serve a janela, e so
    cx.execute('DELETE FROM tentativa WHERE quando < ?',
               (_desde(max(JANELA_MIN, TRAVA_MIN) * 4),))
    if not sucesso:
        cx.commit()


def autentica(cx, login, senha, origem=''):
    """Devolve o token da sessao, ou levanta erro.

    A mensagem de erro e a mesma para login inexistente e senha errada, de
    proposito: a resposta nao deve revelar quais logins existem.
    """
    login = (login or '').strip().lower()
    generico = 'Usuário ou senha incorretos.'

    falta = travado(cx, login, origem)
    if falta:
        raise ErroEscrituracao(
            f'Entradas demais erradas. Tente de novo em {falta} '
            f'minuto{"s" if falta > 1 else ""}.')

    r = cx.execute('SELECT login, senha, ativo FROM usuario WHERE login = ?',
                   (login,)).fetchone()
    if not r or not r[2] or not confere(senha or '', r[1]):
        anota_tentativa(cx, login, origem, False)
        raise ErroEscrituracao(generico)
    anota_tentativa(cx, login, origem, True)

    token = secrets.token_urlsafe(32)
    inicio = datetime.datetime.now()
    expira = inicio + datetime.timedelta(hours=VALIDADE_HORAS)
    cx.execute('INSERT INTO sessao (token, login, criada, expira, origem) '
               ' VALUES (?, ?, ?, ?, ?)',
               (token, login, inicio.strftime('%Y-%m-%d %H:%M:%S'),
                expira.strftime('%Y-%m-%d %H:%M:%S'), origem[:120]))
    cx.execute('UPDATE usuario SET ultimo_acesso = ? WHERE login = ?',
               (agora(), login))
    limpa_sessoes(cx)
    # quem entrou e o autor do proprio evento de entrada; sem isto a trilha
    # atribuiria a entrada ao nome que estiver na configuracao
    try:
        cx.autenticado = {'login': login}
    except AttributeError:
        pass
    # a origem fica em sessao.origem; na trilha ela so faria volume
    registrar(cx, 'entrar', 'sessao', login)
    return token


def sessao(cx, token):
    """O usuario da sessao, se o token existir e nao tiver expirado."""
    if not token:
        return None
    r = cx.execute('SELECT s.login, s.expira, u.nome, u.papel, u.ativo '
                   '  FROM sessao s JOIN usuario u ON u.login = s.login '
                   ' WHERE s.token = ?', (token,)).fetchone()
    if not r:
        return None
    if r[1] < agora() or not r[4]:
        cx.execute('DELETE FROM sessao WHERE token = ?', (token,))
        return None
    return {'login': r[0], 'nome': r[2], 'papel': r[3], 'expira': r[1]}


def encerra_sessao(cx, token):
    r = cx.execute('SELECT login FROM sessao WHERE token = ?',
                   (token,)).fetchone()
    cx.execute('DELETE FROM sessao WHERE token = ?', (token,))
    if r:
        registrar(cx, 'sair', 'sessao', r[0])
    return bool(r)


def limpa_sessoes(cx):
    cx.execute('DELETE FROM sessao WHERE expira < ?', (agora(),))


# ------------------------------------------------------------------- permissao
def pode(u, operacao):
    """O usuario pode esta operacao?

    Sem usuario, nao pode nada: a ausencia de sessao nunca e permissao.
    """
    if not u:
        return False
    papel = PAPEIS.get(u.get('papel') if isinstance(u, dict) else u)
    return bool(papel and operacao in papel['permite'])


def exige(u, operacao):
    if not pode(u, operacao):
        nome = (PAPEIS.get((u or {}).get('papel'), {}).get('nome')
                or 'sem acesso')
        raise ErroEscrituracao(
            f'O papel {nome} não permite esta operação: '
            f'{OPERACOES.get(operacao, operacao).lower()}.')
    return True


def permissoes(u):
    """O que este usuario pode, para a interface esconder o resto."""
    papel = PAPEIS.get((u or {}).get('papel'), {})
    return sorted(papel.get('permite', ()))


def main():
    """Cria o primeiro administrador, ou lista os usuarios."""
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    try:
        with cx:
            prepara(cx)
        if len(sys.argv) > 1 and sys.argv[1] == '--criar':
            import getpass
            print('Primeiro acesso — criação do administrador.\n')
            login = input('Nome de usuário: ').strip().lower()
            nome = input('Nome completo: ').strip()
            cpf = input('CPF (opcional): ').strip()
            crc = input('CRC (opcional): ').strip()
            s1 = getpass.getpass(f'Senha (mínimo {MIN_SENHA}): ')
            if s1 != getpass.getpass('Repita a senha: '):
                print('As senhas não coincidem.')
                return 1
            with cx:
                grava_usuario(cx, {'login': login, 'nome': nome,
                                   'papel': 'administrador', 'cpf': cpf,
                                   'crc': crc, 'senha': s1})
            print(f'\nUsuário {login} criado como administrador.')
            return 0

        us = lista_usuarios(cx)
        if not us:
            print('Nenhum usuário cadastrado. '
                  'Rode: python3 usuarios.py --criar')
            return 0
        print(f'{len(us)} usuário(s):\n')
        for u in us:
            marca = '' if u['ativo'] else '  (inativo)'
            print(f'  {u["login"]:16} {u["nome"][:34]:34} '
                  f'{PAPEIS[u["papel"]]["nome"]:14}{marca}')
    except ErroEscrituracao as e:
        print('Não foi possível:', e)
        return 1
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
