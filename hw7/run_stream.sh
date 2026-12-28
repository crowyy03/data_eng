#!/bin/bash
# Весь сценарий ДЗ 7: поток, замер лага, остановка сервиса модели посреди работы и повторный запуск.
# Запускать из корня репозитория: ./hw7/run_stream.sh
set -euo pipefail
cd "$(dirname "$0")/.."
LOGS=hw7/logs
STOP_AFTER=75
PAUSE_SECONDS=120
export COMPOSE_PROFILES=stream
mkdir -p "$LOGS"

lag() {  # строка группы из kafka-consumer-groups.sh, время по часам контейнера (UTC)
  docker compose exec -T kafka sh -c \
    'echo "$(date -u +%Y-%m-%dT%H:%M:%S) $(/opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka:19092 --describe --group decision-service 2>/dev/null | grep vacancies)"'
}
event() { docker compose exec -T kafka sh -c "echo \"\$(date -u +%Y-%m-%dT%H:%M:%S) $1\"" | tee -a "$LOGS/lag.log"; }

rm -f "$LOGS"/{lag,producer,decision-service,sink,prepare}.log
docker compose rm -sfv kafka decision-service sink  # топики и offset от прошлого запуска
docker compose up -d --wait kafka lab
docker compose exec -T lab python hw7/prepare.py | tee "$LOGS/prepare.log"
docker compose up -d decision-service sink
echo "# время | GROUP TOPIC PARTITION CURRENT-OFFSET LOG-END-OFFSET LAG CONSUMER-ID HOST CLIENT-ID" > "$LOGS/lag.log"
docker compose run --rm -T producer | tee "$LOGS/producer.log"

stopped=no
while true; do
  if [[ -z "$(docker compose ps --status running -q decision-service)" ]]; then
    echo "decision-service не работает:"; docker compose logs --no-log-prefix --tail 20 decision-service; exit 1
  fi
  line=$(lag); echo "$line" | tee -a "$LOGS/lag.log"
  read -r _ _ _ _ offset _ left _ <<< "$line"
  if [[ "$stopped" == no && "$offset" =~ ^[0-9]+$ && "$offset" -ge "$STOP_AFTER" ]]; then
    docker compose kill -s SIGKILL decision-service
    event "=== decision-service убит (SIGKILL), пауза $PAUSE_SECONDS с"
    for _ in 1 2 3; do sleep $((PAUSE_SECONDS / 4)); lag | tee -a "$LOGS/lag.log"; done
    sleep $((PAUSE_SECONDS / 4))
    docker compose start decision-service
    event "=== decision-service запущен снова"
    stopped=yes
  fi
  [[ "$stopped" == yes && "$left" == 0 ]] && break
  sleep 5
done

sleep 10  # приёмник дописывает последнюю пачку
docker compose stop decision-service sink
docker compose logs --no-log-prefix decision-service > "$LOGS/decision-service.log"
docker compose logs --no-log-prefix sink > "$LOGS/sink.log"
docker compose exec -T lab python hw7/check.py | tee "$LOGS/check.log"
