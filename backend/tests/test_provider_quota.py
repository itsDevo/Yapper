import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
import provider_quota
from data import db


class ProviderQuotaTests(unittest.TestCase):
    def test_atomic_daily_allowance_caps_spending_requests(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp, patch.object(config, "DATABASE_URL", ""), \
             patch.object(db, "DB_PATH", Path(temp) / "usage.sqlite"), patch.object(config, "DAILY_PROVIDER_UNITS", 5):
            db.init_db()
            self.assertTrue(provider_quota.reserve("user-1", 3))
            self.assertEqual(provider_quota.remaining("user-1"), 2)
            self.assertFalse(provider_quota.reserve("user-1", 3))
            self.assertTrue(provider_quota.reserve("user-1", 2))
            self.assertEqual(provider_quota.remaining("user-1"), 0)
            self.assertEqual(provider_quota.remaining("user-2"), 5)

    def test_costly_routes_are_reserved(self):
        self.assertEqual(provider_quota.cost("/api/session/end", "POST"), 8)
        self.assertEqual(provider_quota.cost("/api/session/turn/stream", "POST"), 2)
        self.assertEqual(provider_quota.cost("/api/review/due", "GET"), 0)
