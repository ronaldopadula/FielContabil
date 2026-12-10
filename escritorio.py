#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
O escritório: vários clientes, um cadastro de usuários, nenhum vazamento.

Os três níveis vêm do Fiel Contábil, que os resolveu há vinte anos:

    escritório  ──  empresas
         └──────── usuários ── quais empresas cada um alcança

A diferença é COMO o isolamento é garantido. Num banco único com uma coluna
de empresa, basta uma consulta sem o filtro para a contabilidade de um
cliente aparecer na de outro -- e essa consulta é fácil de escrever e difícil
de notar. O isolamento passa a depender de ninguém errar, nunca, em nenhuma
das centenas de consultas do sistema.

Aqui o isolamento é FÍSICO: cada empresa é um arquivo, e nenhuma consulta
alcança dois arquivos. Não há filtro para esquecer. O custo é que consolidar
exige abrir várias bases de propósito, o que é exatamente o que se quer que
seja difícil de fazer por acidente.

    escritorio.db          este cadastro: escritório, usuários, vínculos
    empresas/xxxx.db       a contabilidade de cada empresa

E o sistema continua funcionando sem escritório nenhum: sem a base central,
ele abre uma base de empresa direto, como sempre fez. O modo escritório é
uma camada acima, não uma troca.
"""
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from escrituracao import Conexao, ErroEscrituracao, agora, registrar

NOME_CENTRAL = 'escritorio.db'

DDL = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS escritorio (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nome       TEXT NOT NULL DEFAULT '',
    cnpj       TEXT NOT NULL DEFAULT '',
    responsavel TEXT NOT NULL DEFAULT '',
    crc        TEXT NOT NULL DEFAULT '',
    email      TEXT NOT NULL DEFAULT '',
    criado_em  TEXT NOT NULL DEFAULT ''
);

-- O catalogo das empresas. A contabilidade NAO esta aqui: aqui esta apenas
-- onde ela fica e como se chama.
CREATE TABLE IF NOT EXISTS empresa_atendida (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    apelido   TEXT NOT NULL UNIQUE,      -- como aparece no seletor
    nome      TEXT NOT NULL DEFAULT '',
    cnpj      TEXT NOT NULL DEFAULT '',
    arquivo   TEXT NOT NULL UNIQUE,      -- relativo a pasta das empresas
    ativa     INTEGER NOT NULL DEFAULT 1,
    criada_em TEXT NOT NULL DEFAULT '',
    criada_por TEXT NOT NULL DEFAULT ''
);

-- Os usuarios do escritorio. A senha vive aqui, nao nas bases das empresas:
-- um login para a pessoa, e nao um por empresa que ela atende.
CREATE TABLE IF NOT EXISTS usuario (
    login      TEXT PRIMARY KEY,
    nome       TEXT NOT NULL,
    papel      TEXT NOT NULL,            -- papel no ESCRITORIO
    cpf        TEXT NOT NULL DEFAULT '',
    crc        TEXT NOT NULL DEFAULT '',
    email      TEXT NOT NULL DEFAULT '',
    senha      TEXT NOT NULL DEFAULT '',
    ativo      INTEGER NOT NULL DEFAULT 1,
    criado_em  TEXT NOT NULL DEFAULT '',
    criado_por TEXT NOT NULL DEFAULT '',
    ultimo_acesso TEXT NOT NULL DEFAULT ''
);

-- O vinculo do Fiel, agora com papel: o contador pode ser contador numa
-- empresa e apenas consulta noutra.
CREATE TABLE IF NOT EXISTS usuario_empresa (
    login      TEXT NOT NULL,
    empresa_id INTEGER NOT NULL,
    papel      TEXT NOT NULL,
    desde      TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (login, empresa_id),
    FOREIGN KEY (login) REFERENCES usuario (login),
    FOREIGN KEY (empresa_id) REFERENCES empresa_atendida (id)
);

CREATE TABLE IF NOT EXISTS sessao (
    token    TEXT PRIMARY KEY,
    login    TEXT NOT NULL,
    criada   TEXT NOT NULL,
    expira   TEXT NOT NULL,
    origem   TEXT NOT NULL DEFAULT '',
    empresa_id INTEGER                   -- qual empresa esta aberta
);

CREATE TABLE IF NOT EXISTS tentativa (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    login   TEXT NOT NULL,
    origem  TEXT NOT NULL DEFAULT '',
    quando  TEXT NOT NULL,
    sucesso INTEGER NOT NULL DEFAULT 0
);

-- Quem abriu a contabilidade de quem, e quando. Numa contabilidade de
-- terceiros, saber quem CONSULTOU importa tanto quanto saber quem lancou.
CREATE TABLE IF NOT EXISTS acesso (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    login      TEXT NOT NULL,
    empresa_id INTEGER,
    quando     TEXT NOT NULL,
    origem     TEXT NOT NULL DEFAULT '',
    permitido  INTEGER NOT NULL DEFAULT 1,
    detalhe    TEXT NOT NULL DEFAULT ''
);

-- A trilha do escritorio. Cadastrar empresa, criar usuario e dar vinculo sao
-- justamente os atos que decidem quem alcanca a contabilidade de quem: tem de
-- ficar registrado, com a mesma imutabilidade da trilha de cada empresa.
CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT, usuario TEXT,
    operacao TEXT, entidade TEXT, referencia TEXT, detalhe TEXT
);

CREATE INDEX IF NOT EXISTS ix_acesso_login ON acesso (login, quando);
CREATE INDEX IF NOT EXISTS ix_acesso_emp   ON acesso (empresa_id, quando);
CREATE INDEX IF NOT EXISTS ix_tent_login   ON tentativa (login, quando);
CREATE INDEX IF NOT EXISTS ix_tent_origem  ON tentativa (origem, quando);
"""

