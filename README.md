<p align="center">
  <img src="marca/marca-vertical.svg" alt="Fiel Contábil" width="200">
</p>

<h1 align="center">Fiel Contábil</h1>

<p align="center">
  Escrituração contábil completa, em software livre.<br>
  Roda na sua máquina, sem internet, sem serviço externo e sem nuvem de ninguém.
</p>

---

## O que faz

Escritura, apura e presta contas — da primeira partida dobrada ao arquivo
que vai para a Receita.

- **Plano de contas** próprio, amarrado ao plano referencial da Receita
  Federal, com vigência por conta
- **Lançamentos** em partidas dobradas, com rascunho, estorno e modelos
- **Razão, balancete e diário**, em qualquer período
- **Demonstrações contábeis** calculadas da escrituração: balanço
  patrimonial, DRE e mutações do patrimônio líquido
- **Encerramento do exercício** com apuração do resultado e abertura do
  seguinte, sem ruptura de saldo
- **ECD** — o arquivo do SPED Contábil, com todos os blocos, pronto para o
  validador
- **Usuários e papéis**, com trilha de auditoria imutável e encadeada por
  hash
- **Modo escritório**, para quem atende várias empresas: um cadastro de
  usuários, e a contabilidade de cada cliente em arquivo próprio

As demonstrações que a tela mostra são as mesmas que vão para o bloco J da
ECD. Não existem duas versões do balanço.

## Experimente em dois minutos

```sh
git clone https://github.com/ronaldopadula/fielcontabil.git
cd fielcontabil
python3 exemplo.py          # monta uma empresa fictícia já escriturada
python3 app.py exemplo.db
```

O navegador abre em `http://127.0.0.1:8765`.

```
usuário   ana.contadora
senha     marcenaria-aurora-2026
```

`exemplo.py` monta a **Marcenaria Aurora Ltda.**, que não existe: 58 contas,
2025 escriturado mês a mês e encerrado, 2026 aberto com o primeiro trimestre,
R$ 1.368.000 de receita e a ECD saindo com 988 linhas. É determinístico —
rodar duas vezes dá exatamente a mesma base.

### E o escritório, com três empresas

```sh
python3 exemplo_escritorio.py
python3 app.py demonstracao-escritorio
```

Monta a **Horizonte Contabilidade**, que também não existe, atendendo três
empresas em três estados diferentes:

| | |
|---|---|
| **Marcenaria Aurora** | 2025 encerrado e 2026 aberto — demonstrações fechadas, ECD pronta para gerar |
| **Trigo de Ouro** | 2026 em andamento, seis meses escriturados e nada encerrado |
| **Oficina Céu Azul** | recém-cadastrada, sem um lançamento — o estado de quem está começando |

Cinco usuários, senha `horizonte-demo-2026` para todos. Entre como
`ana.contadora` e depois como `bruno.contador`: **a lista de empresas muda**,
e é isso que o isolamento quer dizer. `helena.chefe` administra o escritório,
`clara.auxiliar` só deixa lançamentos em rascunho e `davi.consulta` lê sem
alterar nada.

Nenhuma das duas bases vai no repositório — os scripts as constroem. Base
pronta num repositório é binário que incha o histórico e nunca mais sai, e
envelhece calada quando o esquema muda; um script quebra no teste e avisa.

### Sem abrir o terminal

Quem só abriu o programa encontra, abaixo da pergunta *"como você vai
usar?"*, a linha **"Só quero ver como funciona"**. Ela monta o mesmo
escritório de demonstração e entra nele, e o sistema avisa com quais
usuários entrar.

A demonstração roda numa pasta à parte (`demonstracao/`) e **não responde a
pergunta do modo no lugar de ninguém**: ao clicar em *Sair da demonstração*,
a escolha reaparece intacta e a pasta de trabalho continua vazia. Enquanto
ela está aberta, uma faixa permanente no alto da tela diz que os dados são
fictícios — sem botão de fechar, porque quem reabre o sistema na semana
seguinte precisa ver isso antes de digitar qualquer coisa.

