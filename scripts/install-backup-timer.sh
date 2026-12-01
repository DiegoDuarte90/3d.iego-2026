#!/usr/bin/env bash
set -euo pipefail
# Ejecutar como el usuario dueño de la aplicación, no como root.
if [[ $(id -u) == 0 ]]; then echo 'Ejecutá como el usuario dueño de la aplicación, sin sudo.' >&2; exit 1; fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"
DATA_DIR="${MANAGER_DATA:-$ROOT/data}"
DATA_DIR="$(realpath "$DATA_DIR")"
[[ -x "$PYTHON" && -f "$DATA_DIR/manager.db" ]] || { echo 'Creá .venv e iniciá la app al menos una vez.' >&2; exit 1; }
# Escapar las rutas para systemd; prohibir saltos de línea y caracteres de expansión.
for v in "$ROOT" "$DATA_DIR"; do [[ "$v" != *$'\n'* && "$v" != *'%'* && "$v" != *'"'* && "$v" != *'\'* && "$v" != *'$'* ]] || { echo 'Ruta no compatible con este instalador.' >&2; exit 1; }; done
sudo tee /etc/systemd/system/3diego-backup.service >/dev/null <<UNIT
[Unit]
Description=3D.IEGO - backup SQLite verificado
[Service]
Type=oneshot
User=$(id -un)
WorkingDirectory="$ROOT"
Environment="MANAGER_DATA=$DATA_DIR"
ExecStart="$PYTHON" "$ROOT/backup_manager.py"
UNIT
sudo tee /etc/systemd/system/3diego-backup.timer >/dev/null <<'UNIT'
[Unit]
Description=3D.IEGO - backup diario 03:00
[Timer]
OnCalendar=*-*-* 03:00:00
Persistent=true
AccuracySec=1min
Unit=3diego-backup.service
[Install]
WantedBy=timers.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now 3diego-backup.timer
sudo systemctl start 3diego-backup.service
systemctl list-timers 3diego-backup.timer --no-pager
