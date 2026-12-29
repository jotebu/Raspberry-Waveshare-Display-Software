#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
fail() { echo "$*" >&2; exit 1; }
dashboard=yes
enable_spi=no
for arg in "$@"; do
  case "$arg" in
    --without-dashboard) dashboard=no ;;
    --enable-spi) enable_spi=yes ;;
    *) fail "Unbekannte Option: $arg" ;;
  esac
done
[[ $EUID == 0 ]] || fail "Bitte mit sudo starten."
grep -aq 'Raspberry Pi' /proc/device-tree/model || fail "Raspberry Pi erforderlich."
. /etc/os-release
[[ $ID == raspbian || $ID == debian ]] && [[ ${VERSION_CODENAME:-} == trixie || ${VERSION_CODENAME:-} == bookworm ]] || fail "Raspberry Pi OS Bookworm oder Trixie erforderlich."
base=/opt/pi-status-display
defaults=/etc/default/pi-status-display
unitdir=/etc/systemd/system
units=(pi-status-display.service pi-status-control.socket pi-status-control@.service pi-status-dashboard.service)
for unit in "${units[@]}"; do
  dropins=$(systemctl show "$unit" -p DropInPaths --value)
  [[ -z $dropins ]] || fail "Vorhandene Dienstanpassung prüfen: $dropins"
  path=$(systemctl show "$unit" -p FragmentPath --value)
  [[ -z $path ]] && continue
  if grep -qxF '# Arvelaro pi-status-display' "$path"; then continue; fi
  if [[ $unit == pi-status-display.service ]] && grep -q '^ExecStart=/opt/pi-status-display/.venv/bin/pi-status-display --config /opt/pi-status-display/config/host.json' "$path"; then continue; fi
  fail "Bestehende Dienstdatei zuerst prüfen: $path"
done
port=8080
if [[ -f $defaults ]]; then
  port=$(sed -n 's/^DISPLAY_PORT=//p' "$defaults")
  port=${port:-8080}
fi
if [[ $dashboard == yes ]]; then
  if ! systemctl is-active --quiet pi-status-dashboard.service; then
    python3 scripts/check_port.py "$port"
  fi
fi
apt-get update
apt-get install -y python3-venv python3-pil python3-gpiozero python3-lgpio python3-spidev python3-setuptools python3-wheel fonts-dejavu-core
if [[ ! -c /dev/spidev0.0 && $enable_spi == yes ]]; then raspi-config nonint do_spi 0; fi
if [[ ! -c /dev/spidev0.0 ]]; then echo "SPI-Geräteknoten fehlt. SPI aktivieren bzw. nach Aktivierung manuell neu starten."; fi
install -d -m 0755 "$base" "$base/config"
stamp=$(date +%Y%m%d-%H%M%S)
if [[ -f $base/config/host.json ]]; then
  cp -p "$base/config/host.json" "$base/config/host.json.backup.$stamp"
else
  printf '{}\n' >"$base/config/host.json"
fi
if [[ ! -f $defaults ]]; then
  printf 'DISPLAY_PORT=8080\nDISPLAY_OWNER=%s\n' "${SUDO_USER:-}" >"$defaults"
fi
getent group pi-status-control >/dev/null || groupadd --system pi-status-control
python3 -m venv --system-site-packages "$base/central-venv"
"$base/central-venv/bin/pip" install --no-index --no-build-isolation --no-deps --force-reinstall .
"$base/central-venv/bin/python" -I -c 'from pi_status_display.config import load_config; load_config("/opt/pi-status-display/config/host.json")'
for unit in "${units[@]}"; do
  if [[ -f $unitdir/$unit ]] && ! cmp -s "systemd/$unit" "$unitdir/$unit"; then cp -p "$unitdir/$unit" "$unitdir/$unit.backup.$stamp"; fi
  install -m 0644 "systemd/$unit" "$unitdir/$unit"
done
systemctl daemon-reload
systemctl enable pi-status-control.socket pi-status-display.service
systemctl restart pi-status-control.socket pi-status-display.service
systemctl is-active --quiet pi-status-control.socket
if [[ -c /dev/spidev0.0 ]]; then systemctl is-active --quiet pi-status-display.service; fi
if [[ $dashboard == yes ]]; then
  systemctl enable --now pi-status-dashboard.service
  systemctl restart pi-status-dashboard.service
  ip=$(hostname -I | awk '{print $1}')
  python3 -c 'import sys,time,urllib.request; time.sleep(1); urllib.request.urlopen("http://127.0.0.1:"+sys.argv[1]+"/",timeout=5).read()' "$port"
  echo "Dashboard: http://$ip:$port"
else
  systemctl disable --now pi-status-dashboard.service
fi
