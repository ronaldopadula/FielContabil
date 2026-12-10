#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Monta um escritório de demonstração: três empresas, cinco usuários.

    python3 exemplo_escritorio.py            # cria ./demonstracao-escritorio
    python3 exemplo_escritorio.py ../pasta   # noutro lugar
    python3 app.py demonstracao-escritorio   # abre

Por que existe, separado do exemplo.py: o modo escritório é a parte do
sistema mais difícil de explicar por escrito e a mais fácil de mostrar. Um
escritório atende empresas diferentes, cada uma num arquivo próprio, e cada
usuário alcança só aquelas a que foi vinculado. Ler isso convence pouco;
entrar como dois usuários distintos e ver listas distintas convence na hora.

AS TRÊS EMPRESAS ESTÃO EM ESTADOS DIFERENTES DE PROPÓSITO:

    Marcenaria Aurora     2025 encerrado, 2026 aberto -- a empresa madura,
                          com demonstrações fechadas e ECD pronta para gerar
    Trigo de Ouro         2026 em andamento, seis meses escriturados e nada
                          encerrado -- o estado em que vive a maior parte
                          das empresas de um escritório
    Oficina Céu Azul      recém-cadastrada, sem um lançamento -- mostra o
                          que o sistema cobra de quem está começando

Quem olha só uma empresa escriturada não vê o sistema pedindo cadastro,
plano de contas e signatário; quem olha só a vazia não vê demonstração
nenhuma. As três juntas mostram o caminho inteiro.

É DETERMINÍSTICO: rodar duas vezes dá exatamente as mesmas bases. As senhas
são iguais para todos e estão impressas ao final -- é uma demonstração, não
uma instalação.

Todas as empresas, pessoas, CNPJs e números são inventados. Os CNPJs têm
dígitos verificadores válidos porque o sistema recusaria inválidos.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import acesso as AC                                                # noqa: E402
import empresa as EMP                                              # noqa: E402
import escritorio as ESC                                           # noqa: E402
import escrituracao as E                                           # noqa: E402
import exemplo                                                     # noqa: E402
import nova_empresa                                                # noqa: E402
import usuarios as U                                               # noqa: E402

PASTA_PADRAO = os.path.join(BASE, 'demonstracao-escritorio')
SENHA = 'horizonte-demo-2026'

ESCRITORIO = {
    'nome': 'HORIZONTE CONTABILIDADE LTDA',
    'cnpj': '45987321000160',
    'crc': 'SP-2-004321/O',
    'email': 'contato@horizontecontabilidade.exemplo',
}

# Cada um existe para mostrar um alcance diferente. Entrar como Bruno e como
# Ana no mesmo sistema devolve listas de empresas que não se tocam -- é o
# isolamento, visto de dentro.
USUARIOS = [
    ('helena.chefe',   'Helena Marques Teixeira', 'administrador',
     'a sócia do escritório: alcança todas as empresas porque é quem as cadastra'),
    ('ana.contadora',  'Ana Lúcia Ferreira',      'contador',
     'escritura a Aurora e a Trigo de Ouro'),
    ('bruno.contador', 'Bruno Siqueira Alves',    'contador',
     'cuida só da Céu Azul — as outras duas não aparecem para ele'),
    ('clara.auxiliar', 'Clara Benites Pimentel',  'auxiliar',
     'digita lançamentos da Trigo de Ouro e os deixa em rascunho'),
    ('davi.consulta',  'Davi Rocha Monteiro',     'consulta',
     'conselho fiscal da Aurora: lê tudo dela, não altera nada'),
]

# login -> [(apelido da empresa, papel naquela empresa)]
VINCULOS = {
    'ana.contadora':  [('Aurora', 'contador'), ('Trigo de Ouro', 'contador')],
    'bruno.contador': [('Céu Azul', 'contador')],
    'clara.auxiliar': [('Trigo de Ouro', 'auxiliar')],
    'davi.consulta':  [('Aurora', 'consulta')],
}

EMPRESAS = [
    {'apelido': 'Aurora', 'arquivo': 'aurora.db',
     'nome': 'MARCENARIA AURORA LTDA.', 'cnpj': '11222333000181'},
    {'apelido': 'Trigo de Ouro', 'arquivo': 'trigo-de-ouro.db',
     'nome': 'TRIGO DE OURO COMERCIO DE ALIMENTOS LTDA',
     'cnpj': '29845176000126'},
    {'apelido': 'Céu Azul', 'arquivo': 'ceu-azul.db',
     'nome': 'OFICINA CEU AZUL LTDA', 'cnpj': '38521904000135'},
]


