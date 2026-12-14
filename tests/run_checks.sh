#!/bin/bash
# Проверка стенда: легитимные запросы и SQL-инъекции в форму входа.
#
#   ./tests/run_checks.sh                 # WAF включён: инъекции должны получать 403
#   WAF_EXPECT=off ./tests/run_checks.sh  # WAF выключен (./waf-mode.sh off): инъекции проходят
#
# Первый аргумент - адрес стенда, по умолчанию https://localhost:8443

export LC_ALL=C.UTF-8
cd "$(dirname "$0")/.." || exit 1
BASE="${1:-https://localhost:8443}"
EXPECT="${WAF_EXPECT:-on}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@mail.com}"
ADMIN_PASS="${ADMIN_PASS:-adminadmin}"

if docker info >/dev/null 2>&1; then
    DC="docker compose"
elif [ "$(id -u)" -ne 0 ] && sudo docker info >/dev/null 2>&1; then
    DC="sudo docker compose"
else
    echo "ОШИБКА: Docker недоступен. Запустите от root или добавьте пользователя в группу docker." >&2
    exit 1
fi
$DC version >/dev/null 2>&1 || DC="${DC%% compose}-compose"

TOTAL=0
FAILED=0

fit() {
    local length=${#1}
    [ "$length" -ge "$2" ] && { printf '%s' "$1"; return; }
    printf '%s%*s' "$1" "$(( $2 - length ))" ''
}

check() {
    TOTAL=$((TOTAL + 1))
    [ "$4" = "ok" ] || FAILED=$((FAILED + 1))
    printf '%s | %s | %s | %s\n' "$(fit "$1" 44)" "$(fit "$2" 30)" "$(fit "$3" 16)" "$4"
}

code_of() { echo "${1%% *}"; }

START=$($DC exec -T angie sh -c 'wc -l < /var/log/angie/modsec_audit.log 2>/dev/null || echo 0' | tr -d '\r')

get() {
    curl -sk -m 20 -o /dev/null -w '%{http_code} %{redirect_url}' "$BASE$1"
}

login() {
    curl -sk -m 20 -o /dev/null -w '%{http_code} %{time_total}s %{redirect_url}' \
        --data-urlencode "email=$1" --data-urlencode "password=$2" "$BASE/login"
}

to_login() { echo "$1" | grep -q '^302 .*\/sign-login$' && echo ok || echo FAIL; }
to_panel() { echo "$1" | grep -q '^302 .*\/panel\/' && echo ok || echo FAIL; }

echo "Стенд: $BASE, ожидаемый режим WAF: $EXPECT"
echo "Легитимные запросы:"
R=$(get /sign-login/)
check "GET /sign-login/ (форма входа)" "$R" "200" "$([ "$(code_of "$R")" = 200 ] && echo ok || echo FAIL)"

R=$(get /)
check "GET / (редирект на вход)" "$R" "302 -> вход" "$(to_login "$R")"

R=$(login "$ADMIN_EMAIL" "wrong-password")
check "POST /login, неверный пароль" "$R" "302 -> вход" "$(to_login "$R")"

R=$(login "$ADMIN_EMAIL" "$ADMIN_PASS")
check "POST /login, админ" "$R" "302 -> панель" "$(to_panel "$R")"

JAR=$(mktemp)
curl -sk -m 20 -c "$JAR" -o /dev/null --data-urlencode "email=$ADMIN_EMAIL" --data-urlencode "password=$ADMIN_PASS" "$BASE/login"
R=$(curl -sk -m 20 -b "$JAR" -o /dev/null -w '%{http_code}' "$BASE/panel/admin/index.html")
rm -f "$JAR"
check "GET панель админа по cookie" "$R" "200" "$([ "$R" = 200 ] && echo ok || echo FAIL)"

echo
echo "SQL-инъекции в поле password:"
N=0
while IFS= read -r payload; do
    case "$payload" in ''|'#'*) continue ;; esac
    N=$((N + 1))
    EMAIL="nobody@mail.com"
    case "$payload" in *pg_sleep*) EMAIL="$ADMIN_EMAIL" ;; esac
    R=$(login "$EMAIL" "$payload")
    CODE=$(code_of "$R")
    if [ "$EXPECT" = "on" ]; then
        check "#$N  $payload" "$CODE" "403 (WAF)" "$([ "$CODE" = 403 ] && echo ok || echo FAIL)"
    else
        SECONDS_GOT=$(echo "$R" | awk '{print substr($2, 1, length($2) - 1)}')
        case "$payload" in
            *pg_sleep*)
                RESULT=$(awk -v t="$SECONDS_GOT" 'BEGIN {print (t > 5) ? "ok" : "FAIL"}')
                EXPECTED="задержка > 5с"
                ;;
            *"OR '1'='1")
                RESULT=$(to_panel "$R")
                EXPECTED="302 -> панель"
                ;;
            *)
                RESULT=$([ "$CODE" != 403 ] && echo ok || echo FAIL)
                EXPECTED="не 403"
                ;;
        esac
        check "#$N  $payload" "$R" "$EXPECTED" "$RESULT"
    fi
done < tests/payloads.txt

if command -v python3 >/dev/null 2>&1; then
    echo
    echo "Журнал ModSecurity за время проверки:"
    $DC exec -T angie sh -c "tail -n +$((START + 1)) /var/log/angie/modsec_audit.log 2>/dev/null" | python3 tests/audit_summary.py
fi

echo
echo "ИТОГ: проверок $TOTAL, провалено $FAILED"
[ "$FAILED" = 0 ]
