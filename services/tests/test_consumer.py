from contextlib import contextmanager
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import uuid

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from logiandes5 import consumer
from logiandes5 import telemetry


class ConsumerTests(unittest.TestCase):
    def setUp(self):
        self.conn = Mock(is_open=True)
        self.channel = Mock(is_open=True)
        self.channel.basic_consume.return_value = "tag"
        self.connect = self.enterContext(patch.object(consumer, "rmq_conn", return_value=self.conn))
        self.enterContext(patch.object(consumer, "publisher_channel", return_value=self.channel))
        self.sleep = self.enterContext(patch.object(consumer.time, "sleep"))
        self.health = self.enterContext(patch.object(consumer, "worker_health"))
        self.enterContext(patch.dict("os.environ", {"AMQP_READINESS_ENABLED": "1"}))

    def run_until_interrupt(self):
        with self.assertRaises(KeyboardInterrupt):
            consumer.consume("rastreo")

    def test_registered_worker_ticks_with_empty_queue_and_clears_on_cancel(self):
        def idle():
            self.channel.basic_consume.assert_called_once()
            self.health.refresh.assert_not_called()
            delay, tick = self.conn.call_later.call_args.args
            self.assertEqual(delay, 0)
            tick()
            delay, next_tick = self.conn.call_later.call_args.args
            self.assertEqual(delay, 5)
            next_tick()
            self.assertEqual(self.health.refresh.call_count, 2)
            cancel = self.channel.add_on_cancel_callback.call_args.args[0]
            cancel(SimpleNamespace(method=SimpleNamespace(consumer_tag="other")))
            self.health.clear.assert_called_once()
            cancel(SimpleNamespace(method=SimpleNamespace(consumer_tag="tag")))
            self.assertEqual(self.health.clear.call_count, 2)
            tick()
            self.assertEqual(self.health.refresh.call_count, 2)
            raise KeyboardInterrupt

        self.channel.start_consuming.side_effect = idle
        self.run_until_interrupt()
        self.assertEqual(self.health.clear.call_count, 3)
        self.conn.close.assert_called_once()

    def test_disconnect_clears_before_backoff_and_reconnects(self):
        ticks = []

        def first_connection():
            tick = self.conn.call_later.call_args.args[1]
            ticks.append(tick)
            tick()
            raise OSError("desconexión de prueba")

        def reconnect():
            ticks[0]()
            self.health.refresh.assert_called_once()
            self.conn.call_later.call_args.args[1]()
            self.assertEqual(self.health.refresh.call_count, 2)
            raise KeyboardInterrupt

        self.sleep.side_effect = lambda seconds: self.assertEqual((seconds, self.health.clear.call_count), (3, 2))
        actions = iter((first_connection, reconnect))
        self.channel.start_consuming.side_effect = lambda: next(actions)()
        with self.assertLogs(consumer.LOG):
            self.run_until_interrupt()
        self.assertEqual(self.connect.call_count, 2)
        self.assertEqual(self.health.clear.call_count, 3)

    def test_registration_failure_never_schedules_tick(self):
        self.channel.basic_consume.side_effect = OSError("registro rechazado")
        self.sleep.side_effect = KeyboardInterrupt
        with self.assertLogs(consumer.LOG):
            self.run_until_interrupt()
        self.conn.call_later.assert_not_called()
        self.health.refresh.assert_not_called()

    def test_normal_consumption_return_clears_before_next_connection(self):
        self.channel.start_consuming.side_effect = [None, KeyboardInterrupt()]
        self.run_until_interrupt()
        self.assertEqual(self.connect.call_count, 2)
        self.assertEqual(self.health.clear.call_count, 3)

    def deliver(self, headers=None, body=None):
        msg = SimpleNamespace(message_id=str(uuid.uuid4()), headers=headers)
        method = SimpleNamespace(delivery_tag=7, routing_key="pedido.confirmado")
        payload = body if body is not None else json.dumps(
            {"v": 1, "pedido_id": 42, "tipo": method.routing_key},
        ).encode()
        self.enterContext(patch.dict("os.environ", {"AMQP_READINESS_ENABLED": "0"}))
        def delivery():
            callback = self.channel.basic_consume.call_args.kwargs["on_message_callback"]
            callback(self.channel, method, msg, payload)
            raise KeyboardInterrupt

        self.channel.start_consuming.side_effect = delivery
        self.sleep.side_effect = KeyboardInterrupt
        self.run_until_interrupt()
        self.conn.call_later.assert_not_called()
        self.health.refresh.assert_not_called()
        self.health.clear.assert_not_called()

    def test_ack_after_commit_and_duplicate_has_no_effect(self):
        for first in (True, False):
            with self.subTest(first=first):
                self.channel.reset_mock()
                events = []
                handler = Mock(side_effect=lambda *_: events.append("effect"))

                @contextmanager
                def transaction():
                    yield Mock()
                    events.append("commit")

                self.channel.basic_ack.side_effect = lambda **_: events.append("ack")
                with patch.object(consumer, "transaction", transaction), patch.object(
                    consumer, "processed_once", return_value=first,
                ), patch.dict(consumer.HANDLERS, {"rastreo": ("q.rastreo", handler)}):
                    self.deliver()
                self.assertEqual(events, (["effect"] if first else []) + ["commit", "ack"])

    def test_retry_publish_precedes_ack_and_failure_leaves_original_unacked(self):
        self.enterContext(patch.object(consumer, "transaction", side_effect=RuntimeError("db")))
        with self.assertLogs(consumer.LOG):
            self.deliver(headers={"x-attempt": 1})
        self.assertEqual([call[0] for call in self.channel.method_calls][-2:], ["basic_publish", "basic_ack"])
        self.assertEqual(self.channel.basic_publish.call_args.kwargs["exchange"], "logiandes.reintentos.30s")
        self.assertEqual(self.channel.basic_publish.call_args.kwargs["properties"].headers["x-attempt"], 2)
        self.channel.reset_mock()
        self.channel.basic_publish.side_effect = OSError("publish")
        with self.assertLogs(consumer.LOG):
            self.deliver()
        self.channel.basic_ack.assert_not_called()

    def test_invalid_or_exhausted_message_is_rejected_for_dlq(self):
        self.enterContext(patch.object(consumer, "transaction", side_effect=RuntimeError("db")))
        for kwargs in ({"body": b"invalid"}, {"headers": {"x-attempt": 3}}):
            with self.subTest(kwargs=kwargs), self.assertLogs(consumer.LOG):
                self.channel.reset_mock()
                self.deliver(**kwargs)
                self.channel.basic_reject.assert_called_once_with(delivery_tag=7, requeue=False)
                self.channel.basic_ack.assert_not_called()
                self.channel.basic_publish.assert_not_called()

    def test_retry_propagates_original_trace_and_preserves_attempt_and_ack(self):
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.enterContext(patch.object(telemetry, "TRACER", provider.get_tracer(__name__)))
        parent = "00-0123456789abcdef0123456789abcdef-1234567890abcdef-01"
        self.enterContext(patch.object(consumer, "transaction", side_effect=RuntimeError("db")))

        with self.assertLogs(consumer.LOG) as logs:
            self.deliver(headers={"traceparent": parent.encode("ascii"), "x-attempt": 1})
        retry, processing = exporter.get_finished_spans()
        self.assertEqual(processing.parent.span_id, int("1234567890abcdef", 16))
        self.assertEqual(retry.parent.span_id, processing.context.span_id)
        headers = self.channel.basic_publish.call_args.kwargs["properties"].headers
        self.assertEqual(headers["x-attempt"], 2)
        self.assertEqual(headers["traceparent"], f"00-{retry.context.trace_id:032x}-{retry.context.span_id:016x}-01")
        self.assertEqual([call[0] for call in self.channel.method_calls][-2:], ["basic_publish", "basic_ack"])
        self.assertTrue(logs.records)

    def test_processed_span_identifies_order_role_and_event(self):
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.enterContext(patch.object(telemetry, "TRACER", provider.get_tracer(__name__)))

        @contextmanager
        def transaction():
            yield Mock()

        with patch.object(consumer, "transaction", transaction), patch.object(
            consumer, "processed_once", side_effect=[True, False],
        ), patch.dict(consumer.HANDLERS, {"rastreo": ("q.rastreo", Mock())}):
            self.deliver()
            self.deliver()
        spans = exporter.get_finished_spans()
        self.assertEqual([s.attributes["logiandes.delivery.outcome"] for s in spans],
                         ["processed", "duplicate"])
        for recorded in spans:
            self.assertEqual(recorded.attributes["logiandes.business.role"], "rastreo")
            self.assertEqual(recorded.attributes["logiandes.order.id"], 42)
            self.assertEqual(recorded.attributes["logiandes.event.type"], "pedido.confirmado")
