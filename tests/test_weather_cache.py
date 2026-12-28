import unittest

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from vaporgrow.weather_service import WeatherReportCache


class TestWeatherReportCache(unittest.TestCase):

    def setUp(self):

        self.cache = WeatherReportCache()
        self.generation_count = 0

    def generate(self):

        self.generation_count += 1

        return {
            "metadata": {
                "status": "ok",
            },
            "generation": self.generation_count,
        }

    def test_initial_cache_miss(self):

        report = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        self.assertEqual(report["generation"], 1)
        self.assertEqual(
            self.cache.statistics()["misses"], 1
        )

    def test_cache_hit(self):

        first = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        second = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        self.assertEqual(first, second)
        self.assertEqual(self.generation_count, 1)
        self.assertEqual(
            self.cache.statistics()["hits"], 1
        )

    def test_sensor_isolation(self):

        first = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        second = self.cache.get_or_generate(
            ("vg-002",),
            self.generate,
        )

        self.assertNotEqual(first, second)
        self.assertEqual(self.generation_count, 2)

    def test_configuration_isolation(self):

        self.cache.get_or_generate(
            ("vg-001", 300, 3.0),
            self.generate,
        )

        self.cache.get_or_generate(
            ("vg-001", 300, 10.0),
            self.generate,
        )

        self.assertEqual(self.generation_count, 2)
        self.assertEqual(
            self.cache.statistics()["active_entries"],
            2,
        )

    def test_cache_hit_mutation_protection(self):

        self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        report = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        report["metadata"]["status"] = "modified"

        subsequent = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        self.assertEqual(
            subsequent["metadata"]["status"],
            "ok",
        )

    def test_cache_miss_mutation_protection(self):

        report = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        report["metadata"]["status"] = "modified"

        subsequent = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        self.assertEqual(
            subsequent["metadata"]["status"],
            "ok",
        )

    def test_cache_expiration(self):

        cache = WeatherReportCache(
            ttl_seconds=60,
        )

        with patch(
            "vaporgrow.weather_service.time.monotonic",
            return_value=1000.0,
        ):

            first = cache.get_or_generate(
                ("vg-001",),
                self.generate,
            )

        with patch(
            "vaporgrow.weather_service.time.monotonic",
            return_value=1059.0,
        ):

            second = cache.get_or_generate(
                ("vg-001",),
                self.generate,
            )

        with patch(
            "vaporgrow.weather_service.time.monotonic",
            return_value=1060.0,
        ):

            third = cache.get_or_generate(
                ("vg-001",),
                self.generate,
            )

        self.assertEqual(first, second)
        self.assertNotEqual(first, third)
        self.assertEqual(self.generation_count, 2)

    def test_expired_entry_statistics(self):

        with patch(
            "vaporgrow.weather_service.time.monotonic",
            return_value=1000.0,
        ):

            self.cache.get_or_generate(
                ("vg-001",),
                self.generate,
            )

        with patch(
            "vaporgrow.weather_service.time.monotonic",
            return_value=1061.0,
        ):

            self.assertEqual(
                self.cache.statistics()["active_entries"],
                0,
            )

    def test_cache_capacity(self):

        cache = WeatherReportCache(
            maximum_entries=2,
        )

        for index in range(3):

            cache.get_or_generate(
                (index,),
                self.generate,
            )

        stats = cache.statistics()

        self.assertEqual(stats["active_entries"], 2)
        self.assertEqual(stats["evictions"], 1)

    def test_least_recently_used_eviction(self):

        cache = WeatherReportCache(
            maximum_entries=2,
        )

        cache.get_or_generate(
            ("A",),
            self.generate,
        )

        cache.get_or_generate(
            ("B",),
            self.generate,
        )

        # Refresh A, making B least recently used.

        cache.get_or_generate(
            ("A",),
            self.generate,
        )

        cache.get_or_generate(
            ("C",),
            self.generate,
        )

        self.assertEqual(self.generation_count, 3)

        cache.get_or_generate(
            ("A",),
            self.generate,
        )

        self.assertEqual(self.generation_count, 3)

        cache.get_or_generate(
            ("B",),
            self.generate,
        )

        self.assertEqual(self.generation_count, 4)

    def test_partial_report_cached(self):

        def generate_partial():

            return {
                "metadata": {
                    "status": "partial",
                },
            }

        self.cache.get_or_generate(
            ("vg-001",),
            generate_partial,
        )

        self.assertEqual(
            self.cache.statistics()["active_entries"],
            1,
        )

    def test_unsuccessful_reports_not_cached(self):

        for status in (
            "invalid_data",
            "stale_data",
            "insufficient_data",
            "error",
        ):

            with self.subTest(status=status):

                self.cache.get_or_generate(
                    (status,),
                    lambda: {
                        "metadata": {
                            "status": status,
                        },
                    },
                )

        self.assertEqual(
            self.cache.statistics()["active_entries"],
            0,
        )

    def test_generator_exception_not_cached(self):

        def failing_generator():

            raise RuntimeError(
                "Simulated computational failure"
            )

        with self.assertRaises(RuntimeError):

            self.cache.get_or_generate(
                ("vg-001",),
                failing_generator,
            )

        self.assertEqual(
            self.cache.statistics()["active_entries"],
            0,
        )

    def test_recovery_after_generator_failure(self):

        def failing_generator():

            raise RuntimeError("Simulated failure")

        with self.assertRaises(RuntimeError):

            self.cache.get_or_generate(
                ("vg-001",),
                failing_generator,
            )

        report = self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        self.assertEqual(
            report["metadata"]["status"],
            "ok",
        )

    def test_concurrent_same_key_requests(self):

        worker_count = 8

        barrier = Barrier(worker_count)

        def request_report():

            barrier.wait(timeout=5)

            return self.cache.get_or_generate(
                ("vg-001",),
                self.generate,
            )

        with ThreadPoolExecutor(
            max_workers=worker_count,
        ) as executor:

            futures = [
                executor.submit(request_report)
                for _ in range(worker_count)
            ]

            reports = [
                future.result(timeout=10)
                for future in futures
            ]

        for report in reports:

            self.assertEqual(report, reports[0])

        self.assertEqual(self.generation_count, 1)

        stats = self.cache.statistics()

        self.assertEqual(stats["misses"], 1)
        self.assertEqual(stats["hits"], 7)

    def test_concurrent_distinct_keys(self):

        def request_report(index):

            return self.cache.get_or_generate(
                (index,),
                self.generate,
            )

        with ThreadPoolExecutor(
            max_workers=8,
        ) as executor:

            reports = list(
                executor.map(
                    request_report,
                    range(8),
                )
            )

        self.assertEqual(len(reports), 8)
        self.assertEqual(self.generation_count, 8)

        self.assertEqual(
            self.cache.statistics()["active_entries"],
            8,
        )

    def test_cache_statistics(self):

        for _ in range(4):

            self.cache.get_or_generate(
                ("vg-001",),
                self.generate,
            )

        stats = self.cache.statistics()

        self.assertEqual(stats["requests"], 4)
        self.assertEqual(stats["hits"], 3)
        self.assertEqual(stats["misses"], 1)
        self.assertEqual(stats["hit_rate_pct"], 75.0)

    def test_empty_cache_statistics(self):

        stats = self.cache.statistics()

        self.assertEqual(stats["requests"], 0)
        self.assertEqual(stats["hit_rate_pct"], 0.0)

    def test_cache_reset(self):

        self.cache.get_or_generate(
            ("vg-001",),
            self.generate,
        )

        self.cache.clear()

        stats = self.cache.statistics()

        self.assertEqual(stats["active_entries"], 0)
        self.assertEqual(stats["hits"], 0)
        self.assertEqual(stats["misses"], 0)
        self.assertEqual(stats["evictions"], 0)

    def test_invalid_cache_lifetime(self):

        for ttl in (
            0,
            -1,
            float("nan"),
            float("inf"),
        ):

            with self.subTest(ttl=ttl):

                with self.assertRaises(ValueError):

                    WeatherReportCache(
                        ttl_seconds=ttl,
                    )

    def test_invalid_cache_capacity(self):

        for capacity in (
            0,
            -1,
            1.5,
            True,
        ):

            with self.subTest(capacity=capacity):

                with self.assertRaises(ValueError):

                    WeatherReportCache(
                        maximum_entries=capacity,
                    )

    def test_partial_report_with_errors_not_cached(self):

        report = {
            "metadata": {
                "status": "partial",
            },
            "diagnostics": {
                "errors": [
                    {
                        "section": "signal_intelligence",
                        "status": "error",
                    },
                ],
            },
        }

        result = self.cache.get_or_generate(
            ("vg-001",),
            lambda: report,
        )

        self.assertEqual(result, report)

        self.assertEqual(
            self.cache.statistics()["active_entries"],
            0,
        )

    def test_nonfinite_report_not_cached(self):

        report = {
            "metadata": {
                "status": "ok",
            },
            "temperature": float("nan"),
        }

        with self.assertRaises(ValueError):

            self.cache.get_or_generate(
                ("vg-001",),
                lambda: report,
            )

        self.assertEqual(
            self.cache.statistics()["active_entries"],
            0,
        )

if __name__ == "__main__":

    unittest.main()
