#!/bin/bash
# Rodada extra, a partir da VM3: perda de 5%, 3 protocolos x 3 repeticoes,
# com coleta interna no servidor (VM1) e no emulador (VM2).
#   ./rodar_extra.sh teste     -> 1 teste h2 e 1 h3, para conferir se tudo e gravado
#   ./rodar_extra.sh completo  -> os 9 testes (ordem sorteada em cada repeticao)
# Se for interrompido, rode o mesmo comando de novo: os testes ja feitos sao pulados.

VM1="aluno@192.168.10.10"
VM2="aluno@192.168.20.1"
REPETICOES=3
PROTOCOLOS="h1 h2 h3"
CSV_DIR="$HOME/resultados"          # onde o Chrome salva o CSV
PASTA="$HOME/resultados_extra"      # onde fica tudo desta rodada
LOG="$PASTA/execucao.log"
LIMITE_S=900
ESPERA_QUIC_S=45                    # tempo para o servidor fechar a conexao QUIC e gravar o log

mkdir -p "$PASTA" "$CSV_DIR"
cd "$HOME" || exit 1

log()  { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
ssh1() { ssh -o BatchMode=yes -o ConnectTimeout=10 "$VM1" "$@"; }
ssh2() { ssh -o BatchMode=yes -o ConnectTimeout=10 "$VM2" "$@"; }

fecha_chrome() {
    pkill -f -- "--user-data-dir=/tmp/chrome_" 2>/dev/null
    sleep 2
    pkill -9 -f -- "--user-data-dir=/tmp/chrome_" 2>/dev/null
    find /tmp -maxdepth 1 -type d -name 'chrome_*' -exec rm -rf {} + 2>/dev/null
}

# roda_um <protocolo> <nome>
roda_um() {
    local proto=$1 nome=$2
    local id="${proto}_${nome}"
    local padrao="metricas_${proto}_${nome}_"

    if ls "$PASTA/$padrao"*.csv >/dev/null 2>&1; then
        log "PULANDO  $id (ja existe)"
        return
    fi

    ssh2 "./set_network.sh clean" >> "$LOG" 2>&1
    if ! ssh1 "./coleta_vm1.sh inicio $id" >> "$LOG" 2>&1; then
        log "ERRO     nao consegui iniciar a coleta na VM1 ($id)"
        return
    fi
    if ! ssh2 "./set_network.sh perda5" >> "$LOG" 2>&1; then
        log "ERRO     nao consegui aplicar perda5 na VM2 ($id)"
        ssh1 "./coleta_vm1.sh fim $id" >> "$LOG" 2>&1
        return
    fi
    sleep 2

    log "INICIO   $id"
    ./abrir_chrome.sh "$proto" "$nome" >> "$LOG" 2>&1

    local t=0
    until ls "$CSV_DIR/$padrao"*.csv >/dev/null 2>&1; do
        sleep 5; t=$((t + 5))
        if [ "$t" -ge "$LIMITE_S" ]; then
            log "TIMEOUT  $id (sem CSV apos ${LIMITE_S}s)"
            break
        fi
    done
    sleep 2
    fecha_chrome

    # contadores do emulador: quantos pacotes passaram e quantos foram descartados
    ssh2 "./set_network.sh status" > "$PASTA/${id}_tc.txt" 2>&1
    ssh2 "./set_network.sh clean" >> "$LOG" 2>&1

    [ "$proto" = "h3" ] && sleep "$ESPERA_QUIC_S"
    ssh1 "./coleta_vm1.sh fim $id" >> "$LOG" 2>&1

    mv "$CSV_DIR/$padrao"*.csv "$PASTA/" 2>/dev/null
    log "FIM      $id (${t}s)"
    sleep 5
}

case "$1" in
    teste)
        fecha_chrome
        log "=== TESTE: h2 e h3 com perda5 ==="
        rm -f "$PASTA"/metricas_h[23]_extra_teste_*.csv
        roda_um h2 extra_teste
        roda_um h3 extra_teste
        echo
        echo "==== CONFERENCIA ===="
        echo "-- TCP (h2): linhas com janela anotadas (deve ser mais de 100):"
        ssh1 "grep -c cwnd extra/h2_extra_teste/ss.txt"
        echo "-- QUIC (h3): log do QUIC (deve aparecer pelo menos um arquivo .sqlog):"
        ssh1 "ls -la extra/h3_extra_teste | grep sqlog || echo 'NENHUM .sqlog ENCONTRADO'"
        echo "-- Emulador (h3): pacotes descartados (procure 'dropped'):"
        grep -m1 dropped "$PASTA/h3_extra_teste_tc.txt"
        echo "-- CSVs gerados:"
        ls "$PASTA"/metricas_*extra_teste*.csv
        ;;
    completo)
        fecha_chrome
        log "=== RODADA EXTRA: perda5, $((REPETICOES * 3)) testes ==="
        for rep in $(seq 1 "$REPETICOES"); do
            log "--- repeticao $rep de $REPETICOES ---"
            for p in $(printf '%s\n' $PROTOCOLOS | shuf); do
                roda_um "$p" "extra_perda5_r${rep}"
            done
        done
        ;;
    *)
        echo "Uso: ./rodar_extra.sh teste | completo"
        exit 1
        ;;
esac

ssh2 "./set_network.sh clean" >> "$LOG" 2>&1
feitos=$(ls "$PASTA"/metricas_*_extra_perda5_r*.csv 2>/dev/null | wc -l)
log "=== FIM. CSVs da rodada extra: $feitos de $((REPETICOES * 3)) ==="
