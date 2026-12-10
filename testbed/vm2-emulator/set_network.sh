#!/bin/bash
# Emulador de rede da VM2 - desenho "um fator de cada vez" (niveis de Trevisan et al., 2021)
# Uso: ./set_network.sh <condicao> | clean | status | lista
#
# Base: 50 Mbps, 10 ms, 0% de perda. Em cada condicao so UM fator muda.
#   - Banda e atraso: aplicados na descida (servidor -> cliente), placa enp0s8.
#     O atraso so num sentido soma o mesmo valor ao RTT.
#   - Perda: aplicada nos dois sentidos (enp0s8 e enp0s3), como em Trevisan et al.
#   - Sem jitter (evita reordenar pacotes, o que confundiria o efeito da latencia).

DOWN="enp0s8"   # VM2 -> cliente
UP="enp0s3"     # VM2 -> servidor

# Desliga GRO/GSO/TSO: sem isso o Linux junta pacotes e a perda/banda ficam imprecisas.
desliga_offloads() {
    for i in "$UP" "$DOWN"; do
        sudo ethtool -K "$i" gro off gso off tso off 2>/dev/null \
            || echo "Aviso: nao consegui ajustar offloads em $i (instale: sudo apt install -y ethtool)"
    done
}

limpa() {
    sudo tc qdisc del dev "$DOWN" root 2>/dev/null
    sudo tc qdisc del dev "$UP" root 2>/dev/null
}

# aplica <nome> <banda_kbit> <atraso_ms> <perda_%>
aplica() {
    local nome=$1 banda=$2 atraso=$3 perda=$4
    local burst=$(( banda * 1000 / 8 / 100 ))     # ~10 ms de dados na taxa configurada
    [ "$burst" -lt 15000 ] && burst=15000
    desliga_offloads
    limpa
    sudo tc qdisc add dev "$DOWN" root handle 1: netem delay "${atraso}ms" loss "${perda}%" limit 10000 || exit 1
    sudo tc qdisc add dev "$DOWN" parent 1:1 handle 10: tbf rate "${banda}kbit" burst "$burst" latency 100ms || exit 1
    if [ "$perda" != "0" ]; then
        sudo tc qdisc add dev "$UP" root netem loss "${perda}%" || exit 1
    fi
    echo "$(date +%T) $nome: banda=${banda}kbit atraso=${atraso}ms perda=${perda}%"
}

case "$1" in
    base)    aplica base   50000  10 0 ;;
    lat50)   aplica lat50  50000  50 0 ;;
    lat100)  aplica lat100 50000 100 0 ;;
    lat200)  aplica lat200 50000 200 0 ;;
    perda1)  aplica perda1 50000  10 1 ;;
    perda2)  aplica perda2 50000  10 2 ;;
    perda5)  aplica perda5 50000  10 5 ;;
    banda5)  aplica banda5  5000  10 0 ;;
    banda2)  aplica banda2  2000  10 0 ;;
    banda1)  aplica banda1  1000  10 0 ;;
    clean)   limpa; echo "$(date +%T) rede limpa (sem limitacoes)" ;;
    status)  echo "== $DOWN (descida)"; tc -s qdisc show dev "$DOWN"
             echo "== $UP (subida)";    tc -s qdisc show dev "$UP" ;;
    lista)   echo "base lat50 lat100 lat200 perda1 perda2 perda5 banda5 banda2 banda1" ;;
    *)       echo "Uso: ./set_network.sh <condicao> | clean | status | lista"
             echo "Condicoes: base lat50 lat100 lat200 perda1 perda2 perda5 banda5 banda2 banda1"
             exit 1 ;;
esac
