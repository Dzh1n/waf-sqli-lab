# waf-sqli-lab

![CI](https://github.com/Dzh1n/waf-sqli-lab/actions/workflows/ci.yml/badge.svg)

Стенд для изучения работы WAF на примере SQL-инъекции. Angie с ModSecurity и OWASP
CoreRuleSet 3.3.5 стоит перед FastAPI-приложением, в форме входа которого есть
SQL-инъекция. Стенд разворачивается одной командой в Docker Compose и работает локально.

Одиннадцать инъекций из `tests/payloads.txt` при включённом WAF получают 403.
При выключенном WAF три из них проходят авторизацию без пароля.

```
Клиент ──HTTPS :8443──► Angie + ModSecurity + CRS 3.3.5     контейнер angie
                              │  форма входа и статика раздаются Angie
                              └─► FastAPI :8400                контейнер fastapi_angie
                                        ├─ PostgreSQL 17, таблица users
                                        └─ Redis 7, сессии
```

Применение: тренировка в SQL-инъекциях и проверка своих payload'ов на локальном стенде,
разбор того, какие правила CRS срабатывают и почему, проверка WAF сканером sqlmap.

## Запуск

Нужны Docker Compose (v2 или `docker-compose`) и `openssl`.

```bash
./all_restart.sh
```

Скрипт создаёт самоподписанный сертификат, собирает образы, запускает контейнеры и ждёт,
пока приложение не начнёт отвечать. Стенд открывается на https://localhost:8443,
браузер предупредит о самоподписанном сертификате.

Остановка: `docker compose down`, с удалением базы `docker compose down -v`.

## Архитектура

| Контейнер | Образ | Назначение |
|---|---|---|
| `angie` | Debian 12, Angie и модуль ModSecurity из официального репозитория | TLS, статика, WAF. Единственный опубликованный порт — 8443 |
| `fastapi_angie` | `python:3.11-slim` | приложение с уязвимостями |
| `postgres` | `postgres:17` | база данных |
| `redis` | `redis:7-alpine` | хранилище сессий |

Уязвимости внесены намеренно, на них проверяется WAF:

1. SQL-инъекция в `/login`. Адрес почты подставляется в запрос параметром, а пароль
   строкой: `bd_script.py`, `add=f" AND password = '{data['password']}'"`.
2. Предсказуемый cookie сессии. `SESSID` равен SHA-256 от строки `почта_|||_пароль`.
   Зная почту и пароль, его можно вычислить самостоятельно.

Пароли в базе хранятся открытым текстом. Начальные учётные записи:
`admin@mail.com / adminadmin` и `user@mail.com / useruser`.

## Проверка WAF

```bash
./tests/run_checks.sh
```

Скрипт отправляет легитимные запросы и 11 инъекций из `tests/payloads.txt` в поле
`password`, сверяет коды ответов с ожидаемыми и выводит сработавшие правила из журнала
ModSecurity. Результат при включённом WAF:

| Запрос | Ответ |
|---|---|
| `GET /sign-login/`, форма входа | 200 |
| `POST /login` с верным паролем | 302 в панель |
| `POST /login` с неверным паролем | 302 обратно на форму |
| 11 инъекций в поле `password` | 403 у всех |

```
  заблокировано 11 x POST /login
   11 x 942100  SQL Injection Attack Detected via libinjection
   11 x 949110  Inbound Anomaly Score Exceeded (Total Score: 5)
    2 x 942190  Detects MSSQL code execution and information gathering attempts
    2 x 942360  Detects concatenated basic SQL injection and SQLLFI attempts
    1 x 942270  Looking for basic sql injection. Common attack string for mysql, oracle and others
    1 x 942160  Detects blind sqli tests using sleep() or benchmark()
```

Чтобы убедиться, что инъекция настоящая, повторите проверку с выключенным WAF:

```bash
./waf-mode.sh off
WAF_EXPECT=off ./tests/run_checks.sh
./waf-mode.sh on
```

Без WAF три нагрузки из списка проходят авторизацию без пароля: `' OR '1'='1` даёт
редирект в панель администратора. Слепая инъекция
`' AND 1=(SELECT 1 FROM pg_sleep(5))-- -` задерживает ответ на 5 секунд. В обоих режимах
скрипт проходит 16 проверок из 16.

## Проверка sqlmap

Тот же результат даёт сканер sqlmap 1.10.2:

```bash
sqlmap -u https://localhost:8443/login --data "email=admin@mail.com&password=111111" \
       -p password --batch --technique=T --time-sec=5 --dbms=postgresql
```

| Режим WAF | Результат sqlmap |
|---|---|
| `off` | `POST parameter 'password' is vulnerable`, тип time-based blind, нагрузка `...' AND 5560=(SELECT 5560 FROM PG_SLEEP(5)) AND 'PIoO'='PIoO` |
| `on` | `does not seem to be injectable`, все 38 запросов отклонены с `403 Forbidden` |

## Режимы WAF

Команда `./waf-mode.sh` меняет режим в работающем стенде без пересборки:

| Аргумент | Режим | Что происходит |
|---|---|---|
| `on` | `SecRuleEngine On` | запросы под правилами блокируются |
| `detect` | `SecRuleEngine DetectionOnly` | запросы пропускаются, попадания пишутся в журнал |
| `off` | `SecRuleEngine Off` | правила не применяются |
| `status` | — | показать текущий режим |

## Журналы

```bash
docker compose logs angie                                          # access- и error-лог Angie
docker compose exec angie tail /var/log/angie/modsec_audit.log    # журнал ModSecurity в JSON
```

В каждой записи журнала ModSecurity есть запрос, код ответа и список сработавших правил
с идентификаторами и сообщениями. Сводку по ним выводит `tests/audit_summary.py`.

## Структура

| Путь | Содержание |
|---|---|
| `docker-compose.yml` | четыре сервиса в общей сети Docker, наружу опубликован только порт 8443 |
| `angie/conf/angie.conf` | TLS, раздача формы входа, проксирование в приложение |
| `angie/modsecurity/modsec-config.conf` | подключение движка и правил |
| `angie/modsecurity/modsecurity.conf` | настройки движка: `SecRuleEngine On`, доступ к телу запроса, журнал |
| `angie/modsecurity/rules/` | OWASP CoreRuleSet 3.3.5, лицензия Apache-2.0 в `LICENSE-CRS` |
| `angie/modsecurity/crs-setup.conf` | параметры CRS: уровень паранойи 1, порог аномальной оценки 5 |
| `angie/html/` | форма входа и регистрации |
| `fastapi_angie/src/main_fastapi_angie.py` | маршруты `/login`, `/register`, `/panel/admin`, `/panel/user` |
| `fastapi_angie/src/bd_script.py` | работа с базой, здесь вносится инъекция |
| `scripts/init_db.sql` | таблица `users` и начальные учётные записи |
| `scripts/gen_cert.sh` | самоподписанный сертификат на 825 дней |
| `tests/` | нагрузки, скрипт проверки, сводка журнала |

WAF включён на уровне `http`, поэтому правила применяются ко всем запросам, включая
статику. Имя приложения Angie разрешает во время работы через DNS Docker, поэтому
конфигурация проходит проверку ещё при сборке образа.

## Ограничения

- Приложение уязвимо намеренно. Не публикуйте порт 8443 в интернете, стенд предназначен
  только для локальных экспериментов.
- Версия CoreRuleSet зафиксирована на 3.3.5, уровень паранойи первый, как принято в CRS
  по умолчанию. Более тонкие инъекции и обходы WAF стенд не рассматривает.
- База и Redis не имеют опубликованных портов, доступ к ним только изнутри сети стенда.
