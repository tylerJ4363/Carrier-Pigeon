import unittest
from concurrent.futures import ThreadPoolExecutor

from keys.key_generator import generate
from keys.key_store import KeyStore


class KeyStoreTests(unittest.TestCase):
    def test_concurrent_retrieval_has_one_winner(self):
        keys = generate({})
        store = KeyStore()
        store.store({"keys": keys})
        ids = {"key_IDs": [{"key_ID": keys[0]["key_ID"]}]}

        def redeem():
            try:
                return store.redeem(ids)
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(redeem) for _ in range(2)]
        results = [future.result() for future in futures]
        self.assertCountEqual(results, [None, {"keys": keys}])

    def test_invalid_batch_is_atomic(self):
        keys = generate({"number": 2})
        store = KeyStore()
        with self.assertRaises(ValueError):
            store.store({"keys": [keys[0], keys[0]]})
        self.assertEqual(store.store({"keys": keys}), {"stored": 2})
