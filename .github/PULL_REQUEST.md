Substitui o conteúdo do ramo principal pelo sistema novo, escrito do zero.

O FIEL Contábil de 2003 — PHP 4 com PostgreSQL, da APOENA Soluções em
Software Livre — está preservado na tag [`v2.4-apoena`](../../tree/v2.4-apoena)
e no ramo `apoena-2003`, empurrados antes deste PR. Nada daquele código foi
reaproveitado.

## O que entra

Escrituração contábil completa em Python e SQLite, sem dependência externa
nenhuma:

- plano de contas amarrado ao plano referencial da Receita, com vigência por
  conta (22.462 contas em 22 perfis)
- lançamentos em partidas dobradas, com rascunho, estorno e modelos
- razão, balancete e diário em qualquer período
- balanço, DRE e mutações do patrimônio líquido calculadas da escrituração —
  as mesmas que vão para o bloco J da ECD
- encerramento do exercício com apuração do resultado e abertura do seguinte
- geração da ECD, com todos os blocos
- usuários e papéis, com trilha de auditoria imutável e encadeada por hash
- escolha do modo na primeira tela: **empresa única**, para a escrituração
  interna, ou **escritório**, com um cadastro de usuários e a contabilidade de
  cada cliente em arquivo próprio
- tela de administração do escritório: empresas, usuários e os vínculos entre
  os dois, com a base da empresa nascendo junto com o cadastro

## Como conferir

```sh
python3 exemplo.py                        # uma empresa fictícia escriturada
python3 app.py exemplo.db                 # usuário ana.contadora

python3 exemplo_escritorio.py             # um escritório com três empresas
python3 app.py demonstracao-escritorio    # senha horizonte-demo-2026

python3 testar.py                         # 752 verificações, ~11 segundos
```

No escritório de demonstração, entrar como `ana.contadora` e depois como
`bruno.contador` devolve listas de empresas diferentes — é o isolamento
visto de dentro, e é mais rápido de conferir do que ler o código que o
garante. As três empresas estão em estados diferentes de propósito: uma
encerrada, uma em andamento e uma recém-cadastrada sem lançamento.

A suíte roda num clone limpo, sem configuração e sem dados de ninguém. O
caminho de quem acabou de instalar — baixar, descompactar, abrir, escolher o
modo, criar o administrador, cadastrar a empresa — foi percorrido de ponta a
ponta num navegador de verdade, e dois testes guardam esse estado contra
regressão: `testar_instalacao.py` sobe o servidor sobre uma pasta vazia e
percorre a instalação pela rede nos dois modos, e `testar_rotas.py` percorre
toda rota na base recém-criada.

## O que herdou do projeto de 2003

A arquitetura de três níveis — escritório, empresas, usuários, com o vínculo
usuário × empresa decidindo o que cada um alcança — e o nome. O que mudou foi
*como* o isolamento é garantido: cada empresa é um arquivo, e nenhuma consulta
alcança dois arquivos. Não há filtro para esquecer.

Crédito a **Guilherme Lacerda** e **Claudimir Zavalik** no README.

## Licença

AGPL-3.0, e não GPL, porque o sistema roda como servidor: um escritório pode
hospedá-lo e atender clientes sem nunca distribuir o programa, e a GPL comum
não alcança esse caso.

## Antes de mesclar

- [ ] conferir o `LICENSE` contra https://www.gnu.org/licenses/agpl-3.0.txt
      (o arquivo veio de um espelho; título, data, as 17 seções e a seção 13
      *Remote Network Interaction* foram verificados, mas a fonte oficial é
      a do gnu.org)
- [ ] a aba *Files changed* não traz nenhum `.db`, `.html` gerado ou
      `arquivos-gerados/`
- [ ] a tag `v2.4-apoena` já está no repositório

## O que ainda falta no sistema

- ECF — blocos C, E, J, K, L, M e N
- DFC, DVA e notas explicativas
- destinação do resultado no encerramento
