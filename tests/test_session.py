import base64
import unittest
from unittest.mock import patch

from keys.key_generator import generate
from session import Session


class SessionTests(unittest.TestCase):
    def setUp(self):
        keys = generate({"number": 2})
        self.alice = Session(keys, "alice")
        self.bob = Session(keys, "bob")

    def test_order_and_authentication(self):
        first = self.alice.seal("hello")
        second = self.alice.seal("hello")
        self.assertNotEqual(first["ciphertext"], second["ciphertext"])
        raw = bytearray(base64.b64decode(first["ciphertext"]))
        raw[-1] ^= 1
        with self.assertRaises(ValueError):
            self.bob.open(dict(first, ciphertext=base64.b64encode(raw).decode()))
        with self.assertRaises(ValueError):
            self.bob.open(second)
        self.assertEqual(self.bob.open(first), "hello")
        with self.assertRaises(ValueError):
            self.bob.open(first)
        self.assertEqual(self.bob.open(second), "hello")

    def test_direction(self):
        packet = self.alice.seal("test")
        with self.assertRaises(ValueError):
            self.alice.open(dict(packet, key_ID=self.alice.ids[1]))
        reply = self.bob.seal("received")
        self.assertNotEqual(packet["key_ID"], reply["key_ID"])
        self.assertEqual(self.alice.open(reply), "received")

    def test_expiration(self):
        with patch("session.time.monotonic", return_value=self.alice.deadline):
            self.assertTrue(self.alice.expired())
