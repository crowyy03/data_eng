"""Сервис 3: дописывает ответы из топика answers в таблицу Iceberg.

Номер следующего сообщения хранится в свойствах того же снапшота, что и сами строки, поэтому данные
и позиция чтения меняются одним коммитом Iceberg. После перезапуска приёмник читает с этой позиции
и не записывает ответ второй раз.
"""
import signal
import time

import pyarrow as pa
from confluent_kafka import Consumer, KafkaException, TopicPartition
from pyiceberg.schema import Schema
from pyiceberg.table import Table
from pyiceberg.types import LongType, NestedField, StringType

from common import ANSWER_SCHEMA, ANSWERS_TOPIC, BOOTSTRAP, decode, log
from lakehouse import ANSWERS, open_catalog

SCHEMA = Schema(
    NestedField(1, "vacancy_id", LongType(), required=True),
    NestedField(2, "grade", StringType(), required=True),
    NestedField(3, "work_format", StringType(), required=True),
    NestedField(4, "model", StringType(), required=True),
    NestedField(5, "answered_at", StringType(), required=True),
)
OFFSET_PROPERTY = "kafka-next-offset"
BATCH_ROWS = 10
BATCH_SECONDS = 5
running = True


def stop(*_: object) -> None:
    global running
    running = False


def next_offset(table: Table) -> int:
    snapshot = table.current_snapshot()
    return int(snapshot.summary.additional_properties[OFFSET_PROPERTY]) if snapshot else 0


def main() -> None:
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    table = open_catalog().load_table(ANSWERS)
    consumer = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": "iceberg-sink", "enable.auto.commit": False, "isolation.level": "read_committed"})
    position = next_offset(table)
    consumer.assign([TopicPartition(ANSWERS_TOPIC, 0, position)])
    log(f"старт, строк в {ANSWERS}: {table.scan().count()}, читаю {ANSWERS_TOPIC} с offset {position}")

    rows, deadline = [], time.monotonic() + BATCH_SECONDS
    while running or rows:
        message = consumer.poll(0.5) if running else None
        if message is not None:
            if message.error():
                raise KafkaException(message.error())
            rows.append(decode(message.value(), ANSWER_SCHEMA))
            position = message.offset() + 1
        if rows and (len(rows) >= BATCH_ROWS or time.monotonic() >= deadline or not running):
            table.append(pa.Table.from_pylist(rows, schema=table.schema().as_arrow()), snapshot_properties={OFFSET_PROPERTY: str(position)})
            log(f"записано {len(rows)}, всего в таблице {table.scan().count()}, снапшот {table.current_snapshot().snapshot_id}")
            rows = []
        if not rows:
            deadline = time.monotonic() + BATCH_SECONDS
    consumer.close()
    log("остановлен, буфер записан")


if __name__ == "__main__":
    main()