Não existe botão para converter a demonstração em base real. É o caminho
mais curto para acabar com CNPJ fictício no registro 0000 e signatário
fictício no J930, e começar do zero custa menos de um segundo.

## Para usar de verdade

> Dois manuais, com as telas: **[instalação](docs/instalacao.md)** —
> item a item, do download à cópia de segurança — e
> **[uso](docs/manual.md)** — tela a tela, do plano de contas à ECD.

**Windows** — dois cliques em `iniciar-windows.bat`.
**macOS ou Linux** — `iniciar-mac-linux.sh`, ou `python3 app.py`.

Num servidor sem interface gráfica, acrescente `--sem-navegador`.

Na primeira vez, a primeira tela pergunta **como o sistema vai ser usado**:

| | |
|---|---|
| **Empresa única** | Uma contabilidade só, nesta pasta. É o caso da escrituração interna: a empresa escritura a si mesma. |
| **Escritório de contabilidade** | Várias empresas, um cadastro de usuários, e cada usuário só alcança as empresas a que foi vinculado. |

A escolha é uma vez só, e o sistema não decide por conta própria: enquanto
ninguém escolher, nada é criado — nem base, nem usuário. Depois dela vêm, nesta
ordem, o usuário administrador, o cadastro da empresa e o plano de contas.

A base nasce com o plano referencial da Receita já carregado.

### Empresa única

Quem prefere a linha de comando, ou quer guardar a base fora da pasta do
programa:

```sh
python3 nova_empresa.py ../minha-empresa.db
python3 app.py ../minha-empresa.db
```

### Um escritório, vários clientes

Pela tela: escolher *Escritório de contabilidade*, criar o administrador, e a
partir dali **Administrar** abre o cadastro de empresas, de usuários e dos
vínculos entre os dois. Cadastrar uma empresa cria a base dela no mesmo passo.

Pela linha de comando, o que a tela faz:

```sh
python3 escritorio.py --criar
python3 escritorio.py --usuario ana --nome "Ana" --papel contador
python3 escritorio.py --empresa "Aurora" --nome "MARCENARIA AURORA LTDA"
python3 escritorio.py --vincular ana --empresa-id 1 --papel contador
python3 app.py
```

A contabilidade de cada empresa fica num arquivo separado, e nenhuma consulta
alcança dois arquivos. O isolamento é **físico**, não disciplina de
programação: não há filtro para esquecer.

## O que é preciso ter

Python 3.8 ou mais novo. **Nada além disso.**

Sem framework, sem banco de dados para instalar, sem `pip install`, sem
contêiner. O sistema é um programa Python, uma página HTML e um arquivo
SQLite. Dá para copiar numa pasta e rodar.

(A única exceção é `extrair_referencial.py`, que usa `pandas` e só roda
quando a Receita publica um leiaute novo. Quem apenas usa o sistema nunca
precisa dele.)

## Como foi construído

**1054 verificações** em 21 arquivos, sem framework de testes.

```sh
python3 testar.py            # tudo, em oito segundos
python3 testar.py acesso     # só um
python3 testar_acesso.py     # ou direto, que também diz o que conferiu
```

Todos trabalham sobre uma cópia da base de demonstração, que o próprio
repositório constrói. Rodam no primeiro minuto depois do clone, sem
configuração e sem dados de ninguém.

Dois deles cobrem o estado que mais quebra e menos se testa: o começo.
`testar_rotas.py` percorre toda rota do servidor na base recém-criada e na
base escriturada — sem empresa, sem plano, sem lançamento é exatamente o
estado em que o sistema chega a quem acabou de instalar. E
`testar_instalacao.py` sobe o servidor sobre uma pasta vazia e percorre a
instalação inteira pela rede, nos dois modos: escolher o modo, criar o
administrador, cadastrar a empresa, abrir as telas. Esse caminho cada pessoa
percorre uma vez, e nenhum outro teste passa por ele — todos os demais partem
de uma base já pronta.

As decisões que valem conhecer antes de mexer:

