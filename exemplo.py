#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Monta a base de demonstração: uma empresa inventada, escriturada de verdade.

    python3 exemplo.py                      # cria exemplo.db
    python3 exemplo.py ../demonstracao.db   # noutro lugar
    python3 app.py exemplo.db               # abre

Por que existe: quem chega ao repositório precisa ver o sistema funcionando
antes de decidir se vale a pena. Uma base vazia não mostra nada -- não há
razão, não há balancete, não há demonstração, não sai ECD. E a base de uma
empresa de verdade não pode ir para um repositório público.

Então aqui está uma empresa que não existe, com escrituração que fecha:
MARCENARIA AURORA LTDA., 2025 encerrado e 2026 aberto. Os números são
inventados, mas a escrituração é a mesma que o sistema exige de qualquer
outra -- partidas dobradas, encerramento pelas rotinas do próprio sistema,
amarração ao plano referencial da Receita.

É DETERMINÍSTICO de propósito: rodar duas vezes dá exatamente a mesma base.
Base de demonstração que muda a cada execução não serve para testar nem para
documentar.

O CNPJ 11.222.333/0001-81 tem dígitos verificadores válidos -- o sistema
recusaria um inválido -- e é a sequência que o Brasil inteiro usa como
exemplo. Não pertence a ninguém.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import empresa as EMP                                              # noqa: E402
import escrituracao as E                                           # noqa: E402
import nova_empresa                                                # noqa: E402
import rotinas as R                                                # noqa: E402
import usuarios as U                                               # noqa: E402

CADASTRO = {
    'nome': 'MARCENARIA AURORA LTDA.',
    'nome_fantasia': 'Marcenaria Aurora',
    'cnpj': '11222333000181',
    'natureza_juridica': '2062',          # sociedade empresária limitada
    'cnae_fiscal': '3101200',             # fabricação de móveis de madeira
    'inscricao_estadual': '110042490114',
    'logradouro': 'Rua das Oficinas',
    'numero': '450',
    'bairro': 'Vila Industrial',
    'municipio': 'São Paulo',
    'cep': '03120000',
    'email': 'contato@marcenariaaurora.exemplo',
    'uf': 'SP',
    'cod_municipio': '3550308',           # São Paulo, código do IBGE
    'nire': '35200000000',
    'ind_nire': '0',
    'ind_grande_porte': '0',              # não é sociedade de grande porte
    'tip_ecd': '0',
    'cod_plan_ref': '1',                  # lucro real, plano geral
}

