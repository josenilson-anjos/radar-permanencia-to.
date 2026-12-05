"""Radar da Permanência — painel Streamlit.

Rodar:  streamlit run app/painel.py
Antes:  python src/limpeza.py   (gera data/processed/*.parquet)
"""
import io
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
sys.path.append(str(RAIZ / "src"))
from indicadores import CLASSES, TNR_ATENCAO, TNR_CRITICA, lista_prioritaria, preparar_escolas  # noqa: E402

DADOS = RAIZ / "data" / "processed"
ETAPAS = ["EF Anos Iniciais", "EF Anos Finais", "Ensino Médio"]
INDICADORES = {"abandono": "Abandono", "reprovacao": "Reprovação", "aprovacao": "Aprovação"}
CORES_CLASSE = {"Baixo": "#9aa5b1", "Moderado": "#f2b134", "Alto": "#e8743b", "Crítico": "#c0392b"}
CORES_UNIDADE = {"Tocantins": "#1f77b4", "Norte": "#7fb3d5", "Brasil": "#9aa5b1"}
URL_MALHA = ("https://servicodados.ibge.gov.br/api/v3/malhas/estados/17"
             "?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=municipio")

st.set_page_config(page_title="Radar da Permanência — TO", page_icon="📡", layout="wide")


@st.cache_data
def carregar():
    escolas = preparar_escolas(pd.read_parquet(DADOS / "escolas.parquet"))
    municipios = pd.read_parquet(DADOS / "municipios.parquet")
    referencia = pd.read_parquet(DADOS / "referencia.parquet")
    return escolas, municipios, referencia


@st.cache_data(show_spinner=False)
def malha_municipios():
    try:
        return requests.get(URL_MALHA, timeout=20).json()
    except Exception:
        return None


def pct(v):
    return "—" if pd.isna(v) else f"{v:.1f}%".replace(".", ",")


if not (DADOS / "escolas.parquet").exists():
    st.error("Dados não encontrados. Rode antes: `python src/limpeza.py`")
    st.stop()

escolas, municipios, referencia = carregar()
anos = sorted(escolas["ano"].unique())

# ---------- Filtros ----------
st.sidebar.title("Filtros")
ano = st.sidebar.selectbox("Ano", anos, index=len(anos) - 1)
etapa = st.sidebar.selectbox("Etapa", ETAPAS, index=2)
lista_mun = ["Todos"] + sorted(escolas["municipio"].unique())
mun = st.sidebar.selectbox("Município", lista_mun)
redes = ["Todas"] + sorted(escolas["rede"].unique())
rede = st.sidebar.selectbox("Rede", redes)
st.sidebar.caption("Fonte: INEP — Taxas de Rendimento e Taxa de Não Resposta. Dados públicos e agregados por escola.")
st.sidebar.caption("Josenilson dos Anjos · Estudante de Ciência de Dados")

esc = escolas[(escolas["ano"] == ano) & (escolas["etapa"] == etapa)]
if mun != "Todos":
    esc = esc[esc["municipio"] == mun]
if rede != "Todas":
    esc = esc[esc["rede"] == rede]

st.title("📡 Radar da Permanência — Tocantins")
st.caption(f"Ano {ano} · {etapa} · {mun if mun != 'Todos' else 'todos os municípios'} · rede {rede.lower()}")

aba_geral, aba_reg, aba_mun, aba_esc, aba_lista, aba_tnr, aba_sobre = st.tabs(
    ["Visão geral", "Regiões e estados", "Municípios", "Escolas", "Lista prioritária", "Qualidade do dado (TNR)", "Sobre"])

