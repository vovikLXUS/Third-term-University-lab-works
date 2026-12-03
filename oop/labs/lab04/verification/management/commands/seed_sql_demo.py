"""Extra audit-log data so every button on the Analytics page returns rows.

The base ``seed_data`` command creates a handful of events that all land on the
same timestamp, which leaves the time-based statements (hourly profile,
failure series, retention cleanup) with nothing to show.  This command spreads
synthetic events over several days and hours and plants two series of
consecutive rejections for the brute-force detector.

    python manage.py seed_sql_demo
    python manage.py seed_sql_demo --reset
"""

import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from verification.models import (
    AccessPoint,
    CustomUser,
    SensorDevice,
    VerificationEvent,
)

PREFIX = "EV-DEMO-"


class Command(BaseCommand):
    help = "Generates demo verification events for the Analytics page."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete previously generated demo events before seeding.",
        )
        parser.add_argument(
            "--days",
            type=int,
            default=14,
            help="How many days back the generated events should span.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            deleted, _ = VerificationEvent.objects.filter(
                event_code__startswith=PREFIX
            ).delete()
            self.stdout.write(f"Removed {deleted} previously generated demo event(s).")

        employees = list(CustomUser.objects.filter(role=CustomUser.Role.EMPLOYEE))
        points = list(AccessPoint.objects.all())
        sensors = list(SensorDevice.objects.all())

        if not (employees and points and sensors):
            self.stdout.write(
                self.style.ERROR(
                    "No employees, access points or sensors found - run "
                    "'python manage.py seed_data' first."
                )
            )
            return

        rng = random.Random(20261025)  # reproducible demo data
        now = timezone.now()
        counter = VerificationEvent.objects.filter(event_code__startswith=PREFIX).count()
        created = 0

        # 1. Ordinary traffic: mostly granted, spread over working hours.
        for day in range(options["days"]):
            for _ in range(rng.randint(4, 9)):
                employee = rng.choice(employees)
                sensor = rng.choice(sensors)
                granted = rng.random() > 0.2
                moment = now - timedelta(
                    days=day,
                    hours=rng.randint(0, 10) - 10 + 18,  # 08:00 - 18:00
                    minutes=rng.randint(0, 59),
                )
                counter += 1
                self._event(
                    code=f"{PREFIX}{counter:04d}",
                    user=employee,
                    sensor=sensor,
                    granted=granted,
                    score=round(rng.uniform(92.0, 99.9), 1)
                    if granted
                    else round(rng.uniform(35.0, 68.0), 1),
                    moment=moment,
                )
                created += 1

        # 2. Two brute-force series: repeated rejections minutes apart.
        for series_index, employee in enumerate(employees[:2]):
            start = now - timedelta(days=series_index + 1, hours=3)
            sensor = sensors[series_index % len(sensors)]
            for attempt in range(4 + series_index):
                counter += 1
                self._event(
                    code=f"{PREFIX}{counter:04d}",
                    user=employee,
                    sensor=sensor,
                    granted=False,
                    score=round(rng.uniform(31.0, 49.0), 1),
                    moment=start + timedelta(minutes=3 * attempt),
                )
                created += 1

        # 3. Stale successful events, so the retention cleanup has work to do.
        for index, employee in enumerate(employees[:3]):
            counter += 1
            self._event(
                code=f"{PREFIX}{counter:04d}",
                user=employee,
                sensor=sensors[index % len(sensors)],
                granted=True,
                score=round(rng.uniform(95.0, 99.0), 1),
                moment=now - timedelta(days=400 + index * 10),
            )
            created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {created} demo event(s). "
                f"Audit log now holds {VerificationEvent.objects.count()} record(s)."
            )
        )

    def _event(self, code, user, sensor, granted, score, moment):
        """Create one event, then force its auto_now_add timestamp."""
        event, is_new = VerificationEvent.objects.get_or_create(
            event_code=code,
            defaults={
                "user": user,
                "access_point": sensor.access_point,
                "sensor": sensor,
                "success": granted,
                "match_score": score,
                "status": "SUCCESS" if granted else "REJECTED_LOW_MATCH",
            },
        )
        if is_new:
            VerificationEvent.objects.filter(pk=event.pk).update(timestamp=moment)
        return event
