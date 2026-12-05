import tempfile
import unittest
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from use.outbox import FileOutboxTransport
from use.outbox_worker import OutboxWorker
from use.transport import HttpWebhookTransport, make_cloudevent


class TestDurableOutbox(unittest.TestCase):
    def test_persisted_enqueue_is_idempotent_across_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            sent = []
            path = Path(directory) / "outbox.jsonl"
            sender = lambda event: sent.append(event["id"])
            outbox = FileOutboxTransport(path, sender)
            event = make_cloudevent(
                "com.use.test", "urn:test", {"payload": 1}, idempotency_key="stable-key"
            )
            first = outbox.publish(event)
            second = outbox.publish(event)
            self.assertEqual(first, second)
            self.assertEqual(len(outbox.pending), 1)
            self.assertEqual(sent, [])

            restarted = FileOutboxTransport(path, sender)
            self.assertEqual(len(restarted.pending), 1)
            result = restarted.drain(now=100)
            self.assertEqual(result[0]["status"], "delivered")
            self.assertEqual(sent, [event["id"]])
            self.assertEqual(restarted.pending, [])

    def test_retry_schedule_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "retry.jsonl"
            calls = []
            def sender(event):
                calls.append(event["id"])
                if len(calls) == 1:
                    raise OSError("temporary network outage")
            event = make_cloudevent("com.use.retry", "urn:test", {"n": 2})
            first = FileOutboxTransport(path, sender, base_delay=1, max_delay=8)
            first.publish(event)
            scheduled = first.drain(now=100)
            self.assertEqual(scheduled[0]["status"], "retry_scheduled")
            self.assertEqual(scheduled[0]["next_retry_at"], 101)

            restarted = FileOutboxTransport(path, sender, base_delay=1, max_delay=8)
            self.assertEqual(restarted.drain(now=100.5), [])
            delivered = restarted.drain(now=101)
            self.assertEqual(delivered[0]["status"], "delivered")
            self.assertEqual(calls, [event["id"], event["id"]])

    def test_max_attempts_moves_event_to_dead_letter(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = FileOutboxTransport(
                Path(directory) / "dlq.jsonl",
                lambda event: (_ for _ in ()).throw(RuntimeError("permanent failure")),
                base_delay=1,
                max_delay=2,
                max_attempts=2,
            )
            event = make_cloudevent("com.use.dead", "urn:test", {})
            outbox.publish(event)
            self.assertEqual(outbox.drain(now=10)[0]["status"], "retry_scheduled")
            self.assertEqual(outbox.drain(now=11)[0]["status"], "dead_lettered")
            self.assertEqual(len(outbox.dlq), 1)
            self.assertEqual(outbox.dlq[0]["attempts"], 2)
            self.assertEqual(outbox.pending, [])

    def test_event_id_reuse_with_different_content_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = FileOutboxTransport(Path(directory) / "idempotency.jsonl", lambda e: None)
            event = make_cloudevent("com.use.test", "urn:test", {"v": 1})
            outbox.publish(event)
            changed = dict(event, data={"v": 2})
            with self.assertRaisesRegex(ValueError, "idempotency conflict"):
                outbox.publish(changed)

    def test_two_workers_do_not_double_claim_same_pending_event(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "workers.jsonl"
            sent = []
            sent_lock = threading.Lock()
            def sender(event):
                with sent_lock:
                    sent.append(event["id"])
            first = FileOutboxTransport(path, sender)
            second = FileOutboxTransport(path, sender)
            event = make_cloudevent("com.use.worker", "urn:test", {})
            first.publish(event)
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda outbox: outbox.drain(now=100), [first, second]))
            self.assertEqual(len(sent), 1)
            self.assertEqual(sum(len(result) for result in results), 1)
            self.assertEqual(first.pending, [])

    def test_worker_reports_batch_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            sent = []
            outbox = FileOutboxTransport(
                Path(directory) / "worker-metrics.jsonl",
                lambda event: sent.append(event["id"]),
            )
            for index in range(2):
                outbox.publish(make_cloudevent("com.use.worker", "urn:test", {"i": index}))
            worker = OutboxWorker(outbox, poll_interval=0.01, batch_size=1)
            first = worker.run_once(now=100)
            second = worker.run_once(now=101)
            self.assertEqual(first["delivered"], 1)
            self.assertEqual(first["pending"], 1)
            self.assertEqual(second["delivered"], 1)
            self.assertEqual(second["pending"], 0)
            self.assertEqual(len(sent), 2)

    def test_http_transport_does_not_hide_network_failure(self):
        event = make_cloudevent("com.use.http", "urn:test", {"v": 1})
        transport = HttpWebhookTransport("http://127.0.0.1:9/no-listener", timeout=0.2)
        with self.assertRaises(Exception):
            transport.publish(event)

    def test_http_transport_explicit_dry_run(self):
        event = make_cloudevent("com.use.http", "urn:test", {"v": 1})
        transport = HttpWebhookTransport(
            "http://127.0.0.1:9/no-listener", dry_run=True
        )
        self.assertEqual(transport.publish(event), event["id"])
        self.assertEqual(len(transport._sent), 1)


if __name__ == "__main__":
    unittest.main()