# ---------- Visão geral ----------
with aba_geral:
    ref = referencia[(referencia["etapa"] == etapa) & referencia["unidade"].isin(["Tocantins", "Norte", "Brasil"])]
    to_ano = ref[(ref["unidade"] == "Tocantins") & (ref["ano"] == ano)]
    to_ant = ref[(ref["unidade"] == "Tocantins") & (ref["ano"] == ano - 1)]
    br_ano = ref[(ref["unidade"] == "Brasil") & (ref["ano"] == ano)]
    st.subheader(f"Tocantins em {ano} — {etapa}")
    cols = st.columns(4)
    for col, (ind, nome) in zip(cols, INDICADORES.items()):
        v = to_ano[ind].iloc[0] if len(to_ano) else None
        d = v - to_ant[ind].iloc[0] if len(to_ant) and v is not None else None
        b = br_ano[ind].iloc[0] if len(br_ano) else None
        col.metric(nome, pct(v), None if d is None else f"{d:+.1f} p.p. vs {ano - 1}".replace(".", ","),
                   delta_color="normal" if ind == "aprovacao" else "inverse", help=f"Brasil: {pct(b)}")
    cols[3].metric("Escolas Crítico/Alto", int(esc["classe"].isin(["Crítico", "Alto"]).sum()),
                   help="Escolas desta etapa nas classes Crítico ou Alto (filtros aplicados).")

    ind = st.radio("Indicador", list(INDICADORES), format_func=INDICADORES.get, horizontal=True)
    fig = px.line(ref, x="ano", y=ind, color="unidade", markers=True, color_discrete_map=CORES_UNIDADE,
                  labels={"ano": "Ano", ind: f"{INDICADORES[ind]} (%)", "unidade": ""})
    fig.add_vrect(x0=2020.5, x1=2022.5, fillcolor="lightgray", opacity=0.25, line_width=0,
                  annotation_text="pandemia", annotation_position="top left")
    fig.update_xaxes(dtick=1)
    st.plotly_chart(fig, width="stretch")

    dist = esc["classe"].value_counts().reindex(CLASSES, fill_value=0).reset_index()
    dist.columns = ["classe", "escolas"]
    fig = px.bar(dist, x="classe", y="escolas", color="classe", color_discrete_map=CORES_CLASSE, text="escolas",
                 title="Escolas por classe de risco")
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Escolas")
    st.plotly_chart(fig, width="stretch")

# ---------- Regiões e estados ----------
with aba_reg:
    ind_r = st.radio("Indicador", list(INDICADORES) + ["tnr"], horizontal=True, key="ind_r",
                     format_func=lambda k: INDICADORES.get(k, "Taxa de Não Resposta"))
    maior_melhor = ind_r == "aprovacao"
    base = referencia[(referencia["ano"] == ano) & (referencia["etapa"] == etapa)].dropna(subset=[ind_r])

    reg = base[base["nivel"].isin(["Região", "Brasil"]) | (base["unidade"] == "Tocantins")].copy()
    reg["cor"] = reg["unidade"].map(lambda u: "Tocantins" if u == "Tocantins" else "Brasil" if u == "Brasil" else "Região")
    fig = px.bar(reg.sort_values(ind_r, ascending=not maior_melhor), x=ind_r, y="unidade", orientation="h", color="cor",
                 color_discrete_map={"Tocantins": "#1351B4", "Brasil": "#8A8A8A", "Região": "#F5C48A"}, text=ind_r,
                 title=f"Regiões, Brasil e Tocantins — {ano}", labels={ind_r: "%", "unidade": "", "cor": ""})
    fig.update_layout(yaxis={"categoryorder": "array", "categoryarray": list(reg.sort_values(ind_r, ascending=maior_melhor)["unidade"])})
    st.plotly_chart(fig, width="stretch")

    ufs = base[base["nivel"] == "UF"].copy()
    ufs["posicao"] = ufs[ind_r].rank(ascending=not maior_melhor, method="min").astype(int)
    pos_to = ufs.loc[ufs["unidade"] == "Tocantins", "posicao"]
    if len(pos_to):
        st.metric("Posição do Tocantins entre as 27 UFs", f"{pos_to.iloc[0]}º", help="1º = melhor situação")
    ufs["grupo"] = ufs.apply(lambda r: "Tocantins" if r["unidade"] == "Tocantins" else "Região Norte" if r["regiao"] == "Norte" else "Outras UFs", axis=1)
    ufs["rotulo"] = ufs["posicao"].astype(str) + "º " + ufs["unidade"]
    ufs = ufs.sort_values(ind_r, ascending=not maior_melhor)
    fig = px.bar(ufs, x=ind_r, y="rotulo", orientation="h", color="grupo", text=ind_r, height=750,
                 color_discrete_map={"Tocantins": "#1351B4", "Região Norte": "#F5C48A", "Outras UFs": "#C9CED6"},
                 title=f"Ranking das 27 UFs — {ano}", labels={ind_r: "%", "rotulo": "", "grupo": ""})
    fig.update_layout(yaxis={"categoryorder": "array", "categoryarray": list(ufs["rotulo"])[::-1]})
    br = base.loc[base["unidade"] == "Brasil", ind_r]
    if len(br):
        fig.add_vline(x=br.iloc[0], line_dash="dash", line_color="#8A8A8A", annotation_text=f"Brasil {br.iloc[0]:.1f}%")
    st.plotly_chart(fig, width="stretch")