# O apelido e rotulo de tela, e no Brasil o rotulo tem acento: "Ceu Azul" e
# "Acai Comercio" sao nomes comuns, e recusa-los seria defeito, nao protecao.
# Letras e digitos de qualquer alfabeto, mais espaco, ponto, hifen e
# sublinhado; barra, aspas e sinais de marcacao ficam de fora. Quem vira
# NOME DE ARQUIVO e o campo seguinte, e la a restricao tem razao de ser.
APELIDO = re.compile(r'^[^\W_][\w .-]{1,39}$', re.UNICODE)
ARQUIVO = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,59}\.db$')


# --------------------------------------------------------------- localização
def pasta_dados():
    """Onde ficam as bases. SISTEMA_DADOS permite separar dados de programa."""
    return os.path.abspath(os.environ.get('SISTEMA_DADOS')
                           or os.path.dirname(os.path.abspath(__file__)))


def caminho_central(base=None):
    return os.path.join(base or pasta_dados(), NOME_CENTRAL)


def pasta_empresas(base=None):
    return os.path.join(base or pasta_dados(), 'empresas')


def existe(base=None):
    """Há escritório nesta instalação?"""
    return os.path.exists(caminho_central(base))


def abre(base=None, criar=False):
    cam = caminho_central(base)
    if not criar and not os.path.exists(cam):
        raise ErroEscrituracao('Esta instalação não tem escritório.')
    cx = sqlite3.connect(cam, factory=Conexao, timeout=30)
    cx.row_factory = sqlite3.Row
    if criar:
        # Um escritorio sem a pasta das empresas esta pela metade: a primeira
        # empresa cadastrada falharia. Quem cria o escritorio cria a pasta.
        os.makedirs(pasta_empresas(base), exist_ok=True)
        cx.executescript(DDL)
        import auditoria
        with cx:
            auditoria.prepara(cx)
        if not cx.execute('SELECT 1 FROM escritorio WHERE id = 1').fetchone():
            cx.execute('INSERT INTO escritorio (id, criado_em) VALUES (1, ?)',
                       (agora(),))
            cx.commit()
    return cx


# ---------------------------------------------------------------- empresas
def valida_empresa(cx, dados, id_atual=None):
    erros = []
    apelido = (dados.get('apelido') or '').strip()
    if not APELIDO.match(apelido):
        erros.append('O apelido tem de 2 a 40 caracteres: letras, números, '
                     'espaço, ponto, hífen ou sublinhado.')
    elif cx.execute('SELECT 1 FROM empresa_atendida WHERE apelido = ? '
                    '   AND id IS NOT ?', (apelido, id_atual)).fetchone():
        erros.append(f'Já existe uma empresa com o apelido {apelido}.')

    arq = (dados.get('arquivo') or '').strip()
    if not ARQUIVO.match(arq):
        erros.append('O nome do arquivo deve terminar em .db e conter apenas '
                     'letras, números, ponto, hífen ou sublinhado.')
    elif cx.execute('SELECT 1 FROM empresa_atendida WHERE arquivo = ? '
                    '   AND id IS NOT ?', (arq, id_atual)).fetchone():
        erros.append(f'Já existe uma empresa no arquivo {arq}.')

    cnpj = re.sub(r'\D', '', dados.get('cnpj') or '')
    if cnpj:
        from empresa import cnpj_valido
        if not cnpj_valido(cnpj):
            erros.append('O CNPJ informado não é válido.')
        elif cx.execute('SELECT apelido FROM empresa_atendida '
                        ' WHERE cnpj = ? AND id IS NOT ?',
                        (cnpj, id_atual)).fetchone():
            outra = cx.execute('SELECT apelido FROM empresa_atendida '
                               ' WHERE cnpj = ? AND id IS NOT ?',
                               (cnpj, id_atual)).fetchone()[0]
            erros.append(f'O CNPJ já está cadastrado em {outra}.')
    return erros


