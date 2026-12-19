#!/usr/bin/env bash
# Install user-level login heal symlink and autostart entry. No sudo required.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
bin_dir="$HOME/.local/bin"
autostart_dir="$HOME/.config/autostart"
link="$bin_dir/agent-backpack-login-heal"
desktop="$autostart_dir/agent-backpack-login-heal.desktop"

mkdir -p "$bin_dir" "$autostart_dir"
chmod 755 "$here/login-heal.sh"
ln -sfn "$here/login-heal.sh" "$link"

cat > "$desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Agent Backpack Login Heal
Comment=Reload Clash mixed-port if missing and clean stale Claude TUI processes
Exec=$link
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF
chmod 644 "$desktop"

echo "installed symlink: $link -> $here/login-heal.sh"
echo "installed autostart: $desktop"
