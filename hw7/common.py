import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
VACANCIES_TOPIC = "vacancies"
ANSWERS_TOPIC = "answers"
MODEL_GROUP = "decision-service"
BATCH_FILE = HERE / "data" / "batch.jsonl"

VACANCY_SCHEMA = Draft202012Validator(json.loads((HERE / "schemas" / "vacancy.schema.json").read_text(encoding="utf-8")))
ANSWER_SCHEMA = Draft202012Validator(json.loads((HERE / "schemas" / "answer.schema.json").read_text(encoding="utf-8")))


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")


def log(text: str) -> None:
    print(f"{now_iso()} {text}", flush=True)


def encode(message: dict, schema: Draft202012Validator) -> bytes:
    schema.validate(message)
    return json.dumps(message, ensure_ascii=False).encode("utf-8")


def decode(value: bytes, schema: Draft202012Validator) -> dict:
    message = json.loads(value)
    schema.validate(message)
    return message


def read_batch() -> list[dict]:
    return [json.loads(line) for line in BATCH_FILE.read_text(encoding="utf-8").splitlines()]


def fail(text: str) -> None:
    log(f"ОШИБКА: {text}")
    sys.exit(1)
