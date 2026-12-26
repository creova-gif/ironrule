"""Regression tests for the reproducible eval harness."""
import unittest

from benchmarks.run_benchmarks import run_benchmark
from evals.run_evals import run_evals


class TestEvalHarness(unittest.TestCase):
    def test_synthetic_corpus_perfect_accuracy(self):
        report = run_evals()
        self.assertEqual(report["artifact_class"], "synthetic")
        self.assertEqual(report["cases"], 4)
        self.assertEqual(report["accuracy"], 1.0)

    def test_report_is_deterministic(self):
        self.assertEqual(run_evals(), run_evals())


class TestBenchmarkHarness(unittest.TestCase):
    def test_benchmark_report_shape(self):
        report = run_benchmark()
        self.assertEqual(report["artifact_class"], "synthetic")
        self.assertEqual(report["corpus"]["files"], 200)
        self.assertEqual(report["scanned_files"], 200)
        self.assertGreater(report["total_hits"], 0)

    def test_benchmark_counts_deterministic(self):
        first, second = run_benchmark(), run_benchmark()
        for key in ("scanned_files", "files_with_hits", "total_hits", "corpus"):
            self.assertEqual(first[key], second[key])


if __name__ == "__main__":
    unittest.main()
