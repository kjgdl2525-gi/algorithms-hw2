"""A string-keyed hash table using linear probing."""

import math


class _Entry:
    __slots__ = ("key", "value")

    def __init__(self, key: str, value: str) -> None:
        self.key = key
        self.value = value


class LinearHashTable:
    """Store string keys and values in an open-addressed slot array."""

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

        self._slots: list[_Entry | None] = [None] * initial_capacity
        self._size = 0
        self._max_load = max_load
        self._last_probe_count = 0

    @property
    def capacity(self) -> int:
        """Return the current number of slots."""
        return len(self._slots)

    @property
    def last_probe_count(self) -> int:
        """Return the number of slots examined by the last get or put."""
        return self._last_probe_count

    def __len__(self) -> int:
        return self._size

    @staticmethod
    def _require_string(value: object, name: str) -> None:
        if not isinstance(value, str):
            raise TypeError(f"{name} must be a string")

    def _initial_slot(self, key: str) -> int:
        value = 0
        for character in key:
            value = (value * 31 + ord(character)) % self.capacity
        return value

    def _find_slot(self, key: str) -> tuple[int | None, bool, int]:
        start = self._initial_slot(key)
        for probes in range(1, self.capacity + 1):
            index = (start + probes - 1) % self.capacity
            entry = self._slots[index]
            if entry is None:
                return index, False, probes
            if entry.key == key:
                return index, True, probes
        return None, False, self.capacity

    def get(self, key: str) -> str | None:
        """Return the value for key, or None when key is absent."""
        self._require_string(key, "key")
        index, found, probes = self._find_slot(key)
        self._last_probe_count = probes
        if not found or index is None:
            return None
        entry = self._slots[index]
        if entry is None:
            raise RuntimeError("located slot unexpectedly became empty")
        return entry.value

    def put(self, key: str, value: str) -> None:
        """Insert or replace a string key/value pair."""
        self._require_string(key, "key")
        self._require_string(value, "value")

        index, found, probes = self._find_slot(key)
        self._last_probe_count = probes
        if found:
            if index is None:
                raise RuntimeError("found key has no slot index")
            entry = self._slots[index]
            if entry is None:
                raise RuntimeError("located slot unexpectedly became empty")
            entry.value = value
            return

        needs_resize = self._size == self.capacity
        if needs_resize:
            if self._max_load is None:
                raise OverflowError("hash table is full")
        elif (
            self._max_load is not None
            and (self._size + 1) / self.capacity > self._max_load
        ):
            needs_resize = True

        if needs_resize:
            self._resize()
            index, found, insertion_probes = self._find_slot(key)
            self._last_probe_count += insertion_probes
            if found:
                if index is None:
                    raise RuntimeError("found key has no slot index")
                entry = self._slots[index]
                if entry is None:
                    raise RuntimeError("located slot unexpectedly became empty")
                entry.value = value
                return
            if index is None:
                raise RuntimeError("no empty slot available after capacity check")
        elif index is None:
            raise RuntimeError("no empty slot available")

        self._slots[index] = _Entry(key, value)
        self._size += 1

    def _resize(self) -> None:
        old_slots = self._slots
        self._slots = [None] * (len(old_slots) * 2)

        for entry in old_slots:
            if entry is not None:
                self._insert_rehashed(entry)

    def _insert_rehashed(self, entry: _Entry) -> None:
        start = self._initial_slot(entry.key)
        for offset in range(self.capacity):
            index = (start + offset) % self.capacity
            if self._slots[index] is None:
                self._slots[index] = entry
                return
        raise RuntimeError("unable to rehash entry into expanded table")
