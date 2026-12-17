import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location("smoke_order", Path(__file__).parents[1] / "smoke-order.py")
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


def delivery(role, *, order="42", outcome="processed", event=None, queue=None):
    attrs = {
        "logiandes.business.role": {"stringValue": role},
        "messaging.destination.name": {"stringValue": queue or f"q.{role}"},
        "logiandes.event.type": {"stringValue": event or smoke.EXPECTED_EVENTS[role]},
        "logiandes.delivery.outcome": {"stringValue": outcome},
        "logiandes.order.id": {"intValue": order},
    }
    return {"spanId": "fixture", "name": "rabbitmq.process",
            "attributes": [{"key": k, "value": v} for k, v in attrs.items()]}


class TraceEvidenceTests(unittest.TestCase):
    def payload(self, deliveries):
        core = [{"spanId": "fixture", "name": name} for name in smoke.EXPECTED_SPANS]
        return {"batches": [{"scopeSpans": [{"spans": core + deliveries}]}]}

    def test_every_expected_role_passes(self):
        evidence = self.payload([delivery(role) for role in smoke.EXPECTED_EVENTS])
        self.assertEqual(smoke.missing_trace_evidence(evidence, 42), ([], []))

    def test_generic_consumer_does_not_prove_any_role(self):
        evidence = self.payload([{"spanId": "fixture", "name": "rabbitmq.process"}])
        self.assertEqual(smoke.missing_trace_evidence(evidence, 42), ([], sorted(smoke.EXPECTED_EVENTS)))

    def test_wrong_order_event_queue_or_duplicate_cannot_prove_facturacion(self):
        other = [delivery(role) for role in smoke.EXPECTED_EVENTS if role != "facturacion"]
        for options in ({"order": 43}, {"outcome": "duplicate"}, {"event": "pedido.creado"},
                        {"queue": "q.notificaciones"}, {"outcome": "retry"}):
            with self.subTest(options=options):
                evidence = self.payload(other + [delivery("facturacion", **options)])
                self.assertEqual(smoke.missing_trace_evidence(evidence, 42), ([], ["facturacion"]))
