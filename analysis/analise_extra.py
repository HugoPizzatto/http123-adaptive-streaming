"""
Analise da rodada extra (perda de 5%): como TCP e QUIC reagiram as perdas.
Uso: python analise_extra.py <pasta da rodada complementar> <pasta de saida>
"""
import datetime
import gzip
import glob
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PASTA = Path(sys.argv[1])
SAIDA = Path(sys.argv[2])
SAIDA.mkdir(parents=True, exist_ok=True)
PASSO = 0.1  # s, grade de amostragem da janela


# ---------------- player (CSV) ----------------
def le_csv(arq):
    df = pd.read_csv(arq)
    fim = df.iloc[-1]
    toc = df[df["estado"] == "tocando"]
    alt = toc["resolucao"].astype(str).str.split("x").str[-1]
    return {
        "estado_final": fim["estado"],
        "startup_ms": float(fim["startup_ms"]),
        "bitrate_medio_kbps": toc["bitrate_kbps"].astype(float).mean(),
        "pct_1080p": 100 * (alt == "1080").mean(),
        "trocas_qualidade": int(fim["trocas_qualidade"]),
        "tempo_travado_s": float(fim["tempo_travado_s"]),
        "vazao_media_kbps": df.loc[df["estado"] != "iniciando", "vazao_kbps"].astype(float).mean(),
    }


# ---------------- emulador (tc) ----------------
def le_tc(arq):
    txt = Path(arq).read_text()
    out = {}
    for nome, iface in (("descida", "enp0s8"), ("subida", "enp0s3")):
        bloco = txt.split(f"== {iface}")[1]
        m = re.search(r"qdisc netem.*?Sent \d+ bytes (\d+) pkt \(dropped (\d+)", bloco, re.S)
        env, desc = int(m.group(1)), int(m.group(2))
        out[f"perda_real_{nome}_pct"] = 100 * desc / (env + desc)
        out[f"pacotes_{nome}"] = env + desc
    return out


# ---------------- TCP (nstat + ss) ----------------
def le_nstat(arq):
    v = {}
    for linha in Path(arq).read_text().splitlines():
        p = linha.split()
        if len(p) >= 2 and not linha.startswith("#"):
            v[p[0]] = int(p[1])
    return {
        "segmentos_enviados": v.get("TcpOutSegs", 0),
        "retransmitidos": v.get("TcpRetransSegs", 0),
        "timeouts": v.get("TcpExtTCPTimeouts", 0),
        "episodios_recuperacao": v.get("TcpExtTCPSackRecovery", 0),
        "sondas_perda": v.get("TcpExtTCPLossProbes", 0),
    }


def le_ss(arq):
    """Serie (t, janela total em bytes) somando conexoes com dados pendentes."""
    serie, t, soma, ativo, t0 = [], None, 0, False, None
    for linha in open(arq):
        if linha.startswith("# "):
            if t is not None and ativo:
                serie.append((t, soma))
            t = float(linha[2:])
            t0 = t if t0 is None else t0
            soma, ativo = 0, False
        elif "cwnd:" in linha:
            cwnd = int(re.search(r"cwnd:(\d+)", linha).group(1))
            mss = int(re.search(r" mss:(\d+)", linha).group(1))
            unacked = re.search(r"unacked:(\d+)", linha)
            notsent = re.search(r"notsent:(\d+)", linha)
            if (unacked and int(unacked.group(1)) > 0) or (notsent and int(notsent.group(1)) > 0):
                soma += cwnd * mss
                ativo = True
    if t is not None and ativo:
        serie.append((t, soma))
    return [(a - t0, b) for a, b in serie], t0


# ---------------- QUIC (qlog) ----------------
def le_qlog(arq):
    ev, wall = [], None
    abrir = gzip.open if str(arq).endswith(".gz") else open
    for linha in abrir(arq, "rb"):
        s = linha.strip(b"\x1e").strip()
        try:
            e = json.loads(s)
        except Exception:
            continue
        if "trace" in e:
            w = e["trace"]["common_fields"]["reference_time"]["wall_clock_time"]
            wall = datetime.datetime.fromisoformat(w[:26].replace("Z", "") + "+00:00").timestamp()
        elif "time" in e:
            ev.append(e)
    return wall, ev


