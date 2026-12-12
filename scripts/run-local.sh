#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
start_services() {
    for binary in "$ROOT/unit-manager/build/unit_manager" "$ROOT/node/test/build/test"; do
        [[ -x "$binary" ]] || { echo "Build first: bash scripts/build-local.sh" >&2; exit 1; }
    done
    if ! systemctl --user is-active --quiet edge-infra-manager.service; then
        systemctl --user reset-failed edge-infra-manager.service 2>/dev/null || true
        systemd-run --user --unit=edge-infra-manager \
            --property=WorkingDirectory="$ROOT/unit-manager/build" \
            --property=Restart=on-failure --property=TimeoutStopSec=5s \
            /usr/bin/stdbuf -oL -eL "$ROOT/unit-manager/build/unit_manager"
    fi
    python3 - <<'READY'
import socket, time
for attempt in range(50):
    try:
        with socket.create_connection(('127.0.0.1', 10001), timeout=0.2):
            break
    except OSError:
        time.sleep(0.1)
else:
    raise SystemExit('Gateway did not listen on port 10001; check journalctl --user -u edge-infra-manager')
READY
    if ! systemctl --user is-active --quiet edge-infra-test.service; then
        systemctl --user reset-failed edge-infra-test.service 2>/dev/null || true
        systemd-run --user --unit=edge-infra-test \
            --property=WorkingDirectory="$ROOT/node/test/build" \
            --property=After=edge-infra-manager.service \
            --property=Requires=edge-infra-manager.service \
            --property=Restart=on-failure --property=TimeoutStopSec=5s \
            /usr/bin/stdbuf -oL -eL "$ROOT/node/test/build/test"
    fi
    systemctl --user is-active edge-infra-manager.service edge-infra-test.service
}
case "${1:-start}" in
    start) start_services ;;
    stop) systemctl --user stop edge-infra-test.service edge-infra-manager.service ;;
    restart)
        systemctl --user stop edge-infra-test.service edge-infra-manager.service
        start_services
        ;;
    status) systemctl --user status edge-infra-manager.service edge-infra-test.service --no-pager ;;
    logs) journalctl --user -u edge-infra-manager.service -u edge-infra-test.service -n 60 --no-pager ;;
    *) echo "Usage: $0 {start|stop|restart|status|logs}" >&2; exit 2 ;;
esac
