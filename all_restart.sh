#!/bin/bash

set -e
cd "$(dirname "$0")"

if docker info >/dev/null 2>&1; then
    DOCKER="docker"
elif [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
    DOCKER="sudo docker"
else
    echo "ОШИБКА: Docker недоступен. Запустите скрипт от root или добавьте пользователя в группу docker." >&2
    exit 1
fi

dc() {
    if $DOCKER compose version >/dev/null 2>&1; then
        $DOCKER compose "$@"
    else
        $DOCKER-compose "$@"
    fi
}

bash scripts/gen_cert.sh

echo "=== Сборка и запуск контейнеров ==="
dc up -d --build --remove-orphans

PORT="${WAF_PORT:-8443}"
echo "=== Ожидание https://localhost:${PORT} ==="
for _ in $(seq 1 90); do
    if [ "$(curl -sk -o /dev/null -m 3 -w '%{http_code}' "https://localhost:${PORT}/")" = "302" ]; then
        echo "Стенд запущен: https://localhost:${PORT}"
        dc ps
        exit 0
    fi
    sleep 2
done

echo "Стенд не ответил за 180 секунд. Последние строки журналов:" >&2
dc logs --tail 30 angie >&2
dc logs --tail 30 fastapi_angie >&2
exit 1
