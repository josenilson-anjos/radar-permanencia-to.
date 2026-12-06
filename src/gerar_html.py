"""Gera o painel Indicadores Educacionais – Tocantins em um único arquivo HTML (sem servidor, funciona offline).

Uso:
    python src/gerar_html.py            # lê data/processed e grava docs/index.html
O arquivo pode ser aberto no navegador ou publicado no GitHub Pages (pasta docs/).
"""
import json
from datetime import date
from pathlib import Path

import pandas as pd

from indicadores import CLASSES, PESOS, TNR_ATENCAO, TNR_CRITICA, preparar_escolas

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "data" / "processed"
SAIDA = RAIZ / "docs" / "index.html"
MODELO = Path(__file__).with_name("modelo_painel.html")


def r1(v):
    return None if pd.isna(v) else round(float(v), 1)


def montar_dados():
    esc = preparar_escolas(pd.read_parquet(DADOS / "escolas.parquet"))
    mun = pd.read_parquet(DADOS / "municipios.parquet")
    ref = pd.read_parquet(DADOS / "referencia.parquet")

    # Tabelas de apoio (nomes repetidos viram índices, para o arquivo ficar leve)
    nomes_esc = esc.drop_duplicates("cod_escola").set_index("cod_escola")[["escola", "municipio", "rede", "localizacao"]]
    lista_mun = sorted(esc["municipio"].unique())
    lista_rede = sorted(esc["rede"].unique())
    etapas = ["EF Anos Iniciais", "EF Anos Finais", "Ensino Médio"]
    cods = list(nomes_esc.index)
    idx = {c: i for i, c in enumerate(cods)}

    escolas = [[int(c), r.escola, lista_mun.index(r.municipio), lista_rede.index(r.rede), r.localizacao[0]]
               for c, r in nomes_esc.iterrows()]
    # [escola, ano, etapa, aprovação, reprovação, abandono, tnr, risco, classe, tdi]
    taxas = [[idx[r.cod_escola], int(r.ano), etapas.index(r.etapa), r1(r.aprovacao), r1(r.reprovacao),
              r1(r.abandono), r1(r.tnr), round(float(r.risco), 2), CLASSES.index(r.classe), r1(getattr(r, "tdi", None))]
             for r in esc.itertuples()]
    # Rede: -1 = total das redes; demais = índice em lista_rede (as mesmas redes do filtro das escolas)
    cod_rede = {"Total": -1, **{r: i for i, r in enumerate(lista_rede)}}
    mun = mun[mun["rede"].isin(cod_rede)]
    ref = ref[ref["rede"].isin(cod_rede)]
    # [município, ano, etapa, aprovação, reprovação, abandono, tnr (não publicada), rede, -, tdi]
    # (a TDI fica na posição 9 nas três tabelas, para o painel ler sempre a mesma coluna)
    municipios = [[lista_mun.index(r.municipio) if r.municipio in lista_mun else r.municipio, int(r.ano),
                   etapas.index(r.etapa), r1(r.aprovacao), r1(r.reprovacao), r1(r.abandono), None, cod_rede[r.rede],
                   None, r1(getattr(r, "tdi", None))]
                  for r in mun.itertuples()]
    # [unidade, ano, etapa, aprovação, reprovação, abandono, tnr, rede, -, tdi]
    referencia = [[r.unidade, int(r.ano), etapas.index(r.etapa), r1(r.aprovacao), r1(r.reprovacao), r1(r.abandono),
                   r1(getattr(r, "tnr", None)), cod_rede[r.rede], None, r1(getattr(r, "tdi", None))] for r in ref.itertuples()]
    ufs = ref[ref["nivel"] == "UF"].drop_duplicates("unidade")
    regioes = {reg: sorted(g["unidade"]) for reg, g in ufs.groupby("regiao")}
    return {
        "etapas": etapas, "municipios_nomes": lista_mun, "redes": lista_rede, "classes": CLASSES,
        "anos": sorted(int(a) for a in esc["ano"].unique()),
        "escolas": escolas, "taxas": taxas, "municipios": municipios, "referencia": referencia,
        "regioes": regioes, "pesos": PESOS, "tnr": [TNR_ATENCAO, TNR_CRITICA], "gerado": date.today().strftime("%d/%m/%Y"),
    }


def main():
    dados = json.dumps(montar_dados(), ensure_ascii=False, separators=(",", ":"))
    html = MODELO.read_text(encoding="utf-8").replace("/*__DADOS__*/null", dados)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(html, encoding="utf-8")
    print(f"Gerado {SAIDA} ({SAIDA.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