# =========================================================== Trigo de Ouro
# Um comércio, para a demonstração não ter duas empresas iguais: a Aurora
# fabrica e esta revende. Muda o que importa -- a receita é de revenda, o
# custo é CMV, o estoque é de mercadorias -- e os códigos referenciais
# acompanham, porque o referencial da Receita separa as duas coisas.
CADASTRO_TRIGO = {
    'nome': 'TRIGO DE OURO COMERCIO DE ALIMENTOS LTDA',
    'nome_fantasia': 'Padaria Trigo de Ouro',
    'cnpj': '29845176000126',
    'natureza_juridica': '2062',          # sociedade empresária limitada
    'cnae_fiscal': '4721102',             # padaria e confeitaria com revenda
    'inscricao_estadual': '110558720339',
    'logradouro': 'Avenida das Acácias',
    'numero': '1270',
    'bairro': 'Centro',
    'municipio': 'Campinas',
    'cep': '13015100',
    'email': 'contato@trigodeouro.exemplo',
    'uf': 'SP',
    'cod_municipio': '3509502',           # Campinas, código do IBGE
    'nire': '35200000001',
    'ind_nire': '0',
    'ind_grande_porte': '0',
    'tip_ecd': '0',
    'cod_plan_ref': '1',                  # lucro real, plano geral
}

# (código, descrição, tipo, referencial). Os referenciais foram conferidos
# na tabela da Receita que o próprio sistema carrega -- revenda e produção
# não compartilham conta de receita nem de custo.
PLANO_TRIGO = [
    ('1', 'ATIVO', 'S', ''),
    ('1.01', 'ATIVO CIRCULANTE', 'S', ''),
    ('1.01.01', 'Disponibilidades', 'S', ''),
    ('1.01.01.01', 'Caixa Geral', 'A', '1.01.01.01.01'),
    ('1.01.01.02', 'Banco Conta Movimento', 'A', '1.01.01.02.01'),
    ('1.01.02', 'Créditos a Receber', 'S', ''),
    ('1.01.02.01', 'Clientes Nacionais', 'A', '1.01.02.02.01'),
    ('1.01.03', 'Estoques', 'S', ''),
    ('1.01.03.01', 'Mercadorias para Revenda', 'A', '1.01.03.01.01'),
    ('1.01.04', 'Tributos a Recuperar', 'S', ''),
    ('1.01.04.01', 'ICMS a Recuperar', 'A', '1.01.02.03.02'),
    ('1.02', 'ATIVO NÃO CIRCULANTE', 'S', ''),
    ('1.02.03', 'Imobilizado', 'S', ''),
    ('1.02.03.01', 'Máquinas e Equipamentos', 'A', '1.02.03.01.06'),

    ('2', 'PASSIVO', 'S', ''),
    ('2.01', 'PASSIVO CIRCULANTE', 'S', ''),
    ('2.01.01', 'Fornecedores', 'S', ''),
    ('2.01.01.01', 'Fornecedores Nacionais', 'A', '2.01.01.03.01'),
    ('2.01.02', 'Obrigações Trabalhistas', 'S', ''),
    ('2.01.02.01', 'Salários a Pagar', 'A', '2.01.01.01.01'),
    ('2.01.03', 'Obrigações Tributárias', 'S', ''),
    ('2.01.03.01', 'ICMS a Recolher', 'A', '2.01.01.09.03'),
    ('2.03', 'PATRIMÔNIO LÍQUIDO', 'S', ''),
    ('2.03.01', 'Capital Social', 'S', ''),
    ('2.03.01.01', 'Capital Subscrito e Integralizado', 'A', '2.03.01.01.01'),
    ('2.03.04', 'Lucros ou Prejuízos Acumulados', 'S', ''),
    ('2.03.04.01', 'Lucros Acumulados', 'A', '2.03.04.01.01'),

    ('3', 'RESULTADO', 'S', ''),
    ('3.01', 'RECEITA OPERACIONAL BRUTA', 'S', ''),
    ('3.01.01', 'Receita de Revenda de Mercadorias', 'A', '3.01.01.01.01.05'),
    ('3.02', 'DEDUÇÕES DA RECEITA BRUTA', 'S', ''),
    ('3.02.01', 'ICMS sobre Vendas', 'A', '3.01.01.01.02.03'),
    ('3.03', 'CUSTO DAS MERCADORIAS VENDIDAS', 'S', ''),
    ('3.03.01', 'Custo das Mercadorias Revendidas', 'A', '3.01.01.03.01.02'),
    ('3.04', 'DESPESAS OPERACIONAIS', 'S', ''),
    ('3.04.01', 'Despesas com Pessoal', 'S', ''),
    ('3.04.01.01', 'Salários e Ordenados', 'A', '3.01.01.07.01.02'),
    ('3.04.02', 'Despesas Administrativas', 'S', ''),
    ('3.04.02.01', 'Aluguéis', 'A', '3.01.01.07.01.18'),
    ('3.04.02.02', 'Energia Elétrica e Água', 'A', '3.01.01.07.01.36'),

    ('4', 'APURAÇÃO DO RESULTADO', 'S', ''),
    ('4.01', 'Apuração do Resultado do Exercício', 'A', ''),
]

