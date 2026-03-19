#!/usr/bin/env bash

set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: sync_theme.sh <palette> [theme]"
  exit 1
fi

PALETTE="$1"
THEME="${2:-$PALETTE}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$ROOT/output/$PALETTE"

if [[ -z "${HYPRKARL_PATH:-}" ]]; then
  echo "[error] HYPRKARL_PATH is not set"
  exit 1
fi

DEST="$HYPRKARL_PATH/themes/$THEME"

if [[ ! -d "$SRC" ]]; then
  echo "[error] Source does not exist: $SRC"
  exit 1
fi

echo "Syncing:"
echo "  from: $SRC/"
echo "  to:   $DEST/"
echo

mkdir -p "$DEST"

rsync -av --update "$SRC/" "$DEST/"

echo
echo "Done."