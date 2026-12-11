# Roteiro

O que falta, em ordem de importância. A primeira parte é o que a lei exige
e o sistema não entrega — isso vem antes de qualquer coisa nova. A segunda
é o que o mercado traz e vale a pena imitar. A terceira é o que o mercado
traz e **não** vale.

Levantado em 10/12/2026, contra o código desta data.

---

## Parte 0 — A publicação, e o que ficou pendente dela

O sistema foi publicado em **11/12/2026** no ramo `main` deste repositório.
Os cinco commits foram repetidos por cima do histórico existente, sem
`force push`: o FIEL Contábil de 2003, em PHP, continua inteiro no commit
[`3e3ab9c`](../../tree/3e3ab9caaa23351633ec23ba972051a144392ebb), com os
37 arquivos e os PDFs dos manuais originais.

Falta:

- [x] ~~A documentação~~ — **publicada em 11/12/2026**:
      `docs/instalacao.md`, `docs/manual.md` e as 34 telas em
      `docs/telas/`, já cobrindo a autorização, a duplicação, as três
      formas de retificação e a coluna do exercício anterior.

- [x] ~~O número de versão~~ — **`0.1.0`**, declarado em `app.py` e exibido
      no aviso de abertura e no pé da barra lateral. 0.x enquanto a ECD não
      passar pelo PVA e nenhum contador de fora tiver usado o sistema;
      `1.0.0` quando as duas coisas acontecerem. Falta só publicar o Release
      `v0.1.0` no GitHub, marcado como *pre-release*.

- [x] ~~Descrição e tópicos do repositório~~ — **feitos.** Os dois releases
      estão marcados como *pre-release*, de modo que nenhum é anunciado como
      "Latest" enquanto o sistema estiver em 0.x.
- [ ] **Avisar Guilherme Lacerda e Claudimir Zavalik**, da APOENA, de que o
      nome foi retomado. Em andamento.
- [ ] **Autorização para a tela do FIEL original.** O *Manual de Instalação*
      de 2003 traz a tela de acesso do sistema, com o mascote fox terrier —
      a ilustração que falta à seção *A dívida* do README. Ela é material da
      APOENA, sob **CC BY-NC-SA**, e a cláusula não comercial dessa licença
      conflita com a AGPL deste repositório: um escritório precisa que tudo
      aqui permita uso comercial. Só entra se os autores autorizarem o uso
      sob a licença deste projeto. Até lá, fica de fora, e a história é
      contada só em texto.
- [ ] **Atualizar o corpo do release `v2.4-apoena`** com a origem verificada
      e, sobretudo, com a licença do código de 2003. O texto publicado foi
      escrito antes de os documentos originais aparecerem, e cala sobre a
      licença — num repositório AGPL, esse silêncio induz a erro.

## Parte 1 — O que a lei exige e o sistema não cumpre

### 1.1 Os valores do exercício anterior (art. 176, § 1º) — **corrigido**

> § 1º As demonstrações de cada exercício serão publicadas com a indicação
> dos valores correspondentes das demonstrações do exercício anterior.

**Corrigido em 10/12/2026.** O que havia: a DRE publicada reaproveitava
`demonstracoes.resultado()`, escrita para o registro **J150 da ECD**, onde
o campo inicial é "o saldo final da linha no período imediatamente
anterior" -- que para a ECD pode ser um trimestre do mesmo ano. A coluna
saía rotulada "Exercício anterior" e trazia outro número; e DRA, DLPA e DFC
não tinham coluna de comparação nenhuma.

Como ficou:

| Peça | Comparação |
|---|---|
| Balanço Patrimonial | duas colunas, com o ano em cada cabeçalho |
| DRE | idem, apurada sobre o período do exercício anterior |
| DRA | idem |
| DMPL | dois blocos empilhados, um por exercício |
| DLPA | dois blocos empilhados |
| DFC | coluna do líquido do exercício anterior |

Três decisões que ficaram no código, e o porquê:

- **`demonstracoes.resultado()` não foi tocada.** Ela serve à ECD e estava
  certa para o J150. O que entrou foi `exercicio_anterior()`, ao lado, com
  um comentário dizendo qual é qual -- porque confundir as duas foi o
  defeito.
- **Conta que teve movimento só no exercício anterior continua aparecendo**,
  com zero na coluna de hoje. Omiti-la esconderia justamente a variação que
  a comparação existe para mostrar.