def grava_empresa(cx, dados, id_atual=None, usuario=''):
    erros = valida_empresa(cx, dados, id_atual)
    if erros:
        raise ErroEscrituracao(*erros)
    v = ((dados.get('apelido') or '').strip(),
         (dados.get('nome') or '').strip(),
         re.sub(r'\D', '', dados.get('cnpj') or ''),
         (dados.get('arquivo') or '').strip(),
         1 if dados.get('ativa', 1) else 0)
    if id_atual:
        antes = empresa(cx, id_atual)
        cx.execute('UPDATE empresa_atendida SET apelido=?, nome=?, cnpj=?, '
                   ' arquivo=?, ativa=? WHERE id=?', v + (id_atual,))
        registrar(cx, 'alterar', 'empresa_atendida', str(id_atual),
                  f'{v[0]} — arquivo {v[3]}'
                  + ('' if v[4] else ' — inativada'),
                  antes=str(antes or ''))
        return id_atual
    cur = cx.execute(
        'INSERT INTO empresa_atendida (apelido, nome, cnpj, arquivo, ativa, '
        ' criada_em, criada_por) VALUES (?,?,?,?,?,?,?)',
        v + (agora(), usuario))
    registrar(cx, 'criar', 'empresa_atendida', str(cur.lastrowid),
              f'{v[0]} — arquivo {v[3]}')
    return cur.lastrowid


def empresas(cx, so_ativas=False):
    sql = ('SELECT id, apelido, nome, cnpj, arquivo, ativa, criada_em '
           '  FROM empresa_atendida')
    if so_ativas:
        sql += ' WHERE ativa = 1'
    sql += ' ORDER BY apelido'
    return [dict(zip(('id', 'apelido', 'nome', 'cnpj', 'arquivo', 'ativa',
                      'criada_em'), r)) for r in cx.execute(sql)]


def empresa(cx, empresa_id):
    r = cx.execute('SELECT id, apelido, nome, cnpj, arquivo, ativa '
                   '  FROM empresa_atendida WHERE id = ?',
                   (empresa_id,)).fetchone()
    return dict(zip(('id', 'apelido', 'nome', 'cnpj', 'arquivo', 'ativa'), r)) \
        if r else None


# ----------------------------------------------------------------- vínculos
def vincula(cx, login, empresa_id, papel):
    import usuarios as U
    if papel not in U.PAPEIS:
        raise ErroEscrituracao('Papel desconhecido: ' + str(papel))
    if not cx.execute('SELECT 1 FROM usuario WHERE login = ?',
                      (login,)).fetchone():
        raise ErroEscrituracao(f'Usuário {login} não existe.')
    if not empresa(cx, empresa_id):
        raise ErroEscrituracao('Empresa não encontrada.')
    antes = cx.execute('SELECT papel FROM usuario_empresa '
                       ' WHERE login = ? AND empresa_id = ?',
                       (login, empresa_id)).fetchone()
    cx.execute('INSERT INTO usuario_empresa (login, empresa_id, papel, desde) '
               ' VALUES (?, ?, ?, ?) '
               'ON CONFLICT(login, empresa_id) DO UPDATE SET papel = ?',
               (login, empresa_id, papel, agora(), papel))
    e = empresa(cx, empresa_id)
    registrar(cx, 'alterar' if antes else 'criar', 'vinculo',
              f'{login}@{empresa_id}',
              f'{login} passa a {papel} em {e["apelido"]}',
              antes=f'{antes[0]}' if antes else '')
    return True


