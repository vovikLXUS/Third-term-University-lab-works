"""Паралельна обробка даних (лабораторна робота 6).

Один і той самий запит на вибірку - звіт про спроби верифікації кожного
працівника - виконується чотирма способами:

==================  ==========================================  ===============
Стратегія           Засіб Python                                Аналог у .NET
==================  ==========================================  ===============
SequentialStrategy  звичайний виклик                            послідовний LINQ
ThreadStrategy      ``threading.Thread``                        ``Thread``
TaskPoolStrategy    ``concurrent.futures.ThreadPoolExecutor``   TPL (``Task``)
ProcessStrategy     ``concurrent.futures.ProcessPoolExecutor``  кілька ядер
==================  ==========================================  ===============

Таблиця подій ділиться за значенням ``id`` на стільки частин, скільки є
виконавців. Кожен виконавець обробляє свою частину функцією
``parallel_workers.scan_chunk``, після чого часткові результати зливаються.
Усі стратегії мають спільний інтерфейс (:class:`Strategy`), тому вимірювання
не знає, як саме виконується запит.
"""

import os
import statistics
import threading
import time
import uuid
from abc import ABC, abstractmethod
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass, field

from django.db import connections
from django.db.models import Max, Min

from . import parallel_workers as workers
from .models import BenchmarkRun, CustomUser, VerificationEvent

REPORT_COLUMNS = (
    "username", "attempts", "failures", "failure_rate", "avg_score",
    "min_score", "max_score",
)


def split_range(low, high, parts):
    """Поділити відрізок [low, high] на ``parts`` суміжних частин без перетинів."""
    if low is None or high is None or high < low:
        return []
    total = high - low + 1
    parts = max(1, min(parts, total))
    size, extra = divmod(total, parts)
    chunks, start = [], low
    for index in range(parts):
        end = start + size - 1 + (1 if index < extra else 0)
        chunks.append((start, end))
        start = end + 1
    return chunks


def id_bounds(alias):
    bounds = VerificationEvent.objects.using(alias).aggregate(low=Min("pk"), high=Max("pk"))
    return bounds["low"], bounds["high"]


def merge(partials):
    """Злити часткові результати виконавців в один словник."""
    total = {}
    for partial in partials:
        for user_id, entry in partial.items():
            current = total.get(user_id)
            if current is None:
                total[user_id] = list(entry)
                continue
            current[workers.ATTEMPTS] += entry[workers.ATTEMPTS]
            current[workers.FAILURES] += entry[workers.FAILURES]
            current[workers.SCORE_SUM] += entry[workers.SCORE_SUM]
            current[workers.SCORE_MIN] = min(current[workers.SCORE_MIN], entry[workers.SCORE_MIN])
            current[workers.SCORE_MAX] = max(current[workers.SCORE_MAX], entry[workers.SCORE_MAX])
    return total


def build_report(alias, stats):
    """Перетворити злиту статистику на рядки звіту, впорядковані за ризиком."""
    names = dict(
        CustomUser.objects.using(alias)
        .filter(pk__in=stats.keys())
        .values_list("pk", "username")
    )
    report = []
    for user_id, entry in stats.items():
        attempts = entry[workers.ATTEMPTS]
        report.append({
            "username": names.get(user_id, f"#{user_id}"),
            "attempts": attempts,
            "failures": entry[workers.FAILURES],
            "failure_rate": round(100.0 * entry[workers.FAILURES] / attempts, 2),
            # Суми дробових чисел залежать від порядку додавання, а він у
            # кожної стратегії свій, тому середнє округлюється.
            "avg_score": round(entry[workers.SCORE_SUM] / attempts, 4),
            "min_score": entry[workers.SCORE_MIN],
            "max_score": entry[workers.SCORE_MAX],
        })
    report.sort(key=lambda row: (-row["failure_rate"], -row["attempts"], row["username"]))
    return report


# ---------------------------------------------------------------------------
# Стратегії виконання
# ---------------------------------------------------------------------------
class Strategy(ABC):
    """Спосіб виконати запит над частинами таблиці."""

    code = ""
    label = ""

    def __init__(self, alias, worker_count=1):
        self.alias = alias
        self.worker_count = worker_count

    def start(self):
        """Підготувати виконавців (пул). Час підготовки вимірюється окремо."""

    def stop(self):
        """Звільнити виконавців."""

    @abstractmethod
    def map_chunks(self, chunks):
        """Обробити частини та повернути список часткових результатів."""

    def run(self):
        """Виконати запит повністю: поділ, обробка частин, злиття, звіт."""
        low, high = id_bounds(self.alias)
        chunks = split_range(low, high, self.worker_count)
        partials = self.map_chunks(chunks) if chunks else []
        return build_report(self.alias, merge(partials))

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc_info):
        self.stop()


class SequentialStrategy(Strategy):
    """Послідовне виконання: одна частина - уся таблиця, один потік."""

    code = BenchmarkRun.Strategy.SEQUENTIAL
    label = "Sequential"

    def __init__(self, alias, worker_count=1):
        super().__init__(alias, 1)

    def map_chunks(self, chunks):
        return [workers.scan_chunk(self.alias, low, high) for low, high in chunks]


