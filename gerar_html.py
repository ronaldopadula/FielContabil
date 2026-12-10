#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gera a versao autonoma: um unico arquivo .html com a escrituracao embutida,
que abre direto no navegador sem Python, sem servidor e sem internet.

Reaproveita o estilo e as telas de interface.html, trocando apenas a camada
que busca os dados: em vez de chamar o servidor, consulta a base em memoria.
"""
import json, os, re, sqlite3, sys, unicodedata

BASE = os.path.dirname(os.path.abspath(__file__))
FONTE = os.path.join(BASE, 'interface.html')

# A base a embutir e o nome do arquivo saem da linha de comando; o titulo sai
# do cadastro da propria empresa, ja que e ela que a pagina vai mostrar.
DB = os.path.abspath(next((a for a in sys.argv[1:] if not a.startswith('-')),
                          os.path.join(BASE, 'contabilidade.db')))


def nome_da_empresa(cx):
    try:
        r = cx.execute('SELECT nome FROM empresa LIMIT 1').fetchone()
        return (r[0] or '').strip() if r else ''
    except sqlite3.OperationalError:
        return ''


def arquivo_saida(nome):
    """Escrituracao-<empresa>.html, sem acento nem espaco no nome."""
    limpo = ''.join(c for c in unicodedata.normalize('NFD', nome or '')
                    if unicodedata.category(c) != 'Mn')
    limpo = re.sub(r'[^A-Za-z0-9]+', '-', limpo).strip('-')[:40] or 'empresa'
    return os.path.join(os.path.dirname(DB), f'Escrituracao-{limpo}.html')


def centavos(v):
    return int(round((v or 0) * 100))


def monta_dados():
    cx = sqlite3.connect(DB)
    cx.row_factory = sqlite3.Row

    contas = [[r['codigo'], r['descricao'], r['tipo'], r['nivel'], r['cod_sup'],
               r['natureza'], r['referencial']]
              for r in cx.execute('SELECT * FROM conta ORDER BY codigo')]

    ltex, lidx = [], {}

    def lintern(s):
        s = s or ''
        if s not in lidx:
            lidx[s] = len(ltex)
            ltex.append(s)
        return lidx[s]

    lanc = [[r['id'], r['ano'], r['num_ecd'], r['data'], centavos(r['valor']),
             r['ind_lcto'], r['numero'], r['diario'], r['referencia'],
             lintern(r['historico']), r['situacao']]
            for r in cx.execute('SELECT * FROM lancamento ORDER BY id')]

    # textos repetem muito: guarda-se um dicionario e so o indice em cada partida
    textos, idx = [], {}

    def intern(s):
        s = s or ''
        if s not in idx:
            idx[s] = len(textos)
            textos.append(s)
        return idx[s]

    part = [[r['id'], r['lancamento_id'], r['data'], r['conta'],
             centavos(r['debito']), centavos(r['credito']),
             intern(r['texto_ecd']), intern(r['referencia']), intern(r['parceiro'])]
            for r in cx.execute('SELECT * FROM partida ORDER BY id')]

    dtex, didx = [], {}

    def dintern(s):
        s = s or ''
        if s not in didx:
            didx[s] = len(dtex)
            dtex.append(s)
        return didx[s]

    dem = [[r['ano'], r['tipo'], r['dt_ini'], r['dt_fim'], r['ordem'], r['cod_agl'],
            r['ind_cod_agl'], r['nivel'], r['cod_agl_sup'], r['grupo'],
            dintern(r['descricao']), centavos(r['vl_ini']), r['dc_ini'],
            centavos(r['vl_fim']), r['dc_fim']]
           for r in cx.execute("""SELECT * FROM demonstracao
                                  ORDER BY ano, tipo, dt_fim,
                                           COALESCE(ordem, 999999), cod_agl""")]

    abertura = [[r['exercicio'], r['conta'], centavos(r['valor'])]
                for r in cx.execute('SELECT * FROM saldo_abertura ORDER BY exercicio, conta')]

    # Um registro por exercício, com nome e CNPJ do cadastro da empresa e as
    # contagens apuradas dos próprios lançamentos.
    e = cx.execute('SELECT nome, cnpj FROM empresa WHERE id = 1').fetchone()
    nome, cnpj = (e['nome'], e['cnpj']) if e else ('', '')
    emp = []
    for r in cx.execute('SELECT ano, dt_ini, dt_fim FROM exercicio '
                        ' ORDER BY ano'):
        n = cx.execute(
            "SELECT COUNT(*) l, (SELECT COUNT(*) FROM partida WHERE ano = ?) p,"
            "       (SELECT COALESCE(SUM(debito),0) FROM partida WHERE ano = ?) m"
            "  FROM lancamento WHERE ano = ? AND situacao <> 'Cancelado'",
            (r['ano'], r['ano'], r['ano'])).fetchone()
        emp.append([r['ano'], cnpj, nome, r['dt_ini'], r['dt_fim'],
                    n['l'], n['p'], centavos(n['m'])])
    cx.close()

    return {'contas': contas, 'lanc': lanc, 'ltxt': ltex, 'part': part,
            'txt': textos, 'dem': dem, 'dtxt': dtex, 'emp': emp,
            'abertura': abertura}


# --------------------------------------------------------------- motor local
MOTOR = r"""
/* ---------------------------------------------------------------------------
   Motor de consulta local. Reproduz, no navegador, as mesmas respostas que o
   servidor devolvia — de modo que as telas nao precisam saber a diferenca.
   Os valores circulam em centavos (inteiros) para nao acumular erro de ponto
   flutuante, e so viram reais na saida.
   --------------------------------------------------------------------------- */
