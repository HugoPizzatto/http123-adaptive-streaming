# HTTP/1.1, HTTP/2 and HTTP/3 in adaptive video streaming

Data, scripts and analysis of the undergraduate final project **"HTTP/1.1, HTTP/2 e HTTP/3 no streaming adaptativo de vídeo: uma avaliação sob condições de rede adversas"** (*HTTP/1.1, HTTP/2 and HTTP/3 in adaptive video streaming: an evaluation under adverse network conditions*), Computer Science program, Universidade de Passo Fundo (UPF), Brazil, 2026.

- **Author:** Hugo Pizzatto
- **Advisor:** Marco Antonio Sandini Trentin

The project compares HTTP/1.1, HTTP/2 and HTTP/3 for MPEG-DASH adaptive video delivery, on a testbed of three virtual machines, varying one network factor at a time: latency (50, 100 and 200 ms), packet loss (1, 2 and 5%) and bandwidth (5, 2 and 1 Mbps), starting from a baseline of 50 Mbps, 10 ms and no loss. The main round had 150 runs (3 protocols × 10 conditions × 5 repetitions). A complementary round of 9 runs with 5% loss recorded the internal behavior of TCP and QUIC.

> **Language note:** the scripts, the raw data and the figures are kept exactly as they were used in the experiment and in the thesis, so their comments, file names, column names and labels are in Portuguese. This README explains each of them in English.

## Repository structure

```
testbed/                  scripts used on the virtual machines
  vm1-server/             player page (index.html) and TCP/QUIC logging for the complementary round
  vm2-emulator/           network emulation (tc, netem and tbf)
  vm3-client/             Chrome launcher and experiment automation
data/
  main_round/             150 CSV files (one per run), collection log and failed attempts
  complementary_round/    9 CSV files, tc counters, ss/nstat/qlog records and failed attempts
analysis/                 Python scripts that produce the tables, statistical tests and figures
results/
  tables/                 processed results (means, standard deviations, Kruskal-Wallis tests)
  figures/                figures used in the thesis
```

## Testbed

| Machine | Role | Software |
|---|---|---|
| VM1 (192.168.10.10) | Web server | Caddy v2.11.4 (HTTP/1.1, HTTP/2 and HTTP/3 with quic-go v0.59.1), self-signed certificate for `servidor.tcc` |
| VM2 (192.168.10.1 / 192.168.20.1) | Router and network emulator | `tc` with `netem` and `tbf`; GRO, GSO and TSO disabled |
| VM3 (192.168.20.10) | Client | Google Chrome 152.0.7977.64, dash.js 4.7.4 |

All three VMs run Ubuntu 26.04 LTS (kernel 7.0) with 2 vCPUs and 2 GB of RAM, on Oracle VirtualBox 7.2.14. The video is the first 120 s of *Big Buck Bunny* (Blender Foundation), encoded in H.264 with 2 s segments and five representations: 1080p (4000 kbps), 720p (2000 kbps), 480p (800 kbps), 360p (400 kbps) and 240p (200 kbps), with 64 kbps AAC audio.

### Network emulation (VM2)

`testbed/vm2-emulator/set_network.sh` applies each condition:

- **Server → client (`enp0s8`):** `netem` with the condition's delay and loss and a queue of up to 10,000 packets; below it, `tbf` with the condition's rate, a burst equal to 10 ms of data at that rate (minimum of 15,000 bytes) and a maximum queue latency of 100 ms.
- **Client → server (`enp0s3`):** only `netem` with the condition's loss, when there is loss.

Example for the 5% loss condition:

```
tc qdisc add dev enp0s8 root handle 1: netem delay 10ms loss 5% limit 10000
tc qdisc add dev enp0s8 parent 1:1 handle 10: tbf rate 50000kbit burst 62500 latency 100ms
tc qdisc add dev enp0s3 root netem loss 5%
```

Usage: `./set_network.sh <condition> | clean | status | lista`, where the conditions are `base lat50 lat100 lat200 perda1 perda2 perda5 banda5 banda2 banda1` (*lat* = latency, *perda* = loss, *banda* = bandwidth).

### Client (VM3)

- `abrir_chrome.sh h1|h2|h3 <name>` opens Chrome with a fresh profile and forces the protocol:
  - HTTP/1.1: `--disable-quic --disable-http2`
  - HTTP/2: `--disable-quic`
  - HTTP/3: `--enable-quic --origin-to-force-quic-on=servidor.tcc:443`
