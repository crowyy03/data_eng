"""Меняется ли ответ модели, если описание то же, а название вакансии другое.

Берутся все описания сегмента, опубликованные под разными названиями. Модель отвечает на каждую пару
"название, описание" тем же кодом, что и сервис из ДЗ 7. Результат: hw8/names_check.csv
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hw7"))

from common import log
from decision_model import MODEL, decide
from lakehouse import SILVER, open_catalog


def main() -> None:
    silver = open_catalog().load_table(SILVER).scan(selected_fields=("vacancy_id", "name", "description")).to_pandas()
    pairs = silver.sort_values("vacancy_id").drop_duplicates(["name", "description"])
    pairs = pairs[pairs.groupby("description")["name"].transform("size") > 1].copy()
    pairs["group"] = pairs.groupby("description", sort=False).ngroup()
    log(f"описаний с разными названиями {pairs.group.nunique()}, пар для модели {len(pairs)}")

    decide("прогрев", "Модель загружается в память.")
    answers = [decide(row.name_, row.description) for row in pairs.rename(columns={"name": "name_"}).itertuples()]
    pairs["grade"], pairs["work_format"], pairs["model"] = [a.grade for a in answers], [a.work_format for a in answers], MODEL
    pairs.sort_values(["group", "vacancy_id"])[["group", "vacancy_id", "name", "grade", "work_format", "model"]].to_csv(HERE / "names_check.csv", index=False)

    same = pairs.groupby("group")[["grade", "work_format"]].nunique().eq(1)
    log(f"из {len(same)} описаний ответ не зависит от названия: грейд {int(same.grade.sum())}, формат {int(same.work_format.sum())}, оба {int(same.all(axis=1).sum())}")


if __name__ == "__main__":
    main()
