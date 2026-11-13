#!/usr/bin/env bash
set -euo pipefail

if ! command -v xvfb-run >/dev/null || ! command -v xterm >/dev/null || ! command -v scrot >/dev/null; then
    lint-imports --no-cache 2>&1 | tee arquitectura.log
    exit 0
fi

# La captura corresponde a un terminal real ejecutando import-linter.
# El código de salida original se propaga después de guardar la imagen.
xvfb-run -a -s "-screen 0 1360x1160x24" bash -s <<'CAPTURE'
set -euo pipefail
capture_tmp=$(mktemp -d)
export ARCH_CAPTURE_TMP="$capture_tmp"
trap 'rm -f "$capture_tmp/status" "$capture_tmp/done"; rmdir "$capture_tmp"' EXIT

xterm -title "Arquitectura - import-linter" -fa "DejaVu Sans Mono" -fs 10 \
    -geometry 165x67+0+0 -bg '#10151c' -fg '#e6edf3' -e bash -c '
    printf "Commit: %s\nComando: lint-imports --no-cache\n\n" "${GITHUB_SHA:-local}"
    lint-imports --no-cache 2>&1 | tee arquitectura.log
    result=${PIPESTATUS[0]}
    if [ "$result" -eq 0 ]; then
        printf "\n\033[32mCodigo de salida: %s\033[0m\n" "$result"
    else
        printf "\n\033[31mCodigo de salida: %s\033[0m\n" "$result"
    fi
    printf "%s" "$result" > "$ARCH_CAPTURE_TMP/status"
    while [ ! -f "$ARCH_CAPTURE_TMP/done" ]; do sleep 0.2; done
' &
terminal_pid=$!

for attempt in $(seq 1 300); do
    if [ -f "$capture_tmp/status" ]; then break; fi
    if ! kill -0 "$terminal_pid" 2>/dev/null; then
        echo "El terminal terminó antes de registrar el resultado" >&2
        exit 1
    fi
    sleep 0.2
done
if [ ! -f "$capture_tmp/status" ]; then
    kill "$terminal_pid" 2>/dev/null || true
    echo "Tiempo agotado esperando import-linter" >&2
    exit 1
fi

scrot -d 2 arquitectura.png
result=$(cat "$capture_tmp/status")
touch "$capture_tmp/done"
wait "$terminal_pid"
cat arquitectura.log
echo "Codigo de salida: $result"
exit "$result"
CAPTURE
