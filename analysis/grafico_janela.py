"""Janela de congestionamento com 5% de perda: (a) HTTP/2 x HTTP/3 ao longo do tempo; (b) distribuicao do tamanho da janela.
Uso: python grafico_janela.py <series.json gerado por analise_extra.py> <pasta de saida>"""
import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
series = json.load(open(sys.argv[1])); SAIDA = sys.argv[2] if len(sys.argv) > 2 else "."; REP = 2
INK, INK2, GRID, EIXO = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"
C2, C3 = "#eb6834", "#1baf7a"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "DejaVu Serif"], "font.size": 7.5,
    "axes.edgecolor": EIXO, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2})
def estilo(ax):
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for l in ("top", "right"): ax.spines[l].set_visible(False)

# (a) sobreposto
T0, T1 = 30, 40
fig, ax = plt.subplots(figsize=(3.35, 2.45))
for proto, nome, cor in (("h3", "HTTP/3 (QUIC)", C3), ("h2", "HTTP/2 (TCP)", C2)):
    a = np.array(series[f"{proto}_extra_perda5_r{REP}"]); med = np.median(a[:, 1]) / 1000
    a = a[(a[:, 0] >= T0) & (a[:, 0] <= T1)]
    t, v = a[:, 0], a[:, 1] / 1000
    q = np.where(np.diff(t) > 0.35)[0] + 1
    for k, (tt, vv) in enumerate(zip(np.split(t, q), np.split(v, q))):
        ax.step(tt, vv, where="post", color=cor, lw=1.1, label=nome if k == 0 else None)
    ax.axhline(med, color=cor, lw=1.0, ls=(0, (3, 2)))
    ax.text(T1 + 0.1, med, f"{med:.1f} kB".replace(".", ","), color=cor, va="center", fontsize=7, fontweight="bold")
ax.set_xlim(T0, T1); ax.set_ylim(0, 20); estilo(ax)
ax.set_ylabel("Janela (kB)"); ax.set_xlabel("Tempo da execução (s)")
fig.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 0.925), handlelength=1.5)
fig.suptitle("Janela de congestionamento com 5% de perda", fontsize=9, fontweight="bold", color=INK, y=0.985)
fig.subplots_adjust(left=0.13, right=0.86, bottom=0.17, top=0.80); fig.savefig(f"{SAIDA}/janela_tempo.png", dpi=300, facecolor="white")

# (b) distribuicao: % do tempo em cada faixa de janela (3 execucoes juntas)
faixas = [0, 3, 6, 9, 12, 15, 18, 100]
rot = ["até 3", "3–6", "6–9", "9–12", "12–15", "15–18", "18+"]
fig, ax = plt.subplots(figsize=(3.35, 2.2))
larg = 0.4
for i, (proto, nome, cor) in enumerate((("h2", "HTTP/2 (TCP)", C2), ("h3", "HTTP/3 (QUIC)", C3))):
    v = np.concatenate([np.array(series[f"{proto}_extra_perda5_r{r}"])[:, 1] / 1000 for r in (1, 2, 3)])
    h, _ = np.histogram(v, bins=faixas); h = 100 * h / h.sum()
    x = np.arange(len(rot)) + (i - 0.5) * larg
    ax.bar(x, h, width=larg * 0.92, color=cor, label=nome, zorder=2)
ax.set_xticks(np.arange(len(rot)), rot); estilo(ax)
ax.set_xlabel("Tamanho da janela (kB)"); ax.set_ylabel("Tempo enviando (%)")
ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.13), handlelength=1.2)
fig.tight_layout(); fig.savefig(f"{SAIDA}/janela_distribuicao.png", dpi=300, facecolor="white")
