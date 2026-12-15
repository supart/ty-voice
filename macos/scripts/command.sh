#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
trap 'if [[ -t 0 ]]; then read -r -p "按回车键关闭窗口…" || true; fi' EXIT
case "$1" in
  install|remove) ./ty-tts "$1" ;;
  doctor) ./ty-tts doctor --verify ;;
  preview)
    ./ty-tts speak --text "$(cat examples/试听台词.txt)" --out 试听/默认音色.wav
    if [[ -t 0 ]]; then /usr/bin/open 试听/默认音色.wav; fi ;;
  demo)
    ./ty-tts render --input examples/两句入门.json --out 示例配音
    if [[ -t 0 ]]; then /usr/bin/open 示例配音; fi ;;
  *) exit 2 ;;
esac