**Isolamento físico entre empresas.** Um arquivo por empresa. Num banco único
com coluna `empresa_id`, basta uma consulta sem o filtro para a contabilidade
de um cliente aparecer na de outro — e essa consulta é fácil de escrever e
difícil de notar. Aqui não há filtro para esquecer. `testar_escritorio_http.py`
tenta alcançar a contabilidade alheia por todos os caminhos que ocorreram:
sem vínculo, com vínculo retirado no meio da sessão, com identificador forjado
no pedido e com `../` no cadastro.

**Centavos inteiros.** Toda aritmética de valor é feita em centavos, em
inteiros. Ponto flutuante não soma dinheiro.

**A trilha de auditoria não se apaga.** Dois gatilhos no SQLite recusam
`UPDATE` e `DELETE`, e cada linha guarda o hash da anterior. Isso detecta
adulteração por fora; não a impede, e o código diz isso com todas as letras
em vez de prometer o que não cumpre.

**Vigência no plano referencial.** As 22.462 contas dos 22 perfis da Receita
têm data de início e de fim, e a amarração também. Conta que valia em 2023 e
não vale em 2026 continua certa no exercício dela.

## Livros para a Junta Comercial

Quem entrega a ECD não precisa deles: a autenticação pelo SPED dispensa
qualquer outra (IN DREI nº 82/2021, art. 2º, § 1º). Quem **não** entrega
continua tendo de autenticar o livro na Junta — e desde 2022 o livro é
**digital**: a mesma norma determina escrituração exclusivamente digital
(art. 3º) e proíbe as Juntas de receberem novos livros em papel (art. 4º).

Em *Rotinas → Livros para a Junta*, o sistema fecha o **Livro Diário** e o
**Livro Razão** do período, com termo de abertura e de encerramento nos
moldes do art. 5º, folhas numeradas e os campos de assinatura do
contabilista com CRC e do representante legal (art. 6º). Abre numa aba,
pronto para assinar digitalmente, enviar à Junta ou salvar em PDF.

A quantidade de folhas que o termo declara é **medida**, não estimada: a
própria página se pagina ao abrir e conta as folhas. Tentar prever isso no
servidor erra, porque a altura de cada linha depende de quantas vezes o
histórico quebra na largura do papel.

O número de ordem é sequencial por tipo de livro, fica registrado e não se
repete — a base recusa o segundo com o mesmo número.

> Os artigos citados foram lidos fora do sítio do DREI, cujo PDF não abre
> para leitura automática. Confira a íntegra antes de usar com um cliente, e
> confirme o formato de arquivo que a Junta do seu estado exige.

Diário, razão e balancete também saem em **CSV**, pelo botão *Baixar CSV* de
cada tela.

## Demonstrações contábeis e relatórios

Em *Rotinas → Demonstrações e relatórios*, o sistema fecha o conjunto do
exercício, calculado da escrituração:

| | |
|---|---|
| **Balanço Patrimonial** | Lei 6.404/1976, art. 176, I |
| **DRE** | art. 176, III |
| **DRA** — Resultado Abrangente | CPC 26 |
| **DMPL** | com a **DLPA** incluída, como permite o art. 186, § 2º |
| **DFC** | método direto com conciliação — CPC 03 (R2), itens 18 e 20A |
| **Notas Explicativas** | numeradas e marcadas nas peças; o texto é do contabilista |

A **DFC** sai pelo **método direto**, com a **conciliação** logo abaixo. O
CPC 03 (R2) admite os dois métodos (item 18), e sua Nota Explicativa NE2
registra que o IASB prefere e encoraja o direto; o item 20A exige a
conciliação entre o lucro líquido e o caixa das operações de quem o adota.
O sistema consegue fazer o direto porque tem as partidas: todo lançamento
que toca o caixa tem contrapartida, e é ela que diz em que atividade
aquele dinheiro se enquadra.

Para isso cada conta precisa estar classificada em **caixa, operacional,
investimento ou financiamento**. Em *Rotinas → Fluxos de caixa* o sistema
**sugere** a classificação pela natureza e pelo nome da conta, e você
confirma — a decisão não é dele. O padrão segue o item 34A: juros e
dividendos recebidos como operacionais, dividendos e JCP pagos como
financiamento; classificação diferente é permitida e a demonstração avisa
que precisa ser divulgada em nota.

