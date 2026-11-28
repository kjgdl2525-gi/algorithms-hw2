"""A string-keyed hash table using separate chaining."""

import math


class _Node:
    __slots__ = ("key", "value", "next")

    def __init__(self, key: str, value: str, next_node: "_Node | None" = None):
        self.key = key
        self.value = value
        self.next = next_node


class HashTable:
    """Store string keys and values in chained hash buckets."""

    def __init__(
        self,
        initial_capacity: int = 8,
        max_load: float | None = 0.75,
    ) -> None:
        if (
            not isinstance(initial_capacity, int)
            or isinstance(initial_capacity, bool)
        ):
            raise TypeError("initial_capacity must be an integer")
        if initial_capacity <= 0:
            raise ValueError("initial_capacity must be positive")
        if max_load is not None:
            if not isinstance(max_load, (int, float)) or isinstance(max_load, bool):
                raise TypeError("max_load must be a positive number or None")
            if not math.isfinite(max_load) or max_load <= 0:
                raise ValueError("max_load must be a finite positive number")

        self._buckets: list[_Node | None] = [None] * initial_capacity
        self._size = 0
        self._max_load = max_load

    @property
    def capacity(self) -> int:
        """Return the current number of buckets."""
        return len(self._buckets)

    def __len__(self) -> int:
        return self._size

    def _bucket_index(self, key: str) -> int:
        value = 0
        for character in key:
            value = (value * 31 + ord(character)) % self.capacity
        return value

    @staticmethod
    def _require_string(value: object, name: str) -> None:
        if not isinstance(value, str):
            raise TypeError(f"{name} must be a string")

    def get(self, key: str) -> str | None:
        """Return the value for key, or None when key is absent."""
        self._require_string(key, "key")
        node = self._buckets[self._bucket_index(key)]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return None

    def put(self, key: str, value: str) -> None:
        """Insert or replace a string key/value pair."""
        self._require_string(key, "key")
        self._require_string(value, "value")

        index = self._bucket_index(key)
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next

        self._buckets[index] = _Node(key, value, self._buckets[index])
        self._size += 1
        if self._max_load is not None and self._size / self.capacity > self._max_load:
            self._resize()

    def _resize(self) -> None:
        old_buckets = self._buckets
        self._buckets = [None] * (len(old_buckets) * 2)

        for head in old_buckets:
            node = head
            while node is not None:
                index = self._bucket_index(node.key)
                self._buckets[index] = _Node(
                    node.key,
                    node.value,
                    self._buckets[index],
                )
                node = node.next
