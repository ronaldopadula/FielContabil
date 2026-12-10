#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A folha: o que todo documento impresso do sistema tem em comum.

Livro Diário, Livro Razão, demonstrações contábeis e relatórios de cadastro
saem no mesmo papel -- mesma folha A4, mesma numeração, mesmo bloco de
assinatura, mesmo paginador. Isto existe para que haja UM lugar onde essas
decisões moram: duplicado, o estilo diverge, e a divergência aparece quando
alguém compara dois documentos do mesmo sistema lado a lado.

A PAGINAÇÃO ACONTECE NO NAVEGADOR, e não aqui. O termo de abertura de um
livro declara quantas folhas ele tem, e esse número precisa ser o número de
páginas que saem impressas. Prever isso no servidor não funciona: a altura
de cada linha depende de quantas vezes o texto quebra na largura da coluna,
o que depende da fonte, do corpo e da largura do papel. Então o servidor
entrega os blocos e um script que, ao abrir o documento, mede cada bloco de
verdade, monta as folhas até encher, numera e escreve o total onde for
preciso. É medido, não estimado.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)


def texto(v):
    return (v or '').strip()


def data_br(iso):
    return f'{iso[8:10]}/{iso[5:7]}/{iso[:4]}' if len(iso or '') == 10 else ''


