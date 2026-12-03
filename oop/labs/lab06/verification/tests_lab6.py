"""Лабораторна робота 6: паралельна обробка даних.

Тести не вимірюють швидкість - час залежить від машини. Вони перевіряють те,
без чого вимірювання не мало б сенсу: що таблиця ділиться на частини без
пропусків і перетинів, що кожна стратегія повертає той самий результат, що й
послідовний запит, і що згенеровані дані не порушують обмежень цілісності.
"""

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Avg, Count, F, Q
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse

from verification import parallel_workers as workers
from verification.forms import BenchmarkForm
from verification.models import BenchmarkRun, CustomUser, VerificationEvent
from verification.parallel import (
    ProcessStrategy,
    SequentialStrategy,
    TaskPoolStrategy,
    ThreadStrategy,
    latest_runs,
    merge,
    run_benchmark,
    save_measurements,
    split_range,
)

DB = "bench_small"


class SplitRangeTests(SimpleTestCase):
    def test_parts_cover_the_range_without_gaps_or_overlaps(self):
        for low, high, parts in ((1, 100, 4), (1, 10, 3), (7, 7, 5), (5, 24, 16), (1, 100000, 16)):
            with self.subTest(low=low, high=high, parts=parts):
                chunks = split_range(low, high, parts)
                self.assertEqual(chunks[0][0], low)
                self.assertEqual(chunks[-1][1], high)
                for (_, end), (start, _) in zip(chunks, chunks[1:]):
                    self.assertEqual(start, end + 1)
                self.assertLessEqual(len(chunks), parts)

    def test_parts_are_balanced(self):
        sizes = [end - start + 1 for start, end in split_range(1, 10, 3)]
        self.assertEqual(sizes, [4, 3, 3])

    def test_no_more_parts_than_rows(self):
        self.assertEqual(split_range(1, 3, 8), [(1, 1), (2, 2), (3, 3)])

    def test_empty_table_gives_no_parts(self):
        self.assertEqual(split_range(None, None, 4), [])


class MergeTests(SimpleTestCase):
    def test_partial_results_are_combined_per_user(self):
        merged = merge([
            {1: [2, 1, 150.0, 60.0, 90.0], 2: [1, 0, 99.0, 99.0, 99.0]},
            {1: [3, 0, 290.0, 95.0, 99.0]},
        ])
        self.assertEqual(merged[1], [5, 1, 440.0, 60.0, 99.0])
        self.assertEqual(merged[2], [1, 0, 99.0, 99.0, 99.0])

    def test_merge_does_not_change_its_arguments(self):
        first = {1: [1, 0, 50.0, 50.0, 50.0]}
        merge([first, {1: [1, 1, 40.0, 40.0, 40.0]}])
        self.assertEqual(first[1], [1, 0, 50.0, 50.0, 50.0])


class BenchmarkFormTests(SimpleTestCase):
    def _form(self, workers_value, repeats="3"):
        return BenchmarkForm(data={"dataset": DB, "workers": workers_value, "repeats": repeats})

    def test_workers_are_parsed_sorted_and_deduplicated(self):
        form = self._form("4, 2;2")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["workers"], [2, 4])

    def test_invalid_numbers_of_workers_are_rejected(self):
        for value in ("two", "0", "64", "1,2,3,4,5", " , "):
            with self.subTest(value=value):
                self.assertFalse(self._form(value).is_valid())

    def test_repeats_are_limited(self):
        self.assertFalse(self._form("2", repeats="0").is_valid())
        self.assertFalse(self._form("2", repeats="100").is_valid())


class ParallelDataTestCase(TransactionTestCase):
    """База вимірювань у тестах - окремий файл, тож її бачать і процеси.

    TransactionTestCase фіксує дані по-справжньому: рядки, записані всередині
    незавершеної транзакції звичайного TestCase, інші з'єднання не побачили б.
    """

    databases = {"default", DB}
    EVENTS = 240

    def setUp(self):
        call_command("seed_events", database=DB, count=self.EVENTS, verbosity=0)


class SeedEventsTests(ParallelDataTestCase):
    def test_table_reaches_exactly_the_requested_size(self):
        events = VerificationEvent.objects.using(DB)
        self.assertEqual(events.count(), self.EVENTS)
        call_command("seed_events", database=DB, count=self.EVENTS, verbosity=0)
        self.assertEqual(events.count(), self.EVENTS)  # повторний запуск нічого не додає
        call_command("seed_events", database=DB, count=300, verbosity=0)
        self.assertEqual(events.count(), 300)
        call_command("seed_events", database=DB, count=20, verbosity=0)
        self.assertEqual(events.count(), 20)

    def test_generated_events_respect_the_integrity_rules(self):
        events = VerificationEvent.objects.using(DB)
        success = Q(status__in=VerificationEvent.SUCCESS_STATUSES)
        self.assertFalse(events.filter(Q(match_score__lt=0) | Q(match_score__gt=100)).exists())
        self.assertFalse(events.filter(success=True).exclude(success).exists())
        self.assertFalse(events.filter(success, success=False).exists())
        self.assertFalse(events.exclude(sensor__access_point=F("access_point")).exists())
        self.assertEqual(events.values("event_code").distinct().count(), events.count())
        for event in events[:25]:
            event.full_clean()  # валідатори моделі та clean() з ЛР 5

    def test_events_are_spread_over_time_and_outcomes(self):
        events = VerificationEvent.objects.using(DB)
        self.assertGreater(events.dates("timestamp", "month").count(), 6)
        self.assertGreater(events.values("status").distinct().count(), 2)

    def test_same_seed_gives_the_same_data(self):
        def snapshot():
            return list(
                VerificationEvent.objects.using(DB).order_by("event_code")
                .values_list("event_code", "user_id", "match_score", "status")
            )
        first = snapshot()
        VerificationEvent.objects.using(DB).all().delete()
        call_command("seed_events", database=DB, count=self.EVENTS, verbosity=0)
        self.assertEqual(snapshot(), first)

    def test_working_database_is_never_flooded(self):
        with self.assertRaises(CommandError):
            call_command("seed_events", database="default", count=10, verbosity=0)
        self.assertEqual(VerificationEvent.objects.count(), 0)


