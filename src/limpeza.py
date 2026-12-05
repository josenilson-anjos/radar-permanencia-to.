"""Limpeza: lê as planilhas do INEP, filtra o Tocantins e salva tabelas tratadas em Parquet.

Uso:
    python src/limpeza.py                      # lê data/raw e grava data/processed
    python src/limpeza.py --raw "C:/.../Indicadores Educacionais" --uf TO

Saídas (formato longo, uma linha por unidade x ano x etapa):
    data/processed/escolas.parquet     aprovacao, reprovacao, abandono, tnr por escola
    data/processed/municipios.parquet  aprovacao, reprovacao, abandono por município
    data/processed/referencia.parquet  Brasil, 5 regiões e 27 UFs (rendimento e TNR)
"""
import argparse
from pathlib import Path

import pandas as pd

from coleta import localizar_arquivos

# Códigos usados pelo INEP nas colunas: 1_CAT_FUN_AI = aprovação nos anos iniciais, etc.
INDICADOR = {"1": "aprovacao", "2": "reprovacao", "3": "abandono", "4": "tnr"}
ETAPA = {"FUN_AI": "EF Anos Iniciais", "FUN_AF": "EF Anos Finais", "MED": "Ensino Médio"}
NOMES = {
    "NU_ANO_CENSO": "ano", "SG_UF": "uf", "CO_MUNICIPIO": "cod_municipio", "NO_MUNICIPIO": "municipio",
    "CO_ENTIDADE": "cod_escola", "NO_ENTIDADE": "escola", "NO_CATEGORIA": "localizacao",
    "NO_DEPENDENCIA": "rede", "UNIDGEO": "unidade",
}
UF_NOME = {"TO": "Tocantins"}
REGIOES = {
    "Norte": ["Rondônia", "Acre", "Amazonas", "Roraima", "Pará", "Amapá", "Tocantins"],
    "Nordeste": ["Maranhão", "Piauí", "Ceará", "Rio Grande do Norte", "Paraíba", "Pernambuco", "Alagoas", "Sergipe", "Bahia"],
    "Sudeste": ["Minas Gerais", "Espírito Santo", "Rio de Janeiro", "São Paulo"],
    "Sul": ["Paraná", "Santa Catarina", "Rio Grande do Sul"],
    "Centro-Oeste": ["Mato Grosso do Sul", "Mato Grosso", "Goiás", "Distrito Federal"],
}
REGIAO_DA_UF = {uf: reg for reg, ufs in REGIOES.items() for uf in ufs}


def ler_planilha_inep(caminho, uf=None):
    """Lê uma planilha do INEP: o cabeçalho é a linha que contém NU_ANO_CENSO;
    '--' (sem matrícula) vira vazio; mantém só a UF pedida, se houver coluna SG_UF."""
    bruto = pd.read_excel(caminho, header=None, dtype=str, engine="calamine")
    linha_cab = bruto.index[bruto.eq("NU_ANO_CENSO").any(axis=1)][0]
    df = bruto.iloc[linha_cab + 1:].copy()
    df.columns = bruto.iloc[linha_cab].astype(str).str.strip()
    df = df[df["NU_ANO_CENSO"].str.fullmatch(r"\d{4}", na=False)]  # descarta rodapé
    if uf and "SG_UF" in df.columns:
        df = df[df["SG_UF"] == uf]
    return df.replace({"--": None, "-": None})


def para_formato_longo(df, chaves):
    """Converte colunas 1_CAT_FUN_AI, 3_CAT_MED... em linhas: etapa x indicador."""
    colunas = [c for c in df.columns if c[:6] in {f"{i}_CAT_" for i in INDICADOR} and c[6:] in ETAPA]
    longo = df.melt(id_vars=chaves, value_vars=colunas, var_name="coluna", value_name="valor")
    longo["indicador"] = longo["coluna"].str[0].map(INDICADOR)
    longo["etapa"] = longo["coluna"].str[6:].map(ETAPA)
    longo["valor"] = pd.to_numeric(longo["valor"], errors="coerce")
    largo = (longo.dropna(subset=["valor"])
             .pivot_table(index=chaves + ["etapa"], columns="indicador", values="valor", aggfunc="first")
             .reset_index())
    largo.columns.name = None
    return largo.rename(columns=NOMES)


