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

## Ordem sugerida

1. ~~Coluna do exercício anterior nas peças (1.1)~~ — **feito em
   10/12/2026**.
2. **ECD no PVA** (1.4) — não é código, é a prova que falta.
3. **Lista de conferência das notas explicativas** (1.2).
4. **Análise crítica antes do fechamento** (2.3) — barato e acha erro.
5. **Conciliação que sugere a contrapartida e aprende com o histórico**
   (2.1, 2.2).
6. **Relatórios gerenciais** (2.5).
7. **Calendário de obrigações** (2.6).
8. Portal do cliente (2.4) — só com a decisão consciente de operar um
   serviço exposto.

Os itens 1 a 4 cabem num esforço curto e mudam o que o sistema é. Do 5 em
diante é crescimento, e pode esperar o primeiro contador de fora usar.
