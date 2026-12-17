import importlib.util
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]


def load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FinalPendingTests(unittest.TestCase):
    def test_reconciliation_uses_requests_started_after_fault(self):
        reconcile = load("chaos/reconcile-http.py").reconcile
        fault = datetime.fromisoformat("2026-12-17T12:00:01Z")
        attempts = [
            dict(cliente="pre", http=201, pedido_id=1, inicio_utc="2026-12-17T12:00:00Z",
                 fin_utc="2026-12-17T12:00:02Z"),
            dict(cliente="post", http=201, pedido_id=2, inicio_utc="2026-12-17T12:00:03Z",
                 fin_utc="2026-12-17T12:00:04Z"),
            dict(cliente="timeout", http=0, pedido_id=None),
        ]
        rows = [dict(cliente=client, id=identifier, saga="CONFIRMADO",
                     outbox_pendiente="0", facturas="1", notificaciones_confirmadas="1")
                for client, identifier in (("post", "2"), ("timeout", "3"))]
        result = reconcile(attempts, rows, 2, fault)
        self.assertEqual(result["segundos_hasta_primer_201_posterior"], 3)
        self.assertEqual(result["http_201_sin_fila_coincidente"], ["pre"])
        self.assertEqual(result["persistidos_sin_http_201"], ["timeout"])

    def test_rollout_rejects_skipped_phases_and_measures_elapsed(self):
        rollout = load("deployment/record-rollout.py")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "time.jsonl"
            with patch.object(rollout.time, "monotonic_ns", side_effect=[1, 2_000_000_001]):
                rollout.record(path, "inicio")
                with self.assertRaises(ValueError):
                    rollout.record(path, "datos_listos")
                marker = rollout.record(path, "infra_lista")
            self.assertEqual(marker["segundos_desde_inicio"], 2)

    def test_receiver_uses_only_allowlisted_fields(self):
        receiver = load("observability/k8s/slo-receiver.py")
        alert = {"status": "resolved", "startsAt": "2026-12-17T12:00:00Z",
                 "labels": {"alertname": "LogiAndesOrderBudgetFastBurn", "test": "smoke"},
                 "annotations": {"ignored": "extra field"}}
        result = receiver.notifications({"alerts": [alert]})
        self.assertEqual(result, [{"alert": "LogiAndesOrderBudgetFastBurn", "status": "resolved",
                                  "starts_at": "2026-12-17T12:00:00Z", "test": True}])
        alert["labels"]["alertname"] = "OtherAlert"
        with self.assertRaises(ValueError):
            receiver.notifications({"alerts": [alert]})
