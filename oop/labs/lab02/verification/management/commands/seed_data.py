from django.core.management.base import BaseCommand
from verification.models import (
    CustomUser,
    BiometricProfile,
    BiometricTemplate,
    AccessPoint,
    SensorDevice,
    VerificationEvent,
)


class Command(BaseCommand):
    help = "Seeds database with initial test users, profiles, points, sensors, and events."

    def handle(self, *args, **options):
        self.stdout.write("Seeding database...")

        # 1. Admin
        admin, _ = CustomUser.objects.get_or_create(
            username="admin",
            defaults={
                "first_name": "System",
                "last_name": "Administrator",
                "role": CustomUser.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        admin.set_password("admin123")
        admin.role = CustomUser.Role.ADMIN
        admin.is_staff = True
        admin.is_superuser = True
        admin.save()

        # 2. Auditor
        auditor, _ = CustomUser.objects.get_or_create(
            username="auditor",
            defaults={
                "first_name": "Security",
                "last_name": "Auditor",
                "role": CustomUser.Role.AUDITOR,
                "department": "Security Department",
            },
        )
        auditor.set_password("auditor123")
        auditor.role = CustomUser.Role.AUDITOR
        auditor.save()

        # 3. Employees
        emp1, _ = CustomUser.objects.get_or_create(
            username="ivan.datsyshyn",
            defaults={
                "first_name": "Ivan",
                "last_name": "Datsyshyn",
                "role": CustomUser.Role.EMPLOYEE,
                "position": "Software Engineer",
                "department": "R&D",
                "pin_code": "1234",
            },
        )
        emp1.set_password("employee123")
        emp1.save()

        emp2, _ = CustomUser.objects.get_or_create(
            username="olena.petrenko",
            defaults={
                "first_name": "Olena",
                "last_name": "Petrenko",
                "role": CustomUser.Role.EMPLOYEE,
                "position": "Project Manager",
                "department": "Management",
                "pin_code": "4321",
            },
        )
        emp2.set_password("employee123")
        emp2.save()

        # 4. Access Points
        ap1, _ = AccessPoint.objects.get_or_create(
            point_code="AP-MAIN-01",
            defaults={
                "name": "Main Entrance Turnstile",
                "location": "Central Lobby, 1st Floor",
                "status": AccessPoint.Status.ACTIVE,
            },
        )
        ap2, _ = AccessPoint.objects.get_or_create(
            point_code="AP-SRV-02",
            defaults={
                "name": "Server Room Mantrap",
                "location": "Basement Block B",
                "status": AccessPoint.Status.ACTIVE,
            },
        )

        # 5. Sensors
        s1, _ = SensorDevice.objects.get_or_create(
            sensor_code="SN-CAM-01",
            defaults={
                "access_point": ap1,
                "sensor_type": SensorDevice.SensorType.FACE_CAMERA,
                "is_online": True,
            },
        )
        s2, _ = SensorDevice.objects.get_or_create(
            sensor_code="SN-FNG-02",
            defaults={
                "access_point": ap1,
                "sensor_type": SensorDevice.SensorType.FINGERPRINT,
                "is_online": True,
            },
        )
        s3, _ = SensorDevice.objects.get_or_create(
            sensor_code="SN-IRS-03",
            defaults={
                "access_point": ap2,
                "sensor_type": SensorDevice.SensorType.IRIS_SCANNER,
                "is_online": True,
            },
        )

        # 6. Biometric Profiles
        bp1, _ = BiometricProfile.objects.get_or_create(
            user=emp1,
            defaults={
                "profile_code": "BP-1001",
                "status": BiometricProfile.Status.ACTIVE,
            },
        )
        bp2, _ = BiometricProfile.objects.get_or_create(
            user=emp2,
            defaults={
                "profile_code": "BP-1002",
                "status": BiometricProfile.Status.ACTIVE,
            },
        )

        # 7. Biometric Templates
        BiometricTemplate.objects.get_or_create(
            template_code="BT-1001-FACE",
            defaults={
                "profile": bp1,
                "biometry_type": BiometricTemplate.BiometryType.FACE,
                "template_data": "HASH_VECTOR_FACE_IVAN_DATSYSHYN_98",
                "quality_score": 98.5,
            },
        )
        BiometricTemplate.objects.get_or_create(
            template_code="BT-1001-FNG",
            defaults={
                "profile": bp1,
                "biometry_type": BiometricTemplate.BiometryType.FINGERPRINT,
                "template_data": "HASH_VECTOR_FINGER_IVAN_DATSYSHYN_96",
                "quality_score": 96.0,
            },
        )
        BiometricTemplate.objects.get_or_create(
            template_code="BT-1002-IRIS",
            defaults={
                "profile": bp2,
                "biometry_type": BiometricTemplate.BiometryType.IRIS,
                "template_data": "HASH_VECTOR_IRIS_OLENA_PETRENKO_99",
                "quality_score": 99.2,
            },
        )

        # 8. Verification Events
        VerificationEvent.objects.get_or_create(
            event_code="EV-2026-0001",
            defaults={
                "user": emp1,
                "access_point": ap1,
                "sensor": s1,
                "success": True,
                "match_score": 98.5,
                "status": "SUCCESS",
            },
        )
        VerificationEvent.objects.get_or_create(
            event_code="EV-2026-0002",
            defaults={
                "user": emp2,
                "access_point": ap2,
                "sensor": s3,
                "success": True,
                "match_score": 99.2,
                "status": "SUCCESS",
            },
        )
        VerificationEvent.objects.get_or_create(
            event_code="EV-2026-0003",
            defaults={
                "user": emp1,
                "access_point": ap2,
                "sensor": s3,
                "success": False,
                "match_score": 54.0,
                "status": "REJECTED_LOW_MATCH",
            },
        )

        self.stdout.write(self.style.SUCCESS("Database seeding completed successfully!"))
