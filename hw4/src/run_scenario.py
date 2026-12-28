import argparse
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from kazoo.client import KazooClient

from coordinator import ZK_HOSTS, Log

PAUSE_AFTER_PARTS = 5
PAUSE_SECONDS = 40


def reset_run(zk: KazooClient, base: str) -> None:
    if zk.exists(base):
        zk.delete(base, recursive=True)
    zk.ensure_path(f"{base}/election")
    zk.create(f"{base}/epoch", b"0")
    zk.create(f"{base}/checkpoint", b"{}")
    zk.create(f"{base}/result", b"")


def done_parts(zk: KazooClient, base: str) -> int:
    raw, _ = zk.get(f"{base}/checkpoint")
    return raw.count(b":")


def leader_since(log_path: Path) -> datetime | None:
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if "стал лидером" in line:
            return datetime.fromisoformat(line[:23])
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--fencing", choices=["0", "1"], default="0")
    args = parser.parse_args()
    logs = Path("logs") / args.run
    if logs.exists():
        for old in logs.iterdir():
            old.unlink()
    log = Log(logs / "scenario.log", "scenario")
    base = f"/hw4/{args.run}"
    zk = KazooClient(hosts=ZK_HOSTS, timeout=10.0)
    zk.start()
    reset_run(zk, base)
    log(f"узлы {base} созданы заново, FENCING={args.fencing}")

    env = {**os.environ, "FENCING": args.fencing}
    procs = {}
    for ident in ("A", "B"):
        procs[ident] = subprocess.Popen([sys.executable, "src/coordinator.py", "--id", ident, "--run", args.run],
                                        env=env, stdout=subprocess.DEVNULL, stderr=open(logs / f"stderr-{ident}.log", "w"))
        log(f"запущен координатор {ident}, pid {procs[ident].pid}")
        time.sleep(1.5)

    while done_parts(zk, base) < PAUSE_AFTER_PARTS:
        time.sleep(0.2)
    leader_pid = procs["A"].pid
    os.kill(leader_pid, signal.SIGSTOP)
    paused_at = datetime.now()
    log(f"SIGSTOP лидеру A (pid {leader_pid}) после {done_parts(zk, base)} частей")

    while datetime.now().timestamp() - paused_at.timestamp() < PAUSE_SECONDS:
        time.sleep(0.5)
    since = leader_since(logs / "coordinator-B.log")
    os.kill(leader_pid, signal.SIGCONT)
    log(f"SIGCONT лидеру A через {PAUSE_SECONDS} с паузы")
    if since:
        log(f"смена лидера: B стал лидером через {(since - paused_at).total_seconds():.2f} с после остановки A")

    for ident, proc in procs.items():
        proc.wait(timeout=180)
        log(f"координатор {ident} завершился с кодом {proc.returncode}")
    raw, stat = zk.get(f"{base}/result")
    log(f"указатель {base}/result: версия {stat.version}, данные {raw.decode()}")
    zk.stop()

    lines = []
    for ident in ("A", "B"):
        lines += [l for l in (logs / f"coordinator-{ident}.log").read_text(encoding="utf-8").splitlines()
                  if re.search(r"записал результат|BadVersionError", l)]
    for line in sorted(lines):
        log(f"итог: {line}")


if __name__ == "__main__":
    main()
