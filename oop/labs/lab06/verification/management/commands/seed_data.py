"""Reference data for the project database, declared as code.

Code First means the data set is part of the source tree too: instead of typing
rows into a designer grid, the content is described here and recreated on any
machine with ``python manage.py seed_data``.  The command is idempotent -
``get_or_create()`` keys on the business code of each row, so running it twice
changes nothing.

Every table ends up with at least ten rows, as required by item 3 of the
assignment.  ``INSERT`` here is the same ORM call the CRUD create views use:
``Model.objects.create()`` / ``get_or_create()``.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from verification.models import (
    AccessPoint,
    BiometricProfile,
    BiometricTemplate,
    CustomUser,
    SensorDevice,
    SystemSettings,
    VerificationEvent,
)

# username, first name, last name, role, position, department, pin
STAFF = [
    ("admin", "Олексій", "Шевченко", CustomUser.Role.ADMIN,
     "Адміністратор системи", "Департамент IT та кібербезпеки", "0000"),
    ("auditor", "Олександра", "Коваленко", CustomUser.Role.AUDITOR,
     "Аудитор інформаційної безпеки", "Служба внутрішнього аудиту та безпеки", "1111"),
    ("technician", "Максим", "Остапенко", CustomUser.Role.TECHNICIAN,
     "Технік з обслуговування обладнання", "Відділ біометричних систем", "2222"),
    ("ivan.datsyshyn", "Василь", "Дацишин", CustomUser.Role.EMPLOYEE,
     "Провідний інженер-програміст", "Відділ біометричних систем", "1234"),
    ("olena.petrenko", "Олена", "Петренко", CustomUser.Role.EMPLOYEE,
     "Аналітик інформаційних потоків", "Аналітичний центр", "4321"),
    ("serhii.bondar", "Сергій", "Бондар", CustomUser.Role.EMPLOYEE,
     "Системний адміністратор серверних комплексів", "Відділ системного адміністрування", "2345"),
    ("dmytro.kravets", "Дмитро", "Кравець", CustomUser.Role.EMPLOYEE,
     "Молодший тестувальник ПЗ", "Лабораторія тестування", "5432"),
    ("maryna.lysenko", "Марина", "Лисенко", CustomUser.Role.EMPLOYEE,
     "Інженер з якості даних", "Лабораторія тестування", "3456"),
    ("andrii.moroz", "Андрій", "Мороз", CustomUser.Role.EMPLOYEE,
     "Інженер з експлуатації сенсорів", "Відділ біометричних систем", "6543"),
    ("kateryna.tkach", "Катерина", "Ткач", CustomUser.Role.EMPLOYEE,
     "Спеціалістка з обробки звернень", "Аналітичний центр", "4567"),
    ("taras.melnyk", "Тарас", "Мельник", CustomUser.Role.EMPLOYEE,
     "Інженер мережевої інфраструктури", "Відділ системного адміністрування", "7654"),
    ("nataliia.savchuk", "Наталія", "Савчук", CustomUser.Role.EMPLOYEE,
     "Координаторка контролю доступу", "Служба внутрішнього аудиту та безпеки", "5678"),
    ("yurii.hnatiuk", "Юрій", "Гнатюк", CustomUser.Role.EMPLOYEE,
     "Технік чергової зміни", "Департамент IT та кібербезпеки", "8765"),
]

# code, name, location, status
ACCESS_POINTS = [
    ("AP-MAIN-01", "Головна прохідна (Турнікет 1)", "Корпус А, Центральний вестибюль",
     AccessPoint.Status.ACTIVE),
    ("AP-MAIN-02", "Головна прохідна (Турнікет 2)", "Корпус А, Центральний вестибюль",
     AccessPoint.Status.ACTIVE),
    ("AP-LAB-01", "Лабораторія біометричних досліджень R&D", "Корпус А, 4-й поверх",
     AccessPoint.Status.ACTIVE),
    ("AP-VIP-01", "Вхід до зали засідань дирекції", "Корпус А, 5-й поверх",
     AccessPoint.Status.ACTIVE),
    ("AP-SERVER-01", "Серверний вузол DC-1 (Шлюз)", "Корпус Б, Підземний рівень -1",
     AccessPoint.Status.ACTIVE),
    ("AP-SRV-02", "Шлюз серверної кімнати DC-2", "Корпус Б, Підземний рівень -1",
     AccessPoint.Status.ACTIVE),
    ("AP-ARCH-01", "Архів персональних даних", "Корпус Б, 2-й поверх",
     AccessPoint.Status.ACTIVE),
    ("AP-WARE-01", "Склад обладнання", "Корпус В, 1-й поверх",
     AccessPoint.Status.MAINTENANCE),
    ("AP-PARK-01", "В'їзд на службову парковку", "Територія, КПП-2",
     AccessPoint.Status.ACTIVE),
    ("AP-ROOF-01", "Вихід на технічний поверх", "Корпус А, Дах",
     AccessPoint.Status.BLOCKED),
]

# code, type, access point code, online
SENSORS = [
    ("SN-CAM-01", SensorDevice.SensorType.FACE_CAMERA, "AP-MAIN-01", True),
    ("SN-CAM-101", SensorDevice.SensorType.FACE_CAMERA, "AP-MAIN-01", True),
    ("SN-FNG-02", SensorDevice.SensorType.FINGERPRINT, "AP-MAIN-01", True),
    ("SN-CAM-102", SensorDevice.SensorType.FACE_CAMERA, "AP-MAIN-02", True),
    ("SN-CAM-301", SensorDevice.SensorType.FACE_CAMERA, "AP-LAB-01", True),
    ("SN-FNG-302", SensorDevice.SensorType.FINGERPRINT, "AP-LAB-01", True),
    ("SN-CAM-401", SensorDevice.SensorType.FACE_CAMERA, "AP-VIP-01", True),
    ("SN-IRIS-201", SensorDevice.SensorType.IRIS_SCANNER, "AP-SERVER-01", True),
    ("SN-IRS-03", SensorDevice.SensorType.IRIS_SCANNER, "AP-SRV-02", True),
    ("SN-FNG-203", SensorDevice.SensorType.FINGERPRINT, "AP-ARCH-01", True),
    ("SN-CAM-501", SensorDevice.SensorType.FACE_CAMERA, "AP-PARK-01", True),
    ("SN-IRS-601", SensorDevice.SensorType.IRIS_SCANNER, "AP-WARE-01", False),
]

# profile code, username, status
PROFILES = [
    ("BP-1001", "ivan.datsyshyn", BiometricProfile.Status.ACTIVE),
    ("BP-1002", "olena.petrenko", BiometricProfile.Status.ACTIVE),
    ("BP-1003", "serhii.bondar", BiometricProfile.Status.ACTIVE),
    ("BP-1004", "dmytro.kravets", BiometricProfile.Status.BLOCKED),
    ("BP-1005", "maryna.lysenko", BiometricProfile.Status.ACTIVE),
    ("BP-1006", "andrii.moroz", BiometricProfile.Status.ACTIVE),
    ("BP-1007", "kateryna.tkach", BiometricProfile.Status.PENDING),
    ("BP-1008", "taras.melnyk", BiometricProfile.Status.ACTIVE),
    ("BP-1009", "nataliia.savchuk", BiometricProfile.Status.ACTIVE),
    ("BP-1010", "yurii.hnatiuk", BiometricProfile.Status.PENDING),
]

# template code, profile code, biometry type, quality
TEMPLATES = [
    ("BT-1001-FACE", "BP-1001", BiometricTemplate.BiometryType.FACE, 98.5),
    ("BT-1001-FNG", "BP-1001", BiometricTemplate.BiometryType.FINGERPRINT, 96.0),
    ("BT-1002-FACE", "BP-1002", BiometricTemplate.BiometryType.FACE, 97.0),
    ("BT-1002-IRIS", "BP-1002", BiometricTemplate.BiometryType.IRIS, 99.2),
    ("BT-1003-FINGER", "BP-1003", BiometricTemplate.BiometryType.FINGERPRINT, 94.5),
    ("BT-1004-FACE", "BP-1004", BiometricTemplate.BiometryType.FACE, 82.0),
    ("BT-1005-FACE", "BP-1005", BiometricTemplate.BiometryType.FACE, 95.4),
    ("BT-1006-FACE", "BP-1006", BiometricTemplate.BiometryType.FACE, 97.8),
    ("BT-1006-IRIS", "BP-1006", BiometricTemplate.BiometryType.IRIS, 93.1),
    ("BT-1007-FACE", "BP-1007", BiometricTemplate.BiometryType.FACE, 88.6),
    ("BT-1008-FNG", "BP-1008", BiometricTemplate.BiometryType.FINGERPRINT, 91.7),
    ("BT-1009-FACE", "BP-1009", BiometricTemplate.BiometryType.FACE, 96.3),
    ("BT-1010-FNG", "BP-1010", BiometricTemplate.BiometryType.FINGERPRINT, 85.2),
]

# event code, username, sensor code, success, score, status
EVENTS = [
    ("EV-2026-0001", "ivan.datsyshyn", "SN-CAM-01", True, 98.5, "SUCCESS"),
    ("EV-2026-0002", "olena.petrenko", "SN-IRS-03", True, 99.2, "SUCCESS"),
    ("EV-2026-0003", "ivan.datsyshyn", "SN-IRS-03", False, 54.0, "REJECTED_LOW_MATCH"),
    ("EV-2026-0004", "serhii.bondar", "SN-IRIS-201", True, 97.4, "SUCCESS"),
    ("EV-2026-0005", "dmytro.kravets", "SN-CAM-301", False, 48.3, "REJECTED_LOW_MATCH"),
    ("EV-2026-0006", "maryna.lysenko", "SN-FNG-302", True, 95.1, "SUCCESS"),
    ("EV-2026-0007", "andrii.moroz", "SN-CAM-101", True, 96.8, "SUCCESS"),
    ("EV-2026-0008", "kateryna.tkach", "SN-CAM-102", False, 61.2, "REJECTED_LOW_MATCH"),
    ("EV-2026-0009", "taras.melnyk", "SN-FNG-203", True, 93.9, "SUCCESS"),
    ("EV-2026-0010", "nataliia.savchuk", "SN-CAM-401", True, 98.1, "SUCCESS"),
    ("EV-2026-0011", "yurii.hnatiuk", "SN-CAM-501", False, 52.7, "REJECTED_LOW_MATCH"),
    ("EV-2026-0012", "serhii.bondar", "SN-FNG-02", True, 94.6, "SUCCESS"),
]

PASSWORDS = {
    "admin": "admin123",
    "auditor": "auditor123",
    "technician": "technician123",
}
DEFAULT_PASSWORD = "employee123"


class Command(BaseCommand):
    help = "Seeds the database with the reference data set (10+ rows per table)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--database", default="default",
            help="Alias of the database to seed (lab 6 seeds the benchmark databases).",
        )

    def handle(self, *args, **options):
        db = options["database"]
        # Atomicity (ЛР 5): набір даних з'являється в базі цілком або не
        # з'являється зовсім - збій на середині не лишає половини таблиць.
        with transaction.atomic(using=db):
            self._seed(db)

    def _seed(self, db):
        self.stdout.write(f"Seeding database '{db}'...")

        users = {}
        for username, first, last, role, position, department, pin in STAFF:
            user, _ = CustomUser.objects.using(db).get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "position": position,
                    "department": department,
                    "pin_code": pin,
                },
            )
            if role == CustomUser.Role.ADMIN:
                user.is_staff = True
                user.is_superuser = True
            user.role = role
            user.set_password(PASSWORDS.get(username, DEFAULT_PASSWORD))
            user.save(using=db)
            users[username] = user

        points = {}
        for code, name, location, status in ACCESS_POINTS:
            point, _ = AccessPoint.objects.using(db).get_or_create(
                point_code=code,
                defaults={"name": name, "location": location, "status": status},
            )
            points[code] = point

        sensors = {}
        for code, sensor_type, point_code, online in SENSORS:
            sensor, _ = SensorDevice.objects.using(db).get_or_create(
                sensor_code=code,
                defaults={
                    "access_point": points[point_code],
                    "sensor_type": sensor_type,
                    "is_online": online,
                },
            )
            sensors[code] = sensor

        profiles = {}
        for code, username, status in PROFILES:
            profile, _ = BiometricProfile.objects.using(db).get_or_create(
                user=users[username],
                defaults={"profile_code": code, "status": status},
            )
            profiles[profile.profile_code] = profile

        for code, profile_code, biometry_type, quality in TEMPLATES:
            BiometricTemplate.objects.using(db).get_or_create(
                template_code=code,
                defaults={
                    "profile": profiles[profile_code],
                    "biometry_type": biometry_type,
                    "template_data": f"HASH_VECTOR_{code.replace('-', '_')}",
                    "quality_score": quality,
                },
            )

        for code, username, sensor_code, success, score, status in EVENTS:
            sensor = sensors[sensor_code]
            VerificationEvent.objects.using(db).get_or_create(
                event_code=code,
                defaults={
                    "user": users[username],
                    "access_point": sensor.access_point,
                    "sensor": sensor,
                    "success": success,
                    "match_score": score,
                    "status": status,
                },
            )

        SystemSettings.objects.using(db).get_or_create(pk=SystemSettings.SINGLETON_PK)

        self.stdout.write(self.style.SUCCESS("Database seeding completed successfully!"))
        for model in (
            CustomUser,
            BiometricProfile,
            BiometricTemplate,
            AccessPoint,
            SensorDevice,
            VerificationEvent,
            SystemSettings,
        ):
            self.stdout.write(
                f"  {model.__name__:20} {model.objects.using(db).count():>4} row(s)"
            )
