"""Порівняння послідовного і паралельного виконання запиту (ЛР 6, п. 1, 2, 4, 5).

    python manage.py benchmark_parallel                      # обидві бази
    python manage.py benchmark_parallel --dataset bench_large --workers 2 4 8
    python manage.py benchmark_parallel --repeats 11 --csv results.csv
"""

import csv
import os
import platform
import sys

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from verification.models import VerificationEvent
from verification.parallel import default_worker_counts, run_benchmark, save_measurements


class Command(BaseCommand):
    help = "Runs one query sequentially and in parallel and compares the time."

    def add_arguments(self, parser):
        parser.add_argument("--dataset", choices=[*settings.BENCH_DATABASES, "both"],
                            default="both")
        parser.add_argument("--workers", type=int, nargs="+",
                            help="Numbers of workers to try (default: 2, 4, all cores).")
        parser.add_argument("--repeats", type=int, default=7,
                            help="Timed runs per strategy; the median is reported.")
        parser.add_argument("--no-save", action="store_true",
                            help="Do not store the results in the database.")
        parser.add_argument("--csv", help="Also write the table to this CSV file.")

    def handle(self, *args, **options):
        if options["repeats"] < 1:
            raise CommandError("--repeats must be at least 1.")
        worker_counts = sorted(set(options["workers"] or default_worker_counts()))
        if min(worker_counts) < 1:
            raise CommandError("--workers must be positive numbers.")
        datasets = (
            list(settings.BENCH_DATABASES)
            if options["dataset"] == "both" else [options["dataset"]]
        )
        gil = getattr(sys, "_is_gil_enabled", lambda: True)()
        self.stdout.write(
            f"Python {platform.python_version()} ({'GIL' if gil else 'free-threaded'}), "
            f"{os.cpu_count()} logical cores, workers tried: {worker_counts}, "
            f"repeats: {options['repeats']}"
        )

        csv_rows = []
        for alias in datasets:
            rows = VerificationEvent.objects.using(alias).count()
            self.stdout.write("")
            self.stdout.write(self.style.MIGRATE_HEADING(
                f"{alias}: {rows} rows in the event table"
            ))
            if not rows:
                self.stdout.write("  empty - run 'seed_events' first")
                continue
            measurements, report = run_benchmark(alias, worker_counts, options["repeats"])
            self.stdout.write(
                f"  {'strategy':<12}{'workers':>8}{'median, ms':>12}{'best, ms':>10}"
                f"{'startup, ms':>13}{'speedup':>9}  same result"
            )
            for item in measurements:
                self.stdout.write(
                    f"  {item.label:<12}{item.workers:>8}{item.median_ms:>12.2f}"
                    f"{item.best_ms:>10.2f}{item.startup_ms:>13.1f}{item.speedup:>8.2f}x"
                    f"  {'yes' if item.identical else 'NO'}"
                )
                csv_rows.append([
                    alias, rows, item.label, item.workers, f"{item.median_ms:.3f}",
                    f"{item.best_ms:.3f}", f"{item.startup_ms:.3f}",
                    f"{item.speedup:.3f}", item.identical,
                ])
            self.stdout.write(f"  query result: {len(report)} rows; riskiest employee - "
                              f"{report[0]['username']} ({report[0]['failure_rate']}% rejected)")
            if not options["no_save"]:
                save_measurements(alias, measurements, options["repeats"])

        if options["csv"]:
            with open(options["csv"], "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle, delimiter=";")
                writer.writerow(["dataset", "rows", "strategy", "workers", "median_ms",
                                 "best_ms", "startup_ms", "speedup", "identical"])
                writer.writerows(csv_rows)
            self.stdout.write(f"\nCSV written to {options['csv']}")
