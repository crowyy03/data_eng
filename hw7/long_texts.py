"""Проверка модели до запуска потока: формат работы в N самых длинных вакансиях батча, целиком и по частям.

python hw7/long_texts.py [N, по умолчанию 20] [модель]
"""
import csv
import statistics
import sys
import time

from common import HERE, log, read_batch
from decision_model import CHUNK_CHARS, MODEL, WORK_FORMAT, ask, merge_formats, split_text

QUESTION = {"work_format": WORK_FORMAT}


def answer(name: str, texts: list[str], model: str) -> tuple[str, list[tuple[str, float]], float]:
    started = time.perf_counter()
    replies = [ask(name, text, QUESTION, model)["work_format"] for text in texts]
    seconds = time.perf_counter() - started
    parts = [(r["choice"], r["probabilities"][r["choice"]]) for r in replies]
    return merge_formats(parts), parts, seconds


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    model = sys.argv[2] if len(sys.argv) > 2 else MODEL
    longest = sorted(read_batch(), key=lambda v: -len(v["description"]))[:count]
    ask("прогрев", "Модель загружается в память до замера.", QUESTION, model)

    rows = []
    for v in longest:
        texts = split_text(v["description"])
        whole, _, whole_s = answer(v["name"], [v["description"]], model)
        chunked, parts, chunked_s = answer(v["name"], texts, model)
        rows.append({
            "vacancy_id": v["vacancy_id"], "name": v["name"], "schedule_hh": v["schedule"], "chars": len(v["description"]), "chunks": len(texts),
            "whole": whole, "chunked": chunked, "changed": whole != chunked, "whole_s": round(whole_s, 3), "chunked_s": round(chunked_s, 3),
            "parts": "; ".join(f"{p} {prob:.2f}" for p, prob in parts),
        })
        log(f"{v['vacancy_id']} {len(v['description'])} симв. | целиком: {whole} {whole_s:.2f} с | {len(texts)} частей: {chunked} {chunked_s:.2f} с | {rows[-1]['parts']} | {v['schedule']}")

    out = HERE / "results" / f"long_texts_{count}_{model.split('/')[-1].replace(':', '_')}.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    # format_labels.csv: какой ответ подтверждает текст вакансии, с цитатой. Два варианта через "|", если
    # работодатель сам предлагает выбор.
    with (HERE / "format_labels.csv").open(encoding="utf-8") as f:
        labels = {int(r["vacancy_id"]): r["accepted"].split("|") for r in csv.DictReader(f)}
    for title, checked in (("все размеченные", [r for r in rows if r["vacancy_id"] in labels]), ("где ответ изменился", [r for r in rows if r["changed"] and r["vacancy_id"] in labels])):
        right = {mode: sum(r[mode] in labels[r["vacancy_id"]] for r in checked) for mode in ("whole", "chunked")}
        log(f"{title}: верно целиком {right['whole']} из {len(checked)}, по частям {right['chunked']} из {len(checked)}")

    whole_s, chunked_s = sum(r["whole_s"] for r in rows), sum(r["chunked_s"] for r in rows)
    log(f"модель {model}, часть до {CHUNK_CHARS} символов, длина описаний {rows[-1]['chars']}-{rows[0]['chars']}")
    log(f"ответ о формате изменился в {sum(r['changed'] for r in rows)} из {len(rows)} вакансий")
    log(f"время: целиком {whole_s:.1f} с (медиана {statistics.median(r['whole_s'] for r in rows):.2f}), по частям {chunked_s:.1f} с (медиана {statistics.median(r['chunked_s'] for r in rows):.2f}), дольше в {chunked_s / whole_s:.1f} раза")


if __name__ == "__main__":
    main()
