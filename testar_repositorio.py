#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O que não pode ir para um repositório público.

Isto existe porque o Git guarda histórico. Um arquivo commitado por engano
e removido no commit seguinte continua no repositório, alcançável por quem
souber procurar — e a contabilidade aqui é de terceiros. Conferir na hora
do commit é a única hora que adianta.

Roda com ou sem o .git: o que ele confere é o conteúdo dos arquivos que
acompanham o projeto.
"""
import os
import re
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))

falhas = []


def ok(c, m, d=''):
    print(f'  [{"OK " if c else "FALHA"}] {m}' + (f' -> {d}' if not c and d else ''))
    if not c:
        falhas.append(m)


def arquivos():
    """Os arquivos que o repositório carrega.

    Com Git, pergunta ao Git — é o que de fato será publicado. Sem Git,
    varre a pasta, pulando o que o .gitignore já tira.
    """
    try:
        r = subprocess.run(['git', 'ls-files'], cwd=BASE, capture_output=True,
                           text=True, timeout=30)
        if r.returncode == 0 and r.stdout.strip():
            return [l for l in r.stdout.splitlines() if l.strip()]
    except (OSError, subprocess.SubprocessError):
        pass
    saida = []
    pular = {'.git', '__pycache__', 'arquivos-gerados', 'demonstracao',
             'demonstracao-escritorio', '.venv', 'venv'}
    for raiz, dirs, arqs in os.walk(BASE):
        dirs[:] = [d for d in dirs if d not in pular and not d.startswith('_lab')]
        for a in arqs:
            if a.endswith(('.db', '.pyc')) or a.startswith('_teste_'):
                continue
            saida.append(os.path.relpath(os.path.join(raiz, a), BASE))
    return saida


TEXTO = ('.py', '.html', '.md', '.txt', '.csv', '.json', '.svg', '.bat',
         '.sh', '.yml', '.yaml', '.gitignore')

# CNPJ e CPF que os exemplos e os testes usam. São os valores de teste
# consagrados: dígitos verificadores válidos, titular nenhum.
FICTICIOS = {'11.222.333/0001-81', '11222333000181',
             '111.444.777-35', '11144477735',
             '00.000.000/0001-91', '00000000000191'}

CNPJ = re.compile(r'\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b')
CPF = re.compile(r'\b\d{3}\.\d{3}\.\d{3}-\d{2}\b')
FONE = re.compile(r'\(\d{2}\)\s?9?\d{4}-\d{4}')
# Telefones de teste: a faixa 5555 é reservada para exemplo, como no cinema.
FONE_OK = re.compile(r'\(\d{2}\)\s?9?5555-\d{4}')

# Os dois arquivos cuja função é NOMEAR os termos proibidos para poder
# procurá-los. Sem esta isenção, a guarda acusa a si mesma. Ela precisa ser
# explícita: hoje o testar_repositorio escapa por acidente de como os seus
# padrões foram escritos, e um ajuste inocente neles o faria falhar.
GUARDAS = {'testar_repositorio.py', 'testar_docs.py'}

# Termos de um cliente específico. Já saíram uma vez; a guarda é para não
# voltarem num commit distraído.
PROIBIDOS = [
    (re.compile(r'\bcodemar\b', re.I), 'nome de uma entidade real'),
    (re.compile(r'marad[aá]|maric[aá]', re.I), 'município de um cliente'),
    (re.compile(r'companhia\s+maric', re.I), 'razão social de um cliente'),
]

SEGREDOS = [
    (re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}'), 'token do GitHub'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'chave privada'),
    (re.compile(r'\bAKIA[0-9A-Z]{16}\b'), 'chave da AWS'),
]


lista = arquivos()

print(f'\n1. O repositório carrega {len(lista)} arquivos')
ok(len(lista) > 40, 'o projeto inteiro está aqui', str(len(lista)))

print('\n2. Nenhuma base de dados, nenhum arquivo gerado')
for a in lista:
    base = os.path.basename(a)
    ok(not base.endswith(('.db', '.db-wal', '.db-shm', '.db-journal')),
       f'{a} não é base de dados')
    ok(not a.startswith(('arquivos-gerados/', 'demonstracao/')),
       f'{a} não é arquivo gerado')
ok(os.path.exists(os.path.join(BASE, '.gitignore')),
   'o .gitignore existe, e tira as bases desde o primeiro commit')
with open(os.path.join(BASE, '.gitignore'), encoding='utf-8') as f:
    ig = f.read()
for padrao in ('*.db', 'arquivos-gerados/', '__pycache__/'):
    ok(padrao in ig, f'o .gitignore cobre {padrao}')

print('\n3. Nenhum dado de cliente real')
achados = {'cnpj': [], 'cpf': [], 'fone': [], 'termo': [], 'segredo': []}
for a in lista:
    if not a.endswith(TEXTO):
        continue
    caminho = os.path.join(BASE, a)
    if not os.path.exists(caminho):
        continue
    try:
        with open(caminho, encoding='utf-8', errors='replace') as f:
            t = f.read()
    except OSError:
        continue
    for v in CNPJ.findall(t):
        if v not in FICTICIOS:
            achados['cnpj'].append(f'{a}: {v}')
    for v in CPF.findall(t):
        if v not in FICTICIOS:
            achados['cpf'].append(f'{a}: {v}')
    for v in FONE.findall(t):
        if not FONE_OK.match(v):
            achados['fone'].append(f'{a}: {v}')
    if os.path.basename(a) not in GUARDAS:
        for rx, oque in PROIBIDOS:
            if rx.search(t):
                achados['termo'].append(f'{a}: {oque}')
    for rx, oque in SEGREDOS:
        if rx.search(t):
            achados['segredo'].append(f'{a}: {oque}')

ok(not achados['cnpj'], 'nenhum CNPJ fora dos de exemplo',
   '; '.join(achados['cnpj'][:4]))
ok(not achados['cpf'], 'nenhum CPF fora dos de exemplo',
   '; '.join(achados['cpf'][:4]))
ok(not achados['fone'], 'nenhum telefone fora da faixa de exemplo',
   '; '.join(achados['fone'][:4]))
ok(not achados['termo'], 'nenhum termo de cliente real',
   '; '.join(achados['termo'][:4]))
ok(not achados['segredo'], 'nenhuma chave nem token',
   '; '.join(achados['segredo'][:4]))

print('\n4. A versão é uma só, e está onde se procura por ela')
# A versão num lugar só: app.py. Se ela for repetida no README ou nos
# manuais, um dia alguém atualiza um e esquece o outro, e o sistema passa a
# dizer duas coisas diferentes sobre si mesmo.
import re as _re
_app = open(os.path.join(BASE, 'app.py'), encoding='utf-8').read()
_m = _re.search(r"^VERSAO = '([^']+)'", _app, _re.M)
ok(_m is not None, 'app.py declara VERSAO')
if _m:
    v = _m.group(1)
    ok(_re.fullmatch(r'\d+\.\d+\.\d+', v),
       f'no formato maior.menor.correção ({v})', v)
    ok("'versao': VERSAO" in _app,
       'e a entrega à interface, para a tela poder exibi-la')
    # a versão do ESQUEMA é outra coisa, e confundi-las seria caro
    _mig = open(os.path.join(BASE, 'migrar_tudo.py'), encoding='utf-8').read()
    ok('VERSAO_ATUAL' in _mig,
       'a versão do esquema continua com nome próprio, sem se confundir')

print('\n5. A licença acompanha o código')
lic = os.path.join(BASE, 'LICENSE')
ok(os.path.exists(lic), 'o arquivo LICENSE existe')
if os.path.exists(lic):
    with open(lic, encoding='utf-8', errors='replace') as f:
        texto = f.read()
    ok(len(texto) > 10000, 'e traz o texto da licença, não um resumo',
       f'{len(texto)} caracteres')
    ok('GNU AFFERO GENERAL PUBLIC LICENSE' in texto.upper(),
       'é a AGPL, como o projeto declara')

print()
if falhas:
    print(f'{len(falhas)} FALHA(S):')
    for f in falhas:
        print('  -', f)
    raise SystemExit(1)
print('Todos os testes passaram.')
