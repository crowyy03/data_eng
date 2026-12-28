import argparse
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from kazoo.client import KazooClient, KazooState
from kazoo.exceptions import BadVersionError
from kazoo.retry import KazooRetry

from common import BUCKET, RAW_KEY, STACK_SIZES, s3_client
from skill_job import count_split, make_splits, read_split, stack_csv, stacks_by_size

ZK_HOSTS = os.environ.get("ZK_HOSTS", "localhost:2181,localhost:2182,localhost:2183")
SESSION_TIMEOUT = 10.0


class Log:
    def __init__(self, path: Path, ident: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("a", encoding="utf-8")
        self.ident = ident

    def __call__(self, message: str) -> None:
        line = f"{datetime.now().isoformat(sep=' ', timespec='milliseconds')} [{self.ident}] {message}"
        print(line, flush=True)
        self.file.write(line + "\n")
        self.file.flush()


class Coordinator:
    def __init__(self, ident: str, run: str, fencing: bool, split_delay: float, log: Log) -> None:
        self.ident = ident
        self.base = f"/hw4/{run}"
        self.run = run
        self.fencing = fencing
        self.split_delay = split_delay
        self.log = log
        self.s3 = s3_client()
        retry = KazooRetry(max_tries=-1, delay=0.2, max_delay=1.0)
        self.zk = KazooClient(hosts=ZK_HOSTS, timeout=SESSION_TIMEOUT, connection_retry=retry, command_retry=retry)
        self.stopping = False
        self.zk.add_listener(self.on_state)

    def on_state(self, state: str) -> None:
        if state == KazooState.LOST and self.stopping:
            self.log("сессия ZooKeeper закрыта при завершении")
        elif state == KazooState.LOST:
            self.log("сессия ZooKeeper потеряна (истекла)")
        elif state == KazooState.SUSPENDED:
            self.log("связь с ZooKeeper прервана")
        else:
            self.log("подключён к ZooKeeper")

    def start(self) -> None:
        self.zk.start()
        self.log(f"запущен, session timeout {SESSION_TIMEOUT:.0f} с, FENCING={int(self.fencing)}, жду лидерства")
        election = self.zk.Election(f"{self.base}/election", identifier=self.ident)
        try:
            election.run(self.lead)
        finally:
            self.stopping = True
            self.zk.stop()

    def take_epoch(self) -> tuple[int, int]:
        raw, stat = self.zk.retry(self.zk.get, f"{self.base}/epoch")
        epoch = int(raw or b"0") + 1
        new_stat = self.zk.retry(self.zk.set, f"{self.base}/epoch", str(epoch).encode(), version=stat.version)
        return epoch, new_stat.version

    def load_checkpoint(self) -> dict[str, str]:
        raw, _ = self.zk.retry(self.zk.get, f"{self.base}/checkpoint")
        return json.loads(raw or b"{}")

    def lead(self) -> None:
        epoch, epoch_version = self.take_epoch()
        self.log(f"стал лидером, эпоха {epoch} (версия узла эпохи {epoch_version})")
        size = self.s3.head_object(Bucket=BUCKET, Key=RAW_KEY)["ContentLength"]
        splits = make_splits(size)
        done = self.load_checkpoint()
        self.log(f"чекпоинт прочитан: готово {len(done)} из {len(splits)} частей")
        for i, (start, end) in enumerate(splits):
            if str(i) in done:
                continue
            time.sleep(self.split_delay)
            lines, devops, counts = count_split(read_split(self.s3, start, end, size))
            key = f"tmp/hw4/{self.run}/part-{i:03d}.json"
            self.s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps({"lines": lines, "devops": devops, "counts": counts}, ensure_ascii=False).encode("utf-8"))
            done[str(i)] = key
            self.zk.retry(self.zk.set, f"{self.base}/checkpoint", json.dumps(done).encode())
            self.log(f"часть {i} посчитана ({lines} строк, {devops} DevOps), чекпоинт {len(done)}/{len(splits)}")
        self.publish(epoch, epoch_version, done)

    def merge(self, done: dict[str, str]) -> tuple[int, int, Counter[str]]:
        lines = devops = 0
        total: Counter[str] = Counter()
        for key in done.values():
            part = json.loads(self.s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())
            lines += part["lines"]
            devops += part["devops"]
            total.update(part["counts"])
        return lines, devops, total

    def publish(self, epoch: int, epoch_version: int, done: dict[str, str]) -> None:
        lines, devops, total = self.merge(done)
        by_size = stacks_by_size(total)
        prefix = f"results/devops/zk/{self.run}/epoch-{epoch}-{self.ident}"
        for size, rows in by_size.items():
            self.s3.put_object(Bucket=BUCKET, Key=f"{prefix}/stack_{size}.csv", Body=stack_csv(size, rows))
        self.log(f"контроль: строк {lines}, DevOps {devops}, " + ", ".join(
            f"stack_{s}: {len(by_size[s])} различных / {sum(c for _, c in by_size[s])} всего" for s in STACK_SIZES))
        self.log("топ-10 пар: " + "; ".join(f"{' + '.join(stack)} {count}" for stack, count in by_size[2][:10]))
        pointer = json.dumps({"prefix": prefix, "by": self.ident, "epoch": epoch}).encode()
        result_path = f"{self.base}/result"
        if not self.fencing:
            stat = self.zk.retry(self.zk.set, result_path, pointer)
            self.log(f"записал результат: s3://{BUCKET}/{prefix}, версия указателя {stat.version}")
            return
        tx = self.zk.transaction()
        tx.check(f"{self.base}/epoch", epoch_version)
        tx.set_data(result_path, pointer)
        outcome = self.zk.retry(tx.commit)
        if any(isinstance(r, BadVersionError) for r in outcome):
            self.log(f"BadVersionError: эпоха {epoch} устарела, запись результата отклонена ({outcome})")
            return
        self.log(f"записал результат: s3://{BUCKET}/{prefix}, версия указателя {outcome[1].version}, эпоха {epoch} подтверждена")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--split-delay", type=float, default=2.0)
    args = parser.parse_args()
    fencing = os.environ.get("FENCING", "0") == "1"
    log = Log(Path("logs") / args.run / f"coordinator-{args.id}.log", args.id)
    Coordinator(args.id, args.run, fencing, args.split_delay, log).start()
    log("завершён")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
