#!/bin/bash
# Coleta "por dentro" na VM1 (servidor) durante a rodada extra.
#   ./coleta_vm1.sh inicio <nome>   -> zera contadores e comeca a anotar o TCP
#   ./coleta_vm1.sh fim <nome>      -> para, salva contadores e recolhe o log do QUIC
#
# O que fica em ~/extra/<nome>/:
#   ss.txt     estado de cada conexao TCP com o cliente a cada 0,1 s
#              (janela de congestionamento, RTT, retransmissoes...)
#   nstat.txt  totais do TCP no periodo (retransmissoes, timeouts...)
#   *.sqlog    log interno do QUIC gravado pelo Caddy (so nos testes h3)

PASTA="$HOME/extra"
QLOG="/var/log/qlog"
CLIENTE="192.168.20.10"
nome="$2"

case "$1" in
  inicio)
    [ -z "$nome" ] && { echo "Uso: ./coleta_vm1.sh inicio <nome>"; exit 1; }
    mkdir -p "$PASTA/$nome"
    rm -f "$QLOG"/*.sqlog 2>/dev/null
    nstat -n
    nohup "$0" loop "$PASTA/$nome/ss.txt" > /dev/null 2>&1 < /dev/null &
    echo $! > "$PASTA/$nome/ss.pid"
    echo "coleta iniciada: $nome"
    ;;
  loop)
    while true; do
      echo "# $(date +%s.%N)"
      ss -tinH state established "( sport = :443 and dst $CLIENTE )"
      sleep 0.1
    done > "$2"
    ;;
  fim)
    [ -z "$nome" ] && { echo "Uso: ./coleta_vm1.sh fim <nome>"; exit 1; }
    kill "$(cat "$PASTA/$nome/ss.pid" 2>/dev/null)" 2>/dev/null
    rm -f "$PASTA/$nome/ss.pid"
    nstat > "$PASTA/$nome/nstat.txt"
    mv "$QLOG"/*.sqlog "$PASTA/$nome/" 2>/dev/null
    echo "coleta encerrada: $nome"
    ls -la "$PASTA/$nome"
    ;;
  *)
    echo "Uso: ./coleta_vm1.sh inicio <nome> | fim <nome>"
    exit 1
    ;;
esac
