#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-start}" in
    start)
        bash "$ROOT/scripts/run-local.sh" start
        if ! systemctl --user is-active --quiet edge-infra-demo.service; then
            systemctl --user reset-failed edge-infra-demo.service 2>/dev/null || true
            systemd-run --user --unit=edge-infra-demo \
                --property=WorkingDirectory="$ROOT" \
                --property=Requires=edge-infra-manager.service \
                --property=After=edge-infra-manager.service --property=Restart=on-failure \
                /usr/bin/python3 -u "$ROOT/sample/web_demo.py"
        fi
        echo "Open in the VM browser: http://127.0.0.1:18082"
        ;;
    stop) systemctl --user stop edge-infra-demo.service ;;
    status) systemctl --user status edge-infra-demo.service --no-pager ;;
    logs) journalctl --user -u edge-infra-demo.service -n 30 --no-pager ;;
    *) echo "Usage: $0 {start|stop|status|logs}" >&2; exit 2 ;;
esac