# ------------------------------------------------------------- plano de contas
# Compacto de propósito: 58 contas é o bastante para produzir balanço, DRE,
# mutações e a ECD, e pouco o bastante para alguém ler inteiro numa tela.
# (código, descrição, tipo, referencial)
PLANO = [
    ('1', 'ATIVO', 'S', ''),
    ('1.01', 'ATIVO CIRCULANTE', 'S', ''),
    ('1.01.01', 'Disponibilidades', 'S', ''),
    ('1.01.01.01', 'Caixa Geral', 'A', '1.01.01.01.01'),
    ('1.01.01.02', 'Banco Conta Movimento', 'A', '1.01.01.02.01'),
    ('1.01.02', 'Créditos a Receber', 'S', ''),
    ('1.01.02.01', 'Clientes Nacionais', 'A', '1.01.02.02.01'),
    ('1.01.03', 'Estoques', 'S', ''),
    ('1.01.03.01', 'Matéria-Prima', 'A', '1.01.03.03.01'),
    ('1.01.04', 'Tributos a Recuperar', 'S', ''),
    ('1.01.04.01', 'ICMS a Recuperar', 'A', '1.01.02.03.02'),
    ('1.02', 'ATIVO NÃO CIRCULANTE', 'S', ''),
    ('1.02.03', 'Imobilizado', 'S', ''),
    ('1.02.03.01', 'Máquinas e Equipamentos', 'A', '1.02.03.01.06'),
    ('1.02.03.02', 'Móveis e Utensílios', 'A', '1.02.03.01.07'),
    ('1.02.03.09', '(-) Depreciação Acumulada', 'A', '1.02.03.01.30'),

    ('2', 'PASSIVO', 'S', ''),
    ('2.01', 'PASSIVO CIRCULANTE', 'S', ''),
    ('2.01.01', 'Fornecedores', 'S', ''),
    ('2.01.01.01', 'Fornecedores Nacionais', 'A', '2.01.01.03.01'),
    ('2.01.02', 'Obrigações Trabalhistas', 'S', ''),
    ('2.01.02.01', 'Salários a Pagar', 'A', '2.01.01.01.01'),
    ('2.01.02.02', 'INSS a Recolher', 'A', '2.01.01.09.11'),
    ('2.01.02.03', 'FGTS a Recolher', 'A', '2.01.01.01.04'),
    ('2.01.03', 'Obrigações Tributárias', 'S', ''),
    ('2.01.03.01', 'ICMS a Recolher', 'A', '2.01.01.09.03'),
    ('2.01.03.02', 'IRPJ a Recolher', 'A', '2.01.01.15.01'),
    ('2.01.03.03', 'CSLL a Recolher', 'A', '2.01.01.15.02'),
    ('2.03', 'PATRIMÔNIO LÍQUIDO', 'S', ''),
    ('2.03.01', 'Capital Social', 'S', ''),
    ('2.03.01.01', 'Capital Subscrito e Integralizado', 'A', '2.03.01.01.01'),
    ('2.03.04', 'Lucros ou Prejuízos Acumulados', 'S', ''),
    ('2.03.04.01', 'Lucros Acumulados', 'A', '2.03.04.01.01'),

    ('3', 'RESULTADO', 'S', ''),
    ('3.01', 'RECEITA OPERACIONAL BRUTA', 'S', ''),
    ('3.01.01', 'Receita de Vendas', 'A', '3.01.01.01.01.04'),
    ('3.02', 'DEDUÇÕES DA RECEITA BRUTA', 'S', ''),
    ('3.02.01', 'ICMS sobre Vendas', 'A', '3.01.01.01.02.03'),
    ('3.03', 'CUSTO DAS MERCADORIAS VENDIDAS', 'S', ''),
    ('3.03.01', 'Custo dos Produtos Vendidos', 'A', '3.01.01.03.01.01'),
    ('3.04', 'DESPESAS OPERACIONAIS', 'S', ''),
    ('3.04.01', 'Despesas com Pessoal', 'S', ''),
    ('3.04.01.01', 'Salários e Ordenados', 'A', '3.01.01.07.01.02'),
    ('3.04.01.02', 'Encargos Sociais', 'A', '3.01.01.07.01.05'),
    ('3.04.02', 'Despesas Administrativas', 'S', ''),
    ('3.04.02.01', 'Aluguéis', 'A', '3.01.01.07.01.18'),
    ('3.04.02.02', 'Energia Elétrica e Água', 'A', '3.01.01.07.01.36'),
    ('3.04.02.03', 'Depreciação', 'A', '3.01.01.07.01.23'),
    ('3.05', 'TRIBUTOS SOBRE O LUCRO', 'S', ''),
    ('3.05.01', 'Provisão para IRPJ', 'A', '3.02.01.01.01.02'),
    ('3.05.02', 'Provisão para CSLL', 'A', '3.02.01.01.01.01'),

    ('4', 'APURAÇÃO DO RESULTADO', 'S', ''),
    ('4.01', 'Apuração do Resultado do Exercício', 'A', ''),
]

CONTA_APURACAO = '4.01'
CONTA_ACUMULADO = '2.03.04.01'

# ------------------------------------------------------------------- números
# Uma tabela, não um gerador aleatório: a base tem de sair igual toda vez.
# Vendas de cada mês, em reais. Dezembro puxa, janeiro e fevereiro caem --
# é uma marcenaria.
VENDAS_2025 = [98000, 94000, 112000, 118000, 121000, 115000,
               109000, 124000, 131000, 136000, 142000, 168000]
VENDAS_2026 = [103000, 99000, 119000]

