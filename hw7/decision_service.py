"""Сервис 2: читает вакансию из vacancies, спрашивает модель и пишет ответ в answers.

Ответ и сдвиг offset группы записываются одной транзакцией Kafka. Если сервис убить посреди вакансии,
в answers не останется ни половины ответа, ни ответа без сдвига offset: после запуска вакансия
обработается заново и попадёт в answers ровно один раз.
"""
import time

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer, TopicPartition

from common import ANSWER_SCHEMA, ANSWERS_TOPIC, BOOTSTRAP, MODEL_GROUP, VACANCIES_TOPIC, VACANCY_SCHEMA, decode, encode, log, now_iso
from decision_model import MODEL, decide

# Только что запущенный брокер несколько секунд поднимает координатора групп и отвечает этими ошибками.
BROKER_STARTING = {KafkaError.NOT_COORDINATOR, KafkaError.COORDINATOR_NOT_AVAILABLE, KafkaError.COORDINATOR_LOAD_IN_PROGRESS}
BROKER_START_SECONDS = 60


def committed_offset(consumer: Consumer) -> int:
    deadline = time.monotonic() + BROKER_START_SECONDS
    while True:
        try:
            return consumer.committed([TopicPartition(VACANCIES_TOPIC, 0)], timeout=30)[0].offset
        except KafkaException as error:
            if error.args[0].code() not in BROKER_STARTING or time.monotonic() > deadline:
                raise
            time.sleep(1)


def main() -> None:
    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "group.id": MODEL_GROUP,
        "enable.auto.commit": False,
        "auto.offset.reset": "earliest",
        "session.timeout.ms": 10_000,
    })
    producer = Producer({"bootstrap.servers": BOOTSTRAP, "transactional.id": MODEL_GROUP})
    producer.init_transactions(30)

    committed = committed_offset(consumer)
    start = committed if committed >= 0 else 0
    log(f"старт, модель {MODEL}, группа {MODEL_GROUP}, " + (f"группа уже дочитала до offset {committed}" if committed >= 0 else "группа ещё ничего не читала"))
    decide("прогрев", "Модель загружается в память до первой вакансии.")
    consumer.subscribe([VACANCIES_TOPIC])

    done = 0
    while True:
        message = consumer.poll(1.0)
        if message is None:
            continue
        if message.error():
            raise KafkaException(message.error())
        if done == 0:
            log(f"первое сообщение после запуска: offset {message.offset()}, ожидался {start}")

        vacancy = decode(message.value(), VACANCY_SCHEMA)
        started = time.perf_counter()
        answer = decide(vacancy["name"], vacancy["description"])
        seconds = time.perf_counter() - started

        reply = {"vacancy_id": vacancy["vacancy_id"], "grade": answer.grade, "work_format": answer.work_format, "model": MODEL, "answered_at": now_iso()}
        producer.begin_transaction()
        producer.produce(ANSWERS_TOPIC, key=str(reply["vacancy_id"]), value=encode(reply, ANSWER_SCHEMA))
        producer.send_offsets_to_transaction([TopicPartition(VACANCIES_TOPIC, message.partition(), message.offset() + 1)], consumer.consumer_group_metadata())
        producer.commit_transaction()

        done += 1
        log(f"offset {message.offset()} вакансия {reply['vacancy_id']}: {reply['grade']}, {reply['work_format']}, частей {len(answer.format_parts)}, {seconds:.2f} с")


if __name__ == "__main__":
    main()
