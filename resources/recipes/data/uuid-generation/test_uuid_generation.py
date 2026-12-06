"""Tests for uuid_generation.py — stdlib only, no external deps."""

import time
import unittest
import uuid

import uuid_generation as g


class TestUuidGeneration(unittest.TestCase):
    def test_v4_version(self):
        self.assertEqual(g.new_v4().version, 4)

    def test_v7_version(self):
        self.assertEqual(g.new_v7().version, 7)

    def test_v7_fallback_layout(self):
        timestamp = int(time.time() * 1000)
        uid = g.uuid7_fallback(timestamp)
        self.assertEqual(uid.version, 7)
        self.assertEqual(uid.variant, uuid.RFC_4122)
        self.assertEqual(g.uuid7_timestamp_ms(uid), timestamp)

    def test_v7_timestamp_extraction(self):
        uid = g.new_v7()
        now = time.time_ns() // 1_000_000
        self.assertLessEqual(abs(now - g.uuid7_timestamp_ms(uid)), 1000)

    def test_ulid_format_and_timestamp(self):
        timestamp = int(time.time() * 1000)
        value = g.new_ulid(timestamp)
        self.assertEqual(len(value), 26)
        self.assertTrue(set(value) <= set(g.ULID_ALPHABET))
        self.assertEqual(g.ulid_timestamp_ms(value), timestamp)

    def test_parse_external_uuid(self):
        parsed = g.parse_external_uuid("018f3f20-9a42-7a58-b5b7-8fa8e79d70d2")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.version, 7)
        self.assertIsNone(g.parse_external_uuid("not-a-uuid"))
        self.assertIsNone(g.parse_external_uuid(None))

    def test_binary_roundtrip(self):
        uid = g.new_v4()
        self.assertEqual(len(g.to_bytes(uid)), 16)
        self.assertEqual(g.from_bytes(g.to_bytes(uid)), uid)


if __name__ == "__main__":
    unittest.main()
