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
    arq_mat = DADOS / "matriculas.parquet"
    mat = pd.read_parquet(arq_mat) if arq_mat.exists() else None
    if mat is not None:  # matrícula da própria escola na etapa (microdados do Censo)
        esc = esc.merge(mat[["ano", "cod_escola", "etapa", "matriculas"]], on=["ano", "cod_escola", "etapa"], how="left")

    # Tabelas de apoio (nomes repetidos viram índices, para o arquivo ficar leve)
    nomes_esc = esc.drop_duplicates("cod_escola").set_index("cod_escola")[["escola", "municipio", "rede", "localizacao"]]
    lista_mun = sorted(esc["municipio"].unique())
    lista_rede = sorted(esc["rede"].unique())
    etapas = ["EF Anos Iniciais", "EF Anos Finais", "Ensino Médio"]
    cods = list(nomes_esc.index)
    idx = {c: i for i, c in enumerate(cods)}

    escolas = [[int(c), r.escola, lista_mun.index(r.municipio), lista_rede.index(r.rede), r.localizacao[0]]
               for c, r in nomes_esc.iterrows()]
    # [escola, ano, etapa, aprovação, reprovação, abandono, tnr, risco, classe, tdi, matrículas]
    mat_int = lambda v: None if v is None or pd.isna(v) else int(v)
    taxas = [[idx[r.cod_escola], int(r.ano), etapas.index(r.etapa), r1(r.aprovacao), r1(r.reprovacao),
              r1(r.abandono), r1(r.tnr), round(float(r.risco), 2), CLASSES.index(r.classe), r1(getattr(r, "tdi", None)),
              mat_int(getattr(r, "matriculas", None))]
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
    # Matrículas somadas a partir dos microdados (soma exata das escolas): chave "unidade|ano|etapa|rede"
    # unidade = "TO" (estado) ou índice do município; rede -1 = todas as redes
    matriculas = {}
    if mat is not None:
        cod_nome = dict(zip(mun["cod_municipio"], mun["municipio"]))
        m2 = mat.assign(un=mat["cod_municipio"].map(lambda c: lista_mun.index(cod_nome[c]) if cod_nome.get(c) in lista_mun else None))
        for nivel, chaves in (("TO", []), ("mun", ["un"])):
            for rede_cols in ([], ["rede"]):
                g = m2.groupby(chaves + ["ano", "etapa"] + rede_cols)["matriculas"].sum().reset_index()
                for r in g.itertuples():
                    if nivel == "mun" and r.un is None:
                        continue
                    un = "TO" if nivel == "TO" else int(r.un)
                    rede = cod_rede.get(r.rede) if rede_cols else -1
                    if rede is not None:
                        matriculas[f"{un}|{int(r.ano)}|{etapas.index(r.etapa)}|{rede}"] = int(r.matriculas)
    ufs = ref[ref["nivel"] == "UF"].drop_duplicates("unidade")
    regioes = {reg: sorted(g["unidade"]) for reg, g in ufs.groupby("regiao")}
    return {
        "etapas": etapas, "municipios_nomes": lista_mun, "redes": lista_rede, "classes": CLASSES,
        "anos": sorted(int(a) for a in esc["ano"].unique()),
        "escolas": escolas, "taxas": taxas, "matriculas": matriculas, "municipios": municipios, "referencia": referencia,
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
