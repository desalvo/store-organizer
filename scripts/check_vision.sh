#!/usr/bin/env bash
# Disposable CPU-only integration check on Linux x86_64. Run from the repository root.
set -euo pipefail
tmp=$(mktemp -d)
pid=
cleanup() {
  if [[ -n "$pid" ]]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" || true
  fi
  rm -rf -- "$tmp"
}
trap cleanup EXIT
fetch() {
  curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
    --connect-timeout 20 --max-time 480 --retry 3 "$1" -o "$tmp/$2"
  echo "$3  $tmp/$2" | sha256sum --check -
}
base=https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/resolve/52d6c8ffea26cc873ac5ad116f8631268d7eb503
fetch "https://github.com/ggml-org/llama.cpp/releases/download/b13805/llama-b13805-bin-ubuntu-x64.tar.gz" llama.tar.gz \
  6c2631f792b1e86b9da1f8b9863b8013029a0a435f6091ce5f2c0c598261fad4
fetch "$base/Qwen3VL-2B-Instruct-Q4_K_M.gguf" model.gguf \
  089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae
fetch "$base/mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf" vision.gguf \
  f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82
mkdir "$tmp/llama"
tar -xzf "$tmp/llama.tar.gz" --strip-components=1 -C "$tmp/llama"

export SO_LABEL_VISION_MODEL=Qwen3VL-2B SO_LABEL_VISION_TIMEOUT=180
export SO_LABEL_VISION_URL=http://127.0.0.1:18088/v1/chat/completions
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1 OPENCV_FOR_THREADS_NUM=1 OMP_THREAD_LIMIT=1
SO_LABEL_VISION_API_KEY=$(openssl rand -hex 24)
export SO_LABEL_VISION_API_KEY
LLAMA_API_KEY="$SO_LABEL_VISION_API_KEY" LD_LIBRARY_PATH="$tmp/llama" "$tmp/llama/llama-server" \
  --host 127.0.0.1 --port 18088 -t 3 -tb 3 --parallel 1 -c 4096 -ngl 0 --alias "$SO_LABEL_VISION_MODEL" \
  -m "$tmp/model.gguf" --mmproj "$tmp/vision.gguf" --image-max-tokens 256 > "$tmp/server.log" 2>&1 &
pid=$!
for ((i=0; i<90; ++i)); do
  if ! kill -0 "$pid"; then
    echo "Vision server exited during startup" >&2
    exit 1
  fi
  if curl -fs --max-time 2 http://127.0.0.1:18088/health >/dev/null; then
    python -m scripts.check_vision
    if [[ "${CHECK_VISION_POD:-0}" == 1 ]]; then
      kill "$pid" && wait "$pid" || true
      pid=
      python -m scripts.check_vision_pod "$tmp"
    fi
    exit 0
  fi
  sleep 1
done
echo "Timed out waiting for the local vision server" >&2
exit 1