- **No primeiro exercício a coluna sai com travessão, não com zero**, e a
  peça diz por quê. Zero afirma que não houve movimento; travessão diz que
  não há com o que comparar.

Guardado por `testar_comparativo.py`.

### 1.2 As notas explicativas não guiam o que a lei manda indicar

O § 5º do art. 176 enumera o que as notas explicativas **devem** indicar.
Hoje o sistema aceita texto livre: numera, marca nas peças e imprime — mas
não pergunta nada. Quem esquecer um item exigido não é avisado.

**O que fazer.** Uma lista de conferência ao lado do editor, montada a
partir do texto oficial do § 5º e dos pronunciamentos aplicáveis, marcando
o que já foi tratado e o que ficou em branco. Não gerar texto: só perguntar.

> **A fazer antes de implementar:** transcrever o § 5º do texto oficial no
> Planalto, inciso por inciso. A lista não pode ser escrita de memória nem
> a partir de resumo de terceiro — é o tipo de erro que passa despercebido
> e sai assinado.

**Custo:** baixo. **Benefício:** alto, e é a diferença entre um sistema que
imprime e um que ajuda.

### 1.3 DVA — só se houver companhia aberta na carteira

O art. 176, V, obriga a Demonstração do Valor Adicionado apenas à companhia
aberta. `relatorios.py` já registra isso em comentário e deliberadamente
não a gera. **Fica como está** até que apareça uma companhia aberta entre
as empresas atendidas. Implementar antes é trabalho sem destinatário.

### 1.4 Fechar a dívida que o README declara

Duas lacunas continuam abertas e nenhuma depende de código novo:

- **A ECD nunca passou pelo PVA.** Enquanto não passar, tudo o que o
  sistema diz sobre conformidade é hipótese. É o item de maior risco do
  projeto inteiro e o mais barato de resolver: uma base de verdade, um
  arquivo, o validador.
- **Nenhum contador além do autor usou o sistema.** Um exercício inteiro
  escriturado por outra pessoa encontra mais defeito do que mil testes.

---

## Parte 2 — O que os melhores trazem, e vale imitar

Levantamento do mercado brasileiro (Domínio/Thomson Reuters, Alterdata,
Questor, Contmatic, Makro, SCI, Calima), em ordem do que mais poupa tempo
de quem escritura.

### 2.1 Conciliação bancária de verdade

É aqui que o tempo do escritório vai embora. O mercado já faz:

- importação de OFX com **cruzamento automático** entre extrato e
  escrituração, apontando em segundos o que está pendente e **sugerindo o
  lançamento** que falta;
- leitura de **extrato em PDF**, extraindo os dados e transformando-os em
  lançamentos prontos para vincular às contas;
- **coleta automática do extrato** no banco, mediante autorização única do
  cliente.

O sistema já importa OFX e casa por valor e data. O que falta é a parte que
poupa trabalho: sugerir a contrapartida, aprender com o que já foi
conciliado antes para o mesmo histórico, e conciliar em lote.

**Prioridade: alta.** É o maior ganho por linha de código deste roteiro.

### 2.2 Classificação assistida de lançamentos

Tanto a Alterdata quanto o Domínio vendem classificação automática de
lançamentos como recurso de primeira linha, e as previsões do setor para
2026 apontam a IA classificando lançamentos e conciliando como rotina.

Não é preciso IA para a maior parte do ganho. O histórico da própria
empresa resolve o caso comum: *este histórico, neste valor, nesta conta
bancária, já foi classificado assim 14 vezes*. Uma sugestão baseada em
frequência, que o contador confirma, pega a maioria dos lançamentos
repetitivos — e é auditável, coisa que um modelo não é.

**Prioridade: alta**, na versão por frequência. A versão com modelo de
linguagem fica para depois, se é que fica.

### 2.3 Análise crítica antes do fechamento

A Alterdata chama de "análise crítica": o sistema aponta quais lançamentos
estão inconsistentes antes de o contador fechar o mês. O sistema já faz
parte disso — recusa ECD com conta sem referencial, lista o que impede o
encerramento. Falta a varredura que procura o que é *estranho* sem ser
inválido:

- conta de resultado com saldo invertido;
- lançamento muito fora do padrão do histórico daquela conta;
- conta que teve movimento todo mês e ficou vazia neste;
- partida com valor redondo suspeito em conta que nunca tem valor redondo;
- depreciação que parou de ser lançada;
- saldo credor em conta de ativo, e vice-versa.

**Prioridade: alta.** Barato, usa só o que já está na base, e acha erro de
verdade.