def desvincula(cx, login, empresa_id):
    antes = cx.execute('SELECT papel FROM usuario_empresa '
                       ' WHERE login = ? AND empresa_id = ?',
                       (login, empresa_id)).fetchone()
    cx.execute('DELETE FROM usuario_empresa WHERE login = ? '
               '   AND empresa_id = ?', (login, empresa_id))
    if antes:
        e = empresa(cx, empresa_id)
        registrar(cx, 'excluir', 'vinculo', f'{login}@{empresa_id}',
                  f'{login} deixa de alcançar '
                  f'{e["apelido"] if e else empresa_id}',
                  antes=f'{antes[0]}')
    # e derruba a sessao de quem estiver com essa empresa aberta
    cx.execute('UPDATE sessao SET empresa_id = NULL '
               ' WHERE login = ? AND empresa_id = ?', (login, empresa_id))
    return True


def papel_na_empresa(cx, login, empresa_id):
    """O papel do usuário NAQUELA empresa, ou None se ele não a alcança.

    É a função que decide tudo. Administrador do escritório alcança todas,
    porque é quem cadastra as empresas e os vínculos -- não faria sentido
    cadastrar uma empresa e não poder abri-la.
    """
    u = cx.execute('SELECT papel, ativo FROM usuario WHERE login = ?',
                   (login,)).fetchone()
    if not u or not u[1]:
        return None
    e = empresa(cx, empresa_id)
    if not e or not e['ativa']:
        return None
    if u[0] == 'administrador':
        return 'administrador'
    r = cx.execute('SELECT papel FROM usuario_empresa '
                   ' WHERE login = ? AND empresa_id = ?',
                   (login, empresa_id)).fetchone()
    return r[0] if r else None


def empresas_do_usuario(cx, login):
    """As empresas que este usuário alcança, com o papel em cada uma."""
    u = cx.execute('SELECT papel, ativo FROM usuario WHERE login = ?',
                   (login,)).fetchone()
    if not u or not u[1]:
        return []
    saida = []
    for e in empresas(cx, so_ativas=True):
        p = papel_na_empresa(cx, login, e['id'])
        if p:
            saida.append(dict(e, papel=p))
    return saida


def vinculos(cx, empresa_id=None, login=None):
    sql = ('SELECT ue.login, u.nome, ue.empresa_id, e.apelido, ue.papel, '
           '       ue.desde FROM usuario_empresa ue '
           '  JOIN usuario u ON u.login = ue.login '
           '  JOIN empresa_atendida e ON e.id = ue.empresa_id WHERE 1 = 1')
    arg = []
    if empresa_id:
        sql += ' AND ue.empresa_id = ?'
        arg.append(empresa_id)
    if login:
        sql += ' AND ue.login = ?'
        arg.append(login)
    sql += ' ORDER BY e.apelido, u.nome'
    return [dict(zip(('login', 'nome', 'empresa_id', 'apelido', 'papel',
                      'desde'), r)) for r in cx.execute(sql, arg)]


# -------------------------------------------------------------- empresa ativa
def define_empresa(cx, token, empresa_id):
    """Marca qual empresa a sessão tem aberta.

    Não confere o vínculo: quem confere é acesso.abre_empresa, e é lá que a
    conferência precisa estar. Gravar aqui sem abrir lá não daria acesso a
    nada.
    """
    cx.execute('UPDATE sessao SET empresa_id = ? WHERE token = ?',
               (empresa_id, token))


def empresa_da_sessao(cx, token):
    r = cx.execute('SELECT empresa_id FROM sessao WHERE token = ?',
                   (token,)).fetchone()
    return r[0] if r and r[0] else None


# ------------------------------------------------------------------ acessos
def registra_acesso(cx, login, empresa_id, origem='', permitido=True,
                    detalhe=''):
    cx.execute('INSERT INTO acesso (login, empresa_id, quando, origem, '
               ' permitido, detalhe) VALUES (?, ?, ?, ?, ?, ?)',
               (login, empresa_id, agora(), (origem or '')[:120],
                1 if permitido else 0, detalhe[:200]))


def acessos(cx, limite=200, empresa_id=None, login=None):
    sql = ('SELECT a.id, a.login, u.nome, a.empresa_id, e.apelido, a.quando, '
           '       a.origem, a.permitido, a.detalhe FROM acesso a '
           '  LEFT JOIN usuario u ON u.login = a.login '
           '  LEFT JOIN empresa_atendida e ON e.id = a.empresa_id WHERE 1 = 1')
    arg = []
    if empresa_id:
        sql += ' AND a.empresa_id = ?'
        arg.append(empresa_id)
    if login:
        sql += ' AND a.login = ?'
        arg.append(login)
    sql += ' ORDER BY a.id DESC LIMIT ?'
    arg.append(int(limite))
    return [dict(zip(('id', 'login', 'nome', 'empresa_id', 'apelido',
                      'quando', 'origem', 'permitido', 'detalhe'), r))
            for r in cx.execute(sql, arg)]


