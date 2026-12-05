"""Indicadores: Índice de Risco de Abandono e classificação das escolas.

Risco = 0,5 x abandono + 0,3 x reprovação   (taxas do INEP, em %)

Os pesos seguem a proposta do projeto. A distorção idade-série (peso 0,2 na proposta)
fica de fora nesta versão, que usa apenas aprovação, reprovação, abandono e TNR.

Classificação por limites fixos (iguais para todos os anos, então dá para comparar):
    Baixo     risco = 0          sem abandono nem reprovação registrados
    Moderado  0 < risco <= 1,5
    Alto      1,5 < risco <= 3
    Crítico   risco > 3          ex.: abandono de 6% ou reprovação de 10%
Não se usam quartis porque a maioria das escolas tem risco zero e eles empatariam.

Taxa de Não Resposta (TNR): não entra no cálculo; indica quanto confiar na taxa.
    TNR >= 5%   atenção
    TNR >= 10%  dado pouco confiável
"""
import pandas as pd

PESOS = {"abandono": 0.5, "reprovacao": 0.3}
TNR_ATENCAO, TNR_CRITICA = 5.0, 10.0
CLASSES = ["Baixo", "Moderado", "Alto", "Crítico"]
LIMITES = [-1, 0, 1.5, 3, float("inf")]


def indice_risco(df, pesos=PESOS):
    """Acrescenta a coluna 'risco' (soma ponderada das taxas)."""
    df = df.copy()
    df["risco"] = sum(peso * df[col].fillna(0) for col, peso in pesos.items()).round(2)
    return df


def classificar(df):
    """Acrescenta 'classe' (Baixo/Moderado/Alto/Crítico) pelos limites fixos."""
    df = df.copy()
    df["classe"] = pd.cut(df["risco"], LIMITES, labels=CLASSES)
    return df


def alerta_tnr(tnr):
    if pd.isna(tnr):
        return ""
    if tnr >= TNR_CRITICA:
        return "Dado pouco confiável"
    if tnr >= TNR_ATENCAO:
        return "Atenção"
    return ""


def preparar_escolas(escolas, pesos=PESOS):
    """Pipeline completo: índice, classe e aviso de TNR."""
    df = classificar(indice_risco(escolas, pesos))
    df["aviso_tnr"] = df["tnr"].apply(alerta_tnr) if "tnr" in df else ""
    return df


def lista_prioritaria(df, ano, classes=("Crítico", "Alto")):
    """Escolas do ano escolhido nas classes indicadas, da maior para a menor pontuação."""
    cols = ["cod_escola", "escola", "municipio", "rede", "localizacao", "etapa",
            "aprovacao", "reprovacao", "abandono", "tnr", "risco", "classe", "aviso_tnr"]
    sel = df[(df["ano"] == ano) & df["classe"].isin(classes)]
    return sel[cols].sort_values(["risco", "abandono"], ascending=False).reset_index(drop=True)
