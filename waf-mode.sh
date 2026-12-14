#!/bin/bash
# Режим WAF в работающем стенде, без пересборки:
#   on     - блокировать запросы, попавшие под правила (SecRuleEngine On)
#   detect - только записывать в журнал (SecRuleEngine DetectionOnly)
#   off    - не применять правила (SecRuleEngine Off)
#   status - показать текущий режим

set -e
cd "$(dirname "$0")"

CONF=/etc/angie/modsecurity/modsecurity.conf

dc() {
    if docker compose version >/dev/null 2>&1; then docker compose "$@"; else docker-compose "$@"; fi
}

current() {
    dc exec -T angie grep -E '^SecRuleEngine' "$CONF"
}

case "${1:-status}" in
    on)     VALUE=On ;;
    detect) VALUE=DetectionOnly ;;
    off)    VALUE=Off ;;
    status) current; exit 0 ;;
    *) echo "Использование: $0 on|detect|off|status" >&2; exit 1 ;;
esac

dc exec -T angie sh -c "sed -i 's/^SecRuleEngine .*/SecRuleEngine $VALUE/' $CONF && angie -t -q && angie -s reload"
echo "Режим WAF изменён: $(current)"
