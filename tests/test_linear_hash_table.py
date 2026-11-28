import unittest

from src.linear_hash_table import LinearHashTable


def _keys_for_bucket(capacity, bucket, count):
    keys = []
    for index in range(10000):
        key = f"key-{index}"
        value = 0
        for character in key:
            value = (value * 31 + ord(character)) % capacity
        if value == bucket:
            keys.append(key)
            if len(keys) == count:
                return keys
    raise AssertionError("failed to find enough keys for the requested bucket")


class LinearHashTableTests(unittest.TestCase):
    def test_empty_table_returns_none_and_has_zero_length(self):
        table = LinearHashTable()

        self.assertIsNone(table.get("missing"))
        self.assertEqual(table.last_probe_count, 1)
        self.assertEqual(len(table), 0)

    def test_missing_lookup_stops_at_empty_slot_after_counting_it(self):
        capacity = 5
        keys = _keys_for_bucket(capacity, 4, 4)
        table = LinearHashTable(initial_capacity=capacity, max_load=None)
        for index, key in enumerate(keys[:3]):
            table.put(key, f"value-{index}")

        self.assertIsNone(table.get(keys[3]))
        self.assertEqual(table.last_probe_count, 4)

    def test_put_get_and_length(self):
        table = LinearHashTable()
        table.put("url", "code")

        self.assertEqual(table.get("url"), "code")
        self.assertEqual(len(table), 1)

    def test_updating_existing_key_preserves_length(self):
        table = LinearHashTable()
        table.put("url", "first")
        table.put("url", "updated")

        self.assertEqual(table.get("url"), "updated")
        self.assertEqual(len(table), 1)

    def test_updating_existing_key_does_not_trigger_growth(self):
        table = LinearHashTable(initial_capacity=4, max_load=0.75)
        keys = ("first", "second", "third")
        for key in keys:
            table.put(key, f"value-{key}")

        table.put("second", "updated")

        self.assertEqual(table.capacity, 4)
        self.assertEqual(len(table), 3)
        self.assertEqual(table.get("first"), "value-first")
        self.assertEqual(table.get("second"), "updated")
        self.assertEqual(table.get("third"), "value-third")

    def test_collisions_probe_next_slots_and_wrap_at_array_end(self):
        capacity = 5
        keys = _keys_for_bucket(capacity, capacity - 1, 3)
        table = LinearHashTable(initial_capacity=capacity, max_load=None)

        for index, key in enumerate(keys):
            table.put(key, f"value-{index}")

        self.assertEqual(table.get(keys[0]), "value-0")
        self.assertEqual(table.last_probe_count, 1)
        self.assertEqual(table.get(keys[1]), "value-1")
        self.assertEqual(table.last_probe_count, 2)
        self.assertEqual(table.get(keys[2]), "value-2")
        self.assertEqual(table.last_probe_count, 3)
        self.assertEqual(len(table), 3)

    def test_values_remain_available_after_growth(self):
        table = LinearHashTable(initial_capacity=2, max_load=0.5)
        table.put("first", "value-first")
        self.assertEqual(table.capacity, 2)
        table.put("second", "value-second")

        self.assertEqual(table.capacity, 4)
        self.assertEqual(len(table), 2)
        self.assertEqual(table.get("first"), "value-first")
        self.assertEqual(table.get("second"), "value-second")

    def test_full_array_grows_even_when_max_load_is_above_one(self):
        table = LinearHashTable(initial_capacity=2, max_load=3)
        table.put("first", "value-first")
        table.put("second", "value-second")

        self.assertEqual(table.capacity, 2)
        table.put("third", "value-third")

        self.assertEqual(table.capacity, 4)
        self.assertEqual(len(table), 3)
        self.assertEqual(table.get("first"), "value-first")
        self.assertEqual(table.get("second"), "value-second")
        self.assertEqual(table.get("third"), "value-third")

    def test_max_load_none_keeps_capacity(self):
        table = LinearHashTable(initial_capacity=4, max_load=None)
        table.put("first", "value-first")
        table.put("second", "value-second")

        self.assertEqual(table.capacity, 4)
        self.assertEqual(len(table), 2)

    def test_full_table_allows_update_and_rejects_new_key(self):
        capacity = 3
        table = LinearHashTable(initial_capacity=capacity, max_load=None)
        keys = [f"full-{index}" for index in range(capacity)]
        for index, key in enumerate(keys):
            table.put(key, f"value-{index}")

        table.put(keys[0], "updated")
        self.assertEqual(table.get(keys[0]), "updated")
        self.assertEqual(len(table), capacity)
        self.assertEqual(table.capacity, capacity)

        with self.assertRaises(OverflowError):
            table.put("new-key", "new-value")
        self.assertEqual(len(table), capacity)
        self.assertEqual(table.get(keys[1]), "value-1")

    def test_missing_lookup_in_full_table_checks_each_slot_once(self):
        capacity = 4
        table = LinearHashTable(initial_capacity=capacity, max_load=None)
        for index in range(capacity):
            table.put(f"full-{index}", f"value-{index}")

        self.assertIsNone(table.get("not-present"))
        self.assertEqual(table.last_probe_count, capacity)

    def test_put_rejects_non_string_key_or_value(self):
        table = LinearHashTable()

        with self.assertRaises(TypeError):
            table.put(1, "value")
        with self.assertRaises(TypeError):
            table.put("key", 1)

    def test_get_rejects_non_string_key(self):
        table = LinearHashTable()

        with self.assertRaises(TypeError):
            table.get(None)

    def test_constructor_rejects_invalid_capacity_and_load_factor(self):
        with self.assertRaises(TypeError):
            LinearHashTable(initial_capacity=True)
        with self.assertRaises(ValueError):
            LinearHashTable(initial_capacity=0)
        with self.assertRaises(TypeError):
            LinearHashTable(max_load=False)
        with self.assertRaises(ValueError):
            LinearHashTable(max_load=0)

    def test_capacity_is_read_only(self):
        table = LinearHashTable(initial_capacity=4)

        with self.assertRaises(AttributeError):
            table.capacity = 8
        with self.assertRaises(AttributeError):
            table.last_probe_count = 0


if __name__ == "__main__":
    unittest.main()