def esc(v):
    return (str(v or '').replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def doc(v):
    """CPF ou CNPJ formatado, pelo tamanho. Documento sem pontuação num
    termo assinado parece dado bruto de sistema, e não é."""
    d = ''.join(c for c in (v or '') if c.isdigit())
    if len(d) == 11:
        return f'CPF {d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}'
    if len(d) == 14:
        return f'CNPJ {d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}'
    return f'Documento {esc(v)}' if v else ''


def cnpj(v):
    d = ''.join(c for c in (v or '') if c.isdigit())
    return (f'{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}'
            if len(d) == 14 else (v or ''))


def assinaturas(assinantes):
    """Um bloco de assinatura por signatário, com CRC quando houver."""
    blocos = []
    for a in assinantes:
        linha2 = []
        if texto(a['documento']):
            linha2.append(doc(a['documento']))
        if texto(a['crc']):
            crc = a['crc']
            if texto(a['crc_uf']):
                crc = f"{a['crc_uf']}-{crc}"
            if texto(a['crc_seq']):
                crc = f"{crc}/{a['crc_seq']}"
            linha2.append(f'CRC {esc(crc)}')
        blocos.append(f'''
      <div class="assina">
        <div class="risco"></div>
        <div class="quem">{esc(a['nome'])}</div>
        <div class="papel">{esc(a['qualificacao'] or '')}</div>
        <div class="papel">{' &middot; '.join(linha2)}</div>
      </div>''')
    return '\n'.join(blocos)


ESTILO = """
:root{ --tinta:#111; --linha:#999; }
*{box-sizing:border-box}
body{font:11pt/1.4 Georgia,'Times New Roman',serif; color:var(--tinta);
     margin:0; background:#F2F3F5}
.folha{background:#fff; width:210mm; height:297mm; margin:10mm auto;
       padding:18mm 16mm; box-shadow:0 1px 6px rgba(0,0,0,.18);
       position:relative; overflow:hidden}
.cabecalho{font-size:9pt; border-bottom:1px solid var(--linha);
           padding-bottom:5px; margin-bottom:14px}
h1{font-size:15pt; text-align:center; margin:0 0 20px; letter-spacing:.04em;
   text-transform:uppercase}
.livro-tit{font-size:12pt; margin:0 0 12px}
.conta-tit{font-size:11pt; margin:16px 0 5px; page-break-after:avoid}
dl{margin:0 0 18px}
dt{font-size:9pt; text-transform:uppercase; letter-spacing:.05em;
   color:#555; margin-top:9px}
dd{margin:1px 0 0}
.nota{margin:16px 0 0}
.local{margin:26px 0 30px}
table{width:100%; border-collapse:collapse; font-size:10pt}
/* Cada lançamento é uma tabela própria, então as colunas só se alinham
   entre lançamentos se as larguras forem fixas. Sem isto, cada lançamento
   calcula a sua largura e o livro sai com as colunas dançando de um para
   o outro. */
.lanc{margin-bottom:9px; page-break-inside:avoid; table-layout:fixed}
.lanc td:nth-child(1){width:23mm}
.lanc td:nth-child(2){width:34mm}
.lanc td:nth-child(4),.lanc td:nth-child(5){width:27mm}
.razao{table-layout:fixed}
.razao th:nth-child(1),.razao td:nth-child(1){width:19mm}
.razao th:nth-child(2),.razao td:nth-child(2){width:33mm}
.razao th:nth-child(4),.razao td:nth-child(4),
.razao th:nth-child(5),.razao td:nth-child(5),
.razao th:nth-child(6),.razao td:nth-child(6){width:24mm}
.colunas{display:flex; font-size:8.5pt; text-transform:uppercase;
  letter-spacing:.04em; color:#555; border-bottom:1px solid var(--linha);
  padding-bottom:3px; margin-bottom:6px}
.colunas span:nth-child(1){width:23mm}
.colunas span:nth-child(2){width:34mm}
.colunas span:nth-child(3){flex:1}
.colunas span:nth-child(4),.colunas span:nth-child(5){
  width:27mm; text-align:right}
.lanc-cab td{border-top:1px solid var(--linha); padding-top:3px}
.hist td{font-size:9.5pt; padding-bottom:4px}
td,th{padding:2px 4px; vertical-align:top}
th{font-size:9pt; text-transform:uppercase; letter-spacing:.04em;
   border-bottom:1px solid var(--linha); text-align:left}
.val{text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap}
.cod,.num,.dt{font-family:'Courier New',monospace; font-size:9.5pt;
              white-space:nowrap}
.ant td,.fim td{border-top:1px solid var(--linha); font-weight:bold}
.razao{margin-bottom:14px}
.rodape{position:absolute; bottom:10mm; right:16mm; font-size:9pt;
        color:#555}
.corpo{overflow:hidden}
#blocos[hidden]{display:none}
.cont{font-weight:normal; font-size:9pt; color:#555}
.assina{margin-top:30px; width:72mm; page-break-inside:avoid}
.risco{border-top:1px solid var(--tinta); margin-bottom:4px}
.quem{font-weight:bold}
.papel{font-size:9pt; color:#444}
/* A folha impressa é a MESMA da tela: mesma altura, mesmas margens,
   mesmo recorte. Foi assim que a contagem passou a bater -- enquanto a
   impressão usava padding próprio, o conteúdo medido na tela não cabia na
   página e cada folha virava duas, com três páginas de diferença no total
   que o termo de abertura declarava. */
@page{ size:A4; margin:0 }
@media print{
  body{background:#fff}
  .folha{margin:0; box-shadow:none; page-break-after:always}
  .folha:last-child{page-break-after:auto}
}
"""


# O script que pagina o documento quando ele abre. Mede cada bloco na
# largura e na fonte reais, enche uma folha de cada vez e, no fim, escreve
# o total nos dois termos. Nada aqui estima: tudo é medido.


PAGINA = r"""
(function(){
  var FOLHA = null;                 // altura util de uma folha, em px
  var origem = document.getElementById('blocos');
  var cab = origem.getAttribute('data-cabecalho');
  var COLUNAS = origem.getAttribute('data-colunas') || '';
  // As folhas entram no corpo, entre os dois termos. Dentro de um <div>
  // que as envolvesse, o navegador acrescentava paginas em branco na
  // impressao -- tres, no primeiro livro que isto gerou.
  var fim = document.querySelectorAll('section.folha.termo');
  fim = fim[fim.length - 1];

  function novaFolha(){
    var s = document.createElement('section');
    s.className = 'folha';
    s.innerHTML = '<div class="cabecalho">' + cab + '</div>'
                + (COLUNAS || '')
                + '<div class="corpo"></div>'
                + '<div class="rodape"></div>';
    document.body.insertBefore(s, fim);
    if(FOLHA === null){
      // a altura util e a da folha menos o que cabecalho e rodape ocupam
      var cs = getComputedStyle(s);
      FOLHA = s.clientHeight - parseFloat(cs.paddingTop)
              - parseFloat(cs.paddingBottom)
              - s.querySelector('.cabecalho').offsetHeight
              - 26;               // o rodape e uma folga de seguranca
    }
    return s;
  }

  var blocos = Array.prototype.slice.call(origem.children);
  var folha = novaFolha(), corpo = folha.querySelector('.corpo');

  blocos.forEach(function(b){
    corpo.appendChild(b);
    if(corpo.offsetHeight <= FOLHA) return;
    // nao coube: tenta sozinho numa folha nova
    corpo.removeChild(b);
    if(corpo.children.length === 0){
      // bloco maior que a folha inteira: parte linha a linha, repetindo o
      // cabecalho da conta com "(continuacao)", como num livro encadernado
      partir(b);
      folha = novaFolha(); corpo = folha.querySelector('.corpo');
      return;
    }
    folha = novaFolha(); corpo = folha.querySelector('.corpo');
    corpo.appendChild(b);
    if(corpo.offsetHeight > FOLHA){ corpo.removeChild(b); partir(b);
      folha = novaFolha(); corpo = folha.querySelector('.corpo'); }
  });

  function partir(b){
    var tabela = b.querySelector('table');
    var linhas = Array.prototype.slice.call(tabela.querySelector('tbody').rows);
    var titulo = b.querySelector('h2');
    var i = 0;
    while(i < linhas.length){
      var pedaco = b.cloneNode(false);
      if(titulo){
        var t = titulo.cloneNode(true);
        if(i > 0) t.innerHTML += ' <span class="cont">(continuacao)</span>';
        pedaco.appendChild(t);
      }
      var tb = tabela.cloneNode(false);
      var th = tabela.querySelector('thead');
      if(th) tb.appendChild(th.cloneNode(true));
      var corpoTab = document.createElement('tbody');
      tb.appendChild(corpoTab); pedaco.appendChild(tb);
      corpo.appendChild(pedaco);
      while(i < linhas.length){
        corpoTab.appendChild(linhas[i]);
        if(corpo.offsetHeight > FOLHA){
          if(corpoTab.rows.length === 1){ i++; break; }   // linha gigante
          corpoTab.removeChild(corpoTab.lastChild);
          break;
        }
        i++;
      }
      if(i < linhas.length){
        folha = novaFolha(); corpo = folha.querySelector('.corpo');
      }
    }
  }

  origem.parentNode.removeChild(origem);

  // Folha sem conteudo nenhum nao e folha: o empacotamento pode abrir uma
  // para o bloco seguinte e terminar sem usa-la. Numerar uma folha em
  // branco faria o termo declarar uma folha que nao existe no papel.
  var vazias = document.querySelectorAll('.folha .corpo');
  for(var v = 0; v < vazias.length; v++){
    if(vazias[v].children.length === 0)
      vazias[v].parentNode.parentNode.removeChild(vazias[v].parentNode);
  }

  // numeracao: os dois termos contam como folhas do mesmo instrumento
  var folhas = document.querySelectorAll('.folha');
  var total = folhas.length;
  for(var i = 0; i < total; i++){
    var r = folhas[i].querySelector('.rodape');
    if(!r){ r = document.createElement('div'); r.className = 'rodape';
            folhas[i].appendChild(r); }
    r.textContent = 'Folha ' + (i + 1) + ' de ' + total;
  }
  // Classe propria, com prefixo js-, porque isto SOBRESCREVE o conteudo do
  // elemento. Quando se chamava '.total', uma linha de total de tabela --
  // "Resultado abrangente do exercicio" -- virava o numero de folhas, e a
  // demonstracao saia com uma linha substituida por "4".
  var alvos = document.querySelectorAll('.js-total-folhas');
  for(var j = 0; j < alvos.length; j++) alvos[j].textContent = total;
  document.title = document.title + ' (' + total + ' folhas)';
  window.FOLHAS_DO_LIVRO = total;      // a tela do sistema lê daqui
})();
"""
