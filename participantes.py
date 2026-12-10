#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Participantes: os registros 0150 e 0180 da ECD.

Participante NAO e cliente nem fornecedor. O manual da ECD e explicito:

    "Somente devem ser informados os participantes com os quais a empresa
    tenha um dos relacionamentos constantes em tabela especifica do Sped. A
    grande maioria dos clientes e fornecedores das empresas nao preenche os
    requisitos para ser incluida nos registros 0150."

E um cadastro de PARTES RELACIONADAS -- controladora, controlada, coligada,
vinculada, entidade em pais com tributacao favorecida. E assim que a Receita
cruza operacoes entre partes ligadas: preco de transferencia, juros com
vinculadas, subcapitalizacao.

Sao dois registros encadeados:

    0150   quem e: nome, CNPJ ou CPF, pais, UF, municipio
    0180   qual o vinculo e desde quando (um participante pode ter varios)

E cada partida do lancamento pode apontar para um participante no campo
COD_PART do I250 -- so pode apontar para quem esta nesta tabela, e so quando
houver relacionamento vigente na data da partida, que e o que o PVA confere.

Fonte: Manual de Orientacao da ECD -- registros 0150, 0180 e I250, campo 09.
Quando a Receita publica leiaute novo, e no manual que se confere o que
mudou nesses registros.
"""
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from empresa import UF_IBGE, cnpj_valido, so_digitos
from escrituracao import ErroEscrituracao, agora, config, registrar
from usuarios import cpf_valido

# Tabela de Codigos de Participacao do Participante, campo 02 do 0180,
# transcrita do manual da ECD.
RELACIONAMENTOS = [
    ('01', 'Matriz no exterior', True),
    ('02', 'Filial, inclusive agência ou dependência, no exterior', True),
    ('03', 'Coligada, inclusive equiparada', False),
    ('04', 'Controladora', False),
    ('05', 'Controlada (exceto subsidiária integral)', False),
    ('06', 'Subsidiária integral', False),
    ('07', 'Controlada em conjunto', False),
    ('08', 'Entidade de Propósito Específico (conforme definição da CVM)',
     False),
    ('09', 'Participante do conglomerado, conforme norma específica do órgão '
           'regulador, exceto as que se enquadrem nos tipos precedentes',
     False),
    ('10', 'Vinculadas (Art. 23 da Lei 9.430/96), exceto as que se enquadrem '
           'nos tipos precedentes', False),
    ('11', 'Localizada em país com tributação favorecida (Art. 24 da Lei '
           '9.430/96), exceto as que se enquadrem nos tipos precedentes',
     True),
]
COD_REL = {c: d for c, d, _ in RELACIONAMENTOS}
# o terceiro elemento marca o relacionamento que pressupoe o exterior
SO_EXTERIOR = {c for c, _, ex in RELACIONAMENTOS if ex}

BRASIL = '01058'       # codigo do Brasil na tabela do Banco Central

# ATENCAO ao campo 08 do 0150. O manual se contradiz: a descricao do campo diz
# "Sigla da unidade da federacao" e a tabela de UF do proprio manual traz a
# sigla na coluna "Codigo" (AC, AL, AM...), com o numero do NIRE numa coluna
# separada. Mas o exemplo de preenchimento usa o numero: "Campo 08 - UF: 35
# (Sao Paulo)". Aqui vai a SIGLA, que e o que a descricao e a tabela definem,
# e e tambem o que o registro 0000 usa. Se o PVA recusar, e aqui que se mexe.

DDL = """
CREATE TABLE IF NOT EXISTS participante (
    cod_part  TEXT PRIMARY KEY,          -- codigo criado pela propria empresa
    nome      TEXT NOT NULL,
    cod_pais  TEXT NOT NULL DEFAULT '01058',
    cnpj      TEXT NOT NULL DEFAULT '',
    cpf       TEXT NOT NULL DEFAULT '',
    nit       TEXT NOT NULL DEFAULT '',
    uf        TEXT NOT NULL DEFAULT '',
    ie        TEXT NOT NULL DEFAULT '',
    ie_st     TEXT NOT NULL DEFAULT '',
    cod_mun   TEXT NOT NULL DEFAULT '',
    im        TEXT NOT NULL DEFAULT '',
    suframa   TEXT NOT NULL DEFAULT '',
    ativo     INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL DEFAULT '',
    criado_por TEXT NOT NULL DEFAULT ''
);

