"""Supervised worker for FileOutboxTransport.

Run with: python -m use.outbox_worker --url https://receiver.example/events
Use systemd/Kubernetes/another supervisor for lifecycle and restart policy.
"""
from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from collections.abc import Callable

from .outbox import FileOutboxTransport
from .transport import HttpWebhookTransport


class OutboxWorker:
    def __init__(
        self,
        outbox: FileOutboxTransport,
        *,
        poll_interval: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        if poll_interval <= 0:
            raise ValueError("poll_interval must be positive")
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("batch_size must be a positive integer")
        self.outbox = outbox
        self.poll_interval = float(poll_interval)
        self.batch_size = batch_size

    def run_once(self, now: float | None = None) -> dict:
        outcomes = self.outbox.drain(now=now, max_events=self.batch_size)
        counts = {
            "delivered": sum(item["status"] == "delivered" for item in outcomes),
            "retry_scheduled": sum(item["status"] == "retry_scheduled" for item in outcomes),
            "dead_lettered": sum(item["status"] == "dead_lettered" for item in outcomes),
        }
        return {
            "attempted": len(outcomes),
            **counts,
            "pending": len(self.outbox.pending),
            "dlq": len(self.outbox.dlq),
        }

    def run_forever(
        self,
        stop_event: threading.Event,
        on_tick: Callable[[dict], None] | None = None,
    ) -> None:
        while not stop_event.is_set():
            report = self.run_once()
            if on_tick is not None:
                on_tick(report)
            if report["attempted"] == 0:
                stop_event.wait(self.poll_interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the USE durable outbox worker")
    parser.add_argument("--ledger", default="data/use-outbox.jsonl")
    parser.add_argument("--url", required=True, help="CloudEvents receiver URL")
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--poll-interval", type=float, default=1.0)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--base-delay", type=float, default=1.0)
    parser.add_argument("--max-delay", type=float, default=60.0)
    parser.add_argument("--max-attempts", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true",
                        help="record delivery attempts without making network calls")
    parser.add_argument("--once", action="store_true",
                        help="drain one batch and exit")
    args = parser.parse_args(argv)

    webhook = HttpWebhookTransport(args.url, timeout=args.timeout, dry_run=args.dry_run)
    outbox = FileOutboxTransport(
        args.ledger, webhook.publish,
        base_delay=args.base_delay, max_delay=args.max_delay,
        max_attempts=args.max_attempts,
    )
    worker = OutboxWorker(
        outbox, poll_interval=args.poll_interval, batch_size=args.batch_size
    )

    def emit(report: dict) -> None:
        print(json.dumps({"event": "use.outbox.worker.tick", **report}, sort_keys=True), flush=True)

    if args.once:
        emit(worker.run_once())
        return 0

    stop_event = threading.Event()
    def stop(_signum, _frame):
        stop_event.set()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    print(json.dumps({
        "event": "use.outbox.worker.started",
        "ledger": args.ledger,
        "url": args.url,
        "dry_run": args.dry_run,
    }, sort_keys=True), flush=True)
    worker.run_forever(stop_event, emit)
    print(json.dumps({"event": "use.outbox.worker.stopped"}, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
