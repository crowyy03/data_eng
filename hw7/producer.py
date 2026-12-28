"""Сервис 1: по одной отправляет отобранные вакансии в топик vacancies."""
from confluent_kafka import Producer

from common import BOOTSTRAP, VACANCIES_TOPIC, VACANCY_SCHEMA, encode, fail, log, now_iso, read_batch


def main() -> None:
    failed = []
    producer = Producer({"bootstrap.servers": BOOTSTRAP, "enable.idempotence": True})
    vacancies = read_batch()
    for vacancy in vacancies:
        message = {"vacancy_id": vacancy["vacancy_id"], "name": vacancy["name"], "description": vacancy["description"], "sent_at": now_iso()}
        producer.produce(
            VACANCIES_TOPIC,
            key=str(message["vacancy_id"]),
            value=encode(message, VACANCY_SCHEMA),
            on_delivery=lambda error, _: failed.append(error) if error else None,
        )
        producer.flush()
    if failed:
        fail(f"не доставлено {len(failed)}: {failed[0]}")
    log(f"отправлено в {VACANCIES_TOPIC}: {len(vacancies)}")


if __name__ == "__main__":
    main()
