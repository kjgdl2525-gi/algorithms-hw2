import unittest

from src.hash_table import HashTable
from src.linear_hash_table import LinearHashTable
from experiments.comparison_experiment import (
    measure_chaining_probes,
    measure_linear_probes,
    theoretical_probe_counts,
)


class ComparisonExperimentTests(unittest.TestCase):
    def test_chaining_measure_counts_matching_nodes_and_empty_buckets(self):
        table = HashTable(initial_capacity=4, max_load=None)
        for key in ("a", "e", "i"):
            table.put(key, f"value-{key}")

        measured = measure_chaining_probes(
            table,
            successful_queries=("i", "e", "a"),
            unsuccessful_queries=("m", "b"),
        )

        self.assertEqual(measured.successful_mean, 2)
        self.assertEqual(measured.unsuccessful_mean, 1.5)
        self.assertEqual(measured.successful_query_count, 3)
        self.assertEqual(measured.unsuccessful_query_count, 2)

    def test_linear_measure_includes_the_empty_terminating_slot(self):
        table = LinearHashTable(initial_capacity=5, max_load=None)
        for key in ("a", "f", "k"):
            table.put(key, f"value-{key}")

        measured = measure_linear_probes(
            table,
            successful_queries=("a", "f", "k"),
            unsuccessful_queries=("p", "e"),
        )

        self.assertEqual(measured.successful_mean, 2)
        self.assertEqual(measured.unsuccessful_mean, 2.5)
        self.assertEqual(measured.successful_query_count, 3)
        self.assertEqual(measured.unsuccessful_query_count, 2)

    def test_theoretical_probe_counts_use_the_requested_formulas(self):
        counts = theoretical_probe_counts(0.5)

        self.assertEqual(counts.chaining_successful, 1.25)
        self.assertEqual(counts.chaining_unsuccessful, 0.5)
        self.assertEqual(counts.linear_successful, 1.5)
        self.assertEqual(counts.linear_unsuccessful, 2.5)


if __name__ == "__main__":
    unittest.main()
