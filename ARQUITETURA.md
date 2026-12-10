# Do Fiel Contábil ao sistema novo

**Análise da arquitetura do Fiel Contábil e o que ela ensina para a reescrita**

---

## O que foi analisado

O código do Fiel Contábil, escrito pela APOENA Soluções em Software Livre entre
2003 e 2007: 44.600 linhas de PHP próprias, 16 tabelas em PostgreSQL, três
módulos de interface (administração, operação e supervisão) e os scripts de
criação e atualização do banco.

A pergunta era se dá para continuar a partir dali. A resposta curta: **a
arquitetura de dados, sim, e com proveito. O código, não.**

---

## A arquitetura do Fiel

### Três níveis, não dois

O desenho que sustenta tudo o resto:

```
cliente  — o escritório de contabilidade        parametro_cont
   │
   ├── empresas                                 empresa_cont
   │
   └── usuários                                 usuario_cont
           └── quais empresas alcança           usuarioempresa_cont
```

Isso não é detalhe. É a diferença entre um programa que serve uma empresa e um
sistema que serve um escritório com dezenas de clientes, cada contador
enxergando apenas as empresas que atende.

O sistema novo tem **dois** níveis: uma base por empresa, usuários dentro dela.
Serve bem a quem cuida da própria contabilidade; não serve a um escritório.

### O modelo central

| Tabela | O que guarda |
|---|---|
| `contacontabil_cont` | plano de contas, com máscara configurável por empresa |
| `cablancamento_cont` | cabeçalho do lançamento, com quem digitou e quem liberou |
| `itemlancamento_cont` | as partidas, com centro de custo e anexo |
| `zeramento_cont` | a configuração do encerramento |
| `contadoar_cont` | o plano da DOAR, com as contas amarradas a ele |
| `orcamento_cont` | o previsto, mês a mês, por conta |
| `centrocusto_cont` | centros de custo |
| `historicopadrao_cont` | históricos padronizados |
| `nota_cont`, `termo_cont` | notas explicativas e termos de abertura e encerramento |
| `consulta_cont` | relatórios configuráveis |
| `log_cont` | auditoria de acesso, com IP |

---

## Seis decisões que valem ser herdadas

Estas resistiram a vinte anos e o sistema novo não tem nenhuma delas.

### 1. A conta declara que natureza de saldo admite

```sql
podedevedora CHAR(1),
podecredora  CHAR(1),
```

Caixa com saldo credor é erro, não é uma informação. Fornecedores com saldo
devedor quase sempre também. O Fiel deixa a conta declarar o que é aceitável e
pode acusar na hora.

O sistema novo valida muita coisa no lançamento, mas não isso.

### 2. Quem digitou e quem liberou são campos diferentes

```sql
datadigitacao, horadigitacao, loginoperador
dataliberacao, horaliberacao, loginsupervisor
```

O sistema novo tem rascunho e escriturado, e tem a trilha de auditoria — mas
quem liberou não fica no próprio lançamento. No Fiel, olhar o lançamento já
responde quem o digitou e quem assumiu a responsabilidade por ele.

Segregação de função registrada no dado, não apenas no log.

### 3. A partida sabe qual encerramento a zerou

```sql
codigozeramento INT8
```

Depois do encerramento, cada partida de resultado aponta para o lançamento que
a encerrou. Rastreabilidade que o sistema novo não tem: lá, para saber o que
entrou em cada apuração, é preciso reconstruir por data e contrapartida.

### 4. A partida carrega o comprovante

```sql
nomeimagem VARCHAR(60)
```

O documento digitalizado fica preso à partida. Em 2003 isso era avançado; hoje
é esperado, e o sistema novo não tem.

### 5. A amarração a um plano de demonstração

```sql
contadoar CHAR(7)   -- em contacontabil_cont
```

Cada conta aponta para uma linha do plano da DOAR, e esse plano é um cadastro
próprio (`contadoar_cont`). É **exatamente a mesma ideia** da amarração ao
plano referencial da Receita que o sistema novo implementou — o Fiel chegou lá
vinte anos antes, para outra demonstração.

Isso confirma o desenho: demonstração se monta amarrando contas a linhas, e a
estrutura é cadastro, não código.

### 6. A máscara do plano é da empresa

```sql
mascaraplano VARCHAR(14)
```

Cada empresa define o formato do seu código de contas. O sistema novo presume
o formato `9.99.99.99.99` em várias partes.

---

## O que envelheceu

### No código

- **Senha em texto claro**, `VARCHAR(12)`. Não é hash curto: é a senha.
- **Depende de `register_globals`**, removido do PHP em 2009. O código não roda
  em nenhum PHP moderno sem reescrita de cada entrada de dado.
- **SQL por concatenação**, inclusive `consulta_cont.instrucaosql`, que guarda
  SQL livre no banco para executar depois. É injeção de SQL por desenho.
