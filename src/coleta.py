"""Coleta: localiza as planilhas do INEP baixadas em data/raw.

Baixe os arquivos em gov.br/inep > Dados e Estatísticas > Indicadores Educacionais
e coloque em data/raw (pode manter as subpastas originais):
    tx_rend_escolas_AAAA.xlsx              Taxas de Rendimento por escola
    tx_rend_municipios_AAAA.xlsx           Taxas de Rendimento por município
    tx_rend_brasil_regioes_ufs_AAAA.xlsx   Taxas de Rendimento Brasil/regiões/UFs
    tnr_escolas_AAAA.xlsx                  Taxa de Não Resposta por escola
    tnr_brasil_regioes_ufs_AAAA.xlsx       Taxa de Não Resposta Brasil/regiões/UFs
    TDI_ESCOLAS_AAAA.xlsx                  Distorção idade-série por escola
    TDI_MUNICIPIOS_AAAA.xlsx               Distorção idade-série por município
    TDI_BRASIL_REGIOES_UFS_AAAA.xlsx       Distorção idade-série Brasil/regiões/UFs

Matrículas (microdados do Censo Escolar, gov.br/inep > Microdados):
    microdados_ed_basica_AAAA.csv          até 2024: uma linha por escola, com QT_MAT_*
    Tabela_Escola_AAAA.csv + Tabela_Matricula_AAAA.csv   a partir de 2025 (formato novo do INEP)
"""
import re
from pathlib import Path

PREFIXOS = ["tx_rend_escolas", "tx_rend_municipios", "tx_rend_brasil_regioes_ufs", "tnr_escolas", "tnr_brasil_regioes_ufs",
            "tdi_escolas", "tdi_municipios", "tdi_brasil_regioes_ufs"]


def localizar_arquivos(pasta_raw):
    """Retorna {prefixo: {ano: caminho}} com os .xlsx encontrados (busca em subpastas)."""
    achados = {p: {} for p in PREFIXOS}
    for arq in Path(pasta_raw).rglob("*.xlsx"):
        for prefixo in PREFIXOS:
            m = re.fullmatch(rf"{prefixo}_(\d{{4}})\.xlsx", arq.name, flags=re.IGNORECASE)
            if m:
                achados[prefixo][int(m.group(1))] = arq
    return {p: dict(sorted(a.items())) for p, a in achados.items()}


MICRODADOS = {"microdados": r"microdados_ed_basica_(\d{4})\.csv", "tabela_escola": r"Tabela_Escola_(\d{4})\.csv",
              "tabela_matricula": r"Tabela_Matricula_(\d{4})\.csv"}


def localizar_microdados(pasta_raw):
    """Retorna {tipo: {ano: caminho}} com os CSV de microdados do Censo Escolar (busca em subpastas)."""
    achados = {t: {} for t in MICRODADOS}
    for arq in Path(pasta_raw).rglob("*"):
        for tipo, padrao in MICRODADOS.items():
            m = re.fullmatch(padrao, arq.name, flags=re.IGNORECASE)
            if m:
                achados[tipo][int(m.group(1))] = arq
    return {t: dict(sorted(a.items())) for t, a in achados.items()}


if __name__ == "__main__":
    for prefixo, anos in localizar_arquivos("data/raw").items():
        print(f"{prefixo}: {list(anos) or 'nenhum arquivo'}")