# Seis meses, porque o exercício está em andamento. Uma padaria vende mais
# no inverno; os números são inventados, mas o desenho não é aleatório.
VENDAS_TRIGO = [62000, 58000, 64000, 69000, 74000, 78000]
# Alíquota reduzida: a maior parte do que uma padaria vende é alimento, e
# alimento não paga a alíquota cheia. Com 18% sobre tudo a empresa daria
# prejuízo, e uma demonstração que mostra prejuízo por erro de premissa
# ensina a coisa errada a quem está aprendendo o sistema.
ALIQ_ICMS = 0.12
MARGEM_CMV = 0.52       # revenda tem custo maior que fabricação
COMPRA = 0.62
SALARIOS_TRIGO = 11400.00
ALUGUEL_TRIGO = 3800.00
ENERGIA_TRIGO = 1450.00
CAPITAL_TRIGO = 150000.00


def _escritura_trigo(cx):
    """Seis meses de 2026, sem encerrar: é um exercício em andamento."""
    d, c, lanca = exemplo.d, exemplo.c, exemplo.lanca
    n = 0

    lanca(cx, '2026-01-02', 'DIVER', 'Capital social integralizado',
          [d('1.01.01.02', CAPITAL_TRIGO, 'Depósito dos sócios'),
           c('2.03.01.01', CAPITAL_TRIGO, 'Capital integralizado')])
    n += 1
    lanca(cx, '2026-01-05', 'DIVER', 'Aquisição de forno e balcão refrigerado',
          [d('1.02.03.01', 46000.00, 'Equipamentos da loja'),
           c('1.01.01.02', 46000.00, 'Pagamento à vista')])
    n += 1

    for mes, venda in enumerate(VENDAS_TRIGO, start=1):
        fim = [31, 28, 31, 30, 31, 30][mes - 1]
        dia = f'2026-{mes:02d}'
        icms_venda = round(venda * ALIQ_ICMS, 2)
        cmv = round(venda * MARGEM_CMV, 2)
        compra = round(venda * COMPRA, 2)
        icms_compra = round(compra * ALIQ_ICMS, 2)

        lanca(cx, f'{dia}-08', 'COMPRAS', f'Compra de mercadorias — {mes:02d}/2026',
              [d('1.01.03.01', compra - icms_compra, 'Mercadorias'),
               d('1.01.04.01', icms_compra, 'ICMS a recuperar'),
               c('2.01.01.01', compra, 'A pagar ao fornecedor')])
        n += 1
        lanca(cx, f'{dia}-{fim}', 'VENDAS', f'Vendas do mês — {mes:02d}/2026',
              [d('1.01.02.01', venda, 'Clientes e cartões'),
               c('3.01.01', venda, 'Receita de revenda')])
        n += 1
        lanca(cx, f'{dia}-{fim}', 'VENDAS', f'ICMS sobre vendas — {mes:02d}/2026',
              [d('3.02.01', icms_venda, 'ICMS sobre vendas'),
               c('2.01.03.01', icms_venda, 'ICMS a recolher')])
        n += 1
        lanca(cx, f'{dia}-{fim}', 'COMPRAS', f'Baixa de estoque — {mes:02d}/2026',
              [d('3.03.01', cmv, 'Custo das mercadorias revendidas'),
               c('1.01.03.01', cmv, 'Baixa do estoque')])
        n += 1
        # Apuração do ICMS: o crédito das compras abate o débito das vendas,
        # e o que sobra é o imposto do mês. Sem este lançamento o balanço
        # mostraria crédito e débito inflados lado a lado, o que nenhum
        # contador deixaria passar.
        lanca(cx, f'{dia}-{fim}', 'DIVER', f'Apuração do ICMS — {mes:02d}/2026',
              [d('2.01.03.01', icms_compra, 'Crédito das compras'),
               c('1.01.04.01', icms_compra, 'Baixa do ICMS a recuperar')])
        n += 1
        lanca(cx, f'{dia}-{fim}', 'FOLHA', f'Folha de pagamento — {mes:02d}/2026',
              [d('3.04.01.01', SALARIOS_TRIGO, 'Salários do mês'),
               c('2.01.02.01', SALARIOS_TRIGO, 'Salários a pagar')])
        n += 1
        lanca(cx, f'{dia}-{fim}', 'CAIXA', f'Aluguel e energia — {mes:02d}/2026',
              [d('3.04.02.01', ALUGUEL_TRIGO, 'Aluguel da loja'),
               d('3.04.02.02', ENERGIA_TRIGO, 'Energia elétrica'),
               c('1.01.01.02', ALUGUEL_TRIGO + ENERGIA_TRIGO, 'Pagamento')])
        n += 1
        # recebimento e pagamentos do mês anterior, para o banco se mexer
        if mes > 1:
            ant = VENDAS_TRIGO[mes - 2]
            lanca(cx, f'{dia}-10', 'CAIXA', f'Recebimento de clientes — {mes:02d}/2026',
                  [d('1.01.01.02', ant, 'Crédito em conta'),
                   c('1.01.02.01', ant, 'Baixa de clientes')])
            n += 1
            lanca(cx, f'{dia}-15', 'CAIXA', f'Pagamento a fornecedores — {mes:02d}/2026',
                  [d('2.01.01.01', round(ant * COMPRA, 2), 'Baixa de fornecedores'),
                   c('1.01.01.02', round(ant * COMPRA, 2), 'Débito em conta')])
            n += 1
            lanca(cx, f'{dia}-05', 'CAIXA', f'Pagamento de salários — {mes:02d}/2026',
                  [d('2.01.02.01', SALARIOS_TRIGO, 'Salários pagos'),
                   c('1.01.01.02', SALARIOS_TRIGO, 'Débito em conta')])
            n += 1
            devido = round(ant * ALIQ_ICMS - ant * COMPRA * ALIQ_ICMS, 2)
            lanca(cx, f'{dia}-20', 'CAIXA', f'Recolhimento do ICMS — {mes-1:02d}/2026',
                  [d('2.01.03.01', devido, 'ICMS do mês anterior'),
                   c('1.01.01.02', devido, 'Guia recolhida')])
            n += 1
    return n