- **Códigos em `INT2`** — limite de 32.767 em tabelas que crescem.
- **Sem licença declarada** no repositório.

### Na contabilidade

O Fiel é de 2007. A contabilidade brasileira mudou mais nos quinze anos
seguintes do que nos cinquenta anteriores:

| O que mudou | Consequência |
|---|---|
| Lei 11.638/2007 e a convergência às normas internacionais | A **DOAR foi substituída pela DFC**. Todo o módulo DOAR do Fiel perdeu objeto |
| Pronunciamentos do CPC | DMPL, DVA e demonstração do resultado abrangente passaram a existir como se conhecem hoje |
| SPED | ECD e ECF. O Fiel é anterior e **não gera arquivo nenhum** |
| ITG 2000 | Regras de escrituração, lançamento extemporâneo, formas de retificação |
| LGPD | Responsabilidade sobre dados de terceiros hospedados |

Um sistema contábil de 2007, por melhor que fosse, não atende 2026 sem o SPED
e sem as demonstrações que a convergência criou.

---

## Onde o sistema novo já está

O que ele faz e o Fiel não fazia:

- partidas dobradas validadas em **centavos inteiros**, com fechamento exato
- **plano referencial da Receita** — 22.462 contas, onze perfis — com seis
  regras de amarração conferidas no cadastro
- **demonstrações calculadas** da escrituração e confrontadas, linha a linha,
  com as que a ECD transmitida levou
- **SPED ECD** completo, com os blocos 0, I, J e 9
- **trilha de auditoria imutável**, encadeada por hash
- senha com PBKDF2, permissão por operação, 752 verificações automatizadas

O que falta, e o Fiel tinha: centro de
custo, orçamento, notas explicativas, termos configuráveis, relatórios
configuráveis, anexo de documento, auditoria de acesso.

---

## A recomendação

**Continuidade de projeto, herança de arquitetura, código novo.**

Não é meio-termo nem diplomacia. É o que a análise sustenta:

- **O código não se aproveita.** Reescrever cada entrada de dado para sair do
  `register_globals`, cada consulta para sair da concatenação, e remover o
  módulo DOAR por obsolescência normativa custa mais do que escrever de novo —
  e entrega um sistema que ainda não gera SPED.

- **A arquitetura de dados se aproveita, e muito.** Os três níveis, o vínculo
  usuário × empresa, as seis decisões acima. São vinte anos de uso real
  destilados em escolhas de modelagem, e o sistema novo é mais pobre por não
  as ter.

- **O projeto continua.** O Fiel Contábil foi um sistema contábil livre
  brasileiro quando quase não havia. O que o sucede deve ser isso de novo, com
  as exigências de hoje.

---

## O modelo proposto

```
escritorio                   um por instalação
  usuario                    login, senha, papel
  empresa                    cadastro completo, já existe
  usuario_empresa            quem alcança o quê, e com que papel
                             — o vínculo do Fiel, agora com papel

  exercicio                  já existe
  conta                      + natureza admitida (do Fiel)
                             + máscara por empresa (do Fiel)
  conta_referencial          já existe — generaliza o contadoar
  conta_demonstracao         a mesma ideia, para DFC e DVA
  centro_custo               do Fiel
  lancamento                 + quem liberou, no próprio lançamento (do Fiel)
  partida                    + centro de custo, + anexo, + qual encerramento
                               a zerou (tudo do Fiel)
  orcamento                  do Fiel, em linhas e não em doze colunas
  nota_explicativa           do Fiel
  termo                      do Fiel
  acesso                     auditoria de acesso (do Fiel), além da de escrita
```

A decisão em aberto, e que muda o resto: **base por empresa ou base única com
`empresa_id`**. A primeira garante isolamento que não depende de ninguém
lembrar de filtrar; a segunda permite consolidação e um cadastro único. Para
contabilidade de terceiros, o isolamento tem peso.

---

## Roteiro

1. **Correção de concorrência** — `BEGIN IMMEDIATE`, índice único no número do
   lançamento, WAL, servidor multi-thread, limite de tentativas, migrações
   versionadas. Pré-requisito de tudo, e conserta defeito que já existe.
2. **Os três níveis** — escritório, empresas, usuários, com permissão por
   empresa. A decisão que mais custa adiar.
3. **Completar a contabilidade** — DFC no lugar da DOAR, DVA, notas
   explicativas, encerramento com destinação do resultado.
4. **Herdar as seis decisões** — natureza admitida, liberação no lançamento,
   rastreio do encerramento, anexo, máscara, centro de custo.
5. **Orçamento e relatórios configuráveis** — sem o SQL livre no banco.
6. **ECF** — recupera o que a ECD já produz.

---

*Documento de trabalho. A análise do código do Fiel Contábil foi feita sobre o
repositório do próprio usuário, com autorização dos autores originais para
retomar o projeto.*
