# Indicadores Educacionais — Tocantins

Painel aberto com os indicadores de rendimento escolar do Tocantins (aprovação, reprovação, abandono, distorção idade-série e Taxa de Não Resposta), feito com dados públicos do INEP. Permite comparar o estado com regiões e demais UFs e buscar qualquer escola ou município.

**Painel online:** https://indicadores-educacionais-to.netlify.app

## O problema

O abandono escolar raramente acontece de surpresa: reprovações e abandono anteriores já aparecem nos dados do Censo Escolar. O painel reúne esses sinais por escola e município e aponta onde agir primeiro.

## Dados

Fonte: [INEP — Indicadores Educacionais](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais)

| Arquivo | Indicadores usados |
|---|---|
| `tx_rend_escolas_AAAA.xlsx` | aprovação, reprovação, abandono por escola |
| `tx_rend_municipios_AAAA.xlsx` | aprovação, reprovação, abandono por município |
| `tx_rend_brasil_regioes_ufs_AAAA.xlsx` | Brasil, 5 regiões e 27 UFs (comparação com o Tocantins) |
| `tnr_escolas_AAAA.xlsx` | Taxa de Não Resposta por escola |
| `tnr_brasil_regioes_ufs_AAAA.xlsx` | Taxa de Não Resposta de Brasil, regiões e UFs |
| `TDI_ESCOLAS_AAAA.xlsx` | Distorção idade-série por escola |
| `TDI_MUNICIPIOS_AAAA.xlsx` | Distorção idade-série por município e rede |
| `TDI_BRASIL_REGIOES_UFS_AAAA.xlsx` | Distorção idade-série de Brasil, regiões e UFs |
| `microdados_ed_basica_AAAA.csv` (até 2024) / `Tabela_Escola_AAAA.csv` + `Tabela_Matricula_AAAA.csv` (2025) | matrículas por escola e etapa (microdados do Censo Escolar) |

Etapas: EF Anos Iniciais, EF Anos Finais e Ensino Médio. Somente dados públicos e agregados; nenhum dado nominal de aluno (LGPD).

## Índice de Risco

`Risco = 0,5 × abandono + 0,3 × reprovação`

| Classe | Risco |
|---|---|
| Baixo | 0 |
| Moderado | até 1,5 |
| Alto | 1,5 a 3 |
| Crítico | acima de 3 |

A Taxa de Não Resposta não entra no cálculo: ela avisa quando a taxa da escola é pouco confiável (≥ 5% atenção, ≥ 10% crítica).

## Como executar

```bash
pip install -r requirements.txt
# 1. coloque as planilhas do INEP em data/raw (pode manter as subpastas)
python src/limpeza.py
# 2. abra o painel
streamlit run app/painel.py
```

Para ler direto da sua pasta: `python src/limpeza.py --raw "C:/caminho/Indicadores Educacionais"`

### Versão em HTML (um único arquivo, sem servidor)

```bash
python src/gerar_html.py     # gera docs/index.html
```
Abra `docs/index.html` no navegador ou publique pelo GitHub Pages (Settings → Pages → pasta `/docs`).

## Estrutura

```
src/coleta.py        localiza as planilhas do INEP
src/limpeza.py       lê, filtra o Tocantins e salva em Parquet
src/indicadores.py   Índice de Risco, classes e lista prioritária
app/painel.py        painel Streamlit (filtros, gráficos, mapa, download da lista)
src/gerar_html.py    gera o painel em HTML único (docs/index.html)
src/modelo_painel.html  modelo do painel HTML
data/raw/            planilhas originais (fora do Git)
data/processed/      dados tratados
```

## Próximos passos

- Incluir a distorção idade-série no índice (normalizada).
- Tabela município → Superintendência Regional, para filtro por regional.
- Publicar no Streamlit Community Cloud.

Contribuições são bem-vindas: abra uma issue.

Autor: Josenilson dos Anjos · Licença MIT
