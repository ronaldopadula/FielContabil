# Manual do usuário

Este manual percorre o sistema tela a tela, na ordem em que elas são usadas:
do plano de contas ao arquivo da ECD, passando pelos lançamentos, pelos
livros e pelas demonstrações.

As telas mostradas são da **Marcenaria Aurora Ltda.**, empresa inventada que
acompanha o sistema. Você pode abri-la no seu computador — veja
*[Só quero ver como funciona](instalacao.md#só-quero-ver-como-funciona)*.

Para instalar, veja o **[manual de instalação](instalacao.md)**.

---

## Índice

1. [Como o sistema se organiza](#1-como-o-sistema-se-organiza)
2. [Painel](#2-painel)
3. [Plano de contas](#3-plano-de-contas)
4. [Escriturar](#4-escriturar)
5. [Modelos de lançamento](#5-modelos-de-lançamento)
6. [Razão](#6-razão)
7. [Balancete](#7-balancete)
8. [Diário](#8-diário)
9. [Demonstrações](#9-demonstrações)
10. [Busca](#10-busca)
11. [Empresa](#11-empresa)
12. [Participantes](#12-participantes)
13. [Acesso e assinatura](#13-acesso-e-assinatura)
14. [Rotinas](#14-rotinas)
    - [Encerramento do exercício](#141-encerramento-do-exercício)
    - [Conciliação bancária](#142-conciliação-bancária)
    - [Plano referencial](#143-plano-referencial)
    - [Arquivo da ECD](#144-arquivo-da-ecd)
    - [Livros para a Junta](#145-livros-para-a-junta)
    - [Demonstrações e relatórios](#146-demonstrações-e-relatórios)
    - [Fluxos de caixa](#147-fluxos-de-caixa)
    - [Notas explicativas](#148-notas-explicativas)
15. [Escritório](#15-escritório)
16. [Perguntas frequentes](#16-perguntas-frequentes)
17. [Responsabilidade](#17-responsabilidade)

---

## 1. Como o sistema se organiza

A tela tem duas partes: o **menu**, à esquerda, e o conteúdo, à direita.

No alto do menu fica a marca; logo abaixo, **de quem é a contabilidade
aberta** e o período de escrituração. Num escritório isso importa: a empresa
troca e o programa não, e saber em qual delas você está é a primeira coisa.

No pé do menu ficam o seu nome, o seu papel e o botão **Sair**.

### A ordem natural de trabalho

```
cadastrar a empresa → montar o plano de contas → escriturar
   → conferir no razão e no balancete → encerrar o exercício
      → gerar a ECD, os livros e as demonstrações
```

### O que cada papel pode

| Papel | Pode |
|---|---|
| **Administrador** | Tudo, inclusive usuários e configuração da empresa. |
| **Contador** | A escrituração inteira: lança, escritura, **autoriza**, retifica, encerra e gera a ECD. Não administra usuários. |
| **Auxiliar** | Digita lançamentos e os deixa em **rascunho**, para o contador conferir e escriturar. Não altera o plano de contas, não autoriza e não retifica. |
| **Consulta** | Somente leitura. Serve para conselho fiscal, auditoria e controle interno. |

Botões de operações que o seu papel não alcança simplesmente não aparecem.

---

## 2. Painel

![Painel](telas/uso-05-painel.png)

A primeira tela depois de entrar. Mostra o tamanho da escrituração e os
exercícios.

| O que aparece | O que quer dizer |
|---|---|
| **Lançamentos / Partidas** | Quantos lançamentos e quantas partidas há na base. |
| **Contas no plano** | Quantas contas foram cadastradas. |
| **Exercícios** | Quantos exercícios sociais existem. |
| **Cada exercício** | Movimento do ano, ativo no fim, passivo exigível e patrimônio líquido. |
| **Lançamentos por diário** | Onde a escrituração se concentra. |

A faixa *"saldo final abre o exercício seguinte"* entre dois exercícios
confirma que **não houve ruptura de saldo** no encerramento. Se ela não
aparecer, alguma coisa aconteceu entre um exercício e outro.

Numa base recém-criada, o painel diz o que falta fazer primeiro, em vez de
mostrar zeros:

![Painel de base nova](telas/uso-02-painel-vazio.png)

---

## 3. Plano de contas

![Plano de contas](telas/uso-06-plano-contas.png)

O plano é a estrutura em que a escrituração é mantida — e, neste sistema, é
também a estrutura das demonstrações.

### Ler a tela

| Coluna | O que é |
|---|---|
| **Conta** | O código. A posição na árvore vem dele: `1.01.03.07.05` fica sob `1.01.03.07`. |
| **Tipo** | **S** sintética (soma as subordinadas, não recebe lançamento) ou **A** analítica (recebe lançamento). |
| **Débitos / Créditos** | O movimento acumulado até a data escolhida. |
| **Saldo** | O saldo na data, com **D** ou **C**. |

**Saldos até** muda a data de referência. **Exibir** filtra entre todas as
contas e só as que têm movimento.

### Criar uma conta

**Nova conta** pede o código, a descrição, o tipo e o **referencial**.

O código define a posição: para criar uma analítica sob `1.01.03`, use
`1.01.03.01`. O sistema recusa conta órfã — não dá para criar `1.05.02.01`
se `1.05.02` não existir.

### A amarração ao plano referencial da Receita

Toda conta analítica precisa apontar para uma conta do **plano referencial
da Receita Federal** — são 22.462 contas em 22 perfis, e o sistema já as
traz. É isso que a ECD leva no registro I051.

O campo de referencial busca enquanto você digita, por código ou por nome.
As regras que o sistema confere:

- a conta referencial tem de ser **analítica**;
- toda conta analítica do seu plano **precisa** de referencial;
- a **natureza** tem de ser compatível (conta de ativo não aponta para conta
  de resultado);
- a conta referencial tem de estar **vigente na data** — o referencial muda
  de ano para ano, e uma conta que valia em 2023 pode não valer em 2026;
- conta **sintética não leva** referencial.

Contas erradas aqui aparecem como erro na hora de gerar a ECD, não antes.
Por isso existe a conferência em *[Rotinas → Plano referencial](#143-plano-referencial)*.

### Alterar e desativar

O lápis ao lado de cada conta abre a alteração. **Conta que já recebeu
lançamento não muda de código** — mudar o código reescreveria a história.
Para tirar de uso uma conta que não serve mais, **desative-a**: ela deixa de
aparecer nos lançamentos novos e continua na escrituração antiga.

---

## 4. Escriturar

![Escriturar](telas/uso-10-escriturar.png)

A tela de lançamento. Partidas dobradas: o lançamento só é aceito quando os
**débitos igualam os créditos** e o histórico descreve a operação.

### Os campos

| Campo | O que pôr |
|---|---|
| **Data** | A data do fato. Precisa estar dentro de um exercício aberto. |
| **Diário** | Em qual livro auxiliar o lançamento entra. |
| **Referência** | Classificação curta, que serve para varrer o razão depois: *Energia Elétrica - Pagamento*. |
| **Histórico** | O que fundamenta o lançamento no livro diário. **Mínimo de 10 caracteres** — e vale escrever bem: é o que um auditor vai ler daqui a três anos. |

### As partidas

Cada linha é uma partida: conta, **D** ou **C**, valor e, se precisar, um
histórico próprio da partida.

Ao digitar o código da conta, o nome aparece embaixo — é a confirmação de
que você acertou a conta. Se aparecer *"conta não encontrada"* ou *"conta
sintética — não recebe lançamento"*, o lançamento não será aceito.

**+ Acrescentar partida** adiciona linhas: um lançamento pode ter quantas
precisar.

No rodapé, **Débitos**, **Créditos** e **Diferença** atualizam a cada tecla.
Enquanto a diferença não for zero, o lançamento não fecha.

### Escriturar ou salvar como rascunho

| Botão | O que faz |
|---|---|
| **Escriturar** | Grava em definitivo. Compõe saldo, entra no razão, no diário e nas demonstrações. |
| **Salvar rascunho** | Guarda sem compor saldo. É o que o auxiliar faz: digita e deixa para o contador conferir. |

Rascunhos pendentes aparecem numa lista abaixo do formulário.

### O comprovante

Escriturado o lançamento, **ele aparece na mesma tela**: número, data,
diário, histórico, as partidas e os totais — com *Ver no razão* e *Ver no
diário*, que levam direto ao lançamento recém-feito.

O comprovante fica até você fechá-lo. O formulário embaixo já está limpo
para o próximo.

### A autorização, quando o escritório a exige

Num escritório com auxiliares, a empresa pode exigir que **outra pessoa
confira** o lançamento antes de ele virar definitivo. Com essa exigência
ligada, o rascunho precisa ser **autorizado** para poder ser escriturado — e
**quem digitou não autoriza o próprio lançamento**. Sem essa regra a
autorização seria um carimbo, e pior que um carimbo: deixaria no sistema a
evidência de uma revisão que não houve.

A exigência vem **desligada**. Quem trabalha sozinho não vê diferença
nenhuma.

Alterar um lançamento já autorizado **derruba a autorização**: ela valia
para o conteúdo anterior, e o lançamento volta a rascunho para ser
conferido outra vez. Autorizado por engano? **Devolver** o traz de volta a
rascunho.

> A autorização é **controle interno**, não exigência legal. A autorização
> que a lei reconhece é a assinatura digital do contabilista e do
> representante legal sobre a ECD.

### Abrir um lançamento já feito

No Diário, no Razão ou na Busca, clicar num lançamento abre a tela dele: as
partidas, os totais, e — acima dos botões — **quem digitou e quem
autorizou**, com data. Num escritório essa é a informação que falta quando
algo dá errado.

Os botões mudam conforme o estado do lançamento e conforme a sua permissão.
Botão que você não pode usar não é desenhado.

| Estado | O que aparece |
|---|---|
| **Rascunho** | Editar · Autorizar · Escriturar · Duplicar · Excluir |
| **Autorizado** | Editar · Devolver · Escriturar · Duplicar |
| **Escriturado** | Duplicar · Estornar · Transferir conta · Complementar valor |

**Duplicar** não grava nada. Abre o formulário já preenchido com as contas,
os valores e o histórico do lançamento, como lançamento **novo**, e só
existe lançamento quando você escriturar ou salvar. É o caminho para lançar
a folha deste mês a partir da do mês passado: a cópia é o ponto de partida
do trabalho, não o seu resultado.

### Corrigir um lançamento escriturado

**Lançamento escriturado não se altera.** Mas a norma não o deixa sem saída:
a ITG 2000 (R1), no item 31, dá três caminhos, e o sistema tem os três.

| Botão | Para que serve | Norma |
|---|---|---|
| **Estornar** | Anula o lançamento por inteiro | item 33 |
| **Transferir conta** | O valor foi parar em conta indevida | item 34 |
| **Complementar valor** | Lançou a maior ou a menor | item 35 |

Em todos, o sistema pede o **motivo** e monta sozinho o histórico que o item
32 exige: motivo, data e número do lançamento de origem.

Na **transferência**, informe só a conta certa ao lado da partida errada — o
sistema monta os dois lados do lançamento, creditando a indevida e debitando
a certa. É onde mais se erra fazendo na mão.

Na **complementação**, informe só a diferença. As partidas precisam fechar
entre si.

Quando a correção cai em exercício diferente do original, ou o exercício de
origem já foi encerrado, o sistema marca o lançamento como **extemporâneo**
— tipo `X` na ECD — e avisa na tela.

Feita a correção, o lançamento de origem passa a listar as retificações que
recaíram sobre ele, cada uma clicável. Os dois lados ficam ligados.

Rascunho, sim, pode ser excluído: ele nunca compôs saldo.

---

## 5. Modelos de lançamento

![Modelos](telas/uso-11-modelos.png)

Para o que se repete todo mês — folha de pagamento, aluguel, depreciação.

Um modelo guarda o diário, a referência, o histórico e as partidas, com as
contas já escolhidas. Ao aplicá-lo, você informa a data e os valores, e o
lançamento sai pronto para conferir e escriturar.

Modelos **não escrituram sozinhos**: sempre passam pela sua conferência.

---

## 6. Razão

![Razão](telas/uso-07-razao.png)

O movimento de uma conta em ordem cronológica, com saldo corrido.

Informe a conta e o período. **Conta sintética consolida todas as
subordinadas** — pedir o razão de `1.01` traz o movimento de todas as contas
do ativo circulante juntas.

| Coluna | O que é |
|---|---|
| **Data** | A data do lançamento. |
| **Lançamento** | O número, que identifica o lançamento em todo o sistema. |
| **Referência** | A classificação que você deu. |
| **Histórico** | O que fundamenta. |
| **Débito / Crédito** | O valor da partida. |
| **Saldo** | O saldo corrido depois dessa partida. |

**Saldo anterior** é o saldo no dia anterior ao início do período; **saldo
final**, no último dia.

**Baixar CSV** exporta o que está na tela, com ponto-e-vírgula e decimal com
vírgula — abre direto no Excel brasileiro.

---

## 7. Balancete

![Balancete](telas/uso-08-balancete.png)

Todas as contas com saldo anterior, movimento do período e saldo final.

**Nível** limita a profundidade: nível 2 mostra só até `1.01`, útil para uma
visão de cima. **Somente com saldo** esconde as contas zeradas.

É a tela de conferência por excelência: se o balancete não fecha, nada mais
fecha.

---

## 8. Diário

![Diário](telas/uso-09-diario.png)

Os lançamentos em ordem cronológica, cada um com as suas partidas e o
histórico.

| Filtro | Para que |
|---|---|
| **De / Até** | O período. |
| **Conta** | Só os lançamentos que tocam uma conta. |
| **Histórico, referência ou parceiro** | Busca por texto, ignorando acentos. |
| **Valor mínimo** | Para achar os lançamentos grandes. |
| **Exibição** | *Livro, com partidas* mostra cada lançamento inteiro; *Lista compacta* mostra mais por tela. |

No modo livro, o diário mostra **20 lançamentos por página** — use
*Anterior* e *Próxima*. Um período grande tem muitas páginas; filtrar por
data costuma ser mais prático do que navegar.

---

## 9. Demonstrações

![Demonstrações](telas/uso-12-demonstracoes.png)

Balanço patrimonial, DRE e mutações do patrimônio líquido, **calculadas da
escrituração** — não digitadas. São as mesmas que vão para o bloco J da ECD:
não existem duas versões do balanço da empresa.

Escolha a demonstração, o exercício e o período. A tela abre no **último
período com movimento**, não no último do calendário.

A linha no alto confirma a equação patrimonial: *ativo igual a passivo mais
patrimônio líquido e resultado*. Se ela acusar diferença, há erro na
escrituração — e o balanço não deve ser usado até que se ache.

> **Esta é a tela de conferência, não a peça que se publica.** Ela mostra
> onde o balanço está hoje, período a período. O documento do exercício —
> com as seis demonstrações, a coluna do exercício anterior que o art. 176,
> § 1º, da Lei 6.404/1976 exige, as notas explicativas e os campos de
> assinatura — sai pelo botão **"Demonstrações de 2026, completas"**, no
> alto à direita, ou por
> *[Rotinas → Demonstrações e relatórios](#146-demonstrações-e-relatórios)*.

---

## 10. Busca

![Busca](telas/uso-13-busca.png)

Procura em toda a escrituração: históricos, referências, parceiros, números
de lançamento e valores. Ignora acentos — procurar por `seminario` encontra
`Seminário`.

Serve para a pergunta do dia a dia: *"onde foi parar aquela nota de
R$ 3.400?"*.

---

## 11. Empresa

![Cadastro da empresa](telas/uso-04-cadastro-preenchido.png)

O cadastro que a ECD exige no registro 0000, e os exercícios sociais.

### Identificação

CNPJ, razão social, nome fantasia, NIRE, natureza jurídica (quatro dígitos,
tabela do IBGE), CNAE fiscal (sete dígitos), inscrições estadual e
municipal.

**Arquivamento na Junta** — número e data do arquivamento dos atos
constitutivos. Vai no termo de abertura dos livros. **Não é o NIRE**: o NIRE
é o número de identificação do registro; este é o do arquivamento do ato.

### Endereço

Município vai com o **código do IBGE**, de sete dígitos — o campo mostra
`3550308` como exemplo. Consulte o código do seu na *Tabela de Códigos de
Municípios* do IBGE; o sistema confere se os dois primeiros dígitos
correspondem à UF informada, e avisa quando não correspondem.

### Indicadores do registro 0000

Situação especial, forma de escrituração, tipo de ECD e as demais marcações
do leiaute. Os valores sugeridos atendem à maioria das empresas — **confira
no manual do SPED antes de alterar algum**, porque cada um muda o que a
Receita espera encontrar no arquivo.

### Exercícios sociais

As datas de cada exercício vão para o registro 0000. **Atenção ao primeiro:**
o exercício de abertura começa na data de início das atividades, não em 1º de
janeiro, e é essa data que a ECD tem de levar. O mesmo vale para o exercício
de encerramento, cisão, fusão ou incorporação, que termina antes de 31 de
dezembro.

Aqui também se registra a data em que a ECD de cada exercício foi
transmitida e o recibo.

---

## 12. Participantes

![Participantes](telas/uso-14-participantes.png)

Clientes, fornecedores e demais pessoas que a ECD exige nos registros 0150 e
0180 — e que o registro I250 cita nas partidas.

Cada participante tem código, nome, país, CNPJ ou CPF, UF e município. O
**relacionamento** (cliente, fornecedor, etc.) tem período de vigência: a
partida só pode citar o participante em data coberta por um relacionamento
vigente, e é isso que o PVA confere.

Só quem se enquadra na *Tabela de Códigos de Participação* do manual da ECD
entra no 0150.

---

## 13. Acesso e assinatura

![Acesso e assinatura](telas/uso-15-acesso-assinatura.png)

Três coisas numa tela: quem entra no sistema, quem assina a escrituração e o
que já foi feito.

### Usuários

Criar, alterar e inativar usuários, com os papéis descritos no
[item 1](#1-como-o-sistema-se-organiza).

> **No modo escritório esta seção não cadastra usuários.** Eles são do
> escritório, não da empresa, e se cadastram em *Escritório → Usuários*. Um
> usuário criado aqui nunca conseguiria entrar.

### Signatários da escrituração

Quem assina o livro **não é necessariamente quem opera o sistema**. Estes
vão para o registro **J930** da ECD e para os termos dos livros.

A ECD exige ao menos o **contabilista** (com CRC) e o **representante legal**
da empresa. Enquanto faltar um deles, o sistema avisa e a ECD não sai.

### Trilha de auditoria

Cada operação fica registrada: quando, quem, o quê e sobre qual objeto.

Dois gatilhos no banco **recusam alterar e apagar** qualquer linha da trilha,
e cada linha guarda o hash da anterior — uma corrente. A tela mostra se os
gatilhos estão instalados e se a corrente está intacta.

> Isso **detecta** adulteração feita por fora, direto no arquivo; não a
> impede. Quem tem o arquivo pode remover os gatilhos e recalcular a
> corrente. Para prova pericial, a trilha teria de ficar fora do alcance de
> quem a escreve.

---

## 14. Rotinas

Oito abas, cada uma com uma operação que fecha um ciclo.

### 14.1 Encerramento do exercício

![Encerramento](telas/uso-16-rotina-encerramento.png)

Apura o resultado e abre o exercício seguinte, sem ruptura de saldo.

O que o sistema faz: zera as contas de resultado contra a conta de apuração,
leva o resultado à conta de lucros ou prejuízos acumulados, e grava os saldos
de abertura do exercício seguinte.

Antes de encerrar, o sistema **confere e lista o que impede**: lançamento em
rascunho, conta sem referencial, balanço que não fecha. Encerrar com
pendência produziria um exercício seguinte errado desde o primeiro dia.

Escolha a **conta de apuração** e a **conta de lucros ou prejuízos
acumulados** antes do primeiro encerramento.

### 14.2 Conciliação bancária

![Conciliação](telas/uso-17-rotina-conciliacao.png)

Importa o extrato em CSV — com colunas de data, histórico e valor — e casa
cada linha com a escrituração, por valor e data.

O que casa é marcado como conciliado; o que sobra fica na lista de
pendentes, que é justamente o que você precisa olhar: lançamento que faltou
escriturar, ou movimento do banco que não existe na contabilidade.

### 14.3 Plano referencial

![Plano referencial](telas/uso-18-rotina-referencial.png)

Confere a amarração de todas as contas ao plano referencial da Receita, numa
data.

Aponta conta sem referencial, referencial inexistente, natureza incompatível
e referencial fora de vigência. **Rode isto antes de gerar a ECD** — é mais
rápido do que descobrir pelo erro do PVA.

### 14.4 Arquivo da ECD

![ECD](telas/uso-19-rotina-ecd.png)

Produz o arquivo da Escrituração Contábil Digital a partir dos lançamentos
escriturados. Rascunhos ficam de fora.

Escolha o exercício e clique em **Gerar arquivo**. O sistema informa quantas
linhas, lançamentos, contas e históricos entraram, e grava em
`arquivos-gerados/`.

O arquivo precisa ser **validado no PVA da Receita** antes de transmitir. A
assinatura digital é feita lá, não aqui.

> **Nenhum arquivo gerado por este sistema passou pelo PVA ainda.** Os
> registros foram escritos contra o Manual de Orientação e o gerador recusa o
> que sabe estar errado, mas a validação é o teste que ainda falta. Veja *O
> que ainda não foi provado*, no [README](../README.md).

### 14.5 Livros para a Junta

![Livros](telas/uso-20-rotina-livros.png)

Livro Diário e Livro Razão fechados, com **termo de abertura e termo de
encerramento**, folhas numeradas e campos de assinatura.

Quem entrega a ECD **não precisa** destes livros: a autenticação pelo SPED
dispensa qualquer outra (IN DREI nº 82/2021, art. 2º, § 1º). Esta aba é para
a empresa que **não** entrega.

Os livros são **digitais**: a Junta não recebe mais livro em papel (art. 3º
e 4º). O que sai daqui é o documento fechado, para assinar digitalmente e
enviar pela plataforma da sua Junta — **confira o formato que ela exige, que
varia por estado**.

| Botão | O que faz |
|---|---|
| **Gerar o livro** | Abre o documento numa aba, pronto para imprimir ou salvar em PDF. |
| **Registrar como emitido** | Guarda o número de ordem, o período e a quantidade de folhas. |

O **número de ordem** é sequencial por tipo de livro e não se repete — a
própria base recusa o segundo com o mesmo número.

Antes de gerar, o sistema confere e diz o que falta: cadastro incompleto,
signatário sem CRC, período sem escrituração e — o mais fácil de deixar
passar — **rascunho dentro do período**, que não entraria no livro.

### 14.6 Demonstrações e relatórios

![Relatórios](telas/uso-21-rotina-relatorios.png)

O conjunto do exercício num documento só, com capa e assinaturas:

| Peça | Base |
|---|---|
| **Balanço Patrimonial** | Lei 6.404/1976, art. 176, I |
| **DRE** | art. 176, III |
| **DRA** — Resultado Abrangente | CPC 26 |
| **DMPL**, com a **DLPA** incluída | art. 186, § 2º |
| **DFC** — método direto com conciliação | CPC 03 (R2), itens 18 e 20A |
| **Notas Explicativas** | numeradas e marcadas nas peças |

**Todas trazem o exercício anterior ao lado**, como manda o art. 176, § 1º:
*"As demonstrações de cada exercício serão publicadas com a indicação dos
valores correspondentes das demonstrações do exercício anterior."* O
cabeçalho traz o ano de cada coluna — `2025` e `2026` —, não "anterior" e
"atual", que não dizem nada a quem lê a peça meses depois.

Duas coisas que o documento faz e que vale conhecer:

- **Conta que teve movimento só no exercício anterior continua aparecendo**,
  com zero na coluna de hoje. Omiti-la esconderia a variação que a
  comparação existe para mostrar — a despesa que havia e sumiu é informação.
- **No primeiro exercício a coluna sai com travessão, não com zero**, e a
  peça diz por quê. Zero afirma que não houve movimento; travessão diz que
  não há com o que comparar.

A DMPL e a DLPA, que mostram movimentação e não saldo, saem em **dois blocos
empilhados**, um por exercício.

Abaixo, os **cadastros em PDF e em CSV**: plano de contas, participantes,
signatários, usuários, diários, modelos, exercícios e livros emitidos.

### 14.7 Fluxos de caixa

![Fluxos de caixa](telas/uso-22-rotina-fluxos.png)

A DFC precisa saber, de cada conta, em que atividade o dinheiro que passou
por ela se enquadra. Esta tela é onde isso se define.

| Classe | O que é |
|---|---|
| **Caixa e equivalentes** | O próprio caixa: numerário, bancos, aplicações de liquidez imediata. |
| **Operacional** | A atividade principal da empresa e o que não for investimento nem financiamento. |
| **Investimento** | Compra e venda de ativos de longo prazo. |
| **Financiamento** | O que muda o capital próprio e o de terceiros. |

**O sistema sugere e você confirma.** *Aplicar a sugestão às não
classificadas* classifica tudo de uma vez pela natureza e pelo nome da conta
— e então você revisa. A decisão é sua: uma classificação errada produz uma
DFC que **fecha e mente**, e ninguém confere o que bate.

A marca **sem efeito caixa** é para depreciação, amortização e provisões —
os ajustes da conciliação. *Provisão para IRPJ* **não** é um deles: ela vira
passivo e é paga.

O padrão segue o item 34A do CPC 03 (R2): juros e dividendos recebidos como
operacionais, dividendos e JCP pagos como financiamento. Classificação
diferente é permitida, mas **tem de ser divulgada em nota** — e a tela avisa
quando foge do padrão.

### 14.8 Notas explicativas

![Notas](telas/uso-23-rotina-notas.png)

**O texto das notas é seu.** O sistema não escreve, não sugere e não
completa — uma nota gerada por máquina seria prosa plausível sem lastro, e
ela vai assinada.

O que o sistema faz é o que a mão erra: **numera em sequência e marca nas
demonstrações** as linhas a que cada nota se refere.

Ao criar a nota, informe o título, o texto e os **marcadores**: a peça (BP,
DRE, DRA, DMPL, DLPA ou DFC) e, se quiser, a conta daquela linha. Conta em
branco marca a peça inteira.

No documento, a peça marcada ganha uma coluna **Nota** com o número ao lado
da linha. Peça sem nota não ganha coluna — coluna vazia é ruído.

As setas ↑ ↓ movem a nota de posição. **Excluir ou mover renumera as demais
e arrasta os marcadores junto** — sem isso, apagar a nota 4 deixaria a
demonstração apontando para a nota errada.

---

## 15. Escritório

Visível apenas no modo escritório, para quem administra.

### Empresas

![Empresas](telas/uso-24-escritorio-empresas.png)

As empresas atendidas, com CNPJ, arquivo e quantos usuários alcançam cada
uma. **Nova empresa** cadastra e cria a base no mesmo passo.

A contabilidade de cada empresa fica num arquivo próprio, e **nenhuma
consulta alcança dois arquivos**. O isolamento é físico, não disciplina de
programação.

### Usuários e acessos

![Usuários](telas/uso-25-escritorio-usuarios.png)

As pessoas do escritório e os **vínculos** com as empresas. Um usuário sem
vínculo entra no sistema e não vê empresa nenhuma.

O papel pode variar por empresa: a mesma pessoa pode ser contadora numa e
consulta noutra.

### Quem abriu o quê

![Acessos](telas/uso-26-escritorio-acessos.png)

O registro de qual usuário abriu qual empresa e quando. Num escritório, essa
é a pergunta que aparece quando algo dá errado.

### Trocar de empresa

O botão **Trocar de empresa**, no menu, fecha a empresa atual e volta ao
seletor:

![Seletor de empresas](telas/uso-01-seletor-empresa.png)

---

## 16. Perguntas frequentes

**Escriturei um lançamento errado. Como apago?**
Não se apaga: retifica-se. Abra o lançamento e escolha entre *Estornar*
(anula tudo), *Transferir conta* (o valor foi para a conta errada) ou
*Complementar valor* (lançou a maior ou a menor) — as três formas da ITG
2000 (R1), item 31. O original permanece, e é assim que a contabilidade
funciona. Rascunho, sim, pode ser excluído.

**Quero lançar a folha deste mês igual à do mês passado.**
Abra o lançamento do mês passado e clique em *Duplicar*. O formulário abre
preenchido, como lançamento novo; mude a data, os valores e o que mais
precisar, e só então escriture. Nada é gravado até você mandar.

**O botão Escriturar está cinza e não clica.**
Esta empresa exige autorização antes da escrituração, e o lançamento ainda
está em rascunho. Ele precisa ser autorizado por quem não o digitou.

**Por que a conta não aceita lançamento?**
Ou ela é sintética (tipo **S**), ou está desativada. Lançamento vai em conta
analítica.

**A ECD não gera e reclama de signatário.**
A ECD exige ao menos o contabilista com CRC e o representante legal, em
*Acesso e assinatura → Signatários*.

**O razão aparece vazio.**
Confira o período e a conta. A tela abre na primeira conta analítica com
movimento; se você trocou a conta, pode ter escolhido uma sem lançamento no
período.

**O balanço não fecha.**
Há erro na escrituração. Comece pelo balancete do período e procure o
movimento que não casa. Não use o balanço até achar.

**Posso usar o sistema em mais de um computador?**
Sim, de duas formas: instalando num servidor da rede (veja o
[manual de instalação](instalacao.md#12-instalar-num-servidor-da-rede)), ou
copiando o arquivo da base — mas **nunca use o mesmo arquivo em dois lugares
ao mesmo tempo** por pasta compartilhada: as duas cópias divergem e uma
sobrescreve a outra.

**Como faço backup?**
Copiando o arquivo da base com o sistema fechado. Veja
[Cópia de segurança](instalacao.md#11-cópia-de-segurança).

**Esqueci minha senha.**
Outro administrador redefine em *Acesso e assinatura*. Se você era o único,
a senha não é recuperável — ela é guardada com PBKDF2, que não tem volta.

**O sistema envia meus dados para algum lugar?**
Não. Ele roda no seu computador, a base é um arquivo seu, e não há
comunicação com servidor nenhum. A única coisa que sai daqui é o arquivo da
ECD, que **você** leva ao PVA.

---

## 17. Responsabilidade

Software livre, oferecido **sem garantia**. A responsabilidade pela
escrituração, pelas demonstrações e pelo que for transmitido ao fisco é de
quem assina — o contador e o representante legal da empresa.

Confira os arquivos no validador oficial antes de transmitir.
