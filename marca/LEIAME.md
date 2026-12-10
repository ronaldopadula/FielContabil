# A marca

O nome **Fiel Contábil** e a ideia de um cão contador vêm do projeto de mesmo
nome da APOENA Soluções em Software Livre, de Guilherme Lacerda e Claudimir
Zavalik, publicado em 2003. Este projeto é outro: nenhuma linha daquele código
foi reaproveitada, e o mascote é um desenho novo, de outra raça.

A dívida é de inspiração, e está creditada no README do repositório.

## O mascote

Um **vira-lata caramelo de guarda-livros**: viseira verde, manguitos nos
braços, lápis atrás da orelha e o livro-razão aberto ao lado.

O caramelo não é escolha decorativa. É o cão que todo brasileiro reconhece sem
precisar de legenda, e as orelhas dele — uma em pé e uma caída — dão de graça
a assimetria de que um ícone precisa para continuar legível a 16 pixels.

O disco atrás dele é a **tinta** do sistema, não o âmbar: caramelo sobre âmbar
são a mesma família de matiz e empastam. O âmbar continua sendo a cor da marca
em todo o resto.

---

## Os arquivos

| arquivo | o que é | onde se usa |
|---|---|---|
| `mascote.svg` | o caramelo, limpo | interface, peças pequenas |
| `mascote-livro.svg` | o caramelo com o livro-razão | tela de entrada, capa, impresso |
| `wordmark.svg` | FIEL CONTÁBIL em contornos | cabeçalhos, documentos |
| `wordmark-branco.svg` | o mesmo, de uma cor só | fundo escuro, impressão em preto |
| `assinatura.svg` | CONTABILIDADE LIVRE | sob a marca |
| `marca.svg` | conjunto horizontal | cabeçalho de página, e-mail |
| `marca-vertical.svg` | conjunto empilhado | capa, cartaz, perfil |
| `icone.svg` | o ícone | favicon, aba, barra de tarefas |

Os dois primeiros são **desenhados à mão** e são a fonte de tudo. O ícone
também: ele não é a marca reduzida (ver abaixo). O resto é montagem.

## Como regerar

```sh
python3 gerar_wordmark.py    # as letras viram contornos
python3 gerar_marca.py       # monta os conjuntos
python3 aplicar.py           # leva tudo para dentro de interface.html
```

O `aplicar.py` existe porque o mascote, o ícone e o favicon ficam **embutidos**
em `interface.html` — o sistema é uma página só, e um `.svg` à parte seria mais
um arquivo para se perder na instalação. Embutir à mão significaria lembrar de
três lugares; o script falha alto se algum dos três não for encontrado.

`gerar_wordmark.py` precisa de `fontTools` e da **Inter** instalada
(`/usr/share/fonts/opentype/inter`). A Inter está sob a SIL Open Font
License, que permite expressamente converter e embutir os glifos assim.

Não edite `wordmark.svg`, `marca.svg` nem `marca-vertical.svg` à mão: eles
são saída. Edite o mascote, ou o script, e rode de novo.

## As cores

Cada cor de marca existe em **duas versões, com papéis que não se trocam**.
Usar uma no lugar da outra é o jeito mais rápido de produzir uma tela
ilegível.

| | preenchimento | texto |
|---|---|---|
| âmbar | `#EFB01C` — 1,9:1 em papel, **8,2:1** sobre a tinta | `#8A5E0F` — 5,7:1 em papel |
| verde | `#5E8F38` — a viseira | `#4E7C2E` — 5,0:1 em papel |
| verde em fundo escuro | — | `#8CC05C` — 7,3:1 sobre a tinta |
| tinta | `#16233A` | o mesmo, 15,7:1 |
| caramelo | `#CE8438` — o pelo | — |
| caramelo claro | `#F2DCB6` — focinho, peito, patas | — |
| traço do mascote | `#2B1D12` | — |

Os originais do Fiel eram `#FFCC00` e `#669900`, do conjunto "web-safe" de
2003. O amarelo dá 1,5:1 sobre branco — não serve para texto em lugar
nenhum — e o verde-limão briga com o que estiver ao lado. A estrutura das
duas cores ficou; a profundidade mudou.

Na interface os nomes são `--ambar`, `--latao` (o âmbar de texto),
`--verde`, `--verde-txt` e `--verde-marca`.

## Regras de uso

**O mascote só aparece na entrada.** Dentro do sistema ele some. Uma
contabilidade aberta não é lugar de personagem, é lugar de número.

**O ícone não é a marca reduzida.** É outro desenho, sem contorno nenhum.
Contorno é a primeira coisa que morre quando a arte encolhe: a 16px uma
linha de 2px vira meio pixel e empasta o que está perto. O ícone tem cinco
formas cheias e nada mais.

**A assimetria das orelhas não é enfeite.** Duas orelhas iguais numa cabeça
redonda leem como urso ou panda, não como cão. Uma em pé e uma caída leem como
caramelo — e continuam lendo a 16px, onde todo o resto some.

**O que não se mexe**, porque é o que faz reconhecer: o pelo caramelo com o
focinho e o peito claros, a orelha em pé de um lado e caída do outro, a viseira
verde, o lápis atrás da orelha e a postura sentada de frente.

**A assinatura é "contabilidade livre"**, não mais "software livre para
sindicatos". O sistema escritura qualquer empresa, e prometer menos do que
se faz também é erro de marca.
