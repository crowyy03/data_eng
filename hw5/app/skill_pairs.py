import argparse
import csv
import io
import json
import os
import socket
import time
from collections import Counter
from pathlib import Path

from common import BUCKET, RAW_KEY, STACK_SIZES, s3_client
from skill_job import count_split, make_splits, read_split, stack_csv, stacks_by_size

CGROUP = Path("/sys/fs/cgroup")
HW3_PREFIX = "results/devops/duckdb"


def memory_peak_mib() -> float | None:
    peak = CGROUP / "memory.peak"
    return int(peak.read_text()) / 2**20 if peak.exists() else None


def report_memory(label: str) -> None:
    peak = memory_peak_mib()
    limit = (CGROUP / "memory.max").read_text().strip() if (CGROUP / "memory.max").exists() else "?"
    limit_text = limit if limit == "max" else f"{int(limit) / 2**20:.0f} MiB"
    print(f"{label}: пик памяти контейнера (memory.peak) {peak:.1f} MiB, предел {limit_text}" if peak else f"{label}: memory.peak недоступен")


def write_stacks(s3, prefix: str, total: Counter[str]) -> None:
    by_size = stacks_by_size(total)
    for size, rows in by_size.items():
        s3.put_object(Bucket=BUCKET, Key=f"{prefix}/stack_{size}.csv", Body=stack_csv(size, rows))
    print(", ".join(f"stack_{s}: {len(by_size[s])} различных / {sum(c for _, c in by_size[s])} всего" for s in STACK_SIZES))
    print("топ-10 пар:")
    for stack, count in by_size[2][:10]:
        print(f"  {' + '.join(stack):<24} {count}")
    print(f"результат: s3://{BUCKET}/{prefix}/stack_{{1,2,3}}.csv")


def run_full(args: argparse.Namespace) -> None:
    s3 = s3_client()
    started = time.perf_counter()
    body = s3.get_object(Bucket=BUCKET, Key=RAW_KEY)["Body"].read()
    print(f"прочитан s3://{BUCKET}/{RAW_KEY} целиком: {len(body)} байт")
    vacancies = [json.loads(line) for line in body.split(b"\n") if line.strip()]
    print(f"разобрано вакансий: {len(vacancies)}")
    lines, devops, total = count_split(body)
    del vacancies
    print(f"строк {lines}, DevOps {devops}, время {time.perf_counter() - started:.2f} с")
    write_stacks(s3, args.out, total)
    report_memory("full")


def run_part(args: argparse.Namespace) -> None:
    s3 = s3_client()
    index = int(os.environ["JOB_COMPLETION_INDEX"])
    size = s3.head_object(Bucket=BUCKET, Key=RAW_KEY)["ContentLength"]
    splits = make_splits(size)
    per_pod = -(-len(splits) // args.total)
    mine = list(range(index * per_pod, min((index + 1) * per_pod, len(splits))))
    started = time.perf_counter()
    lines = devops = 0
    total: Counter[str] = Counter()
    for i in mine:
        start, end = splits[i]
        part_lines, part_devops, counts = count_split(read_split(s3, start, end, size))
        lines += part_lines
        devops += part_devops
        total.update(counts)
    key = f"{args.out}/parts/part-{index:02d}.json"
    s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps({"lines": lines, "devops": devops, "counts": total}, ensure_ascii=False).encode("utf-8"))
    print(f"под {socket.gethostname()}, индекс {index} из {args.total}: части файла {mine} "
          f"(байты {splits[mine[0]][0]}..{splits[mine[-1]][1]}), строк {lines}, DevOps {devops}, "
          f"{time.perf_counter() - started:.2f} с -> s3://{BUCKET}/{key}")
    report_memory(f"part {index}")


def run_merge(args: argparse.Namespace) -> None:
    s3 = s3_client()
    keys = sorted(obj["Key"] for obj in s3.list_objects_v2(Bucket=BUCKET, Prefix=f"{args.out}/parts/").get("Contents", []))
    lines = devops = 0
    total: Counter[str] = Counter()
    for key in keys:
        part = json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())
        lines += part["lines"]
        devops += part["devops"]
        total.update(part["counts"])
    print(f"частичных результатов: {len(keys)}, строк {lines}, DevOps {devops}")
    write_stacks(s3, args.out, total)
    report_memory("merge")


def run_seed(args: argparse.Namespace) -> None:
    source = s3_client(args.source)
    target = s3_client()
    if BUCKET not in {b["Name"] for b in target.list_buckets()["Buckets"]}:
        target.create_bucket(Bucket=BUCKET)
    for key in [RAW_KEY, *(f"results/devops/duckdb/stack_{s}.csv" for s in STACK_SIZES)]:
        body = source.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        target.put_object(Bucket=BUCKET, Key=key, Body=body)
        print(f"{args.source}/{BUCKET}/{key} -> {target.meta.endpoint_url}/{BUCKET}/{key}: {len(body)} байт")


def load_stacks(s3, prefix: str, size: int) -> dict[tuple[str, ...], int]:
    rows = list(csv.reader(io.StringIO(s3.get_object(Bucket=BUCKET, Key=f"{prefix}/stack_{size}.csv")["Body"].read().decode("utf-8"))))
    return {tuple(row[:-1]): int(row[-1]) for row in rows[1:]}


def run_verify(args: argparse.Namespace) -> None:
    s3 = s3_client()
    equal = True
    for size in STACK_SIZES:
        mine = load_stacks(s3, args.out, size)
        hw3 = load_stacks(s3, HW3_PREFIX, size)
        equal &= mine == hw3
        print(f"stack_{size}: k8s {len(mine)} / {sum(mine.values())}, ДЗ 3 {len(hw3)} / {sum(hw3.values())} -> {'совпадает' if mine == hw3 else 'РАСХОДИТСЯ'}")
    mine = sorted(load_stacks(s3, args.out, 2).items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    hw3 = sorted(load_stacks(s3, HW3_PREFIX, 2).items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    print("топ-10 пар: k8s | ДЗ 3")
    for (a, ca), (b, cb) in zip(mine, hw3):
        print(f"  {' + '.join(a):<24} {ca:>3} | {' + '.join(b):<24} {cb:>3}")
    print("ИТОГ:", "топ-10 и все сочетания совпадают с ДЗ 3" if equal and mine == hw3 else "есть расхождения")


def run_burn(args: argparse.Namespace) -> None:
    print(f"под {socket.gethostname()}: занимаю процессор {args.seconds} с")
    deadline = time.time() + args.seconds
    while time.time() < deadline:
        sum(i * i for i in range(10000))
    print("готово")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    full = sub.add_parser("full")
    full.add_argument("--out", required=True)
    part = sub.add_parser("part")
    part.add_argument("--out", required=True)
    part.add_argument("--total", type=int, required=True)
    merge = sub.add_parser("merge")
    merge.add_argument("--out", required=True)
    seed = sub.add_parser("seed")
    seed.add_argument("--source", required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--out", required=True)
    burn = sub.add_parser("burn")
    burn.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    {"full": run_full, "part": run_part, "merge": run_merge, "seed": run_seed, "verify": run_verify, "burn": run_burn}[args.mode](args)


if __name__ == "__main__":
    main()
