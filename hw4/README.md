# ДЗ 4: отказоустойчивость координатора расчёта на Apache ZooKeeper

Воронин Илья Андреевич, ИИИ-3-ИнжДан-1-5, вариант 11: DevOps-инженер.

Отчёт: [report/report.pdf](report/report.pdf).

## Что где

| Файл | Что делает |
|---|---|
| `compose.yaml` | три сервера ZooKeeper 3.9.6 в Docker, каждый запускается штатной командой `zkServer.sh start-foreground` |
| `zk/zkN/conf/zoo.cfg`, `zk/zkN/data/myid` | конфигурация сервера N: общие строки `server.1..3`, свои клиентский порт, порты кворума и папка данных |
| `zkcli.sh` | zkCli из архива ZooKeeper 3.9.6, запускается на хосте с Java 17 |
| `status.sh`, `leader.sh` | роли серверов через `zkServer.sh status` |
| `wait_gone.sh` | опрашивает `ls /`, пока эфемерный узел не исчезнет |
| `src/coordinator.py` | координатор расчёта пар навыков из ДЗ 3: выбор лидера, эпоха, чекпоинт в ZooKeeper, публикация результата, `FENCING=1` включает проверку эпохи |
| `src/run_scenario.py` | запускает два координатора, останавливает лидера `SIGSTOP` посреди расчёта на 40 с, затем `SIGCONT` |
| `src/verify.py` | сверяет результат с ДЗ 3 (`s3://hh-lake/results/devops/duckdb/`) |
| `logs/nofence`, `logs/fence` | журналы координаторов и сценария |

## Как запустить

```bash
docker compose up -d
./status.sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh src/run_scenario.py --run nofence
./run.sh src/run_scenario.py --run fence --fencing 1
./run.sh src/verify.py results/devops/zk/fence/epoch-2-B
```

Нужен RustFS с бакетом `hh-lake` из ДЗ 3, координатор читает оттуда данные и пишет туда результат.
