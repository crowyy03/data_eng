import csv
import io
import json
from collections import Counter

from common import BUCKET, RAW_KEY, STACK_SIZES, clean_skills, is_devops, skill_stacks

READ_AHEAD = 64 * 1024
SPLIT_BYTES = 4 * 1024 * 1024


def make_splits(size: int) -> list[tuple[int, int]]:
    return [(start, min(start + SPLIT_BYTES, size)) for start in range(0, size, SPLIT_BYTES)]


def read_split(s3, start: int, end: int, size: int) -> bytes:
    fetch_from = start - 1 if start > 0 else 0
    data = s3.get_object(Bucket=BUCKET, Key=RAW_KEY, Range=f"bytes={fetch_from}-{end - 1}")["Body"].read()
    tail_pos = end
    while tail_pos < size and not data.endswith(b"\n"):
        tail_end = min(tail_pos + READ_AHEAD, size)
        extra = s3.get_object(Bucket=BUCKET, Key=RAW_KEY, Range=f"bytes={tail_pos}-{tail_end - 1}")["Body"].read()
        newline = extra.find(b"\n")
        if newline >= 0:
            data += extra[: newline + 1]
            break
        data += extra
        tail_pos = tail_end
    if start > 0:
        data = data[data.index(b"\n") + 1 :] if b"\n" in data else b""
    return data


def count_split(data: bytes) -> tuple[int, int, Counter[str]]:
    lines = devops = 0
    counts: Counter[str] = Counter()
    for raw_line in data.splitlines():
        if not raw_line.strip():
            continue
        lines += 1
        vacancy = json.loads(raw_line)
        if not is_devops(vacancy):
            continue
        devops += 1
        skills = clean_skills(vacancy)
        for size in STACK_SIZES:
            for stack in skill_stacks(skills, size):
                counts[json.dumps(stack, ensure_ascii=False)] += 1
    return lines, devops, counts


def stacks_by_size(counts: Counter[str]) -> dict[int, list[tuple[tuple[str, ...], int]]]:
    by_size: dict[int, list[tuple[tuple[str, ...], int]]] = {size: [] for size in STACK_SIZES}
    for key, count in counts.items():
        stack = tuple(json.loads(key))
        by_size[len(stack)].append((stack, count))
    for rows in by_size.values():
        rows.sort(key=lambda row: (-row[1], row[0]))
    return by_size


def stack_csv(size: int, rows: list[tuple[tuple[str, ...], int]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([f"skill_{i + 1}" for i in range(size)] + ["vacancies"])
    for stack, count in rows:
        writer.writerow([*stack, count])
    return buf.getvalue().encode("utf-8")
