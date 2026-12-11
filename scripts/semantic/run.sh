#!/usr/bin/env bash
set -euo pipefail

export SEMANTIC_INPUT="$1" SEMANTIC_OUTPUT="$2" OLLAMA_IMAGE="$3"
model="$4"
model_digest="$5"
backend="$6"
mode="${7:-run}"
input_mode="${8:-legacy}"
input="$(realpath -e "$SEMANTIC_INPUT")"
output="$(realpath -m "$SEMANTIC_OUTPUT")"
case "$output/" in "$input/"*) echo "Output sovrapposto all'input" >&2; exit 2;; esac
case "$input/" in "$output/"*) echo "Input sovrapposto all'output" >&2; exit 2;; esac
export SEMANTIC_INPUT="$input" SEMANTIC_OUTPUT="$output"
test -r "$input/manifest.json"
mkdir -p "$output"
project="mentor-$(printf %s "$output" | sha256sum | cut -c1-16)"
compose=(docker compose -p "$project" -f compose.yml)
worker_args=(--model "$model")
if [[ "$model_digest" != "-" ]]; then
    worker_args+=(--model-digest "$model_digest")
fi
if [[ "$backend" == gpu ]]; then
    compose+=(-f gpu.yml)
    worker_args+=(--require-gpu --cpu-url http://ollama-cpu:11434)
else
    export OLLAMA_PARALLEL=4
    worker_args+=(--parallel 1 2 4)
fi
if [[ "$mode" == pilot ]]; then
    worker_args+=(--pilot-only)
fi
case "$input_mode" in
    legacy) ;;
    equivalent|curated)
        test -r "$input/description-inputs/manifest.json"
        worker_args+=(--prepared-input /input/description-inputs --input-mode "$input_mode")
        ;;
    *) echo "Modalità input sconosciuta: $input_mode" >&2; exit 2 ;;
esac
if [[ -f "$output/fixed-ids.json" ]]; then
    worker_args+=(--fixed-selection /output/fixed-ids.json --parallel 1)
fi
if [[ -f "$output/required-ids.json" ]]; then
    worker_args+=(--required /output/required-ids.json)
fi

exec 9>"$output/.launch.lock"
flock 9
worker="$(docker ps -q --filter "label=com.docker.compose.project=$project" --filter "label=com.docker.compose.service=worker")"
if [[ -z "$worker" ]]; then
    if ! docker info >/dev/null 2>&1; then
        echo "Docker non risponde. Tentativo di avvio in WSL."
        if command -v systemctl >/dev/null; then
            systemctl --user start docker 2>/dev/null || sudo -n systemctl start docker 2>/dev/null || true
        fi
        if ! docker info >/dev/null; then
            echo "Avvia Docker per questa WSL e verifica i permessi dell'utente SSH." >&2
            exit 2
        fi
    fi
    docker compose version
    {
        if [[ "$backend" == gpu ]]; then
            nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv
        fi
        lscpu | awk -F: '/^CPU\(s\)|^Model name|^Socket\(s\)|^Core\(s\) per socket/ {print}'
        free -h
        df -h "$output"
    } | tee "$output/resources.txt"
    if ! docker image inspect "$OLLAMA_IMAGE" >/dev/null 2>&1; then
        docker pull "$OLLAMA_IMAGE"
    fi
    export OLLAMA_IMAGE="$(docker image inspect --format '{{index .RepoDigests 0}}' "$OLLAMA_IMAGE")"
    docker volume create mentor-ollama-models >/dev/null
    services=(ollama)
    if [[ "$backend" == gpu ]]; then services+=(ollama-cpu); fi
    echo "Verifica e avvio dei servizi Ollama."
    "${compose[@]}" up -d "${services[@]}"
    "${compose[@]}" build worker
    worker="$("${compose[@]}" run -d --no-deps -T worker "${worker_args[@]}" --image "$OLLAMA_IMAGE" | tail -n 1)"
fi
flock -u 9
echo "Output: $output"
docker logs -f "$worker"
status="$(docker wait "$worker")"
exit "$status"