ALIQ_ICMS = 0.18
MARGEM_CPV = 0.42          # o custo da madeira e dos ferragens
# A compra tem de cobrir o CPV DEPOIS de separado o crédito de ICMS: o que
# entra no estoque é a compra líquida do imposto. Com ICMS de 18%, comprar
# 46% da venda põe só 37,7% no estoque e baixa 42% pelo CPV -- e o estoque
# termina o ano com saldo credor, que é erro contábil, não detalhe.
COMPRA_MP = 0.55
SALARIOS = 21500.00
ENCARGOS = 0.28            # INSS 20% + FGTS 8%
ALUGUEL = 5200.00
ENERGIA = [2850, 2740, 2610, 2480, 2390, 2310,
           2280, 2350, 2520, 2690, 2830, 3050]

DEPRECIACAO_ANUAL = 13800.00
ALIQ_IRPJ = 0.15
ALIQ_CSLL = 0.09

MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho',
       'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
ULT_DIA = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def lanca(cx, data, diario, historico, partidas, referencia=''):
    """Grava e escritura um lançamento já conferido."""
    total_d = sum(p['valor'] for p in partidas if p['dc'] == 'D')
    total_c = sum(p['valor'] for p in partidas if p['dc'] == 'C')
    if abs(total_d - total_c) > 0.004:
        raise SystemExit(f'exemplo: lançamento de {data} não fecha: '
                         f'{total_d:.2f} em débitos e {total_c:.2f} em '
                         f'créditos. Corrija a tabela, não o conferidor.')
    lid, num = E.grava_lancamento(cx, {
        'data': data, 'diario': diario, 'historico': historico,
        'referencia': referencia,
        'partidas': [dict(p, valor=round(p['valor'], 2)) for p in partidas]})
    E.escritura(cx, lid)
    return num


def d(conta, valor, texto=''):
    return {'conta': conta, 'dc': 'D', 'valor': valor, 'texto': texto}


def c(conta, valor, texto=''):
    return {'conta': conta, 'dc': 'C', 'valor': valor, 'texto': texto}


