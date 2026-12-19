#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
if [[ $# -eq 0 ]]; then
  echo "Использование: sudo bash install.sh /mnt/ИМЯ_ПУЛА"
  exit 2
fi
POOL="$1"
shift || true
python3 "$DIR/setup.py" prepare --pool "$POOL" "$@"
echo
echo "Когда приложения запустятся и их первичные мастера будут завершены, выполните:"
echo "  sudo python3 '$DIR/setup.py' configure --pool '$POOL'"
