"""Програмне наповнення таблиці подій верифікації (лабораторна робота 6, п. 3).

    python manage.py seed_events --database bench_large --count 100000
    python manage.py seed_events --database bench_small --count 20

Команда доводить кількість рядків таблиці ``VerificationEvent`` до ``--count``.
Якщо бази ще немає, вона створює її міграціями та заповнює довідковими
даними (працівники, точки доступу, сенсори) командою ``seed_data``.

Згенеровані події не "випадковий шум": вони проходять усі обмеження цілісності
лабораторної роботи 5 - рівень збігу в межах 0..100, ознака успіху узгоджена
зі статусом, сенсор належить точці доступу події, коди подій унікальні.
"""

import random
from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from verification.models import AccessPoint, CustomUser, SensorDevice, VerificationEvent

Status = VerificationEvent.Status

# (статус, частка, нижня і верхня межа рівня збігу)
OUTCOMES = [
    (Status.SUCCESS, 0.78, 95.0, 100.0),
    (Status.SUCCESS_PIN, 0.06, 80.0, 94.9),
    (Status.REJECTED_LOW_MATCH, 0.12, 30.0, 79.9),
    (Status.REJECTED_WRONG_PIN, 0.04, 80.0, 94.9),
]
CODE_PREFIX = "EV-GEN-"


class Command(BaseCommand):
    help = "Fills the verification event table up to the requested number of rows."

    def add_arguments(self, parser):
        parser.add_argument("--database", default="bench_large")
        parser.add_argument("--count", type=int, default=100_000,
                            help="Target number of rows in the table.")
        parser.add_argument("--batch", type=int, default=5000,
                            help="Rows per INSERT statement.")
        parser.add_argument("--seed", type=int, default=42,
                            help="Seed of the random generator (same seed - same data).")

    def handle(self, *args, **options):
        db, target = options["database"], options["count"]
        if db not in settings.DATABASES:
            raise CommandError(f"Unknown database alias '{db}'.")
        if db == "default":
            raise CommandError(
                "Refusing to flood the working database; use a benchmark alias."
            )

        call_command("migrate", database=db, verbosity=0)
        if not CustomUser.objects.using(db).exists():
            call_command("seed_data", database=db, verbosity=0, stdout=open_null())

        events = VerificationEvent.objects.using(db)
        # База вимірювань містить лише згенеровані події, тому їх кількість
        # керована точно: зайві рядки довідкового набору прибираються.
        events.exclude(event_code__startswith=CODE_PREFIX).delete()
        existing = events.count()
        if existing > target:
            keep = list(events.order_by("pk").values_list("pk", flat=True)[:target])
            events.exclude(pk__in=keep).delete()
            existing = target
        missing = target - existing
        if missing <= 0:
            if options["verbosity"]:
                self.stdout.write(f"'{db}' already has {existing} events - nothing to add.")
            return

        users = list(CustomUser.objects.using(db).values_list("pk", flat=True))
        sensors = list(
            SensorDevice.objects.using(db).values_list("pk", "access_point_id")
        )
        if not users or not sensors:
            raise CommandError("Reference data is missing: run seed_data first.")

        rng = random.Random(options["seed"] + existing)
        # Працівники відрізняються надійністю: частині з них відмовляють
        # частіше, тож звіт запиту має що впорядковувати.
        weights = [rng.uniform(0.3, 3.0) for _ in OUTCOMES for _ in users]
        now = timezone.now()
        year = 365 * 24 * 3600
        timestamp_field = VerificationEvent._meta.get_field("timestamp")

        started = timezone.now()
        created = 0
        # auto_now_add підставив би всім подіям поточний час; на час генерації
        # його вимкнено, щоб події розподілилися за останній рік.
        timestamp_field.auto_now_add = False
        try:
            with transaction.atomic(using=db):
                while created < missing:
                    size = min(options["batch"], missing - created)
                    batch = []
                    for offset in range(size):
                        number = existing + created + offset + 1
                        user_index = rng.randrange(len(users))
                        outcome_weights = [
                            share * weights[index * len(users) + user_index]
                            for index, (_, share, _, _) in enumerate(OUTCOMES)
                        ]
                        status, _, low, high = rng.choices(OUTCOMES, outcome_weights)[0]
                        sensor_id, point_id = sensors[rng.randrange(len(sensors))]
                        batch.append(VerificationEvent(
                            event_code=f"{CODE_PREFIX}{number:07d}",
                            user_id=users[user_index],
                            access_point_id=point_id,
                            sensor_id=sensor_id,
                            timestamp=now - timedelta(seconds=rng.randrange(year)),
                            success=status in VerificationEvent.SUCCESS_STATUSES,
                            match_score=round(rng.uniform(low, high), 1),
                            status=status,
                        ))
                    events.bulk_create(batch)
                    created += size
        finally:
            timestamp_field.auto_now_add = True

        seconds = (timezone.now() - started).total_seconds()
        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS(
                f"'{db}': added {created} events in {seconds:.1f} s, "
                f"the table now has {events.count()} rows."
            ))


def open_null():
    """Потік, у який можна писати і який нічого не зберігає."""
    import io

    return io.StringIO()