Duas conferências acompanham a peça e aparecem no documento quando falham:
a variação apurada tem de chegar ao saldo de caixa do balanço, e a
conciliação tem de chegar ao mesmo caixa operacional do método direto. As
transações que **não** envolveram caixa — integralização em bens, por
exemplo — são excluídas da demonstração e divulgadas à parte, como manda o
item 43.

O documento informa também se a companhia está **dispensada** da DFC por
ter patrimônio líquido abaixo de R$ 2 milhões na data do balanço (art.
176, § 6º), com o valor apurado do próprio balanço.

### Notas explicativas, com marcador

Em *Rotinas → Notas explicativas* você escreve as notas do exercício. O
texto é seu — o sistema não escreve, não sugere e não completa. O que ele
faz é o que a mão erra: **numera em sequência e marca nas demonstrações**
as linhas a que cada nota se refere. A peça marcada ganha uma coluna
*Nota* com o número ao lado da linha; peça sem nota não ganha coluna
nenhuma.

Excluir ou mover uma nota **renumera as demais e arrasta os marcadores
junto** — sem isso, apagar a nota 4 deixaria a demonstração apontando para
a nota errada.

Os **cadastros** saem em PDF e em CSV: plano de contas, participantes,
signatários, usuários, diários, modelos, exercícios e livros emitidos.

> Os artigos foram lidos em material secundário — o Planalto não é
> alcançável do ambiente onde isto foi escrito. Confira o texto oficial
> antes de usar com um cliente, em especial o limite de R$ 2 milhões.

## O que falta

- Apoio ao e-Lalur e ao e-Lacs — demonstrativo das adições e exclusões e
  controle da Parte B entre exercícios. É a única parte da ECF digitada à
  mão: o PVA deriva os demais blocos da ECD recuperada. Planejamento em
  [ROTEIRO.md](ROTEIRO.md), Parte 4
- Arquivo completo de ECF — **não planejado, por decisão**: refaria o que o
  PVA já produz a partir da ECD, ao custo de acompanhar um leiaute que muda
  todo ano (ROTEIRO.md, 4.2 e 4.6)
- EFD ICMS-IPI (SPED Fiscal) — **fora de alcance por desenho**, e não por
  falta de tempo: ela se constrói sobre o documento fiscal, que este
  sistema não conhece (ROTEIRO.md, 4.1)
- DVA (só obriga companhia aberta — art. 176, V)
- Destinação do resultado no encerramento

## O que ainda não foi provado

Isto não é lista de defeitos conhecidos: é a lista do que ninguém verificou
ainda. Quem for testar merece saber onde o chão não foi pisado.

**A ECD nunca passou pelo PVA.** O arquivo sai com todos os blocos, os
registros foram escritos contra o Manual de Orientação e o gerador recusa o
que sabe estar errado — mas **nenhum arquivo gerado por este sistema foi
submetido ao validador da Receita**. Até que isso aconteça, "pronto para o
validador" quer dizer pronto para ser testado nele, e não aprovado por ele.
É a primeira coisa a fazer com uma base de verdade.

**O Windows rodou, uma vez.** O `iniciar-windows.bat` foi executado numa
máquina Windows pelo autor, e o sistema subiu e funcionou. É uma máquina só,
com uma instalação de Python só: já não é "nunca testado", mas também não é
"testado em Windows". As variações que costumam morder — Python da Microsoft
Store, caminho com acento ou espaço, antivírus barrando a porta — continuam
sem resposta.

**Nenhum contador além do autor usou o sistema.** Toda a conferência é
automatizada ou feita por quem o escreveu. Escrituração real, com os casos
que só aparecem no uso — lançamento complicado, correção no mês seguinte,
empresa com plano herdado —, ainda não aconteceu.

**Não há backup próprio.** A base é um arquivo SQLite: copiá-lo é o backup,
e isso funciona, mas o sistema não lembra ninguém de fazê-lo nem guarda
versões. Quem usar para valer precisa de rotina própria de cópia.