- `rodar_experimento.sh teste | completo` runs the main round (*teste* = quick check, *completo* = full round), shuffling the order of the 30 combinations in each repetition.
- `rodar_extra.sh teste | completo` runs the complementary round (5% loss, 3 repetitions per protocol) and triggers the logging on VM1.

VM3 reaches VM1 and VM2 over SSH with key-based authentication. The player page (`testbed/vm1-server/index.html`) starts playback automatically, records the metrics every second and saves a CSV file when the video ends.

### Transport logging (VM1, complementary round)

`coleta_vm1.sh inicio|fim <name>` (*inicio* = start, *fim* = stop) records, during each run:

- `ss.txt`: state of the TCP connections to the client every 0.1 s (congestion window, RTT and retransmissions), from `ss`;
- `nstat.txt`: TCP totals for the run (segments sent, retransmitted and retransmission timeouts), from `nstat`;
- `*.sqlog.gz`: internal log of the QUIC connections in qlog format, written by quic-go when Caddy is started with the `QLOGDIR` environment variable (compressed with gzip).

## Data

### Main round (`data/main_round/`)

Each file `metricas_<protocol>_<condition>_r<repetition>_<date-time>.csv` has one row per second of playback:

| Column | Description |
|---|---|
| `t_s` | time since the page started (s) |
| `estado` | player state: `iniciando` (starting), `tocando` (playing), `travado` (stalled), or how the run ended (`fim` = finished, `erro_...` = player error) |
| `tempo_video_s` | video position (s) |
| `resolucao` | displayed resolution |
| `bitrate_kbps` | bitrate of the displayed representation (kbps) |
| `buffer_s` | video downloaded but not yet played (s) |
| `vazao_kbps` | throughput estimated by the player (kbps) |
| `startup_ms` | startup time, from page load to the first frame (ms) |
| `travamentos` | number of stalls so far |
| `tempo_travado_s` | total stall time so far (s) |
| `trocas_qualidade` | number of quality switches so far |
| `protocolo_segmentos` | protocol used for the segments, read from the Resource Timing API |
| `proto_pedido` | protocol requested for the run (`h1`, `h2` or `h3`) |
| `cenario` | condition and repetition |

The `failures/` folder keeps the attempts that were interrupted by a failed segment download and were then repeated. Two other attempts were stopped by the script's time limit and produced no CSV.

### Complementary round (`data/complementary_round/`)

For each run: the player CSV (same format as above), the `tc` counters on VM2 (`*_tc.txt`, with the total number of packets sent and dropped) and, in `vm1/<run>/`, the `ss`, `nstat` and qlog records. The `failures/` folder keeps the two HTTP/3 attempts that failed and were repeated; in both, the `ss` log on VM1 stopped for about 6 minutes, which indicates that the server VM stopped responding during that period.

## Reproducing the analysis

Requires Python 3 and the libraries in `analysis/requirements.txt`:

```
pip install -r analysis/requirements.txt

# main round: tables and statistical tests, then figures
python analysis/analise.py data/main_round output
python analysis/graficos.py output
python analysis/grafico_resolucoes.py output output

# complementary round: transport indicators and congestion window figure
python analysis/analise_extra.py data/complementary_round output_extra
python analysis/grafico_janela.py output_extra/series.json output_extra

# protocol stack diagram
python analysis/grafico_pilhas.py output
```

The generated results match those in `results/tables/`.

## Main results

- **High latency:** at 200 ms, HTTP/3 started playback in 1.14 s, versus 1.69 s for HTTP/1.1 and 2.05 s for HTTP/2, and kept throughput above 44 Mbps, while throughput over TCP dropped to about 19 Mbps.
- **5% packet loss:** HTTP/3 kept an average of 3,373 kbps and spent 73% of the time at 1080p, versus about 1,700 kbps and 2% at 1080p for HTTP/1.1 and HTTP/2.
- **Limited bandwidth:** no advantage for HTTP/3; at 2 and 1 Mbps, HTTP/2 reached slightly higher bitrates.
- **Cause:** under loss, all three protocols lost the same share of packets, but TCP had 31 to 41 retransmission timeouts per run, each one reducing the congestion window to a single packet, while QUIC kept a window almost twice as large (median of 10.1 kB versus 5.8 kB).

These results apply to the implementations evaluated (the Linux TCP stack and the quic-go library), in a virtualized environment, with one network factor varied at a time.