def cria_trigo(caminho, forcar=False):
    import signatarios as SG
    import sqlite3
    nova_empresa.cria(caminho, 2026, forcar)
    cx = sqlite3.connect(caminho, factory=E.Conexao, timeout=30)
    cx.row_factory = sqlite3.Row
    try:
        with cx:
            cx.execute("UPDATE config SET valor = ? WHERE chave = ?",
                       ('4.01', 'conta_apuracao'))
            cx.execute("UPDATE config SET valor = ? WHERE chave = ?",
                       ('2.03.04.01', 'conta_resultado_acumulado'))
            SG.grava(cx, {'nome': 'ANA LUCIA FERREIRA', 'cod_assin': '900',
                          'qualificacao': 'Contabilista',
                          'documento': '111.444.777-35', 'crc': '123456',
                          'crc_uf': 'SP', 'crc_seq': 'O-1',
                          'crc_data': '2016-04-12'})
            SG.grava(cx, {'nome': CADASTRO_TRIGO['nome'], 'cod_assin': '001',
                          'qualificacao': 'Pessoa Jurídica (e-CNPJ ou e-PJ)',
                          'documento': CADASTRO_TRIGO['cnpj'],
                          'resp_legal': True})
            cx.executemany(
                'INSERT INTO diario (codigo, nome, tipo, conta_padrao, '
                ' ativo, ordem) VALUES (?,?,?,?,1,?)',
                [('VENDAS', 'Vendas', 'geral', '', 30),
                 ('COMPRAS', 'Compras e Estoques', 'geral', '', 40),
                 ('FOLHA', 'Pessoal e Encargos', 'geral', '', 50)])
            EMP.grava(cx, CADASTRO_TRIGO)
            EMP.grava_exercicio(cx, {'ano': 2026})
            for cod, desc, tipo, ref in PLANO_TRIGO:
                E.grava_conta(cx, {'codigo': cod, 'descricao': desc,
                                   'tipo': tipo, 'referencial': ref})
            n = _escritura_trigo(cx)
        return n
    finally:
        cx.close()


