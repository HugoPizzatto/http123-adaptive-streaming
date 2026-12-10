"""Proporcao do tempo em cada resolucao com 2% e 5% de perda.
Uso: python grafico_resolucoes.py <pasta com execucoes.csv> <pasta de saida>"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
ex = pd.read_csv(f"{sys.argv[1]}/execucoes.csv")
ex = ex[ex["condicao"].isin(["perda2", "perda5"])]
d = ex.rename(columns={"condicao": "cond", "protocolo": "proto", **{f"pct_{r}p": r for r in ["1080", "720", "480", "360", "240"]}})
d = d.groupby(["cond", "proto"])[["1080", "720", "480", "360", "240"]].mean()
INK, INK2, EIXO = "#0b0b0b", "#52514e", "#c3c2b7"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "DejaVu Serif"], "font.size": 7.5,
                     "axes.edgecolor": EIXO, "xtick.color": INK2, "ytick.color": INK})
RES = ["1080", "720", "480", "360", "240"]
CORES = ["#1f3f73", "#3f6fb0", "#7ea3d4", "#b9cde9", "#e3ebf6"]
NOMES = {"h1": "HTTP/1.1", "h2": "HTTP/2", "h3": "HTTP/3"}
fig, eixos = plt.subplots(2, 1, figsize=(3.35, 2.6), sharex=True)
for ax, (cond, tit) in zip(eixos, [("perda2", "Perda de 2%"), ("perda5", "Perda de 5%")]):
    for i, p in enumerate(["h3", "h2", "h1"]):
        esq = 0
        for r, cor in zip(RES, CORES):
            v = d.loc[(cond, p), r]
            ax.barh(i, v, left=esq, color=cor, height=0.7, edgecolor="white", linewidth=0.8,
                    label=f"{r}p" if (cond == "perda2" and i == 0) else None)
            if v >= 12:
                ax.text(esq + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=6.8,
                        color="white" if r in ("1080", "720") else INK)
            esq += v
    ax.set_yticks(range(3), [NOMES[p] for p in ["h3", "h2", "h1"]])
    ax.set_title(tit, loc="left", fontsize=8, pad=2, color=INK)
    ax.set_xlim(0, 100)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.tick_params(axis="y", length=0)
eixos[-1].set_xlabel("Tempo de reprodução em cada resolução (%)")
fig.legend(ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.55, 0.935), handlelength=1.0,
           columnspacing=0.8, fontsize=7)
fig.suptitle("Resolução exibida com perda de pacotes", fontsize=9, fontweight="bold", color=INK, y=0.99)
fig.subplots_adjust(left=0.17, right=0.95, top=0.79, bottom=0.17, hspace=0.55)
fig.savefig(f"{sys.argv[2] if len(sys.argv) > 2 else '.'}/resolucoes.png", dpi=300, facecolor="white")