class ThreadStrategy(Strategy):
    """Багатопоточність: на кожну частину створюється окремий потік."""

    code = BenchmarkRun.Strategy.THREADS
    label = "Threads"

    def map_chunks(self, chunks):
        results = [None] * len(chunks)
        errors = []

        def work(index, low, high):
            try:
                results[index] = workers.scan_chunk_in_thread(self.alias, low, high)
            except Exception as exc:  # виняток потоку інакше загубився б
                errors.append(exc)

        threads = [
            threading.Thread(target=work, args=(index, low, high))
            for index, (low, high) in enumerate(chunks)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if errors:
            raise errors[0]
        return results


class TaskPoolStrategy(Strategy):
    """Пул задач - аналог TPL: задачі розподіляє готовий пул потоків."""

    code = BenchmarkRun.Strategy.TASKS
    label = "Task pool"

    def start(self):
        self.pool = ThreadPoolExecutor(max_workers=self.worker_count)

    def map_chunks(self, chunks):
        futures = [
            self.pool.submit(workers.scan_chunk, self.alias, low, high)
            for low, high in chunks
        ]
        return [future.result() for future in futures]

    def stop(self):
        # Потоки пулу тримають з'єднання відкритими між задачами; перед
        # зупинкою кожен потік закриває своє.
        size = len(self.pool._threads)
        if size:
            barrier = threading.Barrier(size)
            closing = [
                self.pool.submit(workers.close_connection, self.alias, barrier)
                for _ in range(size)
            ]
            for future in closing:
                future.result()
        self.pool.shutdown()


class ProcessStrategy(Strategy):
    """Кілька ядер: частини обробляють окремі процеси, кожен зі своїм GIL."""

    code = BenchmarkRun.Strategy.PROCESSES
    label = "Processes"

    def start(self):
        database_name = str(connections[self.alias].settings_dict["NAME"])
        self.pool = ProcessPoolExecutor(
            max_workers=self.worker_count,
            initializer=workers.init_process,
            initargs=(self.alias, database_name),
        )

    def map_chunks(self, chunks):
        futures = [
            self.pool.submit(workers.scan_chunk, self.alias, low, high)
            for low, high in chunks
        ]
        return [future.result() for future in futures]

    def stop(self):
        self.pool.shutdown()


PARALLEL_STRATEGIES = (ThreadStrategy, TaskPoolStrategy, ProcessStrategy)


# ---------------------------------------------------------------------------
# Вимірювання
# ---------------------------------------------------------------------------
@dataclass
class Measurement:
    strategy: str
    label: str
    workers: int
    median_ms: float
    best_ms: float
    startup_ms: float
    speedup: float = 1.0
    identical: bool = True
    times_ms: list = field(default_factory=list)


def measure(strategy, repeats):
    """Виміряти одну стратегію; повертає (Measurement, результат запиту).

    Підготовка виконавців і перший, "холодний" запуск ідуть у ``startup_ms``:
    саме тоді створюється пул і стартують процеси. Далі запит повторюється
    ``repeats`` разів на вже готових виконавцях, і в таблицю йде медіана -
    вона не залежить від випадкових стрибків окремих запусків.
    """
    started = time.perf_counter()
    with strategy:
        result = strategy.run()
        startup_ms = (time.perf_counter() - started) * 1000
        times = []
        for _ in range(repeats):
            run_started = time.perf_counter()
            result = strategy.run()
            times.append((time.perf_counter() - run_started) * 1000)
    measurement = Measurement(
        strategy=strategy.code,
        label=strategy.label,
        workers=strategy.worker_count,
        median_ms=statistics.median(times),
        best_ms=min(times),
        startup_ms=startup_ms,
        times_ms=times,
    )
    return measurement, result


def default_worker_counts():
    """2, 4 і всі логічні ядра машини (без повторів і не більше, ніж ядер)."""
    cores = os.cpu_count() or 2
    return sorted({count for count in (2, 4, cores) if 2 <= count <= cores} or {2})


def run_benchmark(alias, worker_counts=None, repeats=7):
    """Послідовний запит і всі паралельні стратегії над однією базою."""
    worker_counts = worker_counts or default_worker_counts()
    baseline, expected = measure(SequentialStrategy(alias), repeats)
    # Для послідовного запиту пулу немає, тому його "підготовка" - це просто
    # час першого, холодного запуску (відкриття з'єднання, прогрів кешу).
    measurements = [baseline]
    for strategy_class in PARALLEL_STRATEGIES:
        for count in worker_counts:
            measurement, result = measure(strategy_class(alias, count), repeats)
            measurement.identical = result == expected
            measurement.speedup = (
                baseline.median_ms / measurement.median_ms if measurement.median_ms else 0.0
            )
            measurements.append(measurement)
    return measurements, expected


def save_measurements(alias, measurements, repeats):
    """Зберегти результати запуску в робочу базу; повертає код запуску."""
    batch = uuid.uuid4().hex
    rows = VerificationEvent.objects.using(alias).count()
    BenchmarkRun.objects.bulk_create([
        BenchmarkRun(
            batch=batch, dataset=alias, rows=rows, strategy=item.strategy,
            workers=item.workers, repeats=repeats,
            median_ms=round(item.median_ms, 3), best_ms=round(item.best_ms, 3),
            startup_ms=round(item.startup_ms, 3), speedup=round(item.speedup, 3),
            identical=item.identical,
        )
        for item in measurements
    ])
    return batch


def latest_runs(alias):
    """Рядки останнього збереженого запуску для бази ``alias``."""
    last = BenchmarkRun.objects.filter(dataset=alias).order_by("-created_at", "-id").first()
    if last is None:
        return []
    return list(BenchmarkRun.objects.filter(batch=last.batch).order_by("id"))
