#!/bin/bash
# Abre o Chrome da VM3 forcando um protocolo, com perfil novo (sem cache).
# Uso: ./abrir_chrome.sh h1|h2|h3 nome_do_cenario
# Ex.: ./abrir_chrome.sh h3 cenario2
# O teste comeca sozinho e, ao fim do video, o CSV vai para ~/resultados

SITE="servidor.tcc"
PROTOCOLO="$1"
CENARIO="${2:-sem_cenario}"
PASTA="$HOME/resultados"

HASH=$(echo | openssl s_client -connect $SITE:443 -servername $SITE 2>/dev/null \
  | openssl x509 -pubkey -noout | openssl pkey -pubin -outform der \
  | openssl dgst -sha256 -binary | base64)
[ -z "$HASH" ] && { echo "Nao consegui ler o certificado do servidor"; exit 1; }

case "$PROTOCOLO" in
  h1) PROTO="--disable-quic --disable-http2" ;;
  h2) PROTO="--disable-quic" ;;
  h3) PROTO="--enable-quic --origin-to-force-quic-on=$SITE:443" ;;
  *)  echo "Uso: ./abrir_chrome.sh h1|h2|h3 nome_do_cenario"; exit 1 ;;
esac

# Perfil novo a cada execucao, ja configurado para salvar o CSV em ~/resultados sem perguntar
mkdir -p "$PASTA"
PERFIL=$(mktemp -d /tmp/chrome_XXXXXX)
mkdir -p "$PERFIL/Default"
echo "{\"download\":{\"default_directory\":\"$PASTA\",\"prompt_for_download\":false}}" > "$PERFIL/Default/Preferences"

export DISPLAY=${DISPLAY:-:0}
echo "$(date +%T) Abrindo Chrome: protocolo=$PROTOCOLO cenario=$CENARIO"
google-chrome --user-data-dir="$PERFIL" --ignore-certificate-errors-spki-list="$HASH" \
  --no-first-run --no-default-browser-check --autoplay-policy=no-user-gesture-required \
  $PROTO "https://$SITE/?proto=$PROTOCOLO&cenario=$CENARIO" > /dev/null 2>&1 &
