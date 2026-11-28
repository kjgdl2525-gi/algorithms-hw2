import unittest

from src.hash_table import HashTable


class HashTableTests(unittest.TestCase):
    def test_empty_table_returns_none_and_has_zero_length(self):
        table = HashTable()

        self.assertIsNone(table.get("missing"))
        self.assertEqual(len(table), 0)

    def test_put_and_get(self):
        table = HashTable()
        table.put("url", "code")

        self.assertEqual(table.get("url"), "code")
        self.assertEqual(len(table), 1)

    def test_colliding_keys_are_all_retrievable(self):
        table = HashTable(initial_capacity=4, max_load=None)
        # Under the specified Horner function, each key hashes to bucket 1.
        for key in ("a", "e", "i"):
            table.put(key, f"value-{key}")

        for key in ("a", "e", "i"):
            with self.subTest(key=key):
                self.assertEqual(table.get(key), f"value-{key}")
        self.assertEqual(len(table), 3)

    def test_updating_existing_key_does_not_increase_length(self):
        table = HashTable()
        table.put("url", "first")
        table.put("url", "updated")

        self.assertEqual(table.get("url"), "updated")
        self.assertEqual(len(table), 1)

    def test_values_remain_available_after_growth(self):
        table = HashTable(initial_capacity=2, max_load=0.5)
        for index in range(8):
            table.put(f"key-{index}", f"value-{index}")

        self.assertEqual(len(table), 8)
        for index in range(8):
            with self.subTest(index=index):
                self.assertEqual(table.get(f"key-{index}"), f"value-{index}")

    def test_capacity_doubles_only_after_load_threshold_is_exceeded(self):
        table = HashTable(initial_capacity=4, max_load=0.75)
        for index in range(3):
            table.put(f"key-{index}", f"value-{index}")
        self.assertEqual(table.capacity, 4)

        table.put("key-3", "value-3")

        self.assertEqual(table.capacity, 8)

    def test_max_load_none_allows_more_entries_than_initial_capacity(self):
        table = HashTable(initial_capacity=2, max_load=None)
        for index in range(5):
            table.put(f"key-{index}", f"value-{index}")

        self.assertEqual(len(table), 5)
        self.assertEqual(table.capacity, 2)
        for index in range(5):
            self.assertEqual(table.get(f"key-{index}"), f"value-{index}")

    def test_capacity_is_read_only(self):
        table = HashTable(initial_capacity=4)

        with self.assertRaises(AttributeError):
            table.capacity = 8

    def test_put_rejects_non_string_key_or_value(self):
        table = HashTable()

        with self.assertRaises(TypeError):
            table.put(1, "value")
        with self.assertRaises(TypeError):
            table.put("key", 1)

    def test_get_rejects_non_string_key(self):
        table = HashTable()

        with self.assertRaises(TypeError):
            table.get(None)

    def test_updating_colliding_key_preserves_other_values(self):
        table = HashTable(initial_capacity=4, max_load=None)
        table.put("a", "first")
        table.put("e", "second")
        table.put("i", "third")

        table.put("e", "updated")

        self.assertEqual(table.get("a"), "first")
        self.assertEqual(table.get("e"), "updated")
        self.assertEqual(table.get("i"), "third")
        self.assertEqual(len(table), 3)
        self.assertIsNone(table.get("m"))


if __name__ == "__main__":
    unittest.main()
