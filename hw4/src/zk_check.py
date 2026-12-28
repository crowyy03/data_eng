import logging
import sys

from kazoo.client import KazooClient
from kazoo.handlers.threading import KazooTimeoutError

from coordinator import ZK_HOSTS


def main() -> None:
    logging.getLogger("kazoo").setLevel(logging.CRITICAL)
    zk = KazooClient(hosts=ZK_HOSTS, timeout=10.0)
    try:
        zk.start(timeout=10)
    except KazooTimeoutError:
        print(f"{ZK_HOSTS}: ансамбль не отвечает, за 10 с не удалось открыть сессию")
        sys.exit(1)
    zk.ensure_path("/hw4-check")
    stat = zk.set("/hw4-check", b"ok")
    print(f"{ZK_HOSTS}: сессия 0x{zk.client_id[0]:x}, запись /hw4-check прошла (версия {stat.version}), ls / = {zk.get_children('/')}")
    zk.stop()


if __name__ == "__main__":
    main()