# ---------- Municípios ----------
with aba_mun:
    m = municipios[(municipios["ano"] == ano) & (municipios["etapa"] == etapa)].copy()
    ind_m = st.radio("Indicador do mapa", list(INDICADORES), format_func=INDICADORES.get, horizontal=True, key="ind_m")
    malha = malha_municipios()
    escala = "Blues" if ind_m == "aprovacao" else "Reds"
    if malha:
        m["codarea"] = m["cod_municipio"].astype(str)
        fig = px.choropleth(m, geojson=malha, locations="codarea", featureidkey="properties.codarea",
                            color=ind_m, hover_name="municipio", color_continuous_scale=escala,
                            labels={ind_m: f"{INDICADORES[ind_m]} (%)"})
        fig.update_geos(fitbounds="locations", visible=False)
        fig.update_layout(height=600, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("Mapa indisponível (sem acesso à malha do IBGE). Mostrando ranking.")
    top = m.sort_values(ind_m, ascending=(ind_m == "aprovacao")).head(20)
    fig = px.bar(top, x=ind_m, y="municipio", orientation="h", color=ind_m, color_continuous_scale=escala,
                 title=f"20 municípios com {'menor' if ind_m == 'aprovacao' else 'maior'} {INDICADORES[ind_m].lower()}",
                 labels={ind_m: f"{INDICADORES[ind_m]} (%)", "municipio": ""})
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False, height=600)
    st.plotly_chart(fig, width="stretch")

# ---------- Escolas ----------
with aba_esc:
    st.subheader("Abandono × reprovação por escola")
    fig = px.scatter(esc, x="reprovacao", y="abandono", color="classe", color_discrete_map=CORES_CLASSE,
                     category_orders={"classe": CLASSES}, hover_name="escola",
                     hover_data={"municipio": True, "rede": True, "tnr": True, "risco": True},
                     labels={"reprovacao": "Reprovação (%)", "abandono": "Abandono (%)", "classe": "Classe"})
    st.plotly_chart(fig, width="stretch")
    st.caption("Cada ponto é uma escola. Escolas pequenas podem ter taxas extremas: um aluno pode valer 10 p.p. ou mais.")

    por_rede = esc.groupby(["rede", "classe"], observed=True).size().reset_index(name="escolas")
    fig = px.bar(por_rede, x="rede", y="escolas", color="classe", color_discrete_map=CORES_CLASSE,
                 category_orders={"classe": CLASSES}, title="Classes de risco por rede",
                 labels={"rede": "", "escolas": "Escolas", "classe": "Classe"})
    st.plotly_chart(fig, width="stretch")

