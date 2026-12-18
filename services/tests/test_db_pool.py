import os
import unittest
from unittest.mock import patch

from logiandes5 import core


class DatabasePoolTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "_POOL", None))
        self.create_pool = self.enterContext(patch.object(core, "ThreadedConnectionPool"))
        self.enterContext(patch.dict(os.environ, {"PGUSER": "test", "PGPASSWORD": "test"}, clear=True))

    def assert_pool_size(self, minimum, maximum):
        self.assertIs(core.db_pool(), self.create_pool.return_value)
        self.assertEqual(self.create_pool.call_args.kwargs["minconn"], minimum)
        self.assertEqual(self.create_pool.call_args.kwargs["maxconn"], maximum)

    def test_defaults_and_pool_reuse(self):
        self.assert_pool_size(1, 3)
        self.assertIs(core.db_pool(), self.create_pool.return_value)
        self.create_pool.assert_called_once()

    def test_explicit_sizes(self):
        with patch.dict(os.environ, {"PGPOOL_MIN": "3", "PGPOOL_MAX": "6"}):
            self.assert_pool_size(3, 6)

    def test_equal_minimum_and_maximum_are_valid(self):
        with patch.dict(os.environ, {"PGPOOL_MIN": "1", "PGPOOL_MAX": "1"}):
            self.assert_pool_size(1, 1)

    def test_invalid_sizes_fail_before_opening_connections(self):
        for minimum, maximum in (("0", "3"), ("3", "2"), ("1", "-1"), ("x", "3"), ("1", "2.5")):
            with self.subTest(minimum=minimum, maximum=maximum):
                with patch.dict(os.environ, {"PGPOOL_MIN": minimum, "PGPOOL_MAX": maximum}):
                    with self.assertRaisesRegex(ValueError, "PGPOOL_MIN.*PGPOOL_MAX"):
                        core.db_pool()
                self.assertIsNone(core._POOL)
        self.create_pool.assert_not_called()