# ------------------------------------------------------------------ cadastro
def dados(cx):
    r = cx.execute('SELECT nome, cnpj, responsavel, crc, email '
                   '  FROM escritorio WHERE id = 1').fetchone()
    return dict(zip(('nome', 'cnpj', 'responsavel', 'crc', 'email'), r)) \
        if r else {}


def grava_dados(cx, d):
    if not (d.get('nome') or '').strip():
        raise ErroEscrituracao('Informe o nome do escritório.')
    cnpj = re.sub(r'\D', '', d.get('cnpj') or '')
    if cnpj:
        from empresa import cnpj_valido
        if not cnpj_valido(cnpj):
            raise ErroEscrituracao('O CNPJ do escritório não é válido.')
    cx.execute('UPDATE escritorio SET nome=?, cnpj=?, responsavel=?, crc=?, '
               ' email=? WHERE id=1',
               (d['nome'].strip(), cnpj, (d.get('responsavel') or '').strip(),
                (d.get('crc') or '').strip(), (d.get('email') or '').strip()))
    return True


def instalado(cx):
    return bool(cx.execute('SELECT 1 FROM usuario WHERE ativo = 1 '
                           ' LIMIT 1').fetchone())


AJUDA = """Escritório: várias empresas, um cadastro de usuários.

  python3 escritorio.py --criar
      cria a base central e a pasta das empresas

  python3 escritorio.py --empresa "Padaria Aurora" [--cnpj 11222333000181]
      cadastra uma empresa E CRIA a base dela, pronta para escriturar

  python3 escritorio.py --usuario ana --nome "Ana Ferreira" [--papel contador]
      cadastra um usuário do escritório (pede a senha sem ecoar)

  python3 escritorio.py --vincular ana --empresa-id 1 [--papel contador]
      dá a um usuário acesso a uma empresa

  python3 escritorio.py --desvincular ana --empresa-id 1
      tira o acesso

  python3 escritorio.py
      mostra o que está cadastrado

Papéis: administrador, contador, auxiliar, consulta. O administrador do
escritório alcança todas as empresas, porque é quem as cadastra.

A tela de administração faz o mesmo: Administrar, no seletor de
empresas. Esta linha de comando serve a quem administra por SSH,
ou quer um roteiro de instalação sem passar pelo navegador.
"""


def arg(nome, padrao=None):
    """O valor que vem depois de --nome na linha de comando."""
    if nome in sys.argv:
        i = sys.argv.index(nome)
        if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith('--'):
            return sys.argv[i + 1]
    return padrao


def nome_de_arquivo(apelido):
    """Um nome de arquivo a partir do apelido: sem acento, sem espaço."""
    import unicodedata
    limpo = ''.join(c for c in unicodedata.normalize('NFD', apelido)
                    if unicodedata.category(c) != 'Mn').lower()
    limpo = re.sub(r'[^a-z0-9]+', '-', limpo).strip('-')[:40]
    return (limpo or 'empresa') + '.db'


def cmd_empresa(cx, apelido):
    """Cadastra a empresa e cria a base dela, que são sempre as duas coisas.

    Cadastrar sem criar a base deixa o escritório apontando para um arquivo
    que não existe, e quem abrir a empresa recebe um erro que não tem como
    resolver sozinho. Então aqui as duas andam juntas.
    """
    arquivo = arg('--arquivo') or nome_de_arquivo(apelido)
    dados = {'apelido': apelido, 'nome': arg('--nome', apelido),
             'cnpj': arg('--cnpj', ''), 'arquivo': arquivo}
    erros = valida_empresa(cx, dados)
    if erros:
        print('Não foi possível cadastrar:')
        for e in erros:
            print(f'  - {e}')
        return 1
    # O cadastro e a base numa transacao so: se a base nao nascer, o cadastro
    # volta atras, e nao sobra empresa apontando para arquivo nenhum.
    import acesso
    with cx:
        eid = grava_empresa(cx, dados, usuario='(linha de comando)')
        acesso.prepara_empresa(cx, eid)
    print(f'Empresa {apelido} cadastrada com o número {eid}.')
    print(f'  base: empresas/{arquivo}')
    print(f'\nPara dar acesso a alguém:')
    print(f'  python3 escritorio.py --vincular <usuario> --empresa-id {eid}')
    return 0


