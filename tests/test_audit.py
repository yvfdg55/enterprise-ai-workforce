from __future__ import annotations

import unittest
from datetime import datetime

from runtime.audit import AuditEvent, AuditStore


class FakeConnection:
    def __init__(self) -> None:
        self.executions = []
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, sql, params=None):
        self.executions.append((sql, params))

    def commit(self):
        self.commits += 1


class AuditStoreTests(unittest.TestCase):
    def test_append_initializes_schema_and_writes_event(self) -> None:
        connection = FakeConnection()
        store = AuditStore("postgresql://test", connect=lambda _dsn: connection)
        event_id = store.append(
            AuditEvent(
                event_type="workflow.completed",
                actor_subject="user-1",
                company_id="company-a",
                correlation_id="trace-1",
                decision="advisory_only",
                metadata={"workflow": "financial-review"},
            )
        )
        self.assertTrue(event_id)
        self.assertEqual(len(connection.executions), 2)
        self.assertEqual(connection.commits, 2)
        self.assertIn("CREATE TABLE IF NOT EXISTS", connection.executions[0][0])
        self.assertIn("workflow.completed", connection.executions[1][1])

    def test_required_identity_fields_are_validated(self) -> None:
        store = AuditStore("postgresql://test", connect=lambda _dsn: FakeConnection())
        with self.assertRaises(ValueError):
            store.append(AuditEvent("", "user-1", "company-a", "trace-1"))


if __name__ == "__main__":
    unittest.main()