def mes_a_mes(cx, ano, vendas, ate_mes=None):
    """O ciclo de um mês, repetido. Devolve o total de lançamentos."""
    n = 0
    receber, pagar = 0.0, 0.0          # o que ficou a receber e a pagar
    icms_ant = None                    # o ICMS que o mes anterior deixou
    for i, venda in enumerate(vendas[:ate_mes] if ate_mes else vendas):
        m = i + 1
        fim = f'{ano}-{m:02d}-{ULT_DIA[i]:02d}'
        dia10 = f'{ano}-{m:02d}-10'
        dia20 = f'{ano}-{m:02d}-20'
        venda = float(venda)
        icms_venda = round(venda * ALIQ_ICMS, 2)
        cpv = round(venda * MARGEM_CPV, 2)
        compra = round(venda * COMPRA_MP, 2)
        icms_compra = round(compra * ALIQ_ICMS, 2)
        encargos = round(SALARIOS * ENCARGOS, 2)
        inss = round(SALARIOS * 0.20, 2)
        fgts = round(encargos - inss, 2)
        energia = float(ENERGIA[i])

        n += lanca(cx, fim, 'VENDAS',
                   f'Vendas de móveis sob encomenda em {MES[i]} de {ano}, '
                   f'conforme notas fiscais do período.',
                   [d('1.01.02.01', venda, 'Duplicatas a receber'),
                    c('3.01.01', venda, 'Receita bruta do mês')]) and 1
        n += lanca(cx, fim, 'VENDAS',
                   f'ICMS incidente sobre as vendas de {MES[i]} de {ano}, '
                   f'à alíquota de 18%.',
                   [d('3.02.01', icms_venda, 'ICMS sobre vendas'),
                    c('2.01.03.01', icms_venda, 'ICMS a recolher')]) and 1
        n += lanca(cx, dia10, 'COMPRAS',
                   f'Compra de matéria-prima em {MES[i]} de {ano}, '
                   f'com crédito de ICMS destacado.',
                   [d('1.01.03.01', compra - icms_compra, 'Matéria-prima'),
                    d('1.01.04.01', icms_compra, 'Crédito de ICMS'),
                    c('2.01.01.01', compra, 'Fornecedores')]) and 1
        n += lanca(cx, fim, 'DIVER',
                   f'Baixa de estoque pelo custo dos produtos vendidos '
                   f'em {MES[i]} de {ano}.',
                   [d('3.03.01', cpv, 'CPV do mês'),
                    c('1.01.03.01', cpv, 'Baixa de matéria-prima')]) and 1
        n += lanca(cx, fim, 'FOLHA',
                   f'Folha de pagamento de {MES[i]} de {ano}, com INSS '
                   f'patronal de 20% e FGTS de 8%.',
                   [d('3.04.01.01', SALARIOS, 'Salários do mês'),
                    d('3.04.01.02', encargos, 'Encargos sobre a folha'),
                    c('2.01.02.01', SALARIOS, 'Salários a pagar'),
                    c('2.01.02.02', inss, 'INSS a recolher'),
                    c('2.01.02.03', fgts, 'FGTS a recolher')]) and 1
        n += lanca(cx, dia10, 'CAIXA',
                   f'Aluguel do galpão e contas de consumo de {MES[i]} '
                   f'de {ano}.',
                   [d('3.04.02.01', ALUGUEL, 'Aluguel do galpão'),
                    d('3.04.02.02', energia, 'Energia elétrica e água'),
                    c('1.01.01.02', ALUGUEL + energia, 'Pagamento')]) and 1

        # recebimentos e pagamentos: o mês seguinte paga o que o anterior
        # deixou, que é como uma marcenaria pequena de fato funciona
        if receber:
            n += lanca(cx, dia20, 'CAIXA',
                       f'Recebimento de duplicatas de clientes referentes '
                       f'ao mês anterior.',
                       [d('1.01.01.02', receber, 'Crédito em conta'),
                        c('1.01.02.01', receber, 'Baixa de duplicatas')]) and 1
        if pagar:
            n += lanca(cx, dia20, 'CAIXA',
                       f'Pagamento de fornecedores referente ao mês anterior.',
                       [d('2.01.01.01', pagar, 'Baixa de fornecedores'),
                        c('1.01.01.02', pagar, 'Débito em conta')]) and 1
        n += lanca(cx, f'{ano}-{m:02d}-05', 'CAIXA',
                   f'Pagamento da folha e recolhimento dos encargos de '
                   f'{MES[i]} de {ano}.',
                   [d('2.01.02.01', SALARIOS, 'Salários pagos'),
                    d('2.01.02.02', inss, 'INSS recolhido'),
                    d('2.01.02.03', fgts, 'FGTS recolhido'),
                    c('1.01.01.02', SALARIOS + encargos, 'Débito em conta')]) \
            and 1
        # O ICMS do mes e recolhido no mes SEGUINTE, que e como a apuracao
        # funciona -- e e por isso que a conta a recolher fecha o ano com o
        # saldo de dezembro, nao zerada.
        if icms_ant:
            saida, credito = icms_ant
            n += lanca(cx, f'{ano}-{m:02d}-15', 'CAIXA',
                       f'Recolhimento do ICMS apurado no mês anterior, '
                       f'deduzidos os créditos das entradas.',
                       [d('2.01.03.01', saida, 'ICMS sobre as saídas'),
                        c('1.01.04.01', credito, 'Crédito das entradas'),
                        c('1.01.01.02', round(saida - credito, 2),
                          'Guia recolhida')]) and 1
        icms_ant = (icms_venda, icms_compra)
        receber, pagar = venda, compra
    return n