def tratar(pasta_raw, pasta_saida, uf="TO"):
    arqs = localizar_arquivos(pasta_raw)
    if not arqs["tx_rend_escolas"]:
        raise SystemExit(f"Nenhum tx_rend_escolas_AAAA.xlsx encontrado em {pasta_raw}")
    saida = Path(pasta_saida)
    saida.mkdir(parents=True, exist_ok=True)

    # Escolas: rendimento + taxa de não resposta
    ch_esc = ["NU_ANO_CENSO", "CO_MUNICIPIO", "NO_MUNICIPIO", "CO_ENTIDADE", "NO_ENTIDADE", "NO_CATEGORIA", "NO_DEPENDENCIA"]
    escolas = []
    for ano, arq in arqs["tx_rend_escolas"].items():
        print(f"Lendo escolas {ano}...")
        rend = para_formato_longo(ler_planilha_inep(arq, uf), ch_esc)
        if ano in arqs["tnr_escolas"]:
            tnr = para_formato_longo(ler_planilha_inep(arqs["tnr_escolas"][ano], uf), ch_esc)
            rend = rend.merge(tnr[["ano", "cod_escola", "etapa", "tnr"]], on=["ano", "cod_escola", "etapa"], how="left")
        escolas.append(rend)
    escolas = pd.concat(escolas, ignore_index=True)
    escolas[["ano", "cod_municipio", "cod_escola"]] = escolas[["ano", "cod_municipio", "cod_escola"]].astype(int)
    escolas.to_parquet(saida / "escolas.parquet", index=False)

    # Municípios: total das redes e localizações
    ch_mun = ["NU_ANO_CENSO", "CO_MUNICIPIO", "NO_MUNICIPIO", "NO_CATEGORIA", "NO_DEPENDENCIA"]
    municipios = []
    for ano, arq in arqs["tx_rend_municipios"].items():
        print(f"Lendo municípios {ano}...")
        municipios.append(para_formato_longo(ler_planilha_inep(arq, uf), ch_mun))
    if municipios:
        m = pd.concat(municipios, ignore_index=True)
        m = m[(m["localizacao"] == "Total") & (m["rede"] == "Total")].drop(columns=["localizacao", "rede"])
        m[["ano", "cod_municipio"]] = m[["ano", "cod_municipio"]].astype(int)
        m.to_parquet(saida / "municipios.parquet", index=False)

    # Referência: Brasil, regiões e UFs (total das redes e localizações), rendimento + TNR
    ch_ref = ["NU_ANO_CENSO", "UNIDGEO", "NO_CATEGORIA", "NO_DEPENDENCIA"]
    referencia = []
    for ano, arq in arqs["tx_rend_brasil_regioes_ufs"].items():
        print(f"Lendo Brasil/regiões/UFs {ano}...")
        df = ler_planilha_inep(arq)
        if ano in arqs["tnr_brasil_regioes_ufs"]:
            tnr = ler_planilha_inep(arqs["tnr_brasil_regioes_ufs"][ano])
            df = df.merge(tnr[ch_ref + [c for c in tnr.columns if c.startswith("4_CAT_")]], on=ch_ref, how="left")
        df = df[(df["NO_CATEGORIA"] == "Total") & (df["NO_DEPENDENCIA"] == "Total")]
        df["UNIDGEO"] = df["UNIDGEO"].str.strip()
        referencia.append(para_formato_longo(df, ch_ref))
    if referencia:
        r = pd.concat(referencia, ignore_index=True).drop(columns=["localizacao", "rede"])
        r["ano"] = r["ano"].astype(int)
        r["nivel"] = r["unidade"].map(lambda u: "Brasil" if u == "Brasil" else "Região" if u in REGIOES else "UF")
        r["regiao"] = r["unidade"].map(lambda u: u if u in REGIOES else REGIAO_DA_UF.get(u))
        r.to_parquet(saida / "referencia.parquet", index=False)

    print(f"Pronto: {escolas['cod_escola'].nunique()} escolas, anos {sorted(escolas['ano'].unique())}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--raw", default="data/raw", help="pasta com as planilhas do INEP")
    p.add_argument("--saida", default="data/processed")
    p.add_argument("--uf", default="TO")
    a = p.parse_args()
    tratar(a.raw, a.saida, a.uf)
