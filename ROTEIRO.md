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
EFD sai de onde as notas estão, não de onde está a contabilidade.

**Decisão: ECF. O SPED Fiscal fica fora de alcance, e por desenho.**

Marco legal conferido na fonte: a ECF é regida pela **IN RFB nº 2.004, de
18 de janeiro de 2021**. São obrigadas todas as pessoas jurídicas,
inclusive imunes e isentas, tributadas pelo lucro real, arbitrado ou
presumido, excetuadas as optantes pelo Simples Nacional, os órgãos
públicos, autarquias e fundações públicas, e as inativas. O prazo é o
último dia útil de julho do ano seguinte ao ano-calendário, encerrando-se
às 23h59min59s, horário de Brasília. A escrituração é assinada com
certificado ICP-Brasil.

### 4.2 O que o PVA já faz, e que não cabe refazer

Esta parte nasceu maior e encolheu depois de uma informação de prática
real: a ECF **não é montada fora do PVA**. O fluxo que funciona é este —

1. gera-se a ECD e transmite-se;
2. abre-se a ECF e **recupera-se a ECD transmitida**, e o próprio PVA
   preenche os blocos derivados;
3. preenche-se **o e-Lalur e o e-Lacs à mão**;
4. transmite-se.

Medindo uma ECF de Lucro Real já transmitida — 13.568 registros, 83 tipos
distintos — vê-se com precisão o tamanho de cada parte:

| Bloco | Registros | Conteúdo | Quem preenche |
|---|---:|---|---|
| L | 4.190 | referencial patrimonial e de resultado, custos | PVA, da ECD |
| M | 2.972 | e-Lalur e e-Lacs, Parte A e Parte B | **o contador** |
| C | 2.707 | recuperação da ECD | PVA, da ECD |
| J | 1.941 | plano de contas e mapeamento | PVA, da ECD |
| E | 940 | recuperação da ECF anterior e saldos | PVA |
| K | 370 | saldos das contas | PVA, da ECD |
| N | 275 | apuração do IRPJ e da CSLL | calculado sobre M |
| 0 e 9 | 124 | abertura, identificação, encerramento | PVA |
| Y | 35 | informações gerais e econômicas | cadastro |
| demais | 14 | blocos não aplicáveis ao regime | — |

**10.272 registros (75,7%) o PVA produz sozinho, desde que a ECD esteja
certa.** Escrever um gerador de ECF para refazê-los seria duplicar, com
risco, um trabalho que já funciona — e assumir a manutenção de um leiaute
que muda todo ano. **Não vale a pena, e o sistema não deve tentar.**

```
   escrituração do sistema
             │
             ▼
            ECD  ──transmitida──►  PVA da ECF
             │                        │ recupera
             │                        ▼
             │               blocos C, E, J, K, L, 0, 9
             │                        │
             └──► demonstrativo       │
                  de Lalur/Lacs ──────┤ digitado pelo contador
                  (o que falta)       ▼
                                     ECF
```

Isso muda a natureza do trabalho: **a contribuição do sistema para a ECF
não é um arquivo, são duas coisas** — uma ECD impecável, e um apoio ao
e-Lalur.

### 4.3 Primeira contribuição: a ECD como alicerce

Se o PVA deriva seis blocos da ECD, então **todo defeito da ECD reaparece
deformado na ECF**, e mais tarde, quando é mais caro. O caso crítico é o
registro I051: o mapeamento conta → plano referencial. Uma conta analítica
sem amarração não gera I051, e o buraco só aparece no bloco L.

Duas conferências foram feitas aqui, e as duas dão razão ao sistema.

**O plano referencial que o sistema carrega já é o da ECF.** As 22 tabelas
gravadas são as tabelas da ECF, pelos nomes dela. Conferidas contra as
*Tabelas Dinâmicas do Leiaute 12 da ECF* (AC 2025), publicadas pela
Receita:

| Tabela | Oficial | No sistema | Divergências |
|---|---:|---:|---:|
| L100A — patrimoniais, Lucro Real | 732 | 732 | 0 |
| L300A — resultado, Lucro Real | 392 | 392 | 0 |
| P150A — resultado, Lucro Presumido | 390 | 390 | 0 |

Encaixe exato. É esse encaixe que faz a recuperação do PVA funcionar.

**A conferência de amarração já existe e agora não mente.** A rotina de
plano referencial passa seis regras por todo o plano, e a primeira delas é
exatamente a conta analítica sem referencial, rotulada como erro J051. Ela
tinha um falso positivo: acusava a conta de apuração do resultado, que
**não é erro** — o I051 mapeia ativo, passivo, patrimônio líquido, receitas
e despesas (Manual da ECD, leiaute 9, registro I051), a apuração leva
COD_NAT 09, e o plano referencial do perfil não tem linha de natureza 09
para onde apontá-la. Corrigido em 11/12/2026: o achado saiu do balde de
erros para um aviso próprio, e a base de demonstração passa agora com zero
problemas. Num relatório cujo contrato é "cada item desta lista é um erro
que o PVA apontaria", um falso positivo desacredita a lista inteira.

