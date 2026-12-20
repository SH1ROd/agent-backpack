#!/usr/bin/env bash
# User-level login self-heal for Ubuntu desktop:
# 1. Kill stale Claude Code TUI processes whose TTY was deleted (e.g. after logout).
# 2. If Clash Verge core is running but 127.0.0.1:7897 is not listening, reload its config.
# Safe, idempotent, no sudo required.

set -u

state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/agent-backpack"
mkdir -p "$state_dir"
log_file="$state_dir/login-heal.log"

log() {
  printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$log_file"
}

if [ -f "$log_file" ]; then
  size=$(stat -c %s "$log_file" 2>/dev/null || echo 0)
  if [ "$size" -gt 200000 ]; then
    tail -n 500 "$log_file" > "$log_file.tmp" 2>/dev/null && mv "$log_file.tmp" "$log_file"
  fi
fi

clean_stale_claude() {
  local killed=0 pid state tty
  for pid in $(pgrep -x claude 2>/dev/null || true); do
    [ -d "/proc/$pid" ] || continue
    state=$(awk '{print $3}' "/proc/$pid/stat" 2>/dev/null || true)
    tty=$(readlink "/proc/$pid/fd/0" 2>/dev/null || true)

    if [ "$state" = "Z" ] || [ "$state" = "X" ]; then
      continue
    fi

    # Only treat a process as stale when its stdin TTY is gone/deleted.
    # A live interactive session (valid /dev/pts/N) is never touched.
    if [ -n "$tty" ] && [[ "$tty" != *"(deleted)"* ]]; then
      continue
    fi
    if [ -z "$tty" ] && [ -r "/proc/$pid/fd/0" ]; then
      continue
    fi

    log "kill stale claude pid=$pid state=${state:-?} tty=${tty:-missing}"
    kill -TERM "$pid" 2>/dev/null || true
    sleep 0.3
    if kill -0 "$pid" 2>/dev/null; then
      kill -KILL "$pid" 2>/dev/null || true
    fi
    killed=$((killed + 1))
  done
  log "stale claude cleanup complete killed=$killed"
}

start_fcitx5() {
  if ! command -v fcitx5 >/dev/null 2>&1; then
    log "fcitx5 not installed; skip"
    return 0
  fi
  if pgrep -x fcitx5 >/dev/null 2>&1; then
    log "fcitx5 already running"
    return 0
  fi
  log "starting fcitx5"
  nohup /usr/bin/fcitx5 -d >/dev/null 2>&1 &
  sleep 1
  if pgrep -x fcitx5 >/dev/null 2>&1; then
    log "fcitx5 started"
  else
    log "fcitx5 failed to start"
  fi
}

clean_stale_clash_core() {
  local killed=0 pid ppid parent_comm
  for pid in $(pgrep -x verge-mihomo 2>/dev/null || true); do
    ppid=$(awk '{print $4}' "/proc/$pid/stat" 2>/dev/null || true)
    [ -n "$ppid" ] || continue
    parent_comm=$(cat "/proc/$ppid/comm" 2>/dev/null || true)
    case "$parent_comm" in
      clash-verge*) continue ;;
    esac
    log "kill orphan clash core pid=$pid ppid=$ppid parent=${parent_comm:-unknown}"
    kill -TERM "$pid" 2>/dev/null || true
    sleep 0.3
    if kill -0 "$pid" 2>/dev/null; then
      kill -KILL "$pid" 2>/dev/null || true
    fi
    killed=$((killed + 1))
  done
  log "stale clash core cleanup complete killed=$killed"
}

clash_newest_core_pid() {
  ps -eo pid=,etimes=,comm= 2>/dev/null | awk '$3 == "verge-mihomo" {print $2, $1}' | sort -n | head -n 1 | awk '{print $2}'
}

clash_listener_pid() {
  ss -ltnp 2>/dev/null | grep -F '127.0.0.1:7897' | sed -n 's/.*pid=\([0-9][0-9]*\).*/\1/p' | head -n 1
}

clash_port_listening() {
  ss -ltn 2>/dev/null | awk '{print $4}' | grep -qE '127\.0\.0\.1:7897$'
}

heal_clash() {
  local sock="/tmp/verge/verge-mihomo.sock"
  local cfg="$HOME/.local/share/io.github.clash-verge-rev.clash-verge-rev/clash-verge.yaml"
  local i newest listener last_reload=0

  for i in $(seq 1 45); do
    newest=$(clash_newest_core_pid)
    listener=$(clash_listener_pid)

    if [ -n "$newest" ] && [ -n "$listener" ] && [ "$newest" = "$listener" ]; then
      log "clash 127.0.0.1:7897 listening (pid=$listener)"
      return 0
    fi

    # Service mode runs verge-mihomo as root; unprivileged ss cannot show its pid.
    if clash_port_listening && [ -z "$listener" ] && [ -n "$newest" ]; then
      log "clash 127.0.0.1:7897 listening (service mode, pid hidden; core=$newest)"
      return 0
    fi

    if [ -n "$newest" ] && [ -S "$sock" ] && [ -f "$cfg" ]; then
      if [ "$i" -eq 1 ] || [ $((i - last_reload)) -ge 3 ]; then
        log "clash listener mismatch/missing (newest=$newest listener=${listener:-none}); reload config (attempt $i)"
        curl -sS --max-time 3 --unix-socket "$sock" \
          -X PUT 'http://localhost/configs?force=true' \
          -H 'Content-Type: application/json' \
          -d "{\"path\":\"$cfg\"}" >/dev/null 2>&1 || true
        last_reload=$i
      fi
    fi

    if [ -z "$newest" ] && [ "$i" -ge 10 ]; then
      log "clash not running; skip"
      return 0
    fi
    sleep 1
  done

  log "clash heal timeout (newest=${newest:-none} listener=${listener:-none})"
}

check_tun_rules() {
  if ip rule show 2>/dev/null | grep -qE '^(9000|9001|9002|9010):'; then
    if ip link show 2>/dev/null | grep -qE '^[0-9]+: Meta:'; then
      log "TUN rules active (Meta interface present)"
    else
      log "stale TUN rules detected without Meta interface; run: sudo bash tools/ubuntu-login-heal/cleanup-tun-rules.sh"
    fi
  fi
}

start_fcitx5
clean_stale_claude
clean_stale_clash_core
heal_clash
check_tun_rules
log "login heal done"
exit 0
