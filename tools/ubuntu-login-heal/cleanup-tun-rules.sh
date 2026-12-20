#!/usr/bin/env bash
# Manually remove stale Clash TUN policy-routing rules after an abnormal stop.
# Requires root (run with sudo). Safe when no Meta interface is active.
set -u

if ip link show 2>/dev/null | grep -qE '^[0-9]+: Meta:'; then
  echo "Meta TUN interface is active; refusing to remove rules. Stop Clash TUN first." >&2
  exit 1
fi

for pref in 9000 9001 9002 9010; do
  while ip rule show | grep -q "^${pref}:"; do
    ip rule del pref "$pref" || break
  done
done
ip route flush table 2022 2>/dev/null || true
systemctl restart systemd-resolved 2>/dev/null || true
resolvectl flush-caches 2>/dev/null || true
echo "stale Clash TUN rules cleaned"