def cria(caminho, forcar=False, com_usuario=True):
    """Monta a base. com_usuario=False deixa o cadastro de usuarios vazio.

    No modo escritorio quem entra e conferido contra a base central, e um
    usuario gravado aqui nunca conseguiria entrar -- ficaria no cadastro
    sem servir para nada e confundindo quem o visse. O escritorio de
    demonstracao chama com False por isso.
    """
    r = nova_empresa.cria(caminho, 2025, forcar)
    cx = E.conecta(caminho) if hasattr(E, 'conecta') else None
    if cx is None:
        import sqlite3
        cx = sqlite3.connect(caminho, factory=E.Conexao, timeout=30)
        cx.row_factory = sqlite3.Row
    try:
        with cx:
            cx.execute("UPDATE config SET valor = ? WHERE chave = ?",
                       (CONTA_APURACAO, 'conta_apuracao'))
            cx.execute("UPDATE config SET valor = ? WHERE chave = ?",
                       (CONTA_ACUMULADO, 'conta_resultado_acumulado'))
            cx.execute("UPDATE config SET valor = ? WHERE chave = ?",
                       ('ana.contadora', 'usuario'))

            if com_usuario:
                U.grava_usuario(cx, {
                    'login': 'ana.contadora', 'nome': 'Ana Lúcia Ferreira',
                    'papel': 'administrador', 'crc': 'SP-123456/O-1',
                    'senha': 'marcenaria-aurora-2026'}, iteracoes=20000)

            # Quem assina o livro -- o J930 exige os dois, e sem eles a ECD
            # nao sai. Pessoas ficticias, como a empresa inteira.
            import signatarios as SG
            SG.grava(cx, {'nome': 'ANA LUCIA FERREIRA', 'cod_assin': '900',
                          'qualificacao': 'Contabilista',
                          'documento': '111.444.777-35', 'crc': '123456',
                          'crc_uf': 'SP', 'crc_seq': 'O-1',
                          'crc_data': '2016-04-12'})
            SG.grava(cx, {'nome': CADASTRO['nome'], 'cod_assin': '001',
                          'qualificacao': 'Pessoa Jurídica (e-CNPJ ou e-PJ)',
                          'documento': CADASTRO['cnpj'], 'resp_legal': True})

            # diários próprios da marcenaria, além dos três que toda base
            # nova já traz (DIVER, CAIXA e DRE)
            cx.executemany(
                'INSERT INTO diario (codigo, nome, tipo, conta_padrao, '
                ' ativo, ordem) VALUES (?,?,?,?,1,?)',
                [('VENDAS', 'Vendas', 'geral', '', 30),
                 ('COMPRAS', 'Compras e Estoques', 'geral', '', 40),
                 ('FOLHA', 'Pessoal e Encargos', 'geral', '', 50)])

            EMP.grava(cx, CADASTRO)
            for ano in (2025, 2026):
                EMP.grava_exercicio(cx, {'ano': ano})

            for cod, desc, tipo, ref in PLANO:
                E.grava_conta(cx, {'codigo': cod, 'descricao': desc,
                                   'tipo': tipo, 'referencial': ref})

            # a constituição
            lanca(cx, '2025-01-02', 'DIVER',
                  'Integralização do capital social subscrito pelos sócios, '
                  'em dinheiro e em bens, conforme contrato social.',
                  [d('1.01.01.02', 180000.00, 'Depósito em conta'),
                   d('1.02.03.01', 90000.00, 'Serra, plaina e coladeira'),
                   d('1.02.03.02', 30000.00, 'Bancadas e armários'),
                   c('2.03.01.01', 300000.00, 'Capital integralizado')],
                  'Contrato social')

            mes_a_mes(cx, 2025, VENDAS_2025)

            lanca(cx, '2025-12-31', 'DIVER',
                  'Depreciação do exercício de 2025, calculada pelo método '
                  'linear sobre o custo de aquisição.',
                  [d('3.04.02.03', DEPRECIACAO_ANUAL, 'Depreciação do ano'),
                   c('1.02.03.09', DEPRECIACAO_ANUAL, 'Depreciação acumulada')])

        # os tributos sobre o lucro dependem do resultado, então são
        # calculados depois de tudo o mais estar escriturado
        with cx:
            lucro = _lucro_antes(cx, 2025)
            irpj = round(lucro * ALIQ_IRPJ, 2)
            csll = round(lucro * ALIQ_CSLL, 2)
            lanca(cx, '2025-12-31', 'DIVER',
                  'Provisão para o imposto de renda e a contribuição social '
                  'sobre o lucro do exercício de 2025.',
                  [d('3.05.01', irpj, 'IRPJ a 15%'),
                   d('3.05.02', csll, 'CSLL a 9%'),
                   c('2.01.03.02', irpj, 'IRPJ a recolher'),
                   c('2.01.03.03', csll, 'CSLL a recolher')])

        with cx:
            R.encerra_exercicio(cx, 2025)
            cx.execute("UPDATE config SET valor = '2026' "
                       " WHERE chave = 'exercicio_aberto'")

        with cx:
            mes_a_mes(cx, 2026, VENDAS_2026)

        confere_naturezas(cx)

        n = cx.execute('SELECT COUNT(*) FROM lancamento').fetchone()[0]
        p = cx.execute('SELECT COUNT(*) FROM partida').fetchone()[0]
        return dict(r, lancamentos=n, partidas=p, lucro=lucro,
                    irpj=irpj, csll=csll)
    finally:
        cx.close()


