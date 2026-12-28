import argparse
import csv
import io

from common import BUCKET, STACK_SIZES, s3_client

HW3_PREFIX = "results/devops/duckdb"


def load_stacks(s3, prefix: str, size: int) -> dict[tuple[str, ...], int]:
    body = s3.get_object(Bucket=BUCKET, Key=f"{prefix}/stack_{size}.csv")["Body"].read().decode("utf-8")
    reader = csv.reader(io.StringIO(body))
    next(reader)
    return {tuple(row[:-1]): int(row[-1]) for row in reader}


def top(stacks: dict[tuple[str, ...], int], n: int) -> list[tuple[tuple[str, ...], int]]:
    return sorted(stacks.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("prefix")
    args = parser.parse_args()
    s3 = s3_client()
    equal = True
    for size in STACK_SIZES:
        mine = load_stacks(s3, args.prefix, size)
        hw3 = load_stacks(s3, HW3_PREFIX, size)
        same = mine == hw3
        equal &= same
        print(f"stack_{size}: этот запуск {len(mine)} / {sum(mine.values())}, ДЗ 3 {len(hw3)} / {sum(hw3.values())} -> {'совпадает' if same else 'РАСХОДИТСЯ'}")
    mine = load_stacks(s3, args.prefix, 2)
    hw3 = load_stacks(s3, HW3_PREFIX, 2)
    print("топ-10 пар: этот запуск | ДЗ 3")
    for (a, ca), (b, cb) in zip(top(mine, 10), top(hw3, 10)):
        print(f"  {' + '.join(a):<24} {ca:>3} | {' + '.join(b):<24} {cb:>3}")
    print("ИТОГ:", "все сочетания совпадают с ДЗ 3" if equal else "есть расхождения")


if __name__ == "__main__":
    main()
