"""Лабораторна робота 5: CRUD, ACID, ролі та повнота функціоналу.

Кожен клас тестів відповідає одному пункту завдання:

* ``CrudTests``            - п. 2, CRUD для всіх даних проєкту;
* ``AtomicityTests`` ... ``DurabilityTests`` - п. 3, властивості ACID;
* ``RoleTests``            - п. 4, ролі;
* ``VerificationProcessTests`` та ``UseCaseTests`` - п. 1, функціонал,
  заявлений у діаграмах лабораторної роботи 1.
"""

import os
import tempfile
from unittest import mock

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.utils import ConnectionHandler
from django.test import TestCase
from django.urls import reverse

from verification import services
from verification.forms import (
    EmployeeAdminUpdateForm,
    SystemSettingsForm,
    VerificationEventForm,
)
from verification.models import (
    AccessPoint,
    BiometricProfile,
    BiometricTemplate,
    CustomUser,
    SensorDevice,
    SystemSettings,
    VerificationEvent,
)

Status = VerificationEvent.Status


class Lab5TestCase(TestCase):
    """Спільний набір даних: по одному користувачу кожної ролі та обладнання."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username="t.admin", password="pass12345", role=CustomUser.Role.ADMIN
        )
        cls.auditor = CustomUser.objects.create_user(
            username="t.auditor", password="pass12345", role=CustomUser.Role.AUDITOR
        )
        cls.technician = CustomUser.objects.create_user(
            username="t.tech", password="pass12345", role=CustomUser.Role.TECHNICIAN
        )
        cls.employee = CustomUser.objects.create_user(
            username="t.employee", password="pass12345",
            role=CustomUser.Role.EMPLOYEE, pin_code="4321",
        )
        cls.other = CustomUser.objects.create_user(
            username="t.other", password="pass12345", role=CustomUser.Role.EMPLOYEE
        )
        cls.point = AccessPoint.objects.create(
            point_code="AP-T1", name="Gate One", location="Lobby"
        )
        cls.second_point = AccessPoint.objects.create(
            point_code="AP-T2", name="Gate Two", location="Yard"
        )
        cls.sensor = SensorDevice.objects.create(
            access_point=cls.point, sensor_code="SN-T1",
            sensor_type=SensorDevice.SensorType.FACE_CAMERA,
        )
        cls.foreign_sensor = SensorDevice.objects.create(
            access_point=cls.second_point, sensor_code="SN-T2",
            sensor_type=SensorDevice.SensorType.FINGERPRINT,
        )
        cls.profile = BiometricProfile.objects.create(
            user=cls.employee, profile_code="BP-T1"
        )
        cls.template = BiometricTemplate.objects.create(
            profile=cls.profile, template_code="BT-T1",
            biometry_type=BiometricTemplate.BiometryType.FACE,
            template_data="DATA", quality_score=96.0,
        )
        cls.other_profile = BiometricProfile.objects.create(
            user=cls.other, profile_code="BP-T2"
        )
        cls.other_template = BiometricTemplate.objects.create(
            profile=cls.other_profile, template_code="BT-T2",
            biometry_type=BiometricTemplate.BiometryType.FACE,
            template_data="DATA", quality_score=91.0,
        )
        cls.event = VerificationEvent.objects.create(
            event_code="EV-T1", user=cls.employee, access_point=cls.point,
            sensor=cls.sensor, success=True, match_score=97.0, status=Status.SUCCESS,
        )
        SystemSettings.load()

    def url(self, name, obj=None):
        kwargs = {"pk": obj.pk} if obj is not None else None
        return reverse(f"verification:{name}", kwargs=kwargs)


# ---------------------------------------------------------------------------
# П. 2. CRUD для всіх даних проєкту
# ---------------------------------------------------------------------------
class CrudTests(Lab5TestCase):
    """Create, Read, Update, Delete через веб-інтерфейс для кожної сутності."""

    def setUp(self):
        self.client.force_login(self.admin)

    def _cycle(self, prefix, model, create_data, update_data, lookup):
        # Create
        response = self.client.post(self.url(f"{prefix}-create"), create_data)
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        obj = model.objects.get(**lookup)
        # Read: список і картка
        self.assertEqual(self.client.get(self.url(f"{prefix}-list")).status_code, 200)
        self.assertEqual(self.client.get(self.url(f"{prefix}-detail", obj)).status_code, 200)
        # Update
        response = self.client.post(
            self.url(f"{prefix}-update", obj), {**update_data, "version": obj.version}
        )
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        fresh = model.objects.get(pk=obj.pk)
        self.assertEqual(fresh.version, obj.version + 1)
        # Delete
        self.assertEqual(self.client.get(self.url(f"{prefix}-delete", obj)).status_code, 200)
        response = self.client.post(self.url(f"{prefix}-delete", obj))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(model.objects.filter(pk=obj.pk).exists())
        return fresh

    def test_employee_crud(self):
        fresh = self._cycle(
            "employee", CustomUser,
            {"username": "crud.user", "first_name": "A", "last_name": "B",
             "email": "", "role": "EMPLOYEE", "position": "", "department": "",
             "pin_code": "1234", "password1": "Str0ng-pass!", "password2": "Str0ng-pass!"},
            {"username": "crud.user", "first_name": "Changed", "last_name": "B",
             "email": "", "role": "AUDITOR", "position": "", "department": "",
             "pin_code": "9999", "is_active": "on"},
            {"username": "crud.user"},
        )
        self.assertEqual((fresh.first_name, fresh.role, fresh.pin_code), ("Changed", "AUDITOR", "9999"))

    def test_biometric_profile_crud(self):
        fresh = self._cycle(
            "biometric-profile", BiometricProfile,
            {"user": self.admin.pk, "profile_code": "BP-CRUD", "status": "PENDING"},
            {"user": self.admin.pk, "profile_code": "BP-CRUD", "status": "ACTIVE"},
            {"profile_code": "BP-CRUD"},
        )
        self.assertEqual(fresh.status, "ACTIVE")

    def test_biometric_template_crud(self):
        fresh = self._cycle(
            "biometric-template", BiometricTemplate,
            {"profile": self.profile.pk, "template_code": "BT-CRUD",
             "biometry_type": "IRIS", "template_data": "X", "quality_score": "90"},
            {"profile": self.profile.pk, "template_code": "BT-CRUD",
             "biometry_type": "IRIS", "template_data": "Y", "quality_score": "99.5"},
            {"template_code": "BT-CRUD"},
        )
        self.assertEqual((fresh.template_data, fresh.quality_score), ("Y", 99.5))

    def test_access_point_crud(self):
        fresh = self._cycle(
            "access-point", AccessPoint,
            {"point_code": "AP-CRUD", "name": "N", "location": "L", "status": "ACTIVE"},
            {"point_code": "AP-CRUD", "name": "N2", "location": "L", "status": "BLOCKED"},
            {"point_code": "AP-CRUD"},
        )
        self.assertEqual((fresh.name, fresh.status), ("N2", "BLOCKED"))

    def test_sensor_device_crud(self):
        fresh = self._cycle(
            "sensor-device", SensorDevice,
            {"access_point": self.point.pk, "sensor_code": "SN-CRUD",
             "sensor_type": "IRIS_SCANNER", "resolution": "500", "is_online": "on"},
            {"access_point": self.second_point.pk, "sensor_code": "SN-CRUD",
             "sensor_type": "IRIS_SCANNER", "resolution": "1200"},
            {"sensor_code": "SN-CRUD"},
        )
        self.assertEqual((fresh.access_point, fresh.resolution, fresh.is_online),
                         (self.second_point, 1200, False))

    def test_verification_event_crud(self):
        fresh = self._cycle(
            "verification-event", VerificationEvent,
            {"event_code": "EV-CRUD", "user": self.employee.pk,
             "access_point": self.point.pk, "sensor": self.sensor.pk,
             "success": "on", "match_score": "96", "status": "SUCCESS"},
            {"event_code": "EV-CRUD", "user": self.employee.pk,
             "access_point": self.point.pk, "sensor": self.sensor.pk,
             "match_score": "40", "status": "REJECTED_LOW_MATCH"},
            {"event_code": "EV-CRUD"},
        )
        self.assertEqual((fresh.success, fresh.status), (False, "REJECTED_LOW_MATCH"))

    def test_system_settings_read_and_update(self):
        """Єдиний рядок налаштувань не створюють і не видаляють - лише R та U."""
        url = self.url("system-settings")
        self.assertEqual(self.client.get(url).status_code, 200)
        current = SystemSettings.load()
        response = self.client.post(url, {
            "approve_threshold": "90", "pin_threshold": "70",
            "min_scan_quality": "60", "max_scan_attempts": "2",
            "version": current.version,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(SystemSettings.load().approve_threshold, 90)
        self.assertEqual(SystemSettings.objects.count(), 1)

    def test_delete_page_warns_about_related_records(self):
        response = self.client.get(self.url("employee-delete", self.employee))
        impact = dict(response.context["cascade_impact"])
        self.assertEqual(impact["biometric profiles"], 1)
        self.assertEqual(impact["biometric templates"], 1)
        self.assertEqual(response.context["detached_events"], 1)
        self.assertContains(response, "delete-impact")

    def test_deleting_an_employee_cascades_and_keeps_the_audit_log(self):
        self.client.post(self.url("employee-delete", self.employee))
        self.assertFalse(BiometricProfile.objects.filter(pk=self.profile.pk).exists())
        self.assertFalse(BiometricTemplate.objects.filter(pk=self.template.pk).exists())
        self.event.refresh_from_db()
        self.assertIsNone(self.event.user)  # подія лишилась, посилання обнулено

    def test_password_change_page(self):
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 200)
        response = self.client.post(reverse("password_change"), {
            "old_password": "pass12345",
            "new_password1": "N3w-secret-pass", "new_password2": "N3w-secret-pass",
        })
        self.assertRedirects(response, reverse("password_change_done"))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("N3w-secret-pass"))


# ---------------------------------------------------------------------------
# П. 3. ACID
# ---------------------------------------------------------------------------
class AtomicityTests(Lab5TestCase):
    """Atomicity: складена операція виконується повністю або не виконується."""

    REGISTRATION = {
        "username": "guest.one", "first_name": "G", "last_name": "One",
        "email": "", "position": "", "department": "", "pin_code": "2468",
        "password1": "Str0ng-pass!", "password2": "Str0ng-pass!",
        "biometry_type": "FACE", "sample": "face-scan-1", "scan_quality": "92",
    }

    def test_requests_are_wrapped_in_a_transaction(self):
        self.assertTrue(settings.DATABASES["default"]["ATOMIC_REQUESTS"])

    def test_registration_creates_three_rows_together(self):
        response = self.client.post(self.url("register"), self.REGISTRATION)
        self.assertRedirects(response, self.url("index"))
        user = CustomUser.objects.get(username="guest.one")
        self.assertEqual(user.role, CustomUser.Role.EMPLOYEE)
        self.assertEqual(user.biometric_profile.status, BiometricProfile.Status.PENDING)
        template = user.biometric_profile.templates.get()
        self.assertTrue(template.template_data.startswith("SHA256:"))
        self.assertNotIn("face-scan-1", template.template_data)

    def test_rejected_scan_rolls_back_the_user_and_the_profile(self):
        """Третій запис не вдався - перші два відкочуються."""
        before = (CustomUser.objects.count(), BiometricProfile.objects.count())
        response = self.client.post(
            self.url("register"), {**self.REGISTRATION, "scan_quality": "10"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["scan_quality"])
        self.assertEqual(
            (CustomUser.objects.count(), BiometricProfile.objects.count()), before
        )

    def test_unexpected_error_rolls_back_the_whole_request(self):
        """Збій посеред запиту (ATOMIC_REQUESTS): у базі не лишається нічого."""
        self.client.raise_request_exception = False
        with mock.patch.object(
            services, "_save_template", side_effect=RuntimeError("disk failure")
        ):
            response = self.client.post(self.url("register"), self.REGISTRATION)
        self.assertEqual(response.status_code, 500)
        self.assertFalse(CustomUser.objects.filter(username="guest.one").exists())
        self.assertFalse(BiometricProfile.objects.filter(profile_code__startswith="BP-U").exists())

    def test_enrolment_updates_template_and_profile_together(self):
        with mock.patch.object(
            BiometricProfile, "save", side_effect=RuntimeError("boom")
        ):
            with self.assertRaises(RuntimeError):
                services.enrol_template(
                    user=self.employee, biometry_type="FACE",
                    sample="new-face", scan_quality=99.0,
                )
        self.template.refresh_from_db()
        self.assertEqual(self.template.template_data, "DATA")  # шаблон не змінено


class ConsistencyTests(Lab5TestCase):
    """Consistency: некоректні дані не потрапляють у базу жодним шляхом."""

    def _db_rejects(self, **changes):
        """Запис в обхід форм має відхилити сама база (CHECK / UNIQUE)."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                VerificationEvent.objects.filter(pk=self.event.pk).update(**changes)

    def test_database_rejects_a_match_score_out_of_range(self):
        self._db_rejects(match_score=150)
        self._db_rejects(match_score=-1)

    def test_database_rejects_success_that_contradicts_the_status(self):
        self._db_rejects(success=True, status=Status.REJECTED_LOW_MATCH)
        self._db_rejects(success=False, status=Status.SUCCESS)

    def test_database_rejects_a_template_quality_out_of_range(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BiometricTemplate.objects.filter(pk=self.template.pk).update(quality_score=101)

    def test_database_rejects_a_second_template_of_the_same_type(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BiometricTemplate.objects.create(
                    profile=self.profile, template_code="BT-DUP",
                    biometry_type=BiometricTemplate.BiometryType.FACE,
                    template_data="D",
                )

    def test_database_rejects_a_second_settings_row(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SystemSettings.objects.bulk_create([SystemSettings(pk=2)])

    def test_database_rejects_inverted_thresholds(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SystemSettings.objects.update(pin_threshold=99, approve_threshold=95)

    def test_database_rejects_a_dangling_foreign_key(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SensorDevice.objects.filter(pk=self.sensor.pk).update(access_point_id=999999)
                # зовнішні ключі SQLite перевіряє наприкінці транзакції
                transaction.get_connection().check_constraints()

    def test_form_rejects_a_sensor_of_another_access_point(self):
        form = VerificationEventForm(data={
            "event_code": "EV-X", "user": self.employee.pk,
            "access_point": self.point.pk, "sensor": self.foreign_sensor.pk,
            "success": "on", "match_score": "96", "status": "SUCCESS",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("sensor", form.errors)

    def test_form_rejects_contradicting_success_and_status(self):
        form = VerificationEventForm(data={
            "event_code": "EV-X", "access_point": self.point.pk,
            "success": "on", "match_score": "96", "status": "REJECTED_WRONG_PIN",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("status", form.errors)

    def test_form_rejects_scores_out_of_range(self):
        form = VerificationEventForm(data={
            "event_code": "EV-X", "access_point": self.point.pk,
            "match_score": "250", "status": "REJECTED_LOW_MATCH",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("match_score", form.errors)

    def test_pin_must_consist_of_digits(self):
        self.employee.pin_code = "12ab"
        with self.assertRaises(ValidationError) as caught:
            self.employee.full_clean()
        self.assertIn("pin_code", caught.exception.message_dict)

    def test_settings_form_rejects_inverted_thresholds(self):
        form = SystemSettingsForm(instance=SystemSettings.load(), data={
            "approve_threshold": "80", "pin_threshold": "90",
            "min_scan_quality": "70", "max_scan_attempts": "3", "version": "0",
        })
        self.assertFalse(form.is_valid())

    def test_last_administrator_cannot_be_demoted_or_deactivated(self):
        data = {"username": "t.admin", "first_name": "", "last_name": "", "email": "",
                "position": "", "department": "", "pin_code": "1234", "version": "0"}
        demote = EmployeeAdminUpdateForm(
            instance=self.admin, data={**data, "role": "EMPLOYEE", "is_active": "on"}
        )
        self.assertFalse(demote.is_valid())
        deactivate = EmployeeAdminUpdateForm(
            instance=CustomUser.objects.get(pk=self.admin.pk), data={**data, "role": "ADMIN"}
        )
        self.assertFalse(deactivate.is_valid())
        # З другим адміністратором те саме змінення дозволене.
        CustomUser.objects.create_user(username="t.admin2", password="x", role="ADMIN")
        allowed = EmployeeAdminUpdateForm(
            instance=CustomUser.objects.get(pk=self.admin.pk),
            data={**data, "role": "EMPLOYEE", "is_active": "on"},
        )
        self.assertTrue(allowed.is_valid(), allowed.errors)

    def test_administrator_cannot_delete_own_account_or_the_last_admin(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url("employee-delete", self.admin))
        self.assertContains(response, "delete-refusal")
        self.client.post(self.url("employee-delete", self.admin))
        self.assertTrue(CustomUser.objects.filter(pk=self.admin.pk).exists())


class IsolationTests(Lab5TestCase):
    """Isolation: паралельні правки не затирають одна одну."""

    def test_write_transactions_take_the_lock_immediately(self):
        options = settings.DATABASES["default"]["OPTIONS"]
        self.assertEqual(options["transaction_mode"], "IMMEDIATE")
        self.assertGreaterEqual(options["timeout"], 5)

    def test_stale_form_does_not_overwrite_a_newer_version(self):
        """Два адміністратори відкрили один запис; другий не затирає першого."""
        self.client.force_login(self.admin)
        url = self.url("access-point-update", self.point)
        form_version = self.client.get(url).context["form"].initial["version"]
        payload = {"point_code": "AP-T1", "location": "Lobby", "status": "ACTIVE"}

        first = self.client.post(url, {**payload, "name": "First edit", "version": form_version})
        self.assertEqual(first.status_code, 302)

        second = self.client.post(url, {**payload, "name": "Second edit", "version": form_version})
        self.assertEqual(second.status_code, 200)
        self.assertContains(second, "changed by another user")
        self.point.refresh_from_db()
        self.assertEqual(self.point.name, "First edit")
        self.assertEqual(self.point.version, form_version + 1)

    def test_reloaded_form_saves_normally(self):
        self.client.force_login(self.admin)
        url = self.url("access-point-update", self.point)
        payload = {"point_code": "AP-T1", "location": "Lobby", "status": "ACTIVE"}
        for name in ("One", "Two"):
            version = self.client.get(url).context["form"].initial["version"]
            response = self.client.post(url, {**payload, "name": name, "version": version})
            self.assertEqual(response.status_code, 302)
        self.point.refresh_from_db()
        self.assertEqual((self.point.name, self.point.version), ("Two", 2))

    def test_verification_uses_the_current_state_of_the_sensor(self):
        """Сенсор вимкнули після відкриття форми - рішення за актуальним станом."""
        stale_sensor = SensorDevice.objects.get(pk=self.sensor.pk)
        SensorDevice.objects.filter(pk=self.sensor.pk).update(is_online=False)
        outcome = services.verify_identity(
            user=self.employee, sensor=stale_sensor, scan_quality=95, match_score=99
        )
        self.assertEqual(outcome.event.status, Status.REJECTED_SENSOR_OFFLINE)


class DurabilityTests(TestCase):
    """Durability: зафіксована транзакція переживає закриття з'єднання.

    Тестова база Django живе в пам'яті, тому стійкість перевіряється на
    окремому файлі з тими самими параметрами підключення, що й у робочої бази.
    """

    def _connect(self, path):
        config = {**settings.DATABASES["default"], "NAME": path, "TEST": {}}
        return ConnectionHandler({"default": config})["default"]

    def test_committed_data_survives_reconnect_and_wal_is_enabled(self):
        directory = tempfile.mkdtemp()
        path = os.path.join(directory, "durability.sqlite3")
        first = self._connect(path)
        try:
            with first.cursor() as cursor:
                cursor.execute("PRAGMA journal_mode")
                self.assertEqual(cursor.fetchone()[0].lower(), "wal")
                cursor.execute("PRAGMA synchronous")
                self.assertEqual(cursor.fetchone()[0], 2)  # FULL
                cursor.execute("PRAGMA foreign_keys")
                self.assertEqual(cursor.fetchone()[0], 1)
                cursor.execute("CREATE TABLE journal (id INTEGER PRIMARY KEY, note TEXT)")
            first.set_autocommit(False)
            with first.cursor() as cursor:
                cursor.execute("INSERT INTO journal (note) VALUES ('committed')")
            first.commit()
            with first.cursor() as cursor:
                cursor.execute("INSERT INTO journal (note) VALUES ('never committed')")
            # З'єднання обривається без COMMIT - як під час збою процесу.
        finally:
            first.close()

        second = self._connect(path)
        try:
            with second.cursor() as cursor:
                cursor.execute("SELECT note FROM journal ORDER BY id")
                self.assertEqual(cursor.fetchall(), [("committed",)])
        finally:
            second.close()
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(path + suffix):
                    os.remove(path + suffix)
            os.rmdir(directory)


# ---------------------------------------------------------------------------
# П. 4. Ролі
# ---------------------------------------------------------------------------
class RoleTests(Lab5TestCase):
    WRITE_URLS = [
        ("employee-create", None), ("employee-delete", "other"),
        ("biometric-profile-create", None), ("biometric-profile-update", "profile"),
        ("biometric-profile-delete", "profile"),
        ("biometric-template-create", None), ("biometric-template-update", "template"),
        ("biometric-template-delete", "template"),
        ("access-point-create", None), ("access-point-update", "point"),
        ("access-point-delete", "point"),
        ("sensor-device-create", None), ("sensor-device-delete", "sensor"),
        ("verification-event-create", None), ("verification-event-update", "event"),
        ("verification-event-delete", "event"),
        ("system-settings", None),
    ]

    def _urls(self):
        for name, attr in self.WRITE_URLS:
            yield name, self.url(name, getattr(self, attr) if attr else None)

    def test_only_the_administrator_may_write(self):
        """POST на будь-яку операцію запису від не-адміністратора - 403."""
        counts_before = {
            model: model.objects.count()
            for model in (CustomUser, BiometricProfile, BiometricTemplate,
                          AccessPoint, SensorDevice, VerificationEvent)
        }
        for user in (self.employee, self.auditor, self.technician):
            self.client.force_login(user)
            for name, url in self._urls():
                with self.subTest(role=user.role, url=name):
                    self.assertEqual(self.client.post(url, {}).status_code, 403)
                    self.assertEqual(self.client.get(url).status_code, 403)
        for model, count in counts_before.items():
            self.assertEqual(model.objects.count(), count)

    def test_administrator_reaches_every_write_page(self):
        self.client.force_login(self.admin)
        for name, url in self._urls():
            with self.subTest(url=name):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_anonymous_user_is_sent_to_the_login_page(self):
        for name, url in self._urls():
            with self.subTest(url=name):
                response = self.client.post(url, {})
                self.assertEqual(response.status_code, 302)
                self.assertIn("/accounts/login/", response["Location"])

    def test_audit_log_and_analytics_are_for_auditor_and_admin(self):
        expected = {self.admin: 200, self.auditor: 200, self.technician: 403, self.employee: 403}
        for user, status in expected.items():
            self.client.force_login(user)
            for name in ("verification-event-list", "analytics"):
                with self.subTest(role=user.role, url=name):
                    self.assertEqual(self.client.get(self.url(name)).status_code, status)

    def test_employee_sees_only_own_biometric_data(self):
        self.client.force_login(self.employee)
        profiles = self.client.get(self.url("biometric-profile-list"))
        self.assertContains(profiles, "BP-T1")
        self.assertNotContains(profiles, "BP-T2")
        templates = self.client.get(self.url("biometric-template-list"))
        self.assertContains(templates, "BT-T1")
        self.assertNotContains(templates, "BT-T2")
        self.assertEqual(self.client.get(self.url("biometric-profile-detail", self.other_profile)).status_code, 404)
        self.assertEqual(self.client.get(self.url("biometric-template-detail", self.other_template)).status_code, 404)
        self.assertEqual(self.client.get(self.url("biometric-template-detail", self.template)).status_code, 200)

    def test_auditor_sees_all_biometric_data(self):
        self.client.force_login(self.auditor)
        self.assertContains(self.client.get(self.url("biometric-profile-list")), "BP-T2")
        self.assertEqual(self.client.get(self.url("biometric-template-detail", self.other_template)).status_code, 200)

    def test_technician_services_sensors_but_cannot_move_them(self):
        self.client.force_login(self.technician)
        url = self.url("sensor-device-update", self.sensor)
        form = self.client.get(url).context["form"]
        self.assertEqual(set(form.fields), {"resolution", "is_online", "version"})
        response = self.client.post(url, {
            "resolution": "800", "version": form.initial["version"],
            # спроба техніка перенести сенсор і змінити код ігнорується формою
            "access_point": self.second_point.pk, "sensor_code": "HACKED",
        })
        self.assertEqual(response.status_code, 302)
        self.sensor.refresh_from_db()
        self.assertEqual((self.sensor.resolution, self.sensor.is_online), (800, False))
        self.assertEqual((self.sensor.access_point, self.sensor.sensor_code), (self.point, "SN-T1"))

    def test_calibration_is_for_technician_and_admin(self):
        url = self.url("sensor-calibrate", self.sensor)
        SensorDevice.objects.filter(pk=self.sensor.pk).update(is_online=False)
        for user in (self.employee, self.auditor):
            self.client.force_login(user)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.technician)
        self.assertEqual(self.client.get(url).status_code, 405)  # лише POST
        self.assertEqual(self.client.post(url).status_code, 302)
        self.sensor.refresh_from_db()
        self.assertTrue(self.sensor.is_online)
        self.assertIsNotNone(self.sensor.last_calibrated_at)

    def test_employee_cannot_raise_own_role(self):
        self.client.force_login(self.employee)
        url = self.url("employee-update", self.employee)
        version = self.client.get(url).context["form"].initial["version"]
        response = self.client.post(url, {
            "first_name": "Me", "last_name": "", "email": "", "position": "",
            "department": "", "pin_code": "4321", "version": version,
            "role": "ADMIN", "is_superuser": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.first_name, "Me")
        self.assertEqual(self.employee.role, CustomUser.Role.EMPLOYEE)
        self.assertFalse(self.employee.is_superuser)

    def test_sidebar_follows_the_role(self):
        links = {"Verification log": "can_audit", "System settings": "is_admin_role"}
        for user in (self.admin, self.auditor, self.technician, self.employee):
            self.client.force_login(user)
            page = self.client.get(self.url("index")).content.decode()
            for text, permission in links.items():
                with self.subTest(role=user.role, link=text):
                    self.assertEqual(text in page, getattr(user, permission))


# ---------------------------------------------------------------------------
# П. 1. Повнота функціоналу: процес верифікації з діаграм ЛР 1
# ---------------------------------------------------------------------------
class VerificationProcessTests(Lab5TestCase):
    def _verify(self, quality=95, score=99, sensor=None, user=None, attempt=1):
        return services.verify_identity(
            user=user or self.employee, sensor=sensor or self.sensor,
            scan_quality=quality, match_score=score, attempt=attempt,
        )

    def test_high_match_grants_access_and_writes_the_event(self):
        outcome = self._verify(score=95)
        self.assertEqual(outcome.state, "APPROVED")
        self.assertTrue(outcome.event.success)
        self.assertEqual(outcome.event.status, Status.SUCCESS)
        self.assertEqual(outcome.event.access_point, self.point)

    def test_low_match_denies_access(self):
        outcome = self._verify(score=79.9)
        self.assertEqual((outcome.state, outcome.event.status), ("REJECTED", Status.REJECTED_LOW_MATCH))
        self.assertFalse(outcome.event.success)

    def test_middle_match_asks_for_the_pin_without_writing_an_event(self):
        before = VerificationEvent.objects.count()
        for score in (80, 94.9):
            outcome = self._verify(score=score)
            self.assertEqual(outcome.state, "PIN_REQUIRED")
            self.assertIsNone(outcome.event)
        self.assertEqual(VerificationEvent.objects.count(), before)

    def test_pin_check_finishes_the_session(self):
        good = services.confirm_pin(user=self.employee, sensor=self.sensor, match_score=88, pin="4321")
        self.assertEqual((good.state, good.event.status), ("APPROVED", Status.SUCCESS_PIN))
        bad = services.confirm_pin(user=self.employee, sensor=self.sensor, match_score=88, pin="0000")
        self.assertEqual((bad.state, bad.event.status), ("REJECTED", Status.REJECTED_WRONG_PIN))

    def test_offline_sensor_and_closed_access_point_deny_access(self):
        SensorDevice.objects.filter(pk=self.sensor.pk).update(is_online=False)
        self.assertEqual(self._verify().event.status, Status.REJECTED_SENSOR_OFFLINE)
        AccessPoint.objects.filter(pk=self.point.pk).update(status="MAINTENANCE")
        self.assertEqual(self._verify().event.status, Status.REJECTED_POINT_CLOSED)

    def test_profile_problems_deny_access(self):
        self.assertEqual(self._verify(user=self.admin).event.status, Status.REJECTED_NO_PROFILE)
        self.assertEqual(
            self._verify(sensor=self.foreign_sensor).event.status,  # немає відбитка
            Status.REJECTED_NO_TEMPLATE,
        )
        BiometricProfile.objects.filter(pk=self.profile.pk).update(status="BLOCKED")
        self.assertEqual(self._verify().event.status, Status.REJECTED_PROFILE_INACTIVE)

    def test_low_quality_scan_is_repeated_and_then_cancelled(self):
        before = VerificationEvent.objects.count()
        first = self._verify(quality=40, attempt=1)
        self.assertEqual((first.state, first.attempts_left), ("RESCAN", 2))
        self.assertEqual(VerificationEvent.objects.count(), before)
        last = self._verify(quality=40, attempt=3)
        self.assertEqual((last.state, last.event.status), ("CANCELLED", Status.CANCELLED_LOW_QUALITY))

    def test_thresholds_come_from_the_system_settings(self):
        SystemSettings.objects.update(approve_threshold=90, pin_threshold=60)
        self.assertEqual(self._verify(score=91).state, "APPROVED")
        self.assertEqual(self._verify(score=61).state, "PIN_REQUIRED")

    # --- те саме через веб-інтерфейс ----------------------------------------
    def _post(self, quality, score):
        return self.client.post(self.url("verify"), {
            "sensor": self.sensor.pk, "scan_quality": quality, "match_score": score,
        })

    def test_page_grants_access(self):
        self.client.force_login(self.employee)
        response = self._post(95, 98)
        self.assertContains(response, "Access granted")
        event = VerificationEvent.objects.latest("pk")
        self.assertEqual((event.user, event.sensor, event.status), (self.employee, self.sensor, Status.SUCCESS))

    def test_page_runs_the_pin_branch(self):
        self.client.force_login(self.employee)
        self.assertRedirects(self._post(95, 85), self.url("verify-pin"))
        response = self.client.post(self.url("verify-pin"), {"pin": "4321"})
        self.assertContains(response, "Access granted")
        self.assertEqual(VerificationEvent.objects.latest("pk").status, Status.SUCCESS_PIN)
        # Сесія одноразова: повторно ввести PIN не можна.
        self.assertRedirects(self.client.get(self.url("verify-pin")), self.url("verify"))

    def test_page_denies_access_after_a_wrong_pin(self):
        self.client.force_login(self.employee)
        self._post(95, 85)
        response = self.client.post(self.url("verify-pin"), {"pin": "1111"})
        self.assertContains(response, "Access denied")
        self.assertEqual(VerificationEvent.objects.latest("pk").status, Status.REJECTED_WRONG_PIN)

    def test_page_counts_rescans_in_the_session(self):
        self.client.force_login(self.employee)
        self.assertContains(self._post(30, 99), "Scan again")
        self.assertContains(self._post(30, 99), "Scan again")
        self.assertContains(self._post(30, 99), "Session cancelled")
        self.assertContains(self._post(30, 99), "Scan again")  # лічильник скинуто

    def test_page_requires_login(self):
        self.assertEqual(self.client.get(self.url("verify")).status_code, 302)


class UseCaseTests(Lab5TestCase):
    """Решта прецедентів діаграми: оновлення біоданих, реєстрація."""

    def test_user_updates_own_biometric_data(self):
        self.client.force_login(self.employee)
        response = self.client.post(self.url("my-biometrics"), {
            "biometry_type": "FACE", "sample": "fresh-face", "scan_quality": "88",
        })
        self.assertRedirects(response, self.url("my-biometrics"))
        self.template.refresh_from_db()
        self.assertEqual(self.template.quality_score, 88)
        self.assertEqual(self.template.template_data, services.protect_sample("fresh-face"))
        self.assertEqual(self.profile.templates.count(), 1)  # замінено, а не додано

    def test_user_adds_a_template_of_a_new_type(self):
        self.client.force_login(self.employee)
        self.client.post(self.url("my-biometrics"), {
            "biometry_type": "IRIS", "sample": "iris", "scan_quality": "90",
        })
        self.assertEqual(self.profile.templates.count(), 2)

    def test_low_quality_update_is_rejected(self):
        self.client.force_login(self.employee)
        response = self.client.post(self.url("my-biometrics"), {
            "biometry_type": "FACE", "sample": "blurry", "scan_quality": "20",
        })
        self.assertEqual(response.status_code, 200)
        self.template.refresh_from_db()
        self.assertEqual(self.template.template_data, "DATA")

    def test_blocked_profile_cannot_be_updated(self):
        BiometricProfile.objects.filter(pk=self.profile.pk).update(status="BLOCKED")
        with self.assertRaises(services.EnrolmentError):
            services.enrol_template(
                user=self.employee, biometry_type="FACE", sample="s", scan_quality=95
            )

    def test_user_without_a_profile_gets_a_pending_one(self):
        self.client.force_login(self.technician)
        self.client.post(self.url("my-biometrics"), {
            "biometry_type": "FINGERPRINT", "sample": "finger", "scan_quality": "93",
        })
        profile = BiometricProfile.objects.get(user=self.technician)
        self.assertEqual(profile.status, BiometricProfile.Status.PENDING)

    def test_registered_guest_waits_for_activation(self):
        self.client.post(self.url("register"), AtomicityTests.REGISTRATION)
        guest = CustomUser.objects.get(username="guest.one")
        outcome = services.verify_identity(
            user=guest, sensor=self.sensor, scan_quality=95, match_score=99
        )
        self.assertEqual(outcome.event.status, Status.REJECTED_PROFILE_INACTIVE)

    def test_registration_page_is_public_and_closed_for_signed_in_users(self):
        self.assertEqual(self.client.get(self.url("register")).status_code, 200)
        self.client.force_login(self.employee)
        self.assertRedirects(self.client.get(self.url("register")), self.url("index"))