### 2.4 Portal do cliente

Praticamente todos os concorrentes têm app ou portal para troca de
documentos entre o escritório e o cliente. É o que elimina o
vai-e-vem de e-mail com nota fiscal.

**Prioridade: média, e com ressalva séria.** Um portal exige o sistema
exposto na internet, e aí tudo muda: autenticação forte, TLS, LGPD,
backup fora do prédio, resposta a incidente. Hoje o sistema roda na
máquina do escritório e essa simplicidade é uma virtude, não uma
limitação. Só vale se o senhor estiver disposto a assumir a operação de um
serviço exposto — que é um ofício diferente de escrever contabilidade.

### 2.5 Relatórios gerenciais para o cliente

Balancete, DRE e razão prontos para apresentar ao cliente, com comparação
entre períodos e indicadores. O sistema produz as peças legais muito bem; o
que não produz é a conversa com o dono da empresa: margem, evolução,
composição da despesa, prazo médio.

**Prioridade: média.** É o que faz o cliente perceber valor no contador.

### 2.6 Obrigações acessórias e integração

Domínio e Alterdata integram contábil, fiscal e folha, e geram as
obrigações do calendário. Isso é um produto inteiro, não um recurso.

**Prioridade: fora de alcance**, com uma exceção barata: um **calendário de
obrigações por empresa**, que apenas lembra o que vence e registra o que
foi entregue. Não gera nada, não integra nada, e resolve metade da
ansiedade.

---

## Parte 3 — O que não vale a pena imitar

**Não disputar paridade de recursos com o Domínio.** Ele tem décadas,
equipe e um ecossistema de fiscal e folha. Um sistema livre escrito por uma
pessoa não ganha essa corrida, e tentar ganhá-la é o jeito mais seguro de
entregar tudo pela metade.

A vantagem deste sistema é outra, e é real:

- **é livre e auditável** — o contador pode ler o que o sistema faz com a
  escrituração dele, linha por linha. Nenhum concorrente oferece isso;
- **isola fisicamente cada empresa** num arquivo, de modo que nenhuma
  consulta alcança duas contabilidades. Isso é arquitetura, não disciplina;
- **não altera lançamento escriturado**, e a trilha é encadeada por hash;
- **roda sem internet, sem mensalidade e sem servidor de ninguém**.

O roteiro deve engrossar essa vantagem, não diluí-la. Um escritório pequeno
que hoje paga mensalidade por um sistema fechado é o destinatário natural —
e o que ele precisa é de conciliação que funcione e de demonstrações
publicáveis, não de IA.

**Não gerar texto de nota explicativa automaticamente.** Já está decidido e
continua certo: a nota sai assinada, e prosa plausível sem lastro é o pior
resultado possível.

---

## Parte 4 — ECF e SPED Fiscal

### 4.1 A escolha: ECF, e não SPED Fiscal

As duas obrigações têm nomes parecidos e naturezas opostas. A diferença não
é de tamanho — é de **domínio de dados**.

A **EFD ICMS-IPI** (o "SPED Fiscal") é estadual e se constrói sobre o
documento fiscal: nota a nota, item a item, com CFOP, CST, NCM, unidade,
inventário e CIAP. O Fiel Contábil não tem a noção de documento fiscal.
Conhece conta, lançamento, débito e crédito. Para gerar EFD seria preciso
construir antes um **sistema fiscal inteiro** — cadastro de produtos,
entrada e saída de notas, controle de estoque — e depois submetê-lo a 27
conjuntos de regras estaduais com códigos de ajuste próprios. É um segundo
produto, maior que o primeiro.

Há um argumento mais simples. **A nota fiscal é emitida antes de ser
declarada.** Quem precisa de EFD já opera um emissor que tem os itens; a
EFD sai de onde as notas estão, não de onde está a contabilidade. Um
sistema de escrituração que tentasse produzi-la estaria redigitando dados
que existem íntegros em outro lugar.

A **ECF** é o contrário disso: ela **consome a escrituração contábil** que
o sistema já produz. É a extensão natural, e não uma segunda frente.

**Decisão: ECF. O SPED Fiscal fica fora de alcance, e por desenho.**