def cmd_usuario(cx, login):
    import getpass
    import usuarios as U
    papel = arg('--papel', 'contador')
    if papel not in U.PAPEIS:
        print(f'Papel desconhecido: {papel}. Use um de: '
              f'{", ".join(U.PAPEIS)}.')
        return 1
    senha = arg('--senha') or getpass.getpass('Senha: ')
    try:
        with cx:
            U.grava_usuario(cx, {'login': login, 'nome': arg('--nome', login),
                                 'papel': papel, 'cpf': arg('--cpf', ''),
                                 'crc': arg('--crc', ''), 'senha': senha})
    except ErroEscrituracao as e:
        print('Não foi possível cadastrar:')
        for x in (e.erros or [str(e)]):
            print(f'  - {x}')
        return 1
    print(f'Usuário {login} cadastrado como {U.PAPEIS[papel]["nome"]}.')
    if papel != 'administrador':
        print('\nEle ainda não alcança empresa nenhuma. Para dar acesso:')
        print(f'  python3 escritorio.py --vincular {login} --empresa-id <n>')
    return 0


def cmd_vinculo(cx, login, ligar):
    eid = arg('--empresa-id')
    if not eid or not eid.isdigit():
        print('Falta --empresa-id. Veja os números com: python3 '
              'escritorio.py')
        return 1
    try:
        with cx:
            if ligar:
                vincula(cx, login, int(eid), arg('--papel', 'contador'))
            else:
                desvincula(cx, login, int(eid))
    except ErroEscrituracao as e:
        print(f'Não foi possível: {e}')
        return 1
    e = empresa(cx, int(eid))
    verbo = 'passa a alcançar' if ligar else 'deixa de alcançar'
    print(f'{login} {verbo} {e["apelido"] if e else eid}.')
    return 0


def main():
    if '--ajuda' in sys.argv or '-h' in sys.argv or '--help' in sys.argv:
        print(AJUDA)
        return 0

    if '--criar' in sys.argv:
        if existe():
            print(f'Já existe um escritório em {caminho_central()}')
            return 1
        os.makedirs(pasta_empresas(), exist_ok=True)
        cx = abre(criar=True)
        cx.close()
        print(f'Escritório criado em {caminho_central()}')
        print(f'Pasta das empresas: {pasta_empresas()}\n')
        print('Abra o sistema: python3 app.py')
        print('A tela pede a criação do administrador e o cadastro '
              'do escritório.')
        return 0

    if not existe():
        print('Esta instalação não tem escritório.\n')
        print('O sistema funciona de dois modos:\n')
        print('  empresa     uma base, usuários dentro dela — como está hoje')
        print('  escritório  várias empresas, um cadastro de usuários,')
        print('              cada contador alcançando as que atende\n')
        print('Para criar o escritório:  python3 escritorio.py --criar')
        return 0

    cx = abre()
    try:
        if arg('--empresa'):
            return cmd_empresa(cx, arg('--empresa'))
        if arg('--usuario'):
            return cmd_usuario(cx, arg('--usuario'))
        if arg('--vincular'):
            return cmd_vinculo(cx, arg('--vincular'), True)
        if arg('--desvincular'):
            return cmd_vinculo(cx, arg('--desvincular'), False)

        d = dados(cx)
        print(d.get('nome') or '(escritório sem nome)')
        if d.get('cnpj'):
            c = d['cnpj']
            print(f'  CNPJ {c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}')
        es, us = empresas(cx), cx.execute(
            'SELECT login, nome, papel, ativo FROM usuario '
            ' ORDER BY ativo DESC, nome').fetchall()
        print(f'\n{len(es)} empresa(s):')
        for e in es:
            marca = '' if e['ativa'] else '  (inativa)'
            quem = len(vinculos(cx, empresa_id=e['id']))
            print(f'  {e["apelido"]:22} {e["arquivo"]:28} '
                  f'{quem} usuário(s){marca}')
        print(f'\n{len(us)} usuário(s):')
        import usuarios as U
        for u in us:
            alcanca = len(empresas_do_usuario(cx, u[0]))
            marca = '' if u[3] else '  (inativo)'
            print(f'  {u[0]:16} {u[1][:28]:28} '
                  f'{U.PAPEIS[u[2]]["nome"]:14} '
                  f'{alcanca} empresa(s){marca}')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
