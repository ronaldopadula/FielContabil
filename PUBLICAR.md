# Antes do primeiro push

Lista curta, na ordem. O primeiro item é o único que não dá para desfazer.

O destino é o repositório **`ronaldopadula/fielcontabil`**, que já existe e
hoje guarda o PHP de 2003. O sistema novo passa a ser o ramo principal, e o
código antigo fica preservado numa tag — assim há um só endereço com o nome
Fiel Contábil, a história não se perde, e quem chega vê o sistema de hoje.

---

## 1. Conferir que nenhuma base entrou

O Git guarda histórico. Um arquivo empurrado por engano e apagado no commit
seguinte **continua recuperável** por quem souber procurar. A conferência é
antes, não depois.

```sh
git status --short          # leia linha por linha
```

Nenhuma destas pode aparecer:

- `*.db`, `*.db-wal`, `*.db-shm` — qualquer base, inclusive `exemplo.db`
- `Escrituracao-*.html` — a versão autônoma, com os dados embutidos
- `arquivos-gerados/` — ECDs e CSVs já emitidos
- `Manual-de-uso.*` — refazer com a empresa fictícia antes de publicar

O `.gitignore` cobre todos. Esta conferência existe porque `.gitignore` não
alcança arquivo que já estava rastreado.

Apareceu alguma? **Pare**, tire do índice com `git rm --cached <arquivo>` e
confira de novo.

## 2. A licença

O `LICENSE` já vem no pacote, com o texto da AGPL-3.0 — 34.527 bytes, as 17
seções na ordem e a seção 13 *Remote Network Interaction*, que é a cláusula
que distingue a AGPL da GPL.

Ele **não veio do gnu.org**, que esta rede não alcança, e sim de um espelho.
Foi conferido contra a GPL-3 oficial instalada no sistema: as diferenças
ficam exatamente onde devem ficar, no preâmbulo e nas seções 13 a 17. Ainda
assim, a fonte oficial é https://www.gnu.org/licenses/agpl-3.0.txt — baixe e
compare antes de mesclar, que leva dez segundos:

```sh
curl -sS -o /tmp/agpl.txt https://www.gnu.org/licenses/agpl-3.0.txt
diff /tmp/agpl.txt LICENSE && echo "idêntico"
```

O README já declara a AGPL-3.0 e o `app.py` já exibe o aviso legal ao subir,
que é o que a própria licença exige de um programa servido pela rede.

## 3. Preservar o projeto de 2003

No clone do repositório, **antes de trocar qualquer coisa**:

```sh
git clone https://github.com/ronaldopadula/fielcontabil.git
cd fielcontabil

git tag -a v2.4-apoena -m "FIEL Contábil 2.4 — APOENA Soluções em Software Livre, 2003

Autoria: Guilherme Lacerda e Claudimir Zavalik.
PHP 4 + PostgreSQL, feito para a contabilidade de sindicatos.

Preservado exatamente como estava. O sistema novo, escrito do zero,
segue no ramo principal e credita este projeto no README."

git branch apoena-2003
git push origin v2.4-apoena apoena-2003
```

A tag e o ramo vão **primeiro**, e são empurrados primeiro. Feito isso, nada
do que vier depois apaga o que estava lá.

## 4. O ramo com o sistema novo

```sh
git checkout -b sistema-novo

# tira tudo do ramo, menos o .git
git rm -r --quiet .

# põe o sistema novo (o tar.gz desta conversa)
tar -xzf ~/Downloads/fiel-contabil.tar.gz -C .

git add -A
git status --short          # conferir de novo (passo 1)
```

Nenhum `.db` pode aparecer. O `.gitignore` já vem no pacote.

## 5. O commit e o pull request

```sh
git commit -m "Fiel Contábil: sistema novo, escrito do zero

Escrituração contábil completa em Python e SQLite, sem dependências
externas: plano de contas amarrado ao referencial da Receita,
lançamentos em partidas dobradas, razão, balancete, diário,
demonstrações calculadas da escrituração, encerramento do exercício e
geração da ECD. Serve a empresa única e a escritório com vários
clientes, com isolamento físico entre as contabilidades. 752
verificações em 17 arquivos de teste.

Nenhuma linha do FIEL Contábil de 2003 foi reaproveitada — aquele era
PHP 4 com PostgreSQL. O que veio dele foi a arquitetura de três níveis
e o nome, com crédito a Guilherme Lacerda e Claudimir Zavalik, da
APOENA Soluções em Software Livre. O código deles está preservado na
tag v2.4-apoena.

Licenciado sob a AGPL-3.0."

git push -u origin sistema-novo
gh pr create --base main --head sistema-novo \
  --title "Sistema novo, escrito do zero" \
  --body-file .github/PULL_REQUEST.md
```

Ou abra o PR pela interface do GitHub, com o texto de
`.github/PULL_REQUEST.md`.

**O PR é a última conferência antes de o ramo principal mudar.** Olhe a aba
*Files changed* e confirme que nenhum `.db` entrou e que o `LICENSE` está lá.

## 6. Ajustar o repositório no GitHub

- Descrição: *Escrituração contábil completa, em software livre. Do lançamento
  à ECD, sem depender de nuvem de ninguém.*
- Tópicos: `contabilidade`, `sped`, `ecd`, `escrituracao`, `python`,
  `sqlite`, `brasil`, `software-livre`
- Release a partir da tag `v2.4-apoena`, marcada como versão antiga, para
  quem procurar o projeto original encontrar

## 7. Avisar os autores do projeto original

O crédito está no README e o código deles está preservado na tag. Um e-mail
ao Guilherme e ao Claudimir dizendo que o nome foi retomado é o que fecha o
assunto — e custa cinco linhas.

## 8. Depois, com calma

- Registrar a marca no INPI
- Refazer o manual de uso com a Marcenaria Aurora no lugar dos dados reais
- ECF, DFC e DVA

---

## O que ficou fora, e onde está

A reconstrução da escrituração da empresa real — o ETL dos arquivos SPED, os
scripts de migração daquela base, o que veio do Odoo, e os dois testes de
ouro que confrontavam o recalculado com o transmitido — ficou num
repositório separado, fora deste. São ferramentas de um caso específico:
não servem a mais ninguém e carregam dados de um cliente.

Duas coisas voltaram de lá para o produto, porque eram dele desde sempre:

- **o esquema da base**, que morava dentro daquele ETL e agora é `esquema.py`
- **o gerador da versão autônoma**, que gerava um arquivo com o nome de uma
  empresa fixa e agora serve qualquer base: `python3 gerar_html.py minha.db`

E a suíte de testes deixou de depender daquela base: todos trabalham sobre
uma cópia da base de demonstração, que o repositório constrói sozinho.