**Não há código novo a escrever aqui.** Há uma prova a produzir: a ECD no
PVA (item 1.4). Enquanto ela não for feita, tudo o que se disser sobre ECF
é conjetura.

### 4.4 Segunda contribuição: o e-Lalur e o e-Lacs

É a única parte que o contador digita, e a única que o sistema pode
aliviar. O e-Lalur e o e-Lacs são **apuração de tributo, não
escrituração**: a Parte A registra adições, exclusões e compensações sobre
o lucro contábil; a Parte B controla os valores que atravessam exercícios
— prejuízo fiscal, base negativa de CSLL, diferenças temporárias.

Nada disso se deduz dos débitos e créditos. Uma adição existe porque a lei
tributária recusa uma despesa que a contabilidade registrou corretamente.
**O sistema não pode inferir o bloco M, e não deve tentar.**

O que ele pode fazer, e é exatamente o que falta hoje:

- **um demonstrativo de Lalur e Lacs**, em tela e em planilha, partindo do
  lucro contábil que o sistema já apura, com as adições e exclusões
  lançadas pelo contador sob os códigos oficiais. É daí que sai a
  digitação no PVA, conferida em vez de improvisada;
- **a Parte B persistente entre exercícios**, que é onde mora o erro de ECF
  mais caro: saldo de prejuízo fiscal ou de base negativa que se perde na
  virada do ano. O sistema já guarda exercícios encerrados; guardar a Parte
  B ao lado é barato e evita um prejuízo que não se recupera;
- **as tabelas oficiais** M300A (386 códigos), M350A e a *Tabela Padrão
  RFB — Parte B*, todas no mesmo arquivo já conferido. O sistema já carrega
  22.462 contas referenciais; o precedente existe;
- **a conferência aritmética** do que a Parte A produz, antes de digitar.

A fronteira fica escrita: **o sistema deriva o que sabe, pergunta o que não
sabe, e nunca arbitra uma adição.**

Uma pergunta em aberto, a responder testando o PVA e não supondo: **o PVA
aceita importar um arquivo só com o bloco M**, sobre uma ECF que já
recuperou a ECD? Se aceitar, o demonstrativo pode virar arquivo e a
digitação desaparece. Se não aceitar, o demonstrativo continua valendo como
papel de trabalho. O plano não depende da resposta.

### 4.5 Etapas

**Etapa 0 — a ECD no PVA.** Pré-requisito duro, e não é código.

**Etapa 1 — demonstrativo de Lalur e Lacs**, com as tabelas oficiais, a
tela de adições e exclusões, e a exportação em planilha.

**Etapa 2 — Parte B persistente**, com a virada de exercício carregando os
saldos e avisando quando um saldo controlado não foi utilizado nem
transportado.

**Etapa 3 — testar a importação do bloco M no PVA.** Se funcionar, gerar o
fragmento; se não, parar aqui, que já está bom.

**Nenhuma etapa gera arquivo de ECF completo.** Essa continua sendo
decisão consciente, e não omissão.

### 4.6 O que não fazer

- **Não gerar EFD ICMS-IPI**, pelos motivos de 4.1.
- **Não escrever um gerador de ECF completo** para refazer o que o PVA já
  faz a partir da ECD — custo alto, risco de divergência, e manutenção
  anual obrigatória de um leiaute que muda todo ano.
- **Não calcular adição ou exclusão por conta própria**, nem sugerir uma
  por semelhança com o ano anterior. Erro aqui é tributo pago a menos, com
  nome e CRC de responsável técnico embaixo.
- **Não prometer ECF antes de uma ECF real ter sido transmitida** com apoio
  do sistema — nem no README, nem em release.

---

## Ordem sugerida

1. ~~Coluna do exercício anterior nas peças (1.1)~~ — **feito em
   10/12/2026**.
2. ~~Falso positivo da conferência de amarração (4.3)~~ — **feito em
   11/12/2026**.
3. **ECD no PVA** (1.4, 4.5 etapa 0) — não é código, é a prova que falta, e
   é o alicerce de que o PVA deriva seis blocos da ECF.
4. **Lista de conferência das notas explicativas** (1.2).
5. **Análise crítica antes do fechamento** (2.3) — barato e acha erro.
6. **Demonstrativo de Lalur e Lacs** (4.5 etapa 1) — a única parte da ECF
   que é digitada à mão hoje.
7. **Parte B persistente** (4.5 etapa 2) — evita o erro de ECF mais caro.
8. **Conciliação que sugere a contrapartida e aprende com o histórico**
   (2.1, 2.2).
9. **Relatórios gerenciais** (2.5).
10. **Calendário de obrigações** (2.6).
11. Portal do cliente (2.4) — só com a decisão consciente de operar um
    serviço exposto.

Os itens 3 a 5 cabem num esforço curto e mudam o que o sistema é. O 6 e o 7
são a contribuição real à ECF, e são pequenos porque o PVA faz o resto. Do
8 em diante é crescimento, e pode esperar o primeiro contador de fora usar.