const CT = {}, ORD = {};
D.contas.forEach(([codigo,descricao,tipo,nivel,sup,natureza,referencial])=>{
  CT[codigo] = {codigo,descricao,tipo,nivel,cod_sup:sup,natureza,referencial};
  ORD[codigo] = codigo.split('.').map(s=>s.padStart(4,'0')).join('.');
});
const COD_ORD = Object.keys(CT).sort((a,b)=>ORD[a]<ORD[b]?-1:ORD[a]>ORD[b]?1:0);

const LANC = new Map();
D.lanc.forEach(([id,ano,num_ecd,data,valor,ind_lcto,numero,diario,referencia,h,situacao])=>
  LANC.set(id,{id,ano,num_ecd,data,valor,ind_lcto,numero,diario,referencia,
               historico:D.ltxt[h]||'', situacao, n_part:0}));

const PART = D.part.map(([id,lanc,data,conta,debito,credito,t,rf,pa])=>{
  const l = LANC.get(lanc); if(l) l.n_part++;
  return {id,lanc,data,conta,debito,credito, texto_ecd:D.txt[t]||'',
          referencia:D.txt[rf]||'', parceiro:D.txt[pa]||''};
});
const POR_LANC = new Map();
PART.forEach(p=>{ if(!POR_LANC.has(p.lanc)) POR_LANC.set(p.lanc,[]); POR_LANC.get(p.lanc).push(p); });

/* esta versao e so de consulta: nao ha onde gravar com seguranca */
const enviar = async () => ({erro: 'Esta é a versão de consulta. '
  + 'Para escriturar, use o sistema completo, que grava no seu computador.'});
let CFG = {exercicio_aberto: 2026}, DIARIOS = [];
async function recarregaConfig(){
  const r = document.getElementById('rodape');
  if(r) r.textContent = 'Versão de consulta, sem escrituração.';
}

/* Sem servidor nao ha sessao, e pedir senha aqui nao protegeria nada: os dados
   estao dentro do proprio arquivo, que quem o tem ja pode abrir num editor.
   Entao a versao autonoma entra direto, com permissao de consulta e nada mais
   — que e exatamente o que ela sabe fazer. */
/* O período dos exercícios e o exercício de trabalho saem dos dados
   embutidos, como na versão com servidor saem do cadastro. */
let EXERCICIOS = D.emp.map(([ano,,,dt_ini,dt_fim]) =>
  ({ano, dt_ini, dt_fim, situacao:'encerrado'}));
let PERIODO = EXERCICIOS.length
  ? {de: EXERCICIOS[0].dt_ini, ate: EXERCICIOS[EXERCICIOS.length-1].dt_fim}
  : {de:'', ate:''};
