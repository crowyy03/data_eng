# Инженерия данных: домашние задания и РК 1

Воронин Илья Андреевич, ИИИ-3-ИнжДан-1-5, вариант 11: DevOps-инженер.

| Работа | Папка | Что смотреть |
|---|---|---|
| ДЗ 1. Эволюция систем обработки больших данных | [hw1](hw1) | [отчёт](hw1/report/report.pdf) |
| ДЗ 2. Объектное хранилище RustFS: Erasure Coding, отказы, стоимость | [hw2](hw2) | [отчёт](hw2/report/report.pdf) |
| ДЗ 3. MapReduce и DuckDB поверх RustFS | [hw3](hw3) | [отчёт](hw3/report/report.pdf) |
| ДЗ 4. Отказоустойчивый координатор на ZooKeeper | [hw4](hw4) | [отчёт](hw4/report/report.pdf), [как запустить](hw4/README.md) |
| ДЗ 5. Расчёт пар навыков в Kubernetes | [hw5](hw5) | [отчёт](hw5/report/report.pdf), [как запустить](hw5/README.md) |
| ДЗ 6. Iceberg и PySpark | [hw6](hw6) | [отчёт](hw6/report/report.pdf), [ноутбук со всеми шагами](hw6/hw6.ipynb), [усложнение: Spark ML](hw6/hw6_spark_ml.ipynb), [архив с каталогом и таблицами](hw6/lake_silver_gold.zip) |
| ДЗ 7. Поток через Kafka и decision-модель | [hw7](hw7) | [отчёт](hw7/report/report.pdf), [ответы модели](hw7/results/answers.csv), [схемы сообщений](hw7/schemas), [журналы](hw7/logs) |
| ДЗ 8. Качество ответов и экономия вызовов | [hw8](hw8) | [ноутбук](hw8/hw8.ipynb) |
| ДЗ 9. Граф навыков | [hw9](hw9) | [ноутбук](hw9/hw9.ipynb) |
| РК 1. Как Spark считает пары навыков | [rk1](rk1) | [ноутбук](rk1/rk1.ipynb), ссылка на скринкаст в первой ячейке |

ДЗ 4 и ДЗ 5 самостоятельные проекты, команды из их README запускаются из `hw4` и `hw5`. ДЗ 6-9 и РК 1 работают с одними таблицами Iceberg, поэтому каталог, код и окружение у них общие и лежат в корне.

## Общее для ДЗ 6-9 и РК 1

| Путь | Что это |
|---|---|
| `lake/catalog.db` | каталог Iceberg, файл SQLite |
| `lake/warehouse/` | таблицы `silver.devops_vacancies`, `gold.skill_stacks`, `gold.model_answers`. `bronze.it_vacancies` занимает 199 МиБ и в git не лежит, её создаёт первый шаг `hw6/hw6.ipynb` |
| `src/lakehouse.py` | открывает каталог, создаёт таблицы, запускает Spark и читает им нужный снапшот |
| `Dockerfile`, `compose.yaml`, `requirements.txt` | окружение: Spark и Jupyter, Kafka, три сервиса потока |
| `run_notebook.py` | выполняет ноутбук целиком и сохраняет в него результаты |
| `report/` | сборка PDF для отчётов ДЗ 6 и ДЗ 7 |

Внутри работ:

| Путь | Что это |
|---|---|
| `hw7/select_batch.py`, `prepare.py`, `producer.py`, `decision_service.py`, `sink.py`, `check.py` | отбор 150 вакансий, создание топиков, три сервиса потока, итоговая проверка |
| `hw7/decision_model.py`, `long_texts.py`, `format_labels.csv` | вопросы к модели, нарезка текста, проверка на длинных вакансиях и ожидаемые ответы с цитатами |
| `hw8/names_check.py` | меняется ли ответ модели, если у того же описания другое название |
| `hw9/hw3_results/` | навыки, пары и тройки из ДЗ 3 |
| `rk1/ui_demo.py` | тот же расчёт с открытым Spark UI |

## Как запустить ДЗ 6-9 и РК 1

Нужны Docker и Ollama. В папку `data/` положить `it_vacancies_2024.csv` и `hh.zip` (данные ДЗ 3). Все команды из корня репозитория: пути в каталоге относительные.

```bash
docker compose up -d --build lab
docker compose exec -T lab python run_notebook.py hw6/hw6.ipynb
docker compose exec -T lab python run_notebook.py hw6/hw6_spark_ml.ipynb
```

ДЗ 7, модель работает на хосте:

```bash
ollama pull d3:2b
docker compose up -d --wait kafka
docker compose exec -T lab python hw7/select_batch.py
docker compose exec -T lab python hw7/long_texts.py 20
./hw7/run_stream.sh
```

ДЗ 8, ДЗ 9 и РК 1:

```bash
docker compose exec -T lab python hw8/names_check.py
docker compose exec -T lab python run_notebook.py hw8/hw8.ipynb
docker compose exec -T lab python run_notebook.py hw9/hw9.ipynb
docker compose exec -T lab python run_notebook.py rk1/rk1.ipynb
docker compose exec lab python rk1/ui_demo.py
```

После `ui_demo.py` интерфейс Spark открыт на http://localhost:4040.

Открыть готовые таблицы без пересчёта:

```python
import sys
sys.path.insert(0, "src")
from lakehouse import GOLD, open_catalog

gold = open_catalog().load_table(GOLD)
gold.scan(snapshot_id=gold.snapshot_by_name("hw3").snapshot_id).to_pandas()
```
