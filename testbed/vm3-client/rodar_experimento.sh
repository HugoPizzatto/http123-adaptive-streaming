#!/bin/bash
# Roda o experimento sozinho, a partir da VM3.
#   ./rodar_experimento.sh teste     -> conferencia rapida: condicao "base" nos 3 protocolos
#   ./rodar_experimento.sh completo  -> 10 condicoes x 3 protocolos x REPETICOES
#
# Em cada repeticao, a ordem das 30 combinacoes (condicao x protocolo) e sorteada,
# para que nenhum protocolo seja sempre testado no mesmo horario.
# Se for interrompido, rode o mesmo comando de novo: os testes ja feitos sao pulados.

VM2="aluno@192.168.20.1"
REPETICOES=5
CONDICOES="base lat50 lat100 lat200 perda1 perda2 perda5 banda5 banda2 banda1"
PROTOCOLOS="h1 h2 h3"
PASTA="$HOME/resultados"
LOG="$PASTA/execucao.log"
LIMITE_S=900      # tempo maximo de um teste (15 min)
PAUSA_S=5         # pausa entre testes

mkdir -p "$PASTA"
cd "$HOME" || exit 1

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

fecha_chrome() {
    pkill -f -- "--user-data-dir=/tmp/chrome_" 2>/dev/null
    sleep 2
    pkill -9 -f -- "--user-data-dir=/tmp/chrome_" 2>/dev/null
    find /tmp -maxdepth 1 -type d -name 'chrome_*' -exec rm -rf {} + 2>/dev/null
}

# roda_um <protocolo> <condicao> <nome_do_teste> <pular_se_existir: sim|nao>
roda_um() {
    local proto=$1 cond=$2 nome=$3 pular=$4
    local padrao="$PASTA/metricas_${proto}_${nome}_"

    if [ "$pular" = "sim" ] && ls "$padrao"*.csv >/dev/null 2>&1; then
        log "PULANDO  $proto $nome (ja existe)"
        return
    fi

    if ! ssh -o BatchMode=yes -o ConnectTimeout=10 "$VM2" "./set_network.sh $cond" >> "$LOG" 2>&1; then
        log "ERRO     nao consegui aplicar '$cond' na VM2; teste $proto $nome nao rodou"
        return
    fi
    sleep 2

    log "INICIO   $proto $nome"
    if ! ./abrir_chrome.sh "$proto" "$nome" >> "$LOG" 2>&1; then
        log "ERRO     abrir_chrome.sh falhou para $proto $nome"
        return
    fi

    local t=0
    until ls "$padrao"*.csv >/dev/null 2>&1; do
        sleep 5; t=$((t + 5))
        if [ "$t" -ge "$LIMITE_S" ]; then
            log "TIMEOUT  $proto $nome (sem CSV apos ${LIMITE_S}s)"
            break
        fi
    done
    sleep 2
    fecha_chrome
    log "FIM      $proto $nome (${t}s)"
    sleep "$PAUSA_S"
}

case "$1" in
    teste)
        fecha_chrome
        log "=== TESTE RAPIDO: base x 3 protocolos ==="
        for p in $(printf '%s\n' $PROTOCOLOS | shuf); do
            roda_um "$p" base base_teste nao
        done
        ;;
    completo)
        fecha_chrome
        total=$(( $(echo $CONDICOES | wc -w) * $(echo $PROTOCOLOS | wc -w) * REPETICOES ))
        log "=== EXPERIMENTO COMPLETO: $total testes ==="
        for rep in $(seq 1 "$REPETICOES"); do
            log "--- repeticao $rep de $REPETICOES ---"
            for par in $(for c in $CONDICOES; do for p in $PROTOCOLOS; do echo "$p:$c"; done; done | shuf); do
                p=${par%%:*}; c=${par#*:}
                roda_um "$p" "$c" "${c}_r${rep}" sim
            done
        done
        ;;
    *)
        echo "Uso: ./rodar_experimento.sh teste | completo"
        exit 1
        ;;
esac

ssh -o BatchMode=yes "$VM2" "./set_network.sh clean" >> "$LOG" 2>&1
feitos=$(ls "$PASTA"/metricas_*_r[0-9]*.csv 2>/dev/null | wc -l)
log "=== FIM. CSVs do experimento completo na pasta: $feitos ==="
