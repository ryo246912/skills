#!/usr/bin/env bash
# skills パッケージに同梱する launcher のため、dotfiles 固有の mise task にはしない。
set -euo pipefail

if (( $# < 2 )); then
    printf 'Usage: bash %s <app-url> <port> [port ...]\n' "$0" >&2
    exit 2
fi

app_url=$1
shift
tunnel_script="$HOME/.config/devcontainer/scripts/ensure-plannotator-tunnel"

command -v plannotator >/dev/null || {
    printf 'plannotator is required.\n' >&2
    exit 1
}

if [[ ! -x "$tunnel_script" ]]; then
    printf 'Executable tunnel helper is required: %s\n' "$tunnel_script" >&2
    exit 1
fi

for port in "$@"; do
    "$tunnel_script" "$port"
done

exec plannotator annotate "$app_url" --app
