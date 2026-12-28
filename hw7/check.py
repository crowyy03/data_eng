"""Этап 5: сверяет таблицу Iceberg с отправленным батчем, считает скорость, выгружает ответы в CSV."""
import re
from datetime import datetime

import pandas as pd

from common import HERE, log, read_batch
from lakehouse import ANSWERS, open_catalog

COLUMNS = ["vacancy_id", "grade", "work_format", "model", "answered_at"]


def main() -> None:
    table = open_catalog().load_table(ANSWERS)
    answers = table.scan().to_pandas()
    sent = {v["vacancy_id"] for v in read_batch()}
    got = set(answers.vacancy_id)
    log(f"отправлено {len(sent)}, строк в {ANSWERS} {len(answers)}, снапшотов {len(table.snapshots())}")
    log(f"потеряно: {len(sent - got)}, лишних: {len(got - sent)}, задвоено: {int(answers.vacancy_id.duplicated().sum())}")
    log(f"колонки таблицы: {list(answers.columns)}")
    print(pd.crosstab(answers.grade, answers.work_format, margins=True, margins_name="всего").to_string(), flush=True)

    # Скорость считается отдельно по каждому запуску сервиса: пауза между ними не должна её занижать.
    text = (HERE / "logs" / "decision-service.log").read_text(encoding="utf-8")
    total, total_seconds = 0, 0.0
    for number, run in enumerate(re.split(r"^.*старт, модель.*$", text, flags=re.M)[1:], start=1):
        stamps = [datetime.fromisoformat(t) for t in re.findall(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d) (?:offset|первое)", run)]
        count, seconds = len(stamps) - 1, (stamps[-1] - stamps[0]).total_seconds()
        total, total_seconds = total + count, total_seconds + seconds
        log(f"запуск {number}: {count} вакансий за {seconds:.0f} с, {count / seconds * 60:.0f} в минуту")
    log(f"средняя скорость без учёта остановки: {total / total_seconds * 60:.0f} вакансий в минуту")

    out = HERE / "results" / "answers.csv"
    out.parent.mkdir(exist_ok=True)
    answers.sort_values("answered_at", kind="stable")[COLUMNS].to_csv(out, index=False)
    log(f"ответы выгружены в {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