**As normas foram lidas fora das fontes primárias.** O sítio do Planalto e o
PDF do DREI não abrem do ambiente onde o sistema foi escrito. Os artigos
citados nos documentos e no código vêm de reproduções que conferem entre si,
e estão indicados onde aparecem. Confira na fonte oficial antes de usar com
um cliente.

## A dívida

O nome **Fiel Contábil** e a ideia de um cão contador vêm do projeto
homônimo da **APOENA Soluções em Software Livre Ltda.**, de autoria de
**Guilherme Lacerda** e **Claudimir Zavalik**.

O *Guia de Utilização* do projeto original conta a origem: ele começou em
**2003**, da necessidade do **Sindicato dos Bancários de Porto Alegre e
Região** de informatizar a contabilidade com ferramentas livres — e o
próprio sindicato arcou com o custo da primeira versão. Depois vieram a
Associação Software Livre .ORG, a APCEF-RS e a Federação dos Bancários do
RS. O `ChangeLog` do código marca a versão **1.0 em 01/03/2004** e a **2.4
em 21/08/2006**; há ainda uma entrada 2.5, de 19/03/2007, embora o arquivo
`VERSION` do último instantâneo preservado continue marcando 2.4.

**Aquele projeto não era livre no sentido que este é.** Apesar do nome da
empresa, o FIEL de 2003 saiu sob **Creative Commons BY-NC-SA 2.0 BR** — o
cabeçalho do próprio sistema declara isso em `cwCabec.php`, e o manual de
instalação é explícito: *"Você não pode, em hipótese alguma: fazer uso
comercial do produto."* Uma licença com cláusula não comercial impede o
escritório de contabilidade de usar o sistema para atender clientes, que é
precisamente o uso a que ele se destinava.

Este sistema é **AGPL-3.0**, que permite o uso comercial e exige em troca
que quem o serve pela rede ofereça o código. **A licença deste repositório
alcança apenas o código novo**; o material de 2003, preservado na tag,
permanece sob a licença que seus autores lhe deram.

O código daquele projeto está preservado neste mesmo repositório, na tag
[`v2.4-apoena`](../../tree/v2.4-apoena), que aponta para o commit `3e3ab9c`
— o último antes da reescrita. Para tê-lo de volta na íntegra:

```sh
git checkout v2.4-apoena
```

Este é outro sistema. Nenhuma linha daquele código foi reaproveitada — o
Fiel original é PHP 4 com PostgreSQL, e o mundo que ele atendia não existe
mais. Mas a arquitetura dele acertou coisas que vinte anos depois continuam
certas, e que estão aqui:

- os **três níveis** — escritório, empresas, usuários — com o vínculo
  usuário × empresa decidindo o que cada um alcança
- a **natureza admitida** declarada na conta, em vez de descoberta no saldo
- o **rastreio do encerramento** marcado na própria partida
- a separação entre quem **lança** e quem **libera**

O que mudou foi *como* o isolamento é garantido, e é a diferença entre
confiar que ninguém erra e não dar a ninguém a chance de errar.

O mascote também mudou de raça: o fox terrier do FIEL original virou um vira-lata
caramelo de guarda-livros, de viseira, manguitos e lápis atrás da orelha.
A pasta [`marca/`](marca/) tem os arquivos e o porquê de cada escolha.

## Licença

**GNU Affero General Public License, versão 3.**

A AGPL, e não a GPL, porque este sistema roda como servidor: um escritório
pode hospedá-lo e atender clientes sem nunca distribuir o programa, e a GPL
comum não alcança esse caso. Com a AGPL, quem serve o sistema pela rede tem
de oferecer o código, inclusive modificado. É o que faz "contabilidade livre"
valer na prática.

## Aviso

Software livre, oferecido sem garantia. A responsabilidade pela escrituração,
pelas demonstrações e pelo que for transmitido ao fisco é de quem assina —
o contador e o representante legal da empresa.

Confira os arquivos no validador oficial antes de transmitir.
