#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
UV="${UV:-uv}"
if ! command -v "$UV" >/dev/null 2>&1; then UV="$HOME/.local/bin/uv"; fi
command -v "$UV" >/dev/null 2>&1 || { echo "ERROR: 需要 uv" >&2; exit 1; }
VERSION="$(cat VERSION)"
WITH_ASR=0
if [ "${1:-}" = "--with-asr" ]; then
  WITH_ASR=1
elif [ "$#" -gt 0 ]; then
  echo "用法: $0 [--with-asr]" >&2
  exit 2
fi

SYNC_ARGS=(--locked --no-dev --python 3.12.13)
if [ "$WITH_ASR" -eq 1 ]; then
  SYNC_ARGS+=(--extra asr)
fi
"$UV" sync "${SYNC_ARGS[@]}"
echo "TY Voice Mac v${VERSION} 环境已准备。"
echo "首次使用前检查: ./ty-tts doctor"
if [ "$WITH_ASR" -eq 0 ]; then
  echo "需要本地 ASR 时再执行: $0 --with-asr"
fi