def confere_naturezas(cx):
    """Nenhuma conta pode terminar com saldo de natureza contrária à sua.

    Ativo com saldo credor e passivo com saldo devedor passam despercebidos
    numa base inventada -- a equação continua fechando, porque os dois lados
    erram juntos -- e aparecem como absurdo na primeira tela que alguém abrir.
    Foi assim que a conta de estoque desta base terminou o primeiro ano com
    saldo credor. Então a conferência é aqui, antes de a base existir.
    """
    # So o balanco patrimonial. No grupo 3 convivem receita (credora) e
    # despesa (devedora) sem que o codigo diga qual e qual, entao uma regra
    # por grupo produziria alarme falso -- e alarme falso que se aprende a
    # ignorar e pior do que conferencia nenhuma.
    ruins = []
    for r in cx.execute(
            "SELECT p.conta, c.descricao, "
            "       ROUND(SUM(p.debito - p.credito), 2) AS saldo "
            "  FROM partida p JOIN conta c ON c.codigo = p.conta "
            " WHERE c.tipo = 'A' AND substr(p.conta, 1, 1) IN ('1', '2') "
            " GROUP BY p.conta"):
        g, saldo = r['conta'][0], r['saldo']
        if abs(saldo) < 0.005:
            continue
        # ativo fecha devedor, passivo credor; retificadora inverte, e se
        # declara com (-) no nome
        retif = r['descricao'].strip().startswith('(-)')
        esperado_devedor = (g == '1') != retif
        if (saldo > 0) != esperado_devedor:
            ruins.append(f'{r["conta"]} {r["descricao"]}: '
                         f'{saldo:,.2f}'.replace(',', '.'))
    if ruins:
        raise SystemExit('exemplo: contas com saldo de natureza contrária:\n  '
                         + '\n  '.join(ruins))


def _lucro_antes(cx, ano):
    """Lucro antes do IRPJ: receitas menos deduções, custos e despesas."""
    soma = cx.execute(
        "SELECT COALESCE(SUM(p.credito - p.debito), 0) FROM partida p "
        "  JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE l.ano = ? AND substr(p.conta, 1, 1) = '3'", (ano,)).fetchone()[0]
    return round(soma, 2)


def main():
    alvo = next((a for a in sys.argv[1:] if not a.startswith('-')),
                os.path.join(BASE, 'exemplo.db'))
    r = cria(alvo, forcar='--forcar' in sys.argv)
    print(f'Base de demonstração criada: {r["arquivo"]}\n')
    print(f'  empresa              {CADASTRO["nome"]}')
    print(f'  contas no plano      {len(PLANO)}')
    print(f'  lançamentos          {r["lancamentos"]:,}'.replace(',', '.'))
    print(f'  partidas             {r["partidas"]:,}'.replace(',', '.'))
    print(f'  exercícios           2025 encerrado, 2026 aberto')
    print(f'  lucro antes do IRPJ  {E.brl(int(round(r["lucro"] * 100)))}')
    print(f'  IRPJ provisionado    {E.brl(int(round(r["irpj"] * 100)))}')
    print(f'  CSLL provisionada    {E.brl(int(round(r["csll"] * 100)))}')
    print('\nPara abrir:\n')
    print(f'  python3 app.py {os.path.basename(alvo)}\n')
    print('  usuário  ana.contadora')
    print('  senha    marcenaria-aurora-2026')
    return 0


if __name__ == '__main__':
    sys.exit(main())
