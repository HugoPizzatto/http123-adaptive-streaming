"""
Gera as figuras de resultados a partir de execucoes.csv (saida do analise.py).
Linhas = media das 5 repeticoes; pontos pequenos = cada repeticao.
Uso: python graficos.py <pasta_saida_da_analise>
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PASTA = Path(sys.argv[1] if len(sys.argv) > 1 else "analise")
ex = pd.read_csv(PASTA / "execucoes.csv")

INK, INK2, GRID, EIXO = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"
SERIES = {  # cor fixa por protocolo + marcador e traco como segunda codificacao (impressao P&B)
    "h1": dict(nome="HTTP/1.1", cor="#2a78d6", marker="o", ls="-"),
    "h2": dict(nome="HTTP/2", cor="#eb6834", marker="s", ls="--"),
    "h3": dict(nome="HTTP/3", cor="#1baf7a", marker="^", ls=":"),
}
PAINEIS = [
    ("Latência", "Atraso adicional (ms)", ["base", "lat50", "lat100", "lat200"], ["10\n(base)", "50", "100", "200"]),
    ("Perda de pacotes", "Perda (%)", ["base", "perda1", "perda2", "perda5"], ["0\n(base)", "1", "2", "5"]),
    ("Largura de banda", "Banda (Mbps)", ["base", "banda5", "banda2", "banda1"], ["50\n(base)", "5", "2", "1"]),
]

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "font.size": 9, "axes.edgecolor": EIXO, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": INK,
})


def figura(metrica, escala, rotulo_y, arquivo, ylim0=True, compartilhar_y=True):
    fig, eixos = plt.subplots(1, 3, figsize=(6.3, 2.55), sharey=compartilhar_y)
    for ax, (titulo, rotulo_x, conds, ticks) in zip(eixos, PAINEIS):
        for k, (proto, s) in enumerate(SERIES.items()):
            sub = ex[ex["protocolo"] == proto]
            media = sub.groupby("condicao")[metrica].mean().reindex(conds) * escala
            desloc = (k - 1) * 0.11
            # cada repeticao como ponto pequeno (n = 5 por combinacao); a linha liga as medias
            for i, c in enumerate(conds):
                vals = sub.loc[sub["condicao"] == c, metrica] * escala
                ax.scatter([i + desloc] * len(vals), vals, s=7, color=s["cor"], alpha=0.45,
                           linewidths=0, zorder=2)
            ax.plot([i + desloc for i in range(len(conds))], media, color=s["cor"], marker=s["marker"],
                    ls=s["ls"], lw=1.6, ms=5.5, mec="white", mew=0.6, label=s["nome"], zorder=3)
        ax.set_title(titulo, pad=6)
        ax.set_xticks(range(len(conds)), ticks)
        ax.set_xlabel(rotulo_x, color=INK2)
        ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
        ax.tick_params(length=0)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
        ax.spines["left"].set_visible(not compartilhar_y or ax is eixos[0])
    if ylim0:  # depois de desenhar todos os paineis, para nao cortar nenhum ponto
        for ax in eixos:
            ax.autoscale_view()
            ax.set_ylim(bottom=0)
    eixos[0].set_ylabel(rotulo_y)
    alcas, nomes = eixos[0].get_legend_handles_labels()
    fig.legend(alcas, nomes, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02),
               handlelength=2.6, columnspacing=1.6)
    fig.tight_layout(rect=(0, 0, 1, 0.92), w_pad=1.2)
    fig.savefig(PASTA / arquivo, dpi=300, facecolor="white")
    plt.close(fig)
    print("gerado:", PASTA / arquivo)


figura("startup_ms", 1 / 1000, "Tempo de início (s)", "fig_tempo_inicio.png")
figura("bitrate_medio_kbps", 1, "Taxa de bits média (kbps)", "fig_taxa_bits.png")
figura("vazao_media_kbps", 1 / 1000, "Vazão estimada (Mbps)", "fig_vazao.png", compartilhar_y=False)


ALTURA = 3.4  # polegadas; menor para caberem duas figuras numa coluna


def figura_coluna(metrica, escala, rotulo_y, arquivo, compartilhar_y=True, titulo_fig="", altura=None):
    ALTURA_ = altura or ALTURA
    """Versao para uma coluna do modelo da UPF (8,5 cm): os 3 paineis empilhados."""
    with plt.rc_context({"font.size": 7.5, "axes.titlesize": 8}):
        fig, eixos = plt.subplots(3, 1, figsize=(3.35, ALTURA_), sharey=compartilhar_y)
        for ax, (titulo, rotulo_x, conds, ticks) in zip(eixos, PAINEIS):
            for k, (proto, s) in enumerate(SERIES.items()):
                sub = ex[ex["protocolo"] == proto]
                media = sub.groupby("condicao")[metrica].mean().reindex(conds) * escala
                desloc = (k - 1) * 0.11
                for i, c in enumerate(conds):
                    vals = sub.loc[sub["condicao"] == c, metrica] * escala
                    ax.scatter([i + desloc] * len(vals), vals, s=5, color=s["cor"], alpha=0.45,
                               linewidths=0, zorder=2)
                ax.plot([i + desloc for i in range(len(conds))], media, color=s["cor"], marker=s["marker"],
                        ls=s["ls"], lw=1.3, ms=4, mec="white", mew=0.5, label=s["nome"], zorder=3)
            ax.set_title("Variando " + {"Latência": "a latência", "Perda de pacotes": "a perda de pacotes", "Largura de banda": "a largura de banda"}[titulo], loc="left", pad=3, fontweight="normal", color=INK2)
            ax.set_xticks(range(len(conds)), [t.replace("\n", " ") for t in ticks])
            ax.set_xlabel(rotulo_x, color=INK2, labelpad=1)
            ax.set_ylabel(rotulo_y)
            ax.grid(axis="y", color=GRID, lw=0.5, zorder=0)
            ax.tick_params(length=0, pad=2)
            for lado in ("top", "right"):
                ax.spines[lado].set_visible(False)
        for ax in eixos:
            ax.autoscale_view()
            ax.set_ylim(bottom=0)
        alcas, nomes = eixos[0].get_legend_handles_labels()
        fig.suptitle(titulo_fig, fontsize=9, fontweight="bold", color=INK, y=0.995)
        fig.legend(alcas, nomes, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1 - 0.16 / ALTURA_),
                   handlelength=2.4, columnspacing=1.2)
        fig.tight_layout(rect=(0, 0, 1, 1 - 0.21 / ALTURA_), h_pad=0.6)
        fig.savefig(PASTA / arquivo, dpi=300, facecolor="white")
        plt.close(fig)
        print("gerado:", PASTA / arquivo)


figura_coluna("startup_ms", 1 / 1000, "Tempo de início (s)", "col_tempo_inicio.png", titulo_fig="Tempo de início")
figura_coluna("bitrate_medio_kbps", 1, "Taxa média (kbps)", "col_taxa_bits.png", titulo_fig="Taxa de bits média")
figura_coluna("vazao_media_kbps", 1 / 1000, "Vazão (Mbps)", "col_vazao.png", compartilhar_y=False,
              titulo_fig="Vazão média estimada pelo player", altura=4.15)