def resume_quic(pasta, t0_ss):
    tot = dict(segmentos_enviados=0, retransmitidos=0, timeouts=0, episodios_recuperacao=0,
               sondas_perda=0, voltas_slow_start=0)
    passos = {}  # tempo absoluto da grade -> soma das janelas ativas
    for arq in glob.glob(str(pasta / "*.sqlog*")):
        wall, ev = le_qlog(arq)
        cw, inflight = None, 0
        mudancas = []
        for e in ev:
            n, d = e["name"], e["data"]
            if n == "transport:packet_sent":
                tot["segmentos_enviados"] += 1
            elif n == "recovery:packet_lost":
                tot["retransmitidos"] += 1
            elif n == "recovery:loss_timer_updated" and d.get("event_type") == "expired" and d.get("timer_type") == "pto":
                tot["timeouts"] += 1
            elif n == "recovery:congestion_state_updated":
                if d.get("new") == "recovery":
                    tot["episodios_recuperacao"] += 1
            elif n == "recovery:metrics_updated":
                if "congestion_window" in d:
                    cw = d["congestion_window"]
                if "bytes_in_flight" in d:
                    inflight = d["bytes_in_flight"]
                if cw is not None:
                    mudancas.append((wall + e["time"] / 1000, cw, inflight))
        # volta ao slow start depois do inicio = colapso da janela (congestionamento persistente)
        estados = [e["data"].get("new") for e in ev if e["name"] == "recovery:congestion_state_updated"]
        tot["voltas_slow_start"] += max(0, estados.count("slow_start") - 1)
        # amostra a janela na grade de 0,1 s enquanto ha dados em transito
        for i, (t, c, f) in enumerate(mudancas):
            t_fim = mudancas[i + 1][0] if i + 1 < len(mudancas) else t
            if f <= 0:
                continue
            k = np.ceil(t / PASSO) * PASSO
            while k < t_fim:
                passos[round(k, 1)] = passos.get(round(k, 1), 0) + c
                k += PASSO
    serie = sorted((k - t0_ss, v) for k, v in passos.items())
    return tot, serie


# ---------------- percorre as execucoes ----------------
linhas, series = [], {}
for arq in sorted(PASTA.glob("metricas_h*_extra_perda5_r*_*.csv")):
    m = re.search(r"metricas_(h[123])_extra_perda5_r(\d)_", arq.name)
    proto, rep = m.group(1), int(m.group(2))
    nome = f"{proto}_extra_perda5_r{rep}"
    reg = {"protocolo": proto, "repeticao": rep, **le_csv(arq), **le_tc(PASTA / f"{nome}_tc.txt")}
    pasta_vm1 = PASTA / "vm1" / nome
    serie_tcp, t0 = le_ss(pasta_vm1 / "ss.txt")
    if proto == "h3":
        q, serie = resume_quic(pasta_vm1, t0)
        reg.update(q)
    else:
        reg.update(le_nstat(pasta_vm1 / "nstat.txt"))
        reg["voltas_slow_start"] = reg["timeouts"]  # no TCP do Linux, cada timeout zera a janela
        serie = serie_tcp
    jan = np.array([v for _, v in serie], dtype=float)
    reg["janela_mediana_kB"] = np.median(jan) / 1000 if len(jan) else np.nan
    reg["janela_media_kB"] = jan.mean() / 1000 if len(jan) else np.nan
    reg["pct_tempo_janela_ate_6kB"] = 100 * (jan <= 6000).mean() if len(jan) else np.nan
    reg["retrans_pct"] = 100 * reg["retransmitidos"] / reg["segmentos_enviados"]
    linhas.append(reg)
    series[nome] = serie

ex = pd.DataFrame(linhas).sort_values(["protocolo", "repeticao"])
ex.to_csv(SAIDA / "extra_execucoes.csv", index=False)
cols = ["perda_real_descida_pct", "perda_real_subida_pct", "segmentos_enviados", "retransmitidos", "retrans_pct",
        "timeouts", "voltas_slow_start", "episodios_recuperacao", "janela_mediana_kB", "janela_media_kB",
        "pct_tempo_janela_ate_6kB", "bitrate_medio_kbps", "pct_1080p", "vazao_media_kbps", "startup_ms",
        "trocas_qualidade", "tempo_travado_s"]
res = ex.groupby("protocolo")[cols].agg(["mean", "std"])
res.to_csv(SAIDA / "extra_resumo.csv")
pd.set_option("display.width", 250)
print(ex[["protocolo", "repeticao", "estado_final"] + cols].round(2).to_string())
print()
print(res.round(2).T.to_string())
with open(SAIDA / "series.json", "w") as f:
    json.dump(series, f)
