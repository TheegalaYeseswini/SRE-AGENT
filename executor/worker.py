"""RQ worker plus durable outbox dispatcher."""

from __future__ import annotations

import logging
import os
import threading
import time

from redis import Redis
from rq import Queue, Worker

from executor.dispatch import dispatch_pending, dispatch_stale_executions

LOGGER = logging.getLogger(__name__)


def _dispatch_loop(database_url: str, queue: Queue) -> None:
    while True:
        try:
            dispatch_pending(database_url, queue)
            dispatch_stale_executions(database_url, queue)
        except Exception:
            LOGGER.exception("outbox dispatch failed; will retry")
        time.sleep(1)


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    database_url = os.environ["DATABASE_URL"]
    connection = Redis.from_url(os.environ.get("REDIS_URL", "redis://cache:6379/0"))
    queue = Queue("sre-execution", connection=connection)
    dispatcher = threading.Thread(
        target=_dispatch_loop,
        args=(database_url, queue),
        name="outbox-dispatcher",
        daemon=True,
    )
    dispatcher.start()
    Worker([queue], connection=connection).work()


if __name__ == "__main__":
    main()
