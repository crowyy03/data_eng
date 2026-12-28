"""Этап 1: 150 самых новых вакансий сегмента с разными описаниями из silver."""
import json

from common import BATCH_FILE, log
from lakehouse import SILVER, open_catalog

BATCH_SIZE = 150


def main() -> None:
    silver = open_catalog().load_table(SILVER)
    rows = silver.scan(selected_fields=("vacancy_id", "name", "published_at", "schedule", "experience", "description")).to_pandas()
    ordered = rows.sort_values(["published_at", "vacancy_id"], ascending=[False, False])
    unique = ordered.drop_duplicates("description", keep="first")
    batch = unique.head(BATCH_SIZE)

    seen = ordered[ordered.vacancy_id.isin(batch.vacancy_id) | (ordered.published_at > batch.published_at.min())]
    log(f"в silver {len(rows)} вакансий, разных описаний {len(unique)}")
    log(f"отобрано {len(batch)}: публикации с {batch.published_at.min()} по {batch.published_at.max()}, повторов описаний по пути пропущено {len(seen) - len(seen.drop_duplicates('description'))}")

    BATCH_FILE.parent.mkdir(exist_ok=True)
    with BATCH_FILE.open("w", encoding="utf-8") as out:
        for row in batch.to_dict("records"):
            out.write(json.dumps({**row, "published_at": str(row["published_at"])}, ensure_ascii=False) + "\n")
    log(f"записано в {BATCH_FILE.relative_to(BATCH_FILE.parents[2])}")


if __name__ == "__main__":
    main()
