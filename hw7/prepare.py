"""Перед запуском потока: создаёт топики и пустую таблицу ответов."""
from confluent_kafka.admin import AdminClient, NewTopic

from common import ANSWERS_TOPIC, BOOTSTRAP, VACANCIES_TOPIC, log
from lakehouse import ANSWERS, open_catalog, recreate_table
from sink import SCHEMA


def main() -> None:
    admin = AdminClient({"bootstrap.servers": BOOTSTRAP})
    # Одна партиция: порядок вакансий сохраняется, а лаг группы это одно число.
    for topic, future in admin.create_topics([NewTopic(t, num_partitions=1, replication_factor=1) for t in (VACANCIES_TOPIC, ANSWERS_TOPIC)]).items():
        future.result()
        log(f"создан топик {topic}")
    recreate_table(open_catalog(), ANSWERS, SCHEMA)
    log(f"создана пустая таблица {ANSWERS}")


if __name__ == "__main__":
    main()
