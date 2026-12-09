#!/usr/bin/env bash
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
. "$ROOT/bin/backends/herdr.sh"

fm_backend_herdr_target_ready() {
  FM_BACKEND_HERDR_SESSION=fixture
  FM_BACKEND_HERDR_PANE=pane
}

fm_backend_herdr_cli() {
  case "$2 $3" in
    'pane get') printf '%s\n' "$metadata" ;;
    'pane read')
      case "$*" in
        *'--source recent --lines 24') seq 77 100 ;;
        *'--source recent --lines 2') printf '99\n100\n' ;;
        *'--source visible') seq 77 100 ;;
        *) return 1 ;;
      esac ;;
    *) return 1 ;;
  esac
}

dir=$(mktemp -d "${TMPDIR:-/tmp}/fm-capture-limit.XXXXXXXX")
trap 'rm -rf "$dir"' EXIT
metadata='{"result":{"pane":{"scroll":{"viewport_rows":24}}}}'
fm_backend_herdr_capture fixture 100 > "$dir/out" 2> "$dir/err"
[ "$(cat "$dir/out")" = "$(seq 77 100)" ]
grep -q 'limited to 24 viewport rows (requested 100)' "$dir/err"
fm_backend_herdr_capture fixture 2 > "$dir/out" 2> "$dir/err"
[ "$(cat "$dir/out")" = "$(printf '99\n100')" ]
[ ! -s "$dir/err" ]
metadata='{"result":{"pane":{}}}'
fm_backend_herdr_capture fixture 100 > "$dir/out" 2> "$dir/err"
[ "$(cat "$dir/out")" = "$(seq 77 100)" ]
grep -q 'limited to the visible viewport' "$dir/err"
