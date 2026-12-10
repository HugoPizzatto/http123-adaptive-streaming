"""Diagrama das pilhas de protocolos (HTTP/1.1, HTTP/2 e HTTP/3). Uso: python grafico_pilhas.py <pasta de saida>"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
INK, INK2, EIXO = "#0b0b0b", "#52514e", "#c3c2b7"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "DejaVu Serif"], "font.size": 7.5})
NEUTRO, TLS, TCP, QUIC, BAIXO = "#eef0f6", "#e4e3dc", "#fbd9c9", "#c9eedf", "#f3f2ee"
fig, ax = plt.subplots(figsize=(3.35, 1.75))
ax.set_xlim(0, 10); ax.set_ylim(-0.45, 4 * 0.82 + 0.4); ax.axis("off")
H, G = 0.82, 0.08
def caixa(x, y, w, h, txt, cor, bold=False):
    ax.add_patch(FancyBboxPatch((x + G / 2, y + G / 2), w - G, h - G, boxstyle="round,pad=0,rounding_size=0.08",
                                fc=cor, ec=EIXO, lw=0.7))
    ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", color=INK, fontsize=7.5,
            fontweight="bold" if bold else "normal")
cols = [(0.2, "HTTP/1.1"), (3.4, "HTTP/2"), (6.6, "HTTP/3")]
W = 3.0
for x, nome in cols:
    y0 = 0.0
    caixa(x, y0, W, H, "IP", BAIXO)
    if nome == "HTTP/3":
        caixa(x, y0 + H, W, H, "UDP", BAIXO)
        caixa(x, y0 + 2 * H, W, H, "QUIC + TLS 1.3", QUIC, bold=True)
    else:
        caixa(x, y0 + H, W, H, "TCP", TCP, bold=True)
        caixa(x, y0 + 2 * H, W, H, "TLS", TLS)
    caixa(x, y0 + 3 * H, W, H, nome, NEUTRO)
# fronteira aplicacao x sistema operacional
yb = 2 * H
ax.plot([0.1, 9.9], [yb, yb], color=INK2, lw=0.9, ls=(0, (4, 2)))
ax.text(0.15, 4 * H + 0.12, "Aplicação (navegador ou servidor)", ha="left", va="bottom", color=INK2, fontsize=7)
ax.text(0.15, -0.12, "Sistema operacional", ha="left", va="top", color=INK2, fontsize=7)
fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
fig.savefig(f"{sys.argv[1] if len(sys.argv) > 1 else '.'}/pilhas.png", dpi=300, facecolor="white")