/* Nesta versão não há exercício aberto: o que interessa ao leitor é o último
   com movimento, não um ano futuro ainda vazio. */
const exAberto = () => {
  const com = D.emp.filter(([,,,,,lanc]) => lanc > 0);
  const x = com.length ? com[com.length-1] : null;
  return x ? {de:x[3], ate:x[4]} : PERIODO;
};

let EU = {login:'consulta', nome:'Consulta', papel:'consulta'};
let PODE = ['consultar'], PAPEIS = {consulta:{nome:'Consulta',
  descricao:'Somente leitura.', permite:['consultar']}}, OPERACOES = {};
const podeFazer = op => PODE.includes(op);
async function carregaSessao(){ return {instalado:true, usuario:EU}; }
function aplicaPermissoes(){
  document.querySelectorAll('[data-exige]').forEach(el=>{
    el.hidden = !podeFazer(el.dataset.exige);
  });
}
async function abrir(){ aplicaPermissoes(); await recarregaConfig(); render(); }

const R = c => c/100;                                   /* centavos -> reais */
const sob = (conta, cod) => conta === cod || conta.startsWith(cod + '.');
const sem = s => (s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();

/* saldos de abertura por exercicio, para o exercicio nao arrastar o anterior */
const ABERTURA = {};
(D.abertura||[]).forEach(([ex,conta,v])=>{
  (ABERTURA[ex] = ABERTURA[ex] || {})[conta] = v;
});

/* saldo anterior, debitos, creditos e saldo final de toda a arvore */
function consolidar(ate, de){
  de = de || '0000-01-01';
  const base = new Map();
  for(const p of PART){
    if(p.data > ate) continue;
    let b = base.get(p.conta);
    if(!b){ b = {ant:0,deb:0,cre:0}; base.set(p.conta,b); }
    if(p.data < de) b.ant += p.debito - p.credito;
    else { b.deb += p.debito; b.cre += p.credito; }
  }
  const ano = parseInt((de !== '0000-01-01' ? de : ate).slice(0,4), 10);
  const ab = ABERTURA[ano];
  if(ab){
    /* o exercicio com abertura parte dela, nao do acumulado de tudo */
    const corte = ano + '-01-01';
    for(const p of PART){
      if(p.data >= corte) continue;
      const b = base.get(p.conta);
      if(b) b.ant -= (p.debito - p.credito);
    }
    for(const [conta,v] of Object.entries(ab)){
      let b = base.get(conta);
      if(!b){ b = {ant:0,deb:0,cre:0}; base.set(conta,b); }
      b.ant += v;
    }
  }

  const acc = {};
  for(const c of COD_ORD) acc[c] = {ant:0,deb:0,cre:0,fim:0,mov:false};
  for(const [cod,v] of base){
    const partes = cod.split('.');
    for(let i=partes.length;i>0;i--){
      const k = partes.slice(0,i).join('.'), a = acc[k];
      if(a){ a.ant+=v.ant; a.deb+=v.deb; a.cre+=v.cre; }
    }
    if(acc[cod]) acc[cod].mov = true;
  }
  for(const c in acc) acc[c].fim = acc[c].ant + acc[c].deb - acc[c].cre;
  return acc;
}

const EP = {
  resumo(){
    const acum = {};
    const exercicios = D.emp.map(([ano,cnpj,nome,dt_ini,dt_fim,ql,qp,mov])=>{
      const fim = ano+'-12-31';
      let ativo=0, passivo=0, pl=0;
      for(const p of PART){
        if(p.data > fim) continue;
        const d = p.debito - p.credito;
        if(p.conta[0]==='1') ativo += d;
        else if(sob(p.conta,'2.01')||sob(p.conta,'2.02')) passivo -= d;
        else if(sob(p.conta,'2.03')) pl -= d;
      }
      return {ano,nome,cnpj,dt_ini,dt_fim,lancamentos:ql,partidas:qp,
              movimento:R(mov), ativo:R(ativo), passivo:R(passivo), pl:R(pl)};
    });
    const datas = PART.map(p=>p.data).sort();
    const diarios = {};
    for(const l of LANC.values())
      if(l.situacao!=='Cancelado') diarios[l.diario] = (diarios[l.diario]||0)+1;
    return {exercicios,
      totais:{l:[...LANC.values()].filter(l=>l.situacao!=='Cancelado').length,
              p:PART.length, c:COD_ORD.length, a:datas[0], b:datas[datas.length-1]},
      diarios:Object.entries(diarios).map(([diario,n])=>({diario,n})).sort((x,y)=>y.n-x.n)};
  },

  contas(){
    const n = {};
    for(const p of PART) n[p.conta] = (n[p.conta]||0)+1;
    return {contas: COD_ORD.map(c=>({codigo:c, descricao:CT[c].descricao,
                                     tipo:CT[c].tipo, nivel:CT[c].nivel, n:n[c]||0}))};
  },

  plano(p){
    const ate = p.ate||PERIODO.ate, acc = consolidar(ate);
    const contas = [];
    for(const cod of COD_ORD){
      const c = CT[cod], a = acc[cod];
      if(p.movimentadas==='1' && !a.fim && !a.deb && !a.cre) continue;
      contas.push({codigo:cod, descricao:c.descricao, tipo:c.tipo, nivel:c.nivel,
                   sup:c.cod_sup, natureza:c.natureza, referencial:c.referencial,
                   saldo:R(a.fim), deb:R(a.deb), cre:R(a.cre)});
    }
    return {ate, contas};
  },

  balancete(p){
    /* sem datas pedidas, o ultimo exercicio com movimento */
    const ex = exAberto();
    const de=p.de||ex.de, ate=p.ate||ex.ate;
    const nivel = parseInt(p.nivel||'9',10), soMov = (p.movimentadas||'1')==='1';
    const acc = consolidar(ate, de), linhas = [];
    for(const cod of COD_ORD){
      const c = CT[cod], a = acc[cod];
      if(c.nivel > nivel) continue;
      if(soMov && !a.ant && !a.deb && !a.cre) continue;
      linhas.push({codigo:cod, descricao:c.descricao, tipo:c.tipo, nivel:c.nivel,
                   ant:R(a.ant), deb:R(a.deb), cre:R(a.cre), fim:R(a.fim)});
    }
    const tot = {ant:0,deb:0,cre:0,fim:0};
    for(const cod of COD_ORD) if(CT[cod].nivel===1)
      for(const k in tot) tot[k] += acc[cod][k];
    for(const k in tot) tot[k] = R(tot[k]);
    return {de, ate, linhas, totais:tot};
  },

  razao(p){
    const cod=(p.conta||'').trim(), de=p.de||PERIODO.de, ate=p.ate||PERIODO.ate;
    if(!cod) return {erro:'informe a conta'};
    const anoR = parseInt(de.slice(0,4), 10);
    const abR = ABERTURA[anoR];
    const corteR = abR ? anoR + '-01-01' : '0000-01-01';
    let ant = 0;
    const sel = [];
    for(const x of PART){
      if(!sob(x.conta,cod)) continue;
      if(x.data < de){ if(x.data >= corteR) ant += x.debito - x.credito; }
      else if(x.data <= ate) sel.push(x);
    }
    if(abR) for(const [conta,v] of Object.entries(abR)) if(sob(conta,cod)) ant += v;
    sel.sort((a,b)=> a.data<b.data?-1 : a.data>b.data?1
                   : (LANC.get(a.lanc).num_ecd||0)-(LANC.get(b.lanc).num_ecd||0) || a.id-b.id);
    let saldo = ant;
    const linhas = sel.map(x=>{
      saldo += x.debito - x.credito;
      const l = LANC.get(x.lanc);
      return {id:x.id, data:x.data, conta:x.conta,
              conta_nome:(CT[x.conta]||{}).descricao||'',
              debito:R(x.debito), credito:R(x.credito),
              historico:l.historico, texto_ecd:x.texto_ecd, referencia:x.referencia,
              parceiro:x.parceiro, diario:l.diario, numero:l.numero,
              num_ecd:l.num_ecd, lanc_id:l.id, saldo:R(saldo)};
    });
    return {conta: CT[cod]||{codigo:cod,descricao:'',tipo:'A'}, de, ate,
            saldo_anterior:R(ant), saldo_final:R(saldo), linhas};
  },

  diario(p){
    const de=p.de||PERIODO.de, ate=p.ate||PERIODO.ate;
    const conta=(p.conta||'').trim(), texto=sem((p.q||'').trim());
    const diario=p.diario||'';
    const livro = (p.vista||'lista') === 'livro';
    const por = livro ? 20 : 60;          /* no livro cada lancamento ocupa mais espaco */
    const pagina = Math.max(1, parseInt(p.pagina||'1',10));
    let vmin = NaN;
    if((p.vmin||'').trim()) vmin = parseFloat(String(p.vmin).replace(/\./g,'').replace(',','.'))*100;

    let itens = [...LANC.values()].filter(l=>{
      if(l.data < de || l.data > ate) return false;
      if(diario && l.diario !== diario) return false;
      if(!isNaN(vmin) && l.valor < vmin) return false;
      const ps = POR_LANC.get(l.id) || [];
      if(conta && !ps.some(x=>sob(x.conta,conta))) return false;
      if(texto){
        const alvo = sem(l.referencia) + ' ' + sem(l.historico) + ' ' +
                     ps.map(x=>sem(x.texto_ecd)+' '+sem(x.referencia)+' '+
                                sem(x.parceiro)).join(' ');
        if(!alvo.includes(texto)) return false;
      }
      return true;
    });
    itens.sort((a,b)=> a.data<b.data?-1 : a.data>b.data?1
                     : (a.num_ecd||0)-(b.num_ecd||0) || a.id-b.id);
    const total = itens.length;
    const pag = itens.slice((pagina-1)*por, pagina*por).map(l=>{
      const o = {...l, valor:R(l.valor)};
      if(livro) o.partidas = (POR_LANC.get(l.id)||[]).slice()
        .sort((a,b)=> b.debito-a.debito || a.id-b.id)
        .map(x=>({conta:x.conta, conta_nome:(CT[x.conta]||{}).descricao||'',
                  debito:R(x.debito), credito:R(x.credito), texto_ecd:x.texto_ecd}));
      return o;
    });
    return {total, pagina, por_pagina:por, itens:pag};
  },

  lancamento(p){
    const l = LANC.get(parseInt(p.id,10));
    if(!l) return {erro:'lancamento nao encontrado'};
    const partidas = (POR_LANC.get(l.id)||[]).slice()
      .sort((a,b)=> b.debito-a.debito || a.id-b.id)
      .map(x=>({...x, debito:R(x.debito), credito:R(x.credito),
                conta_nome:(CT[x.conta]||{}).descricao||''}));
    return {lancamento:{...l, valor:R(l.valor)}, partidas};
  },

  demonstracao(p){
    const tipo = p.tipo||'BP';
    const doTipo = D.dem.filter(r=>r[1]===tipo);
    const anos = [...new Set(doTipo.map(r=>r[0]))].sort();
    /* sem ano pedido, o ultimo que a base tem -- nao um ano escrito aqui */
    const ano = parseInt(p.ano || anos[anos.length-1] || CFG.exercicio_aberto, 10);
    const doAno = doTipo.filter(r=>r[0]===ano);
    const periodos = [...new Set(doAno.map(r=>r[3]))].sort();
    const dt = p.periodo || periodos[periodos.length-1] || '';
    let linhas = doAno.filter(r=>r[3]===dt).map(r=>({
      ano:r[0], tipo:r[1], dt_ini:r[2], dt_fim:r[3], ordem:r[4], cod_agl:r[5],
      ind_cod_agl:r[6], nivel:r[7], cod_agl_sup:r[8], grupo:r[9],
      descricao:D.dtxt[r[10]]||'', vl_ini:R(r[11]), dc_ini:r[12],
      vl_fim:R(r[13]), dc_fim:r[14]}));
    if(p.movimentadas==='1') linhas = linhas.filter(l=>l.vl_ini||l.vl_fim);
    /* nesta versão não há recálculo: o que está aqui são as demonstrações
       como foram transmitidas, embutidas no arquivo */
    const de = linhas.length ? linhas[0].dt_ini : '';
    return {tipo, nome:{BP:'Balanço Patrimonial',
              DRE:'Demonstração do Resultado do Exercício',
              DMPL:'Demonstração das Mutações do Patrimônio Líquido'}[tipo],
            ano, periodo:dt, de, periodos, anos, linhas,
            transmitida:true, somente_transmitida:true, equacao:{}};
  },

  busca(p){
    const t = sem((p.q||'').trim());
    if(t.length < 3) return {itens:[], total:0, aviso:'informe ao menos 3 caracteres'};
    const achados = [];
    for(const x of PART){
      const l = LANC.get(x.lanc);
      const alvo = sem(x.texto_ecd)+' '+sem(x.referencia)+' '+sem(x.parceiro)+' '+
                   sem(l.referencia)+' '+sem(l.historico)+' '+
                   x.conta+' '+sem((CT[x.conta]||{}).descricao);
      if(alvo.includes(t)) achados.push({x,l});
      }
    achados.sort((a,b)=> a.x.data<b.x.data?1:a.x.data>b.x.data?-1:0);
    return {total:achados.length,
      itens: achados.slice(0,300).map(({x,l})=>({
        id:x.id, data:x.data, conta:x.conta,
        conta_nome:(CT[x.conta]||{}).descricao||'',
        debito:R(x.debito), credito:R(x.credito),
        historico:l.historico, texto_ecd:x.texto_ecd, referencia:x.referencia,
        parceiro:x.parceiro, diario:l.diario, numero:l.numero, lanc_id:l.id}))};
  }
};

const api = async (rota, p={}) => EP[rota] ? EP[rota](p) : {erro:'rota desconhecida'};

/* exportacao: gera o CSV no proprio navegador */
function baixar(tipo, par){
  const virg = v => typeof v === 'number' ? v.toFixed(2).replace('.',',') : (v??'');
  const cel = v => { const s = virg(v);
    return (String(s).includes(';')||String(s).includes('"'))
      ? '"'+String(s).replace(/"/g,'""')+'"' : s; };
  let cab, linhas;
  if(tipo === 'balancete'){
    const d = EP.balancete(par);
    cab = ['Conta','Descricao','Tipo','Saldo anterior','Debitos','Creditos','Saldo final'];
    linhas = d.linhas.map(l=>[l.codigo,l.descricao,l.tipo,l.ant,l.deb,l.cre,l.fim]);
  } else {
    const d = EP.razao(par);
    cab = ['Data','Lancamento','Conta','Descricao','Referencia','Historico',
           'Debito','Credito','Saldo'];
    linhas = d.linhas.map(l=>[l.data,l.numero,l.conta,l.conta_nome,l.referencia,
                              l.historico,l.debito,l.credito,l.saldo]);
  }
  const txt = cab.join(';')+'\r\n'+linhas.map(l=>l.map(cel).join(';')).join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['﻿'+txt], {type:'text/csv;charset=utf-8'}));
  a.download = tipo+'.csv'; a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href), 2000);
}
"""


def corta(texto, padrao, oque):
    """Remove um trecho e reclama se nao achou.

    O gerador recorta a interface do sistema para a versao autonoma. Se uma
    dessas marcas mudar de nome na interface e o recorte falhar em silencio, a
    pagina sai quebrada e so se descobre abrindo. Entao falha alto.
    """
    novo, n = re.subn(padrao, '', texto, flags=re.S)
    if not n:
        raise SystemExit(f'gerar_html: nao encontrei "{oque}" na interface. '
                         'A interface mudou e este recorte precisa ser '
                         'atualizado.')
    return novo


def troca(texto, de, para, oque):
    if de not in texto:
        raise SystemExit(f'gerar_html: nao encontrei "{oque}" na interface. '
                         'A interface mudou e este recorte precisa ser '
                         'atualizado.')
    return texto.replace(de, para)


def main():
    fonte = open(FONTE, encoding='utf-8').read()

    # a versao autonoma nao tem onde gravar: as telas de escrita saem do menu
    SO_CONSULTA = '''
/* nesta versao o sistema e so de consulta */
nav a[href="#/escriturar"], nav a[href="#/modelos"], nav a[href="#/rotinas"],
nav a[href="#/acesso"], nav a[href="#/empresa"],
nav a[href="#/participantes"]{display:none}
#porta{display:none !important}
.eu{display:none}
'''
    estilo = re.search(r'<style>(.*?)</style>', fonte, re.S).group(1) + SO_CONSULTA
    corpo = re.search(r'<body>(.*?)<script>', fonte, re.S).group(1)
    script = re.search(r'<script>(.*?)</script>\s*</body>', fonte, re.S).group(1)

    # Retira do script tudo que falava com o servidor; o motor local substitui.
    # A ORDEM IMPORTA: o bloco de sessão vai até a linha do CFG, então ele sai
    # antes de essa linha ser removida — do contrário a regex não acha onde
    # parar e leva o resto do arquivo junto.
    script = corta(script, r"/\* =+ sessão e permissões \*/.*?(?=let CFG = )",
                   'bloco de sessão')
    script = re.sub(r"^const api = .*$", '', script, flags=re.M)
    script = re.sub(r"function baixar\(tipo, par\)\{.*?\n\}", '', script, flags=re.S)
    script = re.sub(r"/\* escrita: .*?\n\}\n", '', script, flags=re.S)       # enviar()
    script = re.sub(r"^let CFG = .*$", '', script, flags=re.M)
    script = re.sub(r"async function recarregaConfig\(\)\{.*?\n\}", '', script, flags=re.S)
    script = corta(script,
                   r"/\* Esconde da tela.*?\nfunction aplicaPermissoes\(\)\{.*?\n\}",
                   'aplicaPermissoes')
    script = corta(script, r"async function abrir\(\)\{.*?\n\}", 'abrir')
    # as telas de empresa e de acesso dependem do servidor; saem inteiras.
    # A de empresa é cortada primeiro porque o seu fim é o começo da outra.
    script = corta(script, r"/\* =+ Empresa \*/.*?(?=/\* =+ Participantes)",
                   'tela da empresa')
    script = corta(script,
                   r"/\* =+ Participantes \*/.*?(?=/\* =+ Acesso e assinatura)",
                   'tela de participantes')
    script = corta(script, r"/\* =+ Acesso e assinatura \*/.*?(?=const ROTAS =)",
                   'tela de acesso')
    script = troca(script, 'empresa:vEmpresa, participantes:vParticipantes,\n'
                           '               acesso:vAcesso};', '};',
                   'rotas de empresa, participantes e acesso')
    # a aba do plano referencial e a amarracao tambem consultam o servidor
    script = corta(script, r"async function abaReferencial\(p\)\{.*?\n\}",
                   'aba do plano referencial')
    script = troca(script, "referencial:'Plano referencial', ",
                   '', 'aba referencial no menu')
    script = troca(script,
                   "  else if(aba==='referencial') await abaReferencial();\n",
                   '', 'desvio para a aba referencial')
    script = corta(script, r"/\* -+ amarração ao plano referencial -+ \*/.*?"
                           r"\nfunction limpaRef\(\)\{.*?\n\}", 'amarração')
    script = troca(script, "  if(podeFazer('amarrar')) montaRef(codigo, c);\n"
                           "  else $('#c-ref-area').hidden = true;\n",
                   '', 'chamada da amarração')

    if not os.path.exists(DB):
        raise SystemExit(
            f'Base nao encontrada: {DB}\n\n'
            'Passe o arquivo:  python3 gerar_html.py ../minha-empresa.db')
    cx = sqlite3.connect(DB)
    titulo = nome_da_empresa(cx) or 'Escrituracao'
    cx.close()
    saida = arquivo_saida(titulo)

    dados = monta_dados()
    payload = json.dumps(dados, ensure_ascii=False, separators=(',', ':'))

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Escrituração {titulo}</title>
<style>{estilo}</style>
</head>
<body>{corpo}
<script id="dados" type="application/json">{payload}</script>
<script>
const D = JSON.parse(document.getElementById('dados').textContent);
{MOTOR}
{script}
</script>
</body>
</html>
"""
    with open(saida, 'w', encoding='utf-8') as fh:
        fh.write(html)

    kb = os.path.getsize(saida) / 1024
    print(f'Gerado: {saida}')
    print(f'Tamanho: {kb:,.0f} KB')
    print(f'Partidas embutidas: {len(dados["part"]):,}')
    print(f'Textos no dicionario: {len(dados["txt"]):,}')


if __name__ == '__main__':
    main()
