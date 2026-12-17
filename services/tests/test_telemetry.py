import json
import logging
import unittest
from unittest.mock import MagicMock, Mock, patch

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from logiandes5 import core, relay, telemetry


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        self.exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.enterContext(patch.object(telemetry, "TRACER", provider.get_tracer(__name__)))

    def test_transaction_outbox_and_relay_preserve_context_and_wire_body(self):
        pool = self.enterContext(patch.object(core, "db_pool")).return_value
        connection = MagicMock(closed=False)
        pool.getconn.return_value = connection
        cursor = connection.cursor.return_value.__enter__.return_value
        with telemetry.span("request") as request:
            with core.transaction() as cur:
                message_id = core.emit(cur, 42, "logiandes.eventos", "pedido.creado")
        stored = json.loads(cursor.execute.call_args.args[1][-1])
        enqueue, transaction, _ = self.exporter.get_finished_spans()
        self.assertEqual(transaction.parent.span_id, request.get_span_context().span_id)
        self.assertEqual(enqueue.parent.span_id, transaction.context.span_id)
        connection.__exit__.assert_called_once_with(None, None, None)
        pool.putconn.assert_called_once_with(connection, close=False)

        channel = Mock()
        update = Mock()
        order = Mock()
        order.attach_mock(channel.basic_publish, "publish")
        order.attach_mock(update.execute, "update")
        relay.publish_pending(update, channel, (1, message_id, "logiandes.eventos", "pedido.creado", stored))
        self.assertEqual([call[0] for call in order.mock_calls], ["publish", "update"])
        published = channel.basic_publish.call_args.kwargs
        self.assertEqual(json.loads(published["body"]), {"v": 1, "pedido_id": 42, "tipo": "pedido.creado"})
        self.assertIn(telemetry.OUTBOX_CONTEXT, stored)
        producer = self.exporter.get_finished_spans()[-1]
        self.assertEqual(producer.parent.span_id, enqueue.context.span_id)
        self.assertEqual(producer.context.trace_id, request.get_span_context().trace_id)
        extracted = telemetry.extract_context(published["properties"].headers)
        with telemetry.span("consumer", context=extracted) as received:
            self.assertEqual(received.parent.span_id, producer.context.span_id)

    def test_legacy_or_invalid_context_still_publishes_and_confirm_failure_skips_update(self):
        for metadata in ({}, {telemetry.OUTBOX_CONTEXT: {"traceparent": "invalid"}}):
            body = {"v": 1, **metadata}
            cursor, channel = Mock(), Mock()
            channel.basic_publish.side_effect = RuntimeError("failure")
            with self.assertRaises(RuntimeError):
                relay.publish_pending(cursor, channel, (1, "message", "exchange", "key", body))
            self.assertEqual(json.loads(channel.basic_publish.call_args.kwargs["body"]), {"v": 1})
            cursor.execute.assert_not_called()
            published = self.exporter.get_finished_spans()[-1]
            self.assertIsNone(published.parent)
            self.assertEqual(published.status.status_code, StatusCode.ERROR)

    def test_structured_logs_include_trace_id_and_omit_exception_text(self):
        import sys

        formatter = telemetry.JsonLogFormatter()
        with telemetry.span("test") as span:
            try:
                raise ValueError("sensitive exception detail")
            except ValueError:
                entry = formatter.format(logging.LogRecord(
                    "logiandes5.test", logging.ERROR, __file__, 1, "Safe message", (), sys.exc_info(),
                ))
            payload = json.loads(entry)
            self.assertEqual(payload["trace_id"], f"{span.get_span_context().trace_id:032x}")
            self.assertEqual(payload["error_type"], "ValueError")
            self.assertNotIn("sensitive exception detail", entry)

    def test_dependency_messages_do_not_leak_untrusted_details(self):
        entry = telemetry.JsonLogFormatter().format(logging.LogRecord(
            "pika.connection", logging.ERROR, __file__, 1, "opaque sensitive detail", (), None,
        ))
        self.assertEqual(json.loads(entry)["logger"], "pika.connection")
        self.assertNotIn("opaque sensitive detail", entry)

    def test_query_labels_are_bounded_and_exclude_sql_values(self):
        cases = {
            "INSERT INTO logi_t5.pedidos VALUES ('opaque')": "INSERT pedidos",
            b"INSERT INTO logi_t5.outbox VALUES ('opaque')": "INSERT outbox",
            "SELECT id, cuerpo FROM logi_t5.outbox WHERE enviado_en IS NULL": "SELECT outbox",
            "UPDATE logi_t5.sagas SET estado=%s": "UPDATE sagas",
            "SELECT * FROM otro_esquema.pedidos": None,
            "SELECT * FROM logi_t5.tabla_no_instrumentada": None,
            "SELECT pg_is_in_recovery()": None,
        }
        for query, expected in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(core.query_label(query), expected)