class StrategyTests(ParallelDataTestCase):
    def test_sequential_query_matches_the_database_aggregate(self):
        """Запит рахує те саме, що порахувала б сама база через GROUP BY."""
        report = {row["username"]: row for row in SequentialStrategy(DB).run()}
        expected = (
            VerificationEvent.objects.using(DB).values("user__username")
            .annotate(attempts=Count("pk"), failures=Count("pk", filter=Q(success=False)),
                      average=Avg("match_score"))
        )
        self.assertEqual(len(report), len(expected))
        self.assertEqual(sum(row["attempts"] for row in report.values()), self.EVENTS)
        for row in expected:
            mine = report[row["user__username"]]
            self.assertEqual((mine["attempts"], mine["failures"]), (row["attempts"], row["failures"]))
            self.assertAlmostEqual(mine["avg_score"], row["average"], places=3)

    def test_report_is_ordered_by_the_share_of_rejections(self):
        rates = [row["failure_rate"] for row in SequentialStrategy(DB).run()]
        self.assertEqual(rates, sorted(rates, reverse=True))

    def test_every_parallel_strategy_returns_the_sequential_result(self):
        expected = SequentialStrategy(DB).run()
        for strategy_class in (ThreadStrategy, TaskPoolStrategy, ProcessStrategy):
            for count in (2, 3):
                with self.subTest(strategy=strategy_class.label, workers=count):
                    with strategy_class(DB, count) as strategy:
                        self.assertEqual(strategy.run(), expected)
                        self.assertEqual(strategy.run(), expected)  # пул придатний повторно

    def test_more_workers_than_rows(self):
        call_command("seed_events", database=DB, count=5, verbosity=0)
        expected = SequentialStrategy(DB).run()
        with TaskPoolStrategy(DB, 16) as strategy:
            self.assertEqual(strategy.run(), expected)

    def test_empty_table_gives_an_empty_report(self):
        VerificationEvent.objects.using(DB).all().delete()
        for strategy_class in (SequentialStrategy, ThreadStrategy, TaskPoolStrategy):
            with strategy_class(DB, 4) as strategy:
                self.assertEqual(strategy.run(), [])

    def test_worker_scans_only_its_own_part(self):
        ids = list(VerificationEvent.objects.using(DB).order_by("pk").values_list("pk", flat=True))
        part = workers.scan_chunk(DB, ids[10], ids[19])
        self.assertEqual(sum(entry[workers.ATTEMPTS] for entry in part.values()), 10)

    def test_error_in_a_thread_is_not_lost(self):
        with self.assertRaises(Exception):
            ThreadStrategy("no_such_database", 2).map_chunks([(1, 5), (6, 10)])


class BenchmarkTests(ParallelDataTestCase):
    def test_benchmark_measures_every_variant_and_checks_the_result(self):
        measurements, report = run_benchmark(DB, worker_counts=[2], repeats=2)
        self.assertEqual(
            [(item.strategy, item.workers) for item in measurements],
            [("SEQUENTIAL", 1), ("THREADS", 2), ("TASKS", 2), ("PROCESSES", 2)],
        )
        self.assertTrue(all(item.identical for item in measurements))
        self.assertTrue(all(item.median_ms > 0 and len(item.times_ms) == 2 for item in measurements))
        self.assertEqual(measurements[0].speedup, 1.0)
        self.assertTrue(report)

    def test_results_are_saved_and_the_latest_batch_is_returned(self):
        for _ in range(2):
            measurements, _ = run_benchmark(DB, worker_counts=[2], repeats=1)
            batch = save_measurements(DB, measurements, 1)
        self.assertEqual(BenchmarkRun.objects.count(), 8)
        latest = latest_runs(DB)
        self.assertEqual(len(latest), 4)
        self.assertEqual({run.batch for run in latest}, {batch})
        self.assertEqual({run.rows for run in latest}, {self.EVENTS})
        self.assertEqual(latest_runs("bench_large"), [])


# Сторінка показує обидві бази вимірювань; у тестах лишається одна, щоб тест
# не створював стотисячну базу.
@override_settings(BENCH_DATABASES={DB: "Small data set"})
class ParallelPageTests(ParallelDataTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("verification:parallel")
        self.auditor = CustomUser.objects.create_user(
            username="p.auditor", password="x", role=CustomUser.Role.AUDITOR
        )
        self.employee = CustomUser.objects.create_user(
            username="p.employee", password="x", role=CustomUser.Role.EMPLOYEE
        )

    def test_page_is_for_auditor_and_admin(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.employee)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {}).status_code, 403)
        self.client.force_login(self.auditor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Not measured yet.")

    def test_run_from_the_page_saves_and_shows_the_results(self):
        self.client.force_login(self.auditor)
        response = self.client.post(self.url, {"dataset": DB, "workers": "2", "repeats": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BenchmarkRun.objects.filter(dataset=DB).count(), 4)
        self.assertContains(response, "Processes (ProcessPoolExecutor)")
        self.assertContains(response, "query-result")
        self.assertEqual(len(response.context["report"]), len(SequentialStrategy(DB).run()[:10]))

    def test_invalid_parameters_run_nothing(self):
        self.client.force_login(self.auditor)
        response = self.client.post(self.url, {"dataset": DB, "workers": "many", "repeats": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(BenchmarkRun.objects.exists())