Marco legal conferido na fonte: a ECF é regida pela **IN RFB nº 2.004, de
18 de janeiro de 2021**. <cite index="4-1">São obrigadas ao preenchimento da ECF todas as pessoas
jurídicas, inclusive imunes e isentas, tributadas pelo lucro real, lucro
arbitrado ou lucro presumido</cite>, <cite index="8-1">excetuadas as optantes pelo Simples Nacional,
os órgãos públicos, autarquias e fundações públicas, e as pessoas jurídicas
inativas</cite>. <cite index="9-1">O prazo é o último dia útil do mês de julho do ano
subsequente ao ano-calendário a que se refere a escrituração</cite>, <cite index="6-1">encerrando-se
às 23h59min59s, horário de Brasília, do dia fixado</cite>. <cite index="6-1">A escrituração é
assinada com certificado ICP-Brasil</cite>.

### 4.2 O que a ECF pede, medido

Composição de uma ECF de Lucro Real já transmitida — 13.568 registros,
83 tipos distintos:

| Bloco | Registros | Conteúdo | Origem |
|---|---:|---|---|
| L | 4.190 | referencial patrimonial e de resultado, custos | **derivável** |
| M | 2.972 | e-Lalur e e-Lacs, Parte A e Parte B | **informado** |
| C | 2.707 | recuperação da ECD | **derivável** |
| J | 1.941 | plano de contas e mapeamento | **derivável** |
| E | 940 | recuperação da ECF anterior e saldos | **derivável** |
| K | 370 | saldos das contas | **derivável** |
| N | 275 | apuração do IRPJ e da CSLL | calculado sobre M |
| 0 e 9 | 124 | abertura, identificação, encerramento | **derivável** |
| Y | 35 | informações gerais e econômicas | cadastro |
| demais | 14 | blocos não aplicáveis ao regime | vazios |

Somando: **10.272 registros (75,7%) saem do que o sistema já tem**;
**3.247 (23,9%) dependem de informação tributária que a escrituração não
contém**; 49 são cadastro.

```
        escrituração do sistema
                  │
                  ▼
        ECD (I050/I051/I155/J100/J150)
                  │
        ┌─────────┴──────────┐
        │                    │
   recuperação         plano referencial
   no PVA da ECF       (o sistema já carrega)
        │                    │
        ▼                    ▼
  blocos C, E, J, K       bloco L
        └─────────┬──────────┘
                  │                  ┌─ bloco M — e-Lalur/e-Lacs
                  ▼                  │
                 ECF ◄───────────────┤
                                     └─ bloco Y — cadastro
```

### 4.3 O que o sistema já tem — e que eu não sabia

O `plano_referencial` do sistema **já é o da ECF**. As 22 tabelas gravadas
são as tabelas da ECF, pelos nomes dela. Conferidas contra as *Tabelas
Dinâmicas do Leiaute 12 da ECF* (AC 2025), publicadas pela Receita:

| Tabela | Oficial | No sistema | Divergências |
|---|---:|---:|---:|
| L100A — patrimoniais, Lucro Real | 732 | 732 | 0 |
| L300A — resultado, Lucro Real | 392 | 392 | 0 |
| P150A — resultado, Lucro Presumido | 390 | 390 | 0 |

Encaixe exato. E como o mapeamento conta → referencial já existe para a ECD
(registro I051), **o bloco L — o maior de uma ECF real — é montável com o
que está no sistema hoje.** O mesmo vale para o P, se a empresa for do
Presumido, e para o U, se for imune ou isenta.

Isso reduz a ECF, de "obrigação nova", a "um bloco novo e muita
derivação".

### 4.4 O que falta de verdade: o bloco M

O e-Lalur e o e-Lacs são **apuração de tributo, não escrituração**. A
Parte A registra adições, exclusões e compensações sobre o lucro contábil;
a Parte B controla os valores que atravessam exercícios — prejuízo fiscal,
base negativa de CSLL, diferenças temporárias.

Nada disso se deduz dos débitos e créditos. Uma adição existe porque a lei
tributária recusa uma despesa que a contabilidade registrou corretamente.
**O sistema não pode inferir o bloco M, e não deve tentar.**

O que ele pode fazer, e é muito:

- **carregar as tabelas da Receita** — M300A (386 códigos), M350A, e a
  *Tabela Padrão RFB — Parte B*, todas no mesmo arquivo oficial já
  conferido. O sistema já carrega 22.462 contas referenciais; o precedente
  existe;
- **oferecer a tela em que o contador informa** cada adição e exclusão pelo
  código, com o valor e, quando houver, a conta contábil de origem;
- **manter a Parte B entre exercícios**, que é onde o erro de ECF mais
  caro acontece — saldo de prejuízo fiscal que se perde na virada;
- **calcular o bloco N** a partir do M, que é aritmética, e conferível.