-- Um participante pode ter mais de um vinculo ao longo do tempo, e o PVA
-- confere a data da partida contra a vigencia do vinculo.
CREATE TABLE IF NOT EXISTS participante_relacao (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    cod_part TEXT NOT NULL,
    cod_rel  TEXT NOT NULL,
    dt_ini   TEXT NOT NULL,
    dt_fim   TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (cod_part) REFERENCES participante (cod_part)
);

CREATE INDEX IF NOT EXISTS ix_prel_part
    ON participante_relacao (cod_part);
"""

CODIGO = re.compile(r'^[A-Za-z0-9._-]{1,60}$')
CAMPOS = ('cod_part', 'nome', 'cod_pais', 'cnpj', 'cpf', 'nit', 'uf', 'ie',
          'ie_st', 'cod_mun', 'im', 'suframa', 'ativo')


def prepara(cx):
    cx.executescript(DDL)
    # a partida ganha o campo que vai para o COD_PART do I250
    cols = {r[1] for r in cx.execute('PRAGMA table_info(partida)')}
    if 'cod_part' not in cols:
        cx.execute("ALTER TABLE partida ADD COLUMN cod_part TEXT "
                   "NOT NULL DEFAULT ''")
        cx.execute('CREATE INDEX IF NOT EXISTS ix_part_cod_part '
                   '  ON partida (cod_part)')


def instalado(cx):
    return bool(cx.execute("SELECT name FROM sqlite_master "
                           " WHERE type='table' AND name='participante'"
                           ).fetchone())


# ------------------------------------------------------------------ validacao
def valida(cx, dados, cod_atual=None):
    erros = []
    cod = (dados.get('cod_part') or '').strip()
    if not cod:
        erros.append('Informe o código do participante.')
    elif not CODIGO.match(cod):
        erros.append('O código do participante aceita letras, números, ponto, '
                     'hífen e sublinhado, até 60 caracteres.')
    elif cod != cod_atual and cx.execute(
            'SELECT 1 FROM participante WHERE cod_part = ?', (cod,)).fetchone():
        erros.append(f'Já existe o participante {cod}.')

    if not (dados.get('nome') or '').strip():
        erros.append('Informe o nome do participante.')

    pais = so_digitos(dados.get('cod_pais')) or BRASIL
    if len(pais) > 5:
        erros.append('O código do país tem até cinco dígitos, '
                     'conforme a tabela do Banco Central.')
    brasileiro = pais.zfill(5) == BRASIL

    cnpj = so_digitos(dados.get('cnpj'))
    cpf = so_digitos(dados.get('cpf'))
    if cnpj and cpf:
        erros.append('Informe CNPJ ou CPF, não os dois.')
    if cnpj and not cnpj_valido(cnpj):
        erros.append('O CNPJ do participante não é válido.')
    if cpf and not cpf_valido(cpf):
        erros.append('O CPF do participante não é válido.')
    if brasileiro and not cnpj and not cpf:
        erros.append('Participante no Brasil precisa de CNPJ ou CPF.')

    uf = (dados.get('uf') or '').strip().upper()
    mun = so_digitos(dados.get('cod_mun'))
    # o manual: UF e municipio so devem ser preenchidos se o pais for o Brasil
    if not brasileiro:
        if uf:
            erros.append('UF só é preenchida quando o participante está '
                         'no Brasil.')
        if mun:
            erros.append('O código do município só é preenchido quando o '
                         'participante está no Brasil.')
    else:
        if uf and uf not in UF_IBGE:
            erros.append(f'UF inválida: {uf}.')
        if mun:
            if len(mun) != 7:
                erros.append('O código do município tem sete dígitos.')
            elif uf and uf in UF_IBGE and not mun.startswith(UF_IBGE[uf]):
                erros.append(f'O código do município {mun} não é de {uf}: '
                             f'os municípios de {uf} começam com '
                             f'{UF_IBGE[uf]}.')

    # o manual: IE, IE_ST, IM e Suframa so aceitam letras e numeros
    for campo, rotulo in (('ie', 'Inscrição estadual'),
                          ('ie_st', 'Inscrição estadual do substituto'),
                          ('im', 'Inscrição municipal'),
                          ('suframa', 'Suframa')):
        v = (dados.get(campo) or '').strip()
        if v and not v.isalnum():
            erros.append(f'{rotulo} só aceita letras e números.')
    return erros


def valida_relacao(cx, cod_part, dados, id_atual=None):
    erros = []
    rel = (dados.get('cod_rel') or '').strip().zfill(2)
    if rel not in COD_REL:
        erros.append('Escolha um dos onze códigos de relacionamento '
                     'da tabela do Sped.')
    ini = (dados.get('dt_ini') or '').strip()
    fim = (dados.get('dt_fim') or '').strip()
    for d, nome in ((ini, 'de início'), (fim, 'de término')):
        if d and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', d):
            erros.append(f'A data {nome} deve ser AAAA-MM-DD.')
    if not ini:
        erros.append('Informe a data de início do relacionamento.')
    if ini and fim and ini > fim:
        erros.append('A data de início deve vir antes da de término.')

    # coerencia com o pais: matriz e filial no exterior pressupoem o exterior
    p = cx.execute('SELECT cod_pais FROM participante WHERE cod_part = ?',
                   (cod_part,)).fetchone()
    if p and rel in SO_EXTERIOR and (p[0] or '').zfill(5) == BRASIL:
        erros.append(f'O relacionamento {rel} — {COD_REL[rel]} — pressupõe '
                     'participante no exterior, mas este está no Brasil.')

    # dois vinculos do mesmo codigo nao podem se sobrepor no tempo
    for r in cx.execute(
            'SELECT id, cod_rel, dt_ini, dt_fim FROM participante_relacao '
            ' WHERE cod_part = ? AND cod_rel = ?', (cod_part, rel)):
        if id_atual and r[0] == id_atual:
            continue
        a_fim = r[3] or '9999-12-31'
        b_fim = fim or '9999-12-31'
        if ini <= a_fim and r[2] <= b_fim:
            erros.append(f'Já existe o relacionamento {rel} para este '
                         f'participante no período de {_br(r[2])} a '
                         f'{_br(r[3]) or "hoje"}.')
            break
    return erros


def _br(iso):
    return f'{iso[8:10]}/{iso[5:7]}/{iso[:4]}' if iso and len(iso) >= 10 else ''


# ------------------------------------------------------------------- cadastro
def grava(cx, dados, cod_atual=None):
    erros = valida(cx, dados, cod_atual)
    if erros:
        raise ErroEscrituracao(*erros)

    cod = dados['cod_part'].strip()
    v = (cod, dados['nome'].strip(),
         (so_digitos(dados.get('cod_pais')) or BRASIL).zfill(5),
         so_digitos(dados.get('cnpj')), so_digitos(dados.get('cpf')),
         so_digitos(dados.get('nit')),
         (dados.get('uf') or '').strip().upper(),
         (dados.get('ie') or '').strip(), (dados.get('ie_st') or '').strip(),
         so_digitos(dados.get('cod_mun')), (dados.get('im') or '').strip(),
         (dados.get('suframa') or '').strip(),
         1 if dados.get('ativo', 1) else 0)

    if cod_atual:
        usos = cx.execute('SELECT COUNT(*) FROM partida WHERE cod_part = ?',
                          (cod_atual,)).fetchone()[0]
        if usos and cod != cod_atual:
            raise ErroEscrituracao(
                f'O participante {cod_atual} está em {usos} partidas; '
                'o código não pode mudar.')
        cx.execute(
            'UPDATE participante SET cod_part=?, nome=?, cod_pais=?, cnpj=?, '
            ' cpf=?, nit=?, uf=?, ie=?, ie_st=?, cod_mun=?, im=?, suframa=?, '
            ' ativo=? WHERE cod_part=?', v + (cod_atual,))
        if cod != cod_atual:
            cx.execute('UPDATE participante_relacao SET cod_part = ? '
                       ' WHERE cod_part = ?', (cod, cod_atual))
        registrar(cx, 'alterar', 'participante', cod, dados['nome'].strip())
    else:
        cx.execute(
            'INSERT INTO participante (cod_part, nome, cod_pais, cnpj, cpf, '
            ' nit, uf, ie, ie_st, cod_mun, im, suframa, ativo, criado_em, '
            ' criado_por) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            v + (agora(), config(cx, 'usuario', '')))
        registrar(cx, 'criar', 'participante', cod, dados['nome'].strip())
    return cod


def grava_relacao(cx, cod_part, dados, id_atual=None):
    erros = valida_relacao(cx, cod_part, dados, id_atual)
    if erros:
        raise ErroEscrituracao(*erros)
    rel = dados['cod_rel'].strip().zfill(2)
    ini = dados['dt_ini'].strip()
    fim = (dados.get('dt_fim') or '').strip()
    if id_atual:
        cx.execute('UPDATE participante_relacao SET cod_rel=?, dt_ini=?, '
                   ' dt_fim=? WHERE id=?', (rel, ini, fim, id_atual))
    else:
        cx.execute('INSERT INTO participante_relacao '
                   '(cod_part, cod_rel, dt_ini, dt_fim) VALUES (?,?,?,?)',
                   (cod_part, rel, ini, fim))
    registrar(cx, 'alterar', 'participante', cod_part,
              f'relacionamento {rel} desde {_br(ini)}')
    return True


def exclui_relacao(cx, id_):
    r = cx.execute('SELECT cod_part, cod_rel FROM participante_relacao '
                   ' WHERE id = ?', (id_,)).fetchone()
    if not r:
        raise ErroEscrituracao('Relacionamento não encontrado.')
    cx.execute('DELETE FROM participante_relacao WHERE id = ?', (id_,))
    registrar(cx, 'excluir', 'participante', r[0],
              f'relacionamento {r[1]}')
    return True


def exclui(cx, cod_part):
    usos = cx.execute('SELECT COUNT(*) FROM partida WHERE cod_part = ?',
                      (cod_part,)).fetchone()[0]
    if usos:
        raise ErroEscrituracao(
            f'O participante {cod_part} está em {usos} partidas e não pode '
            'ser excluído. Inative-o: ele deixa de ser oferecido no '
            'lançamento, mas continua nas partidas que já o citam.')
    cx.execute('DELETE FROM participante_relacao WHERE cod_part = ?',
               (cod_part,))
    cx.execute('DELETE FROM participante WHERE cod_part = ?', (cod_part,))
    registrar(cx, 'excluir', 'participante', cod_part)
    return True


# ------------------------------------------------------------------- consulta
def lista(cx, so_ativos=False, data=''):
    """Os participantes, cada um com os seus relacionamentos."""
    if not instalado(cx):
        return []
    sql = ('SELECT cod_part, nome, cod_pais, cnpj, cpf, nit, uf, ie, ie_st, '
           '       cod_mun, im, suframa, ativo FROM participante')
    if so_ativos:
        sql += ' WHERE ativo = 1'
    sql += ' ORDER BY ativo DESC, cod_part'
    saida = []
    for r in cx.execute(sql):
        p = dict(zip(CAMPOS, r))
        p['relacoes'] = relacoes(cx, p['cod_part'])
        p['vigentes'] = [x for x in p['relacoes'] if vigente(x, data)] \
            if data else [x for x in p['relacoes'] if not x['dt_fim']]
        p['usos'] = cx.execute(
            'SELECT COUNT(*) FROM partida WHERE cod_part = ?',
            (p['cod_part'],)).fetchone()[0]
        saida.append(p)
    return saida


def relacoes(cx, cod_part):
    return [dict(zip(('id', 'cod_rel', 'dt_ini', 'dt_fim'), r),
                 descricao=COD_REL.get(r[1], ''))
            for r in cx.execute(
                'SELECT id, cod_rel, dt_ini, dt_fim '
                '  FROM participante_relacao WHERE cod_part = ? '
                ' ORDER BY dt_ini', (cod_part,))]


def vigente(rel, data):
    if not data:
        return not rel['dt_fim']
    if rel['dt_ini'] > data:
        return False
    return not rel['dt_fim'] or rel['dt_fim'] >= data


def pode_usar(cx, cod_part, data):
    """O participante pode ser citado numa partida desta data?

    O PVA confere o COD_PART da partida contra a vigencia do relacionamento
    no 0180. Sem relacionamento vigente, o campo nao deve ser preenchido.
    """
    if not cod_part:
        return []
    p = cx.execute('SELECT nome, ativo FROM participante '
                   ' WHERE cod_part = ?', (cod_part,)).fetchone()
    if not p:
        return [f'O participante {cod_part} não existe no cadastro.']
    rs = [r for r in relacoes(cx, cod_part) if vigente(r, data)]
    if not rs:
        return [f'O participante {cod_part} não tem relacionamento vigente '
                f'em {_br(data)}. O campo do participante só é preenchido '
                'quando há relacionamento identificado no registro 0180.']
    return []


def para_ecd(cx, dt_ini, dt_fim):
    """Os 0150 e 0180 a transmitir: só quem é citado em partida do período.

    O manual pede o cadastro dos participantes com relacionamento; na prática
    o que vai no arquivo é quem aparece na escrituração daquele exercício,
    com os relacionamentos cadastrados.
    """
    usados = {r[0] for r in cx.execute(
        "SELECT DISTINCT p.cod_part FROM partida p "
        "  JOIN lancamento l ON l.id = p.lancamento_id "
        " WHERE p.cod_part <> '' AND p.data BETWEEN ? AND ? "
        "   AND l.estado = 'escriturado'", (dt_ini, dt_fim))} \
        if instalado(cx) else set()
    saida = []
    for p in lista(cx):
        if p['cod_part'] not in usados:
            continue
        saida.append((p, [r for r in p['relacoes']
                          if not r['dt_fim'] or r['dt_fim'] >= dt_ini]))
    return saida


def confere(cx, dt_ini='', dt_fim=''):
    """O que impediria a ECD de passar, do lado dos participantes."""
    if not instalado(cx):
        return []
    problemas = []
    for p in lista(cx):
        if not p['relacoes']:
            problemas.append(
                f'{p["cod_part"]} — {p["nome"]}: sem relacionamento. '
                'O registro 0180 é obrigatório para todo participante '
                'cadastrado.')
        for e in valida(cx, p, p['cod_part']):
            problemas.append(f'{p["cod_part"]}: {e}')
    if dt_ini:
        for r in cx.execute(
                "SELECT DISTINCT p.cod_part, p.data FROM partida p "
                "  JOIN lancamento l ON l.id = p.lancamento_id "
                " WHERE p.cod_part <> '' AND p.data BETWEEN ? AND ? "
                "   AND l.estado = 'escriturado'", (dt_ini, dt_fim)):
            for e in pode_usar(cx, r[0], r[1]):
                if e not in problemas:
                    problemas.append(e)
    return problemas


def main():
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'contabilidade.db')
    cx = sqlite3.connect(db)
    try:
        if not instalado(cx):
            print('Cadastro de participantes ainda não preparado. '
                  'Rode: python3 migrar_participantes.py')
            return 0
        ps = lista(cx)
        if not ps:
            print('Nenhum participante cadastrado.\n')
            print('Participante não é cliente nem fornecedor: são as partes')
            print('relacionadas — controladora, controlada, coligada,')
            print('vinculada. A maioria dos clientes e fornecedores não entra')
            print('aqui. Veja os onze códigos:\n')
            for c, d, ex in RELACIONAMENTOS:
                print(f'  {c}  {d[:66]}')
            return 0
        print(f'{len(ps)} participante(s):\n')
        for p in ps:
            doc = p['cnpj'] or p['cpf'] or '—'
            print(f'  {p["cod_part"]:10} {p["nome"][:40]:40} {doc}')
            for r in p['relacoes']:
                ate = f' a {_br(r["dt_fim"])}' if r['dt_fim'] else ''
                print(f'      {r["cod_rel"]} {r["descricao"][:46]:46} '
                      f'desde {_br(r["dt_ini"])}{ate}')
            if p['usos']:
                print(f'      citado em {p["usos"]} partidas')
        p = confere(cx)
        if p:
            print('\nPendências:')
            for x in p:
                print(f'  - {x}')
    finally:
        cx.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
