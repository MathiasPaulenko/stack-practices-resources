"""Tests for uuid_generation.py — stdlib only, no external deps."""
import unittest

import uuid_generation as g


class TestUuidGeneration(unittest.TestCase):
    def test_v4_version(self):
        self.assertEqual(g.new_v4().version, 4)

    def test_v7_version(self):
        self.assertEqual(g.new_v7().version, 7)

    def test_v7_time_ordered(self):
        ids = [g.new_v7() for _ in range(5)]
        self.assertEqual(ids, sorted(ids))

    def test_ulid_format(self):
        s = g.ulid_from_uuid7(g.new_v7())
        self.assertEqual(len(s), 26)
        alphabet = set("0123456789ABCDEFGHJKMNPQRSTVWXYZ")
        self.assertTrue(set(s) <= alphabet)

    def test_binary_roundtrip(self):
        uid = g.new_v4()
        self.assertEqual(len(g.to_bytes(uid)), 16)
        self.assertEqual(g.from_bytes(g.to_bytes(uid)), uid)


if __name__ == "__main__":
    unittest.main()
