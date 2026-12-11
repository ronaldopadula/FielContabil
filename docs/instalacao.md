# Manual de instalação

Fiel Contábil roda no seu computador. Não há nuvem, não há conta para criar,
não há mensalidade e nada é enviado para lugar nenhum: a contabilidade fica
num arquivo, na sua máquina, e você faz o que quiser com ele.

Este manual leva da pasta baixada até a primeira tela do sistema funcionando.

---

## Índice

1. [O que é preciso ter](#1-o-que-é-preciso-ter)
2. [Baixar o sistema](#2-baixar-o-sistema)
3. [Windows](#3-windows)
4. [macOS](#4-macos)
5. [Linux](#5-linux)
6. [Escolher como o sistema vai ser usado](#6-escolher-como-o-sistema-vai-ser-usado)
7. [Criar o primeiro usuário](#7-criar-o-primeiro-usuário)
8. [Modo empresa única: cadastrar a empresa](#8-modo-empresa-única-cadastrar-a-empresa)
9. [Modo escritório: cadastrar empresas e usuários](#9-modo-escritório-cadastrar-empresas-e-usuários)
10. [Onde ficam os arquivos](#10-onde-ficam-os-arquivos)
11. [Cópia de segurança](#11-cópia-de-segurança)
12. [Instalar num servidor da rede](#12-instalar-num-servidor-da-rede)
13. [Quando alguma coisa não funciona](#13-quando-alguma-coisa-não-funciona)

---

## 1. O que é preciso ter

**Python 3.8 ou mais novo. Só isso.**

Sem banco de dados para instalar, sem servidor web, sem `pip install`, sem
contêiner. O sistema é um programa Python, uma página HTML e um arquivo
SQLite.

| Sistema | Como está o Python |
|---|---|
| **Windows** | Normalmente não vem. O instalador do sistema procura em vários lugares e avisa se não achar. Baixe em [python.org](https://www.python.org/downloads/) e **marque "Add Python to PATH"** na primeira tela do instalador. |
| **macOS** | Vem instalado. Abra o Terminal e digite `python3 --version` para confirmar. |
| **Linux** | Vem instalado em praticamente toda distribuição. Confirme com `python3 --version`. |

Navegador: qualquer um atual — Firefox, Chrome, Edge, Safari.

> **Não precisa de internet para usar.** A internet só é necessária para
> baixar o programa e, depois, para transmitir a ECD à Receita pelo PVA,
> que é outro programa.

---

## 2. Baixar o sistema

No repositório, use o botão **Code → Download ZIP**, ou, se tiver o Git:

```sh
git clone https://github.com/ronaldopadula/fielcontabil.git
```

Descompacte onde quiser guardar a contabilidade. Dica: **não** descompacte
dentro de Downloads ou da Área de Trabalho — escolha uma pasta que você não
vá limpar por engano, como `Documentos\Contabilidade`.

A pasta tem esta cara:

```
fiel-contabil/
├── app.py                    o programa
├── interface.html            a tela
├── iniciar-windows.bat       atalho do Windows
├── iniciar-mac-linux.sh      atalho do macOS e do Linux
├── tabelas/                  o plano referencial da Receita
├── docs/                     estes manuais
└── ... os demais arquivos do sistema
```

---

## 3. Windows

**Dê dois cliques em `iniciar-windows.bat`.**

Uma janela preta abre e fica aberta — ela é o sistema rodando. Logo em
seguida o navegador abre sozinho no endereço `http://127.0.0.1:8765`.

> A janela preta **precisa ficar aberta** enquanto você usa o sistema.
> Fechá-la é como desligar o programa. Para encerrar, feche a janela ou
> pressione `Ctrl+C` nela.

Se o Windows exibir um aviso de segurança ("O Windows protegeu o computador"),
clique em **Mais informações → Executar assim mesmo**. O aviso aparece porque
o arquivo veio da internet, não porque haja algo errado com ele.

Se aparecer a mensagem de que o Python não foi encontrado, instale-o pelo
[python.org](https://www.python.org/downloads/) marcando **"Add Python to
PATH"**, e dê dois cliques de novo.

---

## 4. macOS

Abra o **Terminal**, vá até a pasta e execute:

```sh
cd ~/Documentos/fiel-contabil
./iniciar-mac-linux.sh
```

Se o macOS recusar com "permissão negada", dê permissão de execução uma vez:

```sh
chmod +x iniciar-mac-linux.sh
```

Se preferir não usar o atalho:

```sh
python3 app.py
```

O navegador abre sozinho. Para encerrar, pressione `Ctrl+C` no Terminal.

---

## 5. Linux

```sh
cd ~/fiel-contabil
./iniciar-mac-linux.sh
```

ou, diretamente:

```sh
python3 app.py
```

Num servidor sem interface gráfica, acrescente `--sem-navegador` para o
sistema não tentar abrir um navegador que não existe:

```sh
python3 app.py --sem-navegador
```

---

## 6. Escolher como o sistema vai ser usado

Na primeira vez, antes de qualquer outra coisa, o sistema pergunta:

![Tela de escolha do modo](telas/inst-01-escolha-modo.png)

| Escolha | Quando |
|---|---|
| **Empresa única** | Uma contabilidade só, nesta pasta. É o caso de quem escritura a própria empresa. |
| **Escritório de contabilidade** | Várias empresas, um cadastro de usuários, e a contabilidade de cada cliente num arquivo próprio. Cada usuário alcança apenas as empresas a que foi vinculado. |

**Esta escolha é feita uma vez** e define onde a contabilidade fica guardada.
Não existe botão para converter um modo no outro depois — isso seria mover
contabilidade de lugar, e o sistema não faz isso por conta própria. O que dá
para fazer é começar como empresa única e, mais tarde, criar um escritório
numa pasta separada.

### Só quero ver como funciona

A linha abaixo das duas opções abre um **escritório de demonstração** com
três empresas inventadas e escrituração pronta. Ele roda numa pasta à parte
(`demonstracao/`), nada do que você fizer lá entra na sua contabilidade, e
**esta pergunta continua esperando quando você sair**.

Enquanto a demonstração está aberta, uma faixa no alto da tela avisa que os
dados são fictícios. Ela não fecha — é proposital.

---

## 7. Criar o primeiro usuário

Feita a escolha, o sistema pede o primeiro usuário. Ele será o
**administrador**:

![Primeiro acesso](telas/inst-02-primeiro-acesso.png)

| Campo | O que pôr |
|---|---|
| **Usuário** | Como você vai entrar. Sem espaços, algo curto: `ana.contadora`, `jose`. |
| **Nome** | Seu nome completo. É ele que aparece na trilha de auditoria de cada lançamento. |
| **CPF** | Opcional aqui, mas útil: identifica quem escriturou. |
| **CRC** | Para contabilista. Aparece nos termos dos livros. |
| **Senha** | No mínimo 10 caracteres. Escolha algo que você não use em outro lugar. |

![Primeiro acesso preenchido](telas/inst-03-primeiro-acesso-preenchido.png)

> **Guarde esta senha.** Não há "esqueci minha senha" por e-mail: o sistema
> não tem seu e-mail nem servidor para enviá-lo. Quem perde a senha do único
> administrador precisa de outro administrador para redefini-la — por isso
> vale criar um segundo administrador assim que possível.

Enquanto não houver usuário, o sistema recusa qualquer operação. Depois do
primeiro criado, essa porta se fecha: novos usuários passam a ser criados de
dentro, por quem tem permissão.

---

## 8. Modo empresa única: cadastrar a empresa

Criado o usuário, o sistema leva direto ao **cadastro da empresa** — porque
sem ele a ECD não sai:

![Cadastro da empresa](telas/uso-03-cadastro-empresa.png)

Preencha ao menos o que o registro 0000 da ECD exige:

| Campo | Observação |
|---|---|
| **CNPJ** | Só os números. O sistema confere os dígitos verificadores. |
| **Razão social** | Como aparece na ECD, não o nome fantasia. |
| **Natureza jurídica** | Quatro dígitos, da tabela do IBGE. Ex.: `2062` para sociedade empresária limitada. |
| **CNAE fiscal** | Sete dígitos. |
| **Município e UF** | O município vai com o **código do IBGE**, de sete dígitos. |
| **NIRE** | O número de identificação do registro na Junta. |
| **Arquivamento na Junta** | Número e data do arquivamento dos atos constitutivos. Vai no termo de abertura dos livros — **não é o NIRE**. |

![Cadastro preenchido](telas/uso-04-cadastro-preenchido.png)

Depois do cadastro vem o **plano de contas**. Veja o
[manual do usuário](manual.md#3-plano-de-contas).

---

## 9. Modo escritório: cadastrar empresas e usuários

No modo escritório, o administrador cai num seletor vazio — ainda não há
empresa nenhuma:

![Seletor sem empresas](telas/inst-04-seletor-vazio.png)

Clique em **Administrar** para abrir a tela do escritório:

![Escritório vazio](telas/inst-05-escritorio-vazio.png)

### Cadastrar uma empresa

**Nova empresa** abre o formulário. O apelido é o rótulo que aparece nas
listas; o arquivo é onde a contabilidade dela vai morar:

![Nova empresa](telas/inst-06-nova-empresa.png)

Ao salvar, o sistema **cadastra a empresa e cria a base dela no mesmo passo**.
As duas coisas andam juntas — uma empresa cadastrada apontando para um
arquivo que não existe daria um erro sem solução para quem tentasse abri-la.

![Empresa cadastrada](telas/inst-07-empresa-cadastrada.png)

### Cadastrar usuários e dar acesso

Na aba **Usuários e acessos** ficam as pessoas e os vínculos:

![Usuários do escritório](telas/inst-08-usuarios.png)

| Papel | O que alcança |
|---|---|
| **Administrador** | Tudo, inclusive usuários e configuração. Alcança todas as empresas, porque é quem as cadastra. |
| **Contador** | A escrituração inteira: lança, escritura, estorna, encerra e gera a ECD. Não administra usuários. |
| **Auxiliar** | Digita lançamentos e os deixa em rascunho, para o contador conferir. Não altera o plano de contas. |
| **Consulta** | Somente leitura. Serve para conselho fiscal, auditoria e controle interno. |

Depois de criar o usuário, **vincule-o às empresas** que ele deve alcançar.
Sem vínculo, o usuário entra no sistema e não vê empresa nenhuma — o que é o
comportamento correto, não um defeito.

> **Os usuários são do escritório, não da empresa.** A tela *Acesso e
> assinatura* de dentro de uma empresa não cadastra usuários nesse modo: um
> usuário criado ali nunca conseguiria entrar, porque o login é conferido
> contra o cadastro central.

---

## 10. Onde ficam os arquivos

### Modo empresa única

```
fiel-contabil/
├── contabilidade.db          ← TODA a sua contabilidade está aqui
└── arquivos-gerados/         ECD, CSV e páginas de consulta
```

### Modo escritório

```
fiel-contabil/
├── escritorio.db             usuários, empresas e vínculos
├── empresas/
│   ├── aurora.db             ← a contabilidade de cada cliente,
│   ├── trigo-de-ouro.db        num arquivo próprio
│   └── ceu-azul.db
└── arquivos-gerados/
```

**Uma empresa, um arquivo.** Não é detalhe de implementação: é o que garante
que a contabilidade de um cliente não apareça na de outro. Nenhuma consulta
do sistema alcança dois arquivos.

### Guardar a contabilidade noutro lugar

Para apontar o sistema a uma pasta diferente da do programa:

```sh
python3 app.py /caminho/da/pasta          # uma pasta de dados
python3 app.py ../minha-empresa.db        # um arquivo específico
```

---

## 11. Cópia de segurança

**O sistema não faz backup sozinho.** Isso é responsabilidade sua, e é
simples: a contabilidade é um arquivo.

Com o sistema **fechado**, copie:

- modo empresa única: o arquivo `contabilidade.db`
- modo escritório: o arquivo `escritorio.db` **e** a pasta `empresas/` inteira

Guarde a cópia em outro disco ou serviço. Uma cópia no mesmo computador não
protege de disco queimado nem de roubo.

> Copiar com o sistema aberto costuma funcionar, mas pode capturar o arquivo
> no meio de uma gravação. Feche antes.

Para restaurar, basta pôr o arquivo de volta no lugar.

---

## 12. Instalar num servidor da rede

Para o escritório inteiro usar a mesma instalação, rode num computador que
fique ligado:

```sh
SISTEMA_DADOS=/var/fielcontabil python3 app.py --sem-navegador
```

| Variável | Para que serve |
|---|---|
| `SISTEMA_DADOS` | Pasta onde a contabilidade fica. |
| `PORTA` | Porta do servidor. O padrão é 8765. |
| `ATRAS_DE_PROXY` | `1` quando houver proxy reverso na frente (nginx, Apache). Só então o sistema acredita no cabeçalho de origem. |

**O sistema não traz HTTPS.** Numa rede local isso costuma bastar; exposto à
internet, **não basta** — ponha um proxy reverso com certificado na frente, e
só então ligue `ATRAS_DE_PROXY=1`.

---

## 13. Quando alguma coisa não funciona

**"Python não foi encontrado"** — instale pelo [python.org](https://www.python.org/downloads/)
e marque *Add Python to PATH*. No Windows, feche e reabra a janela depois de
instalar.

**O navegador não abriu sozinho** — abra à mão em `http://127.0.0.1:8765`.

**"Endereço já em uso"** — outro programa ocupa a porta 8765, ou o sistema já
está rodando noutra janela. Use outra porta: `PORTA=8080 python3 app.py`.

**A janela preta fechou sozinha** — houve erro no arranque. Abra o Prompt de
Comando, vá até a pasta e rode `python app.py` para ver a mensagem.

**Esqueci a senha do administrador** — se houver outro administrador, ele
redefine em *Acesso e assinatura*. Se não houver, a senha não é recuperável:
é guardada com PBKDF2, que não tem volta. Por isso crie um segundo
administrador cedo.

**A tela abre em branco** — provavelmente o arquivo `interface.html` não está
junto do `app.py`. Os dois precisam estar na mesma pasta.

---

Dúvidas de uso, tela por tela, no **[manual do usuário](manual.md)**.
