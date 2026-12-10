"""
Analise dos resultados do experimento HTTP/1.1 x HTTP/2 x HTTP/3 (MPEG-DASH).
Uso: python analise.py <pasta_resultados> <pasta_saida>
Le os CSVs metricas_<proto>_<condicao>_r<rep>_*.csv (ignora as subpastas testes/ e descartados/).
"""
import re
import sys
from pathlib import Path

import pandas as pd
from scipy import stats

PASTA = Path(sys.argv[1] if len(sys.argv) > 1 else "resultados")
SAIDA = Path(sys.argv[2] if len(sys.argv) > 2 else "analise")
SAIDA.mkdir(parents=True, exist_ok=True)

DURACAO_VIDEO = 120.0
PROTOS = ["h1", "h2", "h3"]
NOME_PROTO = {"h1": "HTTP/1.1", "h2": "HTTP/2", "h3": "HTTP/3"}
ESPERADO = {"h1": "http/1.1", "h2": "h2", "h3": "h3"}
CONDICOES = ["base", "lat50", "lat100", "lat200", "perda1", "perda2", "perda5", "banda5", "banda2", "banda1"]

padrao = re.compile(r"metricas_(h[123])_([a-z0-9]+)_r(\d+)_\d{8}-\d{6}\.csv$")

execucoes = []
for arq in sorted(PASTA.glob("metricas_*_r*_*.csv")):
    m = padrao.search(arq.name)
    if not m:
        continue
    proto, cond, rep = m.group(1), m.group(2), int(m.group(3))
    df = pd.read_csv(arq)
    fim = df.iloc[-1]
    tocando = df[df["estado"] == "tocando"]
    # proporcao do tempo (amostras de 1 s em reproducao) em cada altura de video
    alturas = tocando["resolucao"].astype(str).str.split("x").str[-1]
    prop = alturas.value_counts(normalize=True)
    protos_vistos = str(fim["protocolo_segmentos"])
    travado = float(fim["tempo_travado_s"])
    execucoes.append({
        "protocolo": proto, "condicao": cond, "repeticao": rep, "arquivo": arq.name,
        "estado_final": fim["estado"],
        "protocolo_ok": protos_vistos == ESPERADO[proto],
        "protocolos_vistos": protos_vistos,
        "startup_ms": float(fim["startup_ms"]),
        "bitrate_medio_kbps": tocando["bitrate_kbps"].astype(float).mean(),
        "travamentos": int(fim["travamentos"]),
        "tempo_travado_s": travado,
        "razao_travamento_pct": 100 * travado / (travado + DURACAO_VIDEO),
        "trocas_qualidade": int(fim["trocas_qualidade"]),
        "buffer_medio_s": tocando["buffer_s"].astype(float).mean(),
        "buffer_min_s": tocando["buffer_s"].astype(float).min(),
        "vazao_media_kbps": df.loc[df["estado"] != "iniciando", "vazao_kbps"].astype(float).mean(),
        "duracao_sessao_s": float(fim["t_s"]),
        **{f"pct_{h}p": 100 * prop.get(h, 0.0) for h in ["1080", "720", "480", "360", "240"]},
    })

ex = pd.DataFrame(execucoes)
ex["ordem_cond"] = ex["condicao"].map({c: i for i, c in enumerate(CONDICOES)})
ex = ex.sort_values(["ordem_cond", "protocolo", "repeticao"]).drop(columns="ordem_cond")
ex.to_csv(SAIDA / "execucoes.csv", index=False)

# ---------- verificacoes ----------
print("Execucoes lidas:", len(ex))
print("Por combinacao (esperado 5):", ex.groupby(["condicao", "protocolo"]).size().unique())
print("Estados finais:", ex["estado_final"].value_counts().to_dict())
print("Protocolo errado/misto:", int((~ex["protocolo_ok"]).sum()))
if (~ex["protocolo_ok"]).any():
    print(ex.loc[~ex["protocolo_ok"], ["arquivo", "protocolos_vistos"]].to_string())

# ---------- resumo: media e desvio padrao ----------
METRICAS = ["startup_ms", "bitrate_medio_kbps", "travamentos", "tempo_travado_s", "razao_travamento_pct",
            "trocas_qualidade", "buffer_medio_s", "vazao_media_kbps",
            "pct_1080p", "pct_720p", "pct_480p", "pct_360p", "pct_240p"]
resumo = ex.groupby(["condicao", "protocolo"])[METRICAS].agg(["mean", "std"])
resumo.columns = [f"{m}_{s}" for m, s in resumo.columns]
resumo = resumo.reset_index()
resumo["ordem"] = resumo["condicao"].map({c: i for i, c in enumerate(CONDICOES)})
resumo = resumo.sort_values(["ordem", "protocolo"]).drop(columns="ordem")
resumo.to_csv(SAIDA / "resumo_media_desvio.csv", index=False)

# ---------- Kruskal-Wallis por condicao ----------
TESTADAS = {"startup_ms": "Tempo de início", "bitrate_medio_kbps": "Taxa de bits média",
            "tempo_travado_s": "Tempo travado"}
linhas_kw = []
for cond in CONDICOES:
    sub = ex[ex["condicao"] == cond]
    for met, nome in TESTADAS.items():
        grupos = [sub.loc[sub["protocolo"] == p, met].values for p in PROTOS]
        todos = pd.Series(pd.concat([pd.Series(g) for g in grupos]))
        if todos.nunique() <= 1:
            h, p = float("nan"), float("nan")      # sem variacao: teste nao se aplica
        else:
            h, p = stats.kruskal(*grupos)
        linhas_kw.append({"condicao": cond, "metrica": nome, "H": h, "p_valor": p,
                          "significativo_5pct": (p < 0.05) if p == p else None})
kw = pd.DataFrame(linhas_kw)
kw.to_csv(SAIDA / "kruskal_wallis.csv", index=False)

pd.set_option("display.width", 250)
print("\nMedias por condicao e protocolo:")
print(ex.groupby(["condicao", "protocolo"])[["startup_ms", "bitrate_medio_kbps", "travamentos",
                                              "tempo_travado_s", "trocas_qualidade", "vazao_media_kbps"]]
      .mean().round(1).reindex(CONDICOES, level=0).to_string())
print("\nKruskal-Wallis (p < 0,05):")
print(kw.pivot(index="condicao", columns="metrica", values="p_valor").reindex(CONDICOES).round(4).to_string())