A fronteira é esta, e deve ficar escrita no sistema: **o sistema deriva o
que sabe e pergunta o que não sabe. Nunca arbitra uma adição.**

### 4.5 Etapas

**Etapa 0 — a ECD no PVA (pré-requisito duro).** A ECF *recupera* a ECD.
Gerar ECF antes de a ECD passar no validador é construir sobre terreno não
provado: um erro de I051 só apareceria depois, deformado, no bloco L. O
item 1.4 deixa de ser dívida e passa a ser condição.

**Etapa 1 — ler o manual antes de escrever código.** Falta conferir, no
*Manual de Orientação do Leiaute da ECF*, uma coisa que decide o desenho:
**quanto do arquivo o sistema deve gerar e quanto o PVA preenche** ao
recuperar a ECD. Os blocos C e J da ECF medida podem ter sido escritos pelo
próprio PVA. Se forem, o sistema gera muito menos do que a tabela de 4.2
sugere. Primeira tarefa da etapa, e não é código.

**Etapa 2 — blocos derivados** (0, C, E, J, K, L, 9), conforme o que a
etapa 1 apurar. É transformação sobre dados que o sistema tem, e testável
contra a própria ECD que ele gera.

**Etapa 3 — bloco M e bloco N.** As tabelas, a tela de adições e
exclusões, a Parte B persistente, e a apuração. É aqui que mora o trabalho
e o risco.

**Etapa 4 — bloco Y.** Cadastro: sócios, participações, remuneração de
administradores. Chato, não difícil.

Etapas 2 a 4 devem nascer com o mesmo rigor do resto: Latin-1 na saída,
contadores de registro recalculados ao fim, e teste automatizado por bloco.
As regras de registro já aprendidas no trabalho com ECD e ECF valem aqui
e estão fora deste arquivo.

### 4.6 O custo recorrente, que precisa ser dito

**O leiaute da ECF muda todo ano.** O arquivo conferido é o leiaute 12,
para o ano-calendário 2025. A ECD é estável há bem mais tempo. Assumir a
ECF é assumir uma manutenção anual obrigatória: tabelas novas, códigos
novos, e uma janela em que o sistema está desatualizado justamente quando o
prazo se aproxima.

Isso não é motivo para não fazer. É motivo para fazer **as tabelas
carregáveis de arquivo externo**, versionadas por ano-calendário, em vez de
cravadas no código — de modo que atualizar o leiaute seja substituir dados,
não reescrever o gerador.

### 4.7 O que não fazer

- **Não gerar EFD ICMS-IPI**, pelos motivos de 4.1.
- **Não calcular adição ou exclusão por conta própria**, nem sugerir uma
  por semelhança com o ano anterior. Erro aqui é tributo pago a menos, com
  nome e CPF de responsável técnico embaixo.
- **Não prometer ECF completa antes de uma ECF real passar no PVA** — nem
  no README, nem em release. O sistema já carrega uma dívida dessas (a ECD
  nunca validada); duas seriam demais.

---

## Ordem sugerida

1. ~~Coluna do exercício anterior nas peças (1.1)~~ — **feito em
   10/12/2026**.
2. **ECD no PVA** (1.4, 4.5 etapa 0) — não é código, é a prova que falta,
   e agora é pré-requisito da ECF.
3. **Lista de conferência das notas explicativas** (1.2).
4. **Análise crítica antes do fechamento** (2.3) — barato e acha erro.
5. **ECF, etapa 1** — conferir no manual a divisão de trabalho com o PVA.
   Leitura, não código, e decide o tamanho de tudo que vem depois.
6. **ECF, etapa 2** — blocos derivados.
7. **Conciliação que sugere a contrapartida e aprende com o histórico**
   (2.1, 2.2).
8. **ECF, etapas 3 e 4** — bloco M, N e Y.
9. **Relatórios gerenciais** (2.5).
10. **Calendário de obrigações** (2.6).
11. Portal do cliente (2.4) — só com a decisão consciente de operar um
    serviço exposto.

Os itens 1 a 4 cabem num esforço curto e mudam o que o sistema é. O 5 é
barato e deve vir antes de qualquer linha de ECF. Do 7 em diante é
crescimento, e pode esperar o primeiro contador de fora usar.

Uma observação sobre sequência: a ECF só vale a pena depois que a ECD
estiver provada no PVA (2). Antes disso, qualquer esforço de ECF está
apostando que o alicerce está reto sem ter medido.