# ---------- Lista prioritária ----------
with aba_lista:
    classes_sel = st.multiselect("Classes", CLASSES[::-1], default=["Crítico", "Alto"])
    base = escolas[escolas["etapa"] == etapa] if st.checkbox("Só a etapa selecionada", value=False) else escolas
    if mun != "Todos":
        base = base[base["municipio"] == mun]
    if rede != "Todas":
        base = base[base["rede"] == rede]
    lista = lista_prioritaria(base, ano, classes_sel)
    st.write(f"**{len(lista)}** linhas (escola × etapa) · {lista['cod_escola'].nunique()} escolas")
    st.dataframe(lista, width="stretch", hide_index=True,
                 column_config={"risco": st.column_config.ProgressColumn("Risco", min_value=0,
                                                                         max_value=float(max(lista["risco"].max(), 1)) if len(lista) else 1,
                                                                         format="%.2f")})
    c1, c2 = st.columns(2)
    c1.download_button("Baixar CSV", lista.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       f"escolas_prioritarias_{ano}.csv", "text/csv")
    buf = io.BytesIO()
    lista.to_excel(buf, index=False, sheet_name="Prioritárias")
    c2.download_button("Baixar Excel", buf.getvalue(), f"escolas_prioritarias_{ano}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---------- Qualidade do dado (TNR) ----------
with aba_tnr:
    st.subheader("Taxa de Não Resposta (TNR)")
    st.caption("Percentual de matrículas sem informação de rendimento. Quanto maior, menos a taxa da escola reflete a realidade.")
    c1, c2 = st.columns(2)
    c1.metric(f"Escolas com TNR ≥ {TNR_ATENCAO:.0f}%", int((esc["tnr"] >= TNR_ATENCAO).sum()))
    c2.metric(f"Escolas com TNR ≥ {TNR_CRITICA:.0f}%", int((esc["tnr"] >= TNR_CRITICA).sum()))
    hist = escolas[escolas["etapa"] == etapa].groupby(["ano", "rede"])["tnr"].mean().reset_index()
    fig = px.line(hist, x="ano", y="tnr", color="rede", markers=True, title="TNR média das escolas por rede",
                  labels={"ano": "Ano", "tnr": "TNR média (%)", "rede": "Rede"})
    fig.update_xaxes(dtick=1)
    st.plotly_chart(fig, width="stretch")
    conf = esc[esc["tnr"] >= TNR_ATENCAO].sort_values("tnr", ascending=False)
    fig = px.bar(conf.head(25), x="tnr", y="escola", orientation="h", color="aviso_tnr",
                 color_discrete_map={"Atenção": "#f2b134", "Dado pouco confiável": "#c0392b"},
                 title="Escolas com maior TNR (para conferir na 2ª etapa do Censo)",
                 labels={"tnr": "TNR (%)", "escola": "", "aviso_tnr": ""}, hover_data=["municipio", "rede"])
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, height=650)
    st.plotly_chart(fig, width="stretch")

# ---------- Sobre ----------
with aba_sobre:
    st.markdown(f"""
**Índice de Risco de Abandono** = 0,5 × abandono + 0,3 × reprovação (taxas do INEP, em %).

| Classe | Risco |
|---|---|
| Baixo | 0 |
| Moderado | até 1,5 |
| Alto | de 1,5 a 3 |
| Crítico | acima de 3 (ex.: abandono de 6% ou reprovação de 10%) |

A **Taxa de Não Resposta** não entra no índice; ela sinaliza quanto confiar na taxa:
≥ {TNR_ATENCAO:.0f}% atenção, ≥ {TNR_CRITICA:.0f}% dado pouco confiável.

As taxas de estado, região, Brasil e município são as publicadas pelo INEP (já ponderadas pela matrícula).
2021 e 2022 foram anos pandêmicos; para tendência, prefira 2023 em diante.

Fonte: INEP — Censo Escolar, Taxas de Rendimento e Taxa de Não Resposta. Somente dados públicos e agregados.
""")