# ================================================================= Céu Azul
CADASTRO_CEU_AZUL = {
    'nome': 'OFICINA CEU AZUL LTDA',
    'nome_fantasia': 'Oficina Céu Azul',
    'cnpj': '38521904000135',
    'natureza_juridica': '2062',
    'cnae_fiscal': '4520001',             # serviços de manutenção de veículos
    'logradouro': 'Rua do Comércio',
    'numero': '88',
    'bairro': 'Jardim Paulista',
    'municipio': 'Sorocaba',
    'cep': '18035200',
    'uf': 'SP',
    'cod_municipio': '3552205',           # Sorocaba, código do IBGE
    'ind_nire': '0',
    'ind_grande_porte': '0',
    'tip_ecd': '0',
    'cod_plan_ref': '1',
}


def cria_ceu_azul(caminho, forcar=False):
    """Cadastro feito, escrituração não começou.

    De propósito sem plano de contas e sem signatário: é o estado em que
    uma empresa nova chega ao escritório, e as telas que avisam o que falta
    só aparecem nele. Uma demonstração em que tudo já está pronto esconde
    metade do sistema.
    """
    import sqlite3
    nova_empresa.cria(caminho, 2026, forcar)
    cx = sqlite3.connect(caminho, factory=E.Conexao, timeout=30)
    cx.row_factory = sqlite3.Row
    try:
        with cx:
            EMP.grava(cx, CADASTRO_CEU_AZUL)
            EMP.grava_exercicio(cx, {'ano': 2026})
    finally:
        cx.close()


# ================================================================== montagem
def cria(pasta, forcar=False):
    pasta = os.path.abspath(pasta)
    central = ESC.caminho_central(pasta)
    if os.path.exists(central) and not forcar:
        raise SystemExit(
            f'Já existe um escritório em {pasta}.\n'
            'Escolha outra pasta, ou use --forcar para refazer — refazer '
            'apaga as bases que estiverem lá.')
    if forcar:
        import shutil
        shutil.rmtree(pasta, ignore_errors=True)
    os.makedirs(ESC.pasta_empresas(pasta), exist_ok=True)

    feito = {}
    cx = ESC.abre(pasta, criar=True)
    try:
        with cx:
            ESC.grava_dados(cx, ESCRITORIO)
            for login, nome, papel, _ in USUARIOS:
                U.grava_usuario(cx, {'login': login, 'nome': nome,
                                     'papel': papel, 'senha': SENHA},
                                iteracoes=20000)
            ids = {}
            for e in EMPRESAS:
                ids[e['apelido']] = ESC.grava_empresa(
                    cx, e, usuario='(demonstração)')
            for login, vinculos in VINCULOS.items():
                for apelido, papel in vinculos:
                    ESC.vincula(cx, login, ids[apelido], papel)

        # As bases das empresas, fora da transação da central: cada uma leva
        # segundos para nascer, e segurar a central todo esse tempo travaria
        # qualquer outro acesso.
        caminhos = {a: AC.caminho_da_empresa(cx, i, pasta)
                    for a, i in ids.items()}
    finally:
        cx.close()

    r = exemplo.cria(caminhos['Aurora'], forcar=True, com_usuario=False)
    feito['Aurora'] = f'{r["lancamentos"]} lançamentos, 2025 encerrado e 2026 aberto'
    n = cria_trigo(caminhos['Trigo de Ouro'], forcar=True)
    feito['Trigo de Ouro'] = f'{n} lançamentos, 2026 em andamento'
    cria_ceu_azul(caminhos['Céu Azul'], forcar=True)
    feito['Céu Azul'] = 'cadastrada, sem escrituração'
    return {'pasta': pasta, 'empresas': feito}


def main():
    alvo = next((a for a in sys.argv[1:] if not a.startswith('-')),
                PASTA_PADRAO)
    r = cria(alvo, forcar='--forcar' in sys.argv)
    print(f'\nEscritório de demonstração criado em {r["pasta"]}\n')
    print(f'  {ESCRITORIO["nome"]}\n')
    for apelido, estado in r['empresas'].items():
        print(f'  {apelido:<16} {estado}')
    print('\n  Usuários — a senha é a mesma para todos:\n')
    for login, nome, papel, alcance in USUARIOS:
        print(f'  {login:<16} {nome:<26} {papel}')
        print(f'  {"":<16} {alcance}')
    print(f'\n  senha            {SENHA}')
    print('\nPara abrir:\n')
    print(f'  python3 app.py {os.path.relpath(r["pasta"], os.getcwd())}\n')
    print('Entre como ana.contadora e depois como bruno.contador: a lista de')
    print('empresas muda, e é isso que o isolamento quer dizer.\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
