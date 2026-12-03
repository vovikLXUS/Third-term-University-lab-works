from datetime import timedelta

from django.db import connection, transaction
from django.test import TestCase, Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from verification.models import (
    CustomUser,
    BiometricProfile,
    BiometricTemplate,
    AccessPoint,
    SensorDevice,
    VerificationEvent,
)
from verification.orm_queries import (
    CATEGORY_ORDER,
    ORM_QUERIES,
    QUERIES_BY_KEY,
    QueryError,
    get_query,
    grouped_queries,
)
from verification.orm_runner import run_query
from verification.forms import (
    EmployeeSearchForm,
    BiometricProfileSearchForm,
    AccessPointSearchForm,
    SensorDeviceSearchForm,
)


class ModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="john.doe",
            password="password123",
            first_name="John",
            last_name="Doe",
            role=CustomUser.Role.EMPLOYEE,
            position="Developer",
            department="IT",
            pin_code="4321",
        )
        self.profile = BiometricProfile.objects.create(
            user=self.user,
            profile_code="BP-001",
            status=BiometricProfile.Status.ACTIVE,
        )
        self.template = BiometricTemplate.objects.create(
            profile=self.profile,
            template_code="BT-001",
            biometry_type=BiometricTemplate.BiometryType.FACE,
            template_data="VEC_DATA_FACE",
            quality_score=97.5,
        )
        self.point = AccessPoint.objects.create(
            point_code="AP-001",
            name="Main Entrance",
            location="Building A",
            status=AccessPoint.Status.ACTIVE,
        )
        self.sensor = SensorDevice.objects.create(
            access_point=self.point,
            sensor_code="SN-001",
            sensor_type=SensorDevice.SensorType.FACE_CAMERA,
            is_online=True,
        )
        self.event = VerificationEvent.objects.create(
            event_code="EV-001",
            user=self.user,
            access_point=self.point,
            sensor=self.sensor,
            success=True,
            match_score=98.0,
            status="SUCCESS",
        )

    def test_model_str_methods(self):
        self.assertEqual(str(self.user), "john.doe (John Doe)")
        self.assertIn("BP-001", str(self.profile))
        self.assertIn("BT-001", str(self.template))
        self.assertEqual(str(self.point), "Main Entrance (Building A)")
        self.assertIn("SN-001", str(self.sensor))
        self.assertIn("EV-001", str(self.event))

    def test_get_absolute_url(self):
        self.assertEqual(
            self.user.get_absolute_url(),
            reverse("verification:employee-detail", kwargs={"pk": self.user.pk}),
        )
        self.assertEqual(
            self.profile.get_absolute_url(),
            reverse("verification:biometric-profile-detail", kwargs={"pk": self.profile.pk}),
        )
        self.assertEqual(
            self.template.get_absolute_url(),
            reverse("verification:biometric-template-detail", kwargs={"pk": self.template.pk}),
        )
        self.assertEqual(
            self.point.get_absolute_url(),
            reverse("verification:access-point-detail", kwargs={"pk": self.point.pk}),
        )
        self.assertEqual(
            self.sensor.get_absolute_url(),
            reverse("verification:sensor-device-detail", kwargs={"pk": self.sensor.pk}),
        )
        self.assertEqual(
            self.event.get_absolute_url(),
            reverse("verification:verification-event-detail", kwargs={"pk": self.event.pk}),
        )


class ViewTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Admin user
        self.admin_user = CustomUser.objects.create_superuser(
            username="admin.user",
            password="adminpassword",
            role=CustomUser.Role.ADMIN,
        )

        # Auditor user
        self.auditor_user = CustomUser.objects.create_user(
            username="auditor.user",
            password="auditorpassword",
            role=CustomUser.Role.AUDITOR,
        )

        # Employee 1
        self.employee1 = CustomUser.objects.create_user(
            username="employee.one",
            password="employeepassword",
            role=CustomUser.Role.EMPLOYEE,
            first_name="Employee",
            last_name="One",
        )

        # Employee 2
        self.employee2 = CustomUser.objects.create_user(
            username="employee.two",
            password="employeepassword",
            role=CustomUser.Role.EMPLOYEE,
            first_name="Employee",
            last_name="Two",
        )

        self.point = AccessPoint.objects.create(
            point_code="AP-TEST",
            name="North Gate",
            location="Zone 1",
        )
        self.sensor = SensorDevice.objects.create(
            access_point=self.point,
            sensor_code="SN-TEST",
            sensor_type=SensorDevice.SensorType.FACE_CAMERA,
        )
        self.profile = BiometricProfile.objects.create(
            user=self.employee1,
            profile_code="BP-TEST",
        )
        self.template = BiometricTemplate.objects.create(
            profile=self.profile,
            template_code="BT-TEST",
            biometry_type=BiometricTemplate.BiometryType.FACE,
            template_data="DATA",
        )
        self.event = VerificationEvent.objects.create(
            event_code="EV-TEST",
            user=self.employee1,
            access_point=self.point,
            sensor=self.sensor,
            success=True,
            match_score=95.0,
            status="SUCCESS",
        )

    def test_login_required_for_views(self):
        # Anonymous users must be redirected to login
        res_index = self.client.get(reverse("verification:index"))
        self.assertEqual(res_index.status_code, 302)

        res_employees = self.client.get(reverse("verification:employee-list"))
        self.assertEqual(res_employees.status_code, 302)

        res_points = self.client.get(reverse("verification:access-point-list"))
        self.assertEqual(res_points.status_code, 302)

    def test_home_page_dynamic_visit_counter(self):
        self.client.force_login(self.employee1)
        response1 = self.client.get(reverse("verification:index"))
        self.assertEqual(response1.status_code, 200)
        self.assertContains(response1, "visited this page <strong>1</strong> time")

        response2 = self.client.get(reverse("verification:index"))
        self.assertEqual(response2.status_code, 200)
        self.assertContains(response2, "visited this page <strong>2</strong> times")

    def test_employee_list_view_and_search(self):
        self.client.force_login(self.employee1)
        response = self.client.get(reverse("verification:employee-list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "employee.one")
        self.assertContains(response, "employee.two")

        # Test search filter
        search_res = self.client.get(
            reverse("verification:employee-list") + "?username=one"
        )
        self.assertEqual(search_res.status_code, 200)
        self.assertContains(search_res, "employee.one")
        self.assertNotContains(search_res, "employee.two")

    def test_employee_update_permissions(self):
        # Employee 1 can update self
        self.client.force_login(self.employee1)
        res_self = self.client.get(
            reverse("verification:employee-update", kwargs={"pk": self.employee1.pk})
        )
        self.assertEqual(res_self.status_code, 200)

        # Employee 1 CANNOT update Employee 2 (403 Forbidden)
        res_other = self.client.get(
            reverse("verification:employee-update", kwargs={"pk": self.employee2.pk})
        )
        self.assertEqual(res_other.status_code, 403)

        # Admin CAN update Employee 2
        self.client.force_login(self.admin_user)
        res_admin = self.client.get(
            reverse("verification:employee-update", kwargs={"pk": self.employee2.pk})
        )
        self.assertEqual(res_admin.status_code, 200)

    def test_employee_create_and_delete_permissions(self):
        # Employee cannot create or delete
        self.client.force_login(self.employee1)
        res_create = self.client.get(reverse("verification:employee-create"))
        self.assertEqual(res_create.status_code, 403)

        res_delete = self.client.get(
            reverse("verification:employee-delete", kwargs={"pk": self.employee2.pk})
        )
        self.assertEqual(res_delete.status_code, 403)

        # Admin can access create and delete
        self.client.force_login(self.admin_user)
        res_admin_create = self.client.get(reverse("verification:employee-create"))
        self.assertEqual(res_admin_create.status_code, 200)

        res_admin_delete = self.client.get(
            reverse("verification:employee-delete", kwargs={"pk": self.employee2.pk})
        )
        self.assertEqual(res_admin_delete.status_code, 200)

    def test_verification_event_log_permissions(self):
        # Employee CANNOT view verification event log (403 Forbidden)
        self.client.force_login(self.employee1)
        res_emp_list = self.client.get(reverse("verification:verification-event-list"))
        self.assertEqual(res_emp_list.status_code, 403)

        res_emp_detail = self.client.get(
            reverse("verification:verification-event-detail", kwargs={"pk": self.event.pk})
        )
        self.assertEqual(res_emp_detail.status_code, 403)

        # Auditor CAN view verification event log (200 OK)
        self.client.force_login(self.auditor_user)
        res_aud_list = self.client.get(reverse("verification:verification-event-list"))
        self.assertEqual(res_aud_list.status_code, 200)
        self.assertContains(res_aud_list, "EV-TEST")

        res_aud_detail = self.client.get(
            reverse("verification:verification-event-detail", kwargs={"pk": self.event.pk})
        )
        self.assertEqual(res_aud_detail.status_code, 200)

        # Admin CAN view verification event log (200 OK)
        self.client.force_login(self.admin_user)
        res_adm_list = self.client.get(reverse("verification:verification-event-list"))
        self.assertEqual(res_adm_list.status_code, 200)

    def test_access_point_and_sensor_device_crud(self):
        self.client.force_login(self.admin_user)

        # Create Access Point
        res = self.client.post(
            reverse("verification:access-point-create"),
            {
                "point_code": "AP-NEW",
                "name": "South Gate",
                "location": "Sector 4",
                "status": AccessPoint.Status.ACTIVE,
            },
        )
        self.assertEqual(res.status_code, 302)
        self.assertTrue(AccessPoint.objects.filter(point_code="AP-NEW").exists())

        # Create Sensor Device
        new_point = AccessPoint.objects.get(point_code="AP-NEW")
        res_sensor = self.client.post(
            reverse("verification:sensor-device-create"),
            {
                "access_point": new_point.id,
                "sensor_code": "SN-NEW",
                "sensor_type": SensorDevice.SensorType.FINGERPRINT,
                "is_online": True,
            },
        )
        self.assertEqual(res_sensor.status_code, 302)
        self.assertTrue(SensorDevice.objects.filter(sensor_code="SN-NEW").exists())


class FormTests(TestCase):
    def test_employee_search_form(self):
        form = EmployeeSearchForm(data={"username": "alice"})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["username"], "alice")

    def test_biometric_profile_search_form(self):
        form = BiometricProfileSearchForm(data={"profile_code": "BP-100"})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["profile_code"], "BP-100")

    def test_access_point_search_form(self):
        form = AccessPointSearchForm(data={"name": "Gate"})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["name"], "Gate")

    def test_sensor_device_search_form(self):
        form = SensorDeviceSearchForm(data={"sensor_code": "SN-99"})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["sensor_code"], "SN-99")


class OrmQueryTests(TestCase):
    """Laboratory work 3: the ORM queries behind the Analytics buttons."""

    def setUp(self):
        self.client = Client()
        self.url = reverse("verification:analytics")

        self.admin_user = CustomUser.objects.create_superuser(
            username="sql.admin",
            password="adminpassword",
            role=CustomUser.Role.ADMIN,
            department="IT Department",
        )
        self.auditor_user = CustomUser.objects.create_user(
            username="sql.auditor",
            password="auditorpassword",
            role=CustomUser.Role.AUDITOR,
            department="Security",
        )
        self.employee = CustomUser.objects.create_user(
            username="sql.employee",
            password="employeepassword",
            first_name="Risky",
            last_name="Employee",
            role=CustomUser.Role.EMPLOYEE,
            department="R&D",
        )
        self.pending_employee = CustomUser.objects.create_user(
            username="sql.pending",
            password="employeepassword",
            first_name="Pending",
            last_name="Employee",
            role=CustomUser.Role.EMPLOYEE,
            department="R&D",
        )

        self.point = AccessPoint.objects.create(
            point_code="AP-SQL-01", name="Main Gate", location="Lobby"
        )
        self.idle_point = AccessPoint.objects.create(
            point_code="AP-SQL-02", name="Side Gate", location="East Wing"
        )
        self.sensor = SensorDevice.objects.create(
            access_point=self.point,
            sensor_code="SN-SQL-01",
            sensor_type=SensorDevice.SensorType.FACE_CAMERA,
        )
        self.offline_sensor = SensorDevice.objects.create(
            access_point=self.idle_point,
            sensor_code="SN-SQL-02",
            sensor_type=SensorDevice.SensorType.IRIS_SCANNER,
            is_online=False,
        )

        self.active_profile = BiometricProfile.objects.create(
            user=self.employee,
            profile_code="BP-SQL-01",
            status=BiometricProfile.Status.ACTIVE,
        )
        self.pending_profile = BiometricProfile.objects.create(
            user=self.pending_employee,
            profile_code="BP-SQL-02",
            status=BiometricProfile.Status.PENDING,
        )
        BiometricTemplate.objects.create(
            profile=self.active_profile,
            template_code="BT-SQL-01",
            biometry_type=BiometricTemplate.BiometryType.FACE,
            template_data="DATA",
            quality_score=97.0,
        )
        BiometricTemplate.objects.create(
            profile=self.pending_profile,
            template_code="BT-SQL-02",
            biometry_type=BiometricTemplate.BiometryType.FACE,
            template_data="DATA",
            quality_score=92.0,
        )

        # Three consecutive rejections three minutes apart, plus one success.
        base = timezone.now() - timedelta(days=1)
        self.failures = []
        for index in range(3):
            self.failures.append(
                self._event(
                    f"EV-SQL-F{index}",
                    user=self.employee,
                    sensor=self.sensor,
                    success=False,
                    score=40.0,
                    moment=base + timedelta(minutes=3 * index),
                )
            )
        self.recent_success = self._event(
            "EV-SQL-S1",
            user=self.employee,
            sensor=self.sensor,
            success=True,
            score=96.0,
            moment=timezone.now() - timedelta(hours=2),
        )
        # A stale success, older than the retention period used in the tests.
        self.stale_success = self._event(
            "EV-SQL-OLD",
            user=self.employee,
            sensor=self.sensor,
            success=True,
            score=95.0,
            moment=timezone.now() - timedelta(days=400),
        )

    def _event(self, code, *, user, sensor, success, score, moment):
        """Create one event and force its auto_now_add timestamp."""
        event = VerificationEvent.objects.create(
            event_code=code,
            user=user,
            access_point=sensor.access_point,
            sensor=sensor,
            success=success,
            match_score=score,
            status="SUCCESS" if success else "REJECTED_LOW_MATCH",
        )
        VerificationEvent.objects.filter(pk=event.pk).update(timestamp=moment)
        event.refresh_from_db()
        return event

    def _run(self, key, **overrides):
        """Execute one registered query with its default parameters."""
        query = QUERIES_BY_KEY[key]
        values = {param.name: param.default for param in query.params}
        values.update(overrides)
        return run_query(query, values)

    def _rows(self, key, **overrides):
        return self._run(key, **overrides).result.rows

    def _dicts(self, key, **overrides):
        result = self._run(key, **overrides).result
        return [dict(zip(result.columns, row)) for row in result.rows]

    # --- every query runs and really reaches the database -------------------
    def test_every_select_executes(self):
        for query in ORM_QUERIES:
            if query.is_dml:
                continue
            with self.subTest(query=query.key):
                report = self._run(query.key)
                self.assertIsNotNone(report.result)
                self.assertEqual(report.result.columns, list(query.columns))

    def test_every_query_generates_sql(self):
        """Every button must send at least one statement to the database."""
        for query in ORM_QUERIES:
            with self.subTest(query=query.key):
                with transaction.atomic():
                    report = self._run(query.key)
                    transaction.set_rollback(True)
                self.assertGreaterEqual(report.statement_count, 1)
                self.assertIn("SELECT", report.generated_sql.upper())

    def test_write_queries_generate_the_matching_statement(self):
        for key, keyword in (
            ("block_risky_profiles", "UPDATE"),
            ("activate_pending_profiles", "UPDATE"),
            ("purge_old_events", "DELETE"),
        ):
            with self.subTest(query=key):
                with transaction.atomic():
                    report = self._run(key)
                    transaction.set_rollback(True)
                self.assertIn(keyword, report.generated_sql.upper())

    def test_registry_is_consistent(self):
        for query in ORM_QUERIES:
            with self.subTest(query=query.key):
                self.assertIn(query.category, CATEGORY_ORDER)
                self.assertTrue(callable(query.build))
                self.assertTrue(query.technique_list)
                if query.is_dml:
                    self.assertTrue(query.after_columns)
                    self.assertTrue(query.requires_admin)
                else:
                    self.assertTrue(query.columns)

    def test_source_shows_the_orm_code(self):
        """The page shows the builder itself, so it can never drift."""
        source = QUERIES_BY_KEY["hourly_load"].source
        self.assertTrue(source.startswith("def build_hourly_load"))
        self.assertIn("ExtractHour", source)
        self.assertIn(".annotate(", source)

    def test_grouped_queries_covers_every_statement(self):
        grouped = grouped_queries()
        total = sum(len(items) for _, items in grouped)
        self.assertEqual(total, len(ORM_QUERIES))

    # --- what the statements actually return -------------------------------
    def test_risk_rating_puts_the_risky_employee_first(self):
        rows = self._dicts("employee_risk")
        self.assertEqual(rows[0]["username"], "sql.employee")
        self.assertEqual(rows[0]["rank"], 1)
        self.assertEqual(rows[0]["total_attempts"], 5)
        self.assertEqual(rows[0]["failed_attempts"], 3)

    def test_risk_rating_honours_min_attempts(self):
        self.assertEqual(self._rows("employee_risk", min_attempts=99), [])

    def test_brute_force_finds_the_series_of_three(self):
        rows = self._dicts("brute_force")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["username"], "sql.employee")
        self.assertEqual(rows[0]["failures_in_series"], 3)

    def test_brute_force_series_falls_apart_with_a_smaller_gap(self):
        self.assertEqual(self._rows("brute_force", gap_minutes=1), [])

    def test_department_report_total_equals_the_sum(self):
        rows = self._dicts("department_report")
        total = [row for row in rows if row["department"] == "== TOTAL =="][0]
        departments = [row for row in rows if row["department"] != "== TOTAL =="]
        self.assertEqual(
            total["employees"], sum(row["employees"] for row in departments)
        )
        self.assertEqual(total["events"], sum(row["events"] for row in departments))

    def test_idle_inventory_lists_the_unused_access_point(self):
        codes = [row["code"] for row in self._dicts("idle_inventory")]
        self.assertIn("AP-SQL-02", codes)
        self.assertNotIn("AP-SQL-01", codes)

    def test_sensor_health_flags_the_offline_sensor(self):
        rows = {row["sensor_code"]: row for row in self._dicts("sensor_health")}
        self.assertEqual(rows["SN-SQL-02"]["verdict"], "OFFLINE - needs attention")
        self.assertEqual(rows["SN-SQL-01"]["link_state"], "online")

    def test_audit_journal_respects_the_row_limit(self):
        self.assertEqual(len(self._rows("audit_journal", row_limit=2)), 2)

    def test_access_point_load_shares_add_up(self):
        rows = self._dicts("access_point_load")
        shares = [row["traffic_share_pct"] for row in rows if row["traffic_share_pct"]]
        self.assertAlmostEqual(sum(shares), 100.0, places=1)

    def test_enrolment_gaps_reports_the_single_template_profile(self):
        codes = [row["profile_code"] for row in self._dicts("enrolment_gaps")]
        self.assertIn("BP-SQL-01", codes)

    def test_hourly_load_covers_every_event_in_the_period(self):
        rows = self._dicts("hourly_load", days=30)
        in_period = VerificationEvent.objects.filter(
            timestamp__gte=timezone.now() - timedelta(days=30)
        ).count()
        self.assertEqual(sum(row["attempts"] for row in rows), in_period)
        self.assertEqual(in_period, 4)  # the 400-day-old event stays outside

    # --- statements that modify data ---------------------------------------
    def test_block_risky_profiles_blocks_and_reports_the_row_count(self):
        report = self._run("block_risky_profiles", min_rejections=2, days=30)
        self.assertEqual(report.rows_affected, 1)
        self.active_profile.refresh_from_db()
        self.assertEqual(self.active_profile.status, BiometricProfile.Status.BLOCKED)
        self.assertIsNotNone(report.result)  # after_sql ran

    def test_block_risky_profiles_does_nothing_above_the_threshold(self):
        report = self._run("block_risky_profiles", min_rejections=99, days=30)
        self.assertEqual(report.rows_affected, 0)
        self.active_profile.refresh_from_db()
        self.assertEqual(self.active_profile.status, BiometricProfile.Status.ACTIVE)

    def test_activate_pending_profiles(self):
        report = self._run("activate_pending_profiles", min_quality=85, days=30)
        self.assertEqual(report.rows_affected, 1)
        self.pending_profile.refresh_from_db()
        self.assertEqual(self.pending_profile.status, BiometricProfile.Status.ACTIVE)

    def test_activate_pending_profiles_respects_the_quality_threshold(self):
        report = self._run("activate_pending_profiles", min_quality=99, days=30)
        self.assertEqual(report.rows_affected, 0)
        self.pending_profile.refresh_from_db()
        self.assertEqual(self.pending_profile.status, BiometricProfile.Status.PENDING)

    def test_purge_old_events_keeps_rejections_and_recent_events(self):
        report = self._run("purge_old_events", days=365)
        self.assertEqual(report.rows_affected, 1)
        self.assertFalse(
            VerificationEvent.objects.filter(pk=self.stale_success.pk).exists()
        )
        self.assertTrue(
            VerificationEvent.objects.filter(pk=self.recent_success.pk).exists()
        )
        self.assertEqual(
            VerificationEvent.objects.filter(success=False).count(), 3
        )

    def test_purge_old_events_deletes_nothing_inside_retention(self):
        self.assertEqual(self._run("purge_old_events", days=36500).rows_affected, 0)

    # --- parameters --------------------------------------------------------
    def test_parameters_fall_back_to_their_defaults(self):
        query = QUERIES_BY_KEY["audit_journal"]
        values = query.coerce_params({})
        self.assertEqual(values["row_limit"], 100)

    def test_parameter_out_of_range_is_rejected(self):
        query = QUERIES_BY_KEY["audit_journal"]
        with self.assertRaises(QueryError):
            query.coerce_params({"row_limit": "999999"})

    def test_non_numeric_parameter_is_rejected(self):
        query = QUERIES_BY_KEY["audit_journal"]
        with self.assertRaises(QueryError):
            query.coerce_params({"days": "yesterday"})

    def test_unknown_query_key_is_rejected(self):
        with self.assertRaises(QueryError):
            get_query("drop_everything")

    # --- the page ----------------------------------------------------------
    def test_redirects_anonymous_user(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_forbidden_for_employee(self):
        self.client.login(username="sql.employee", password="employeepassword")
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_available_to_auditor(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "verification/analytics.html")
        self.assertContains(response, "Show ORM code")
        self.assertContains(response, "Show results")

    def test_the_page_shows_the_generated_sql(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.post(self.url, {"query_key": "hourly_load"})
        self.assertContains(response, "Show generated SQL")
        self.assertGreaterEqual(response.context["report"].statement_count, 1)

    def test_auditor_may_run_a_select(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.post(self.url, {"query_key": "employee_risk"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["report"].query.key, "employee_risk")

    def test_auditor_may_not_run_an_update(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.post(self.url, {"query_key": "block_risky_profiles"})
        self.assertEqual(response.status_code, 403)
        self.active_profile.refresh_from_db()
        self.assertEqual(self.active_profile.status, BiometricProfile.Status.ACTIVE)

    def test_admin_runs_an_update_from_the_page(self):
        self.client.login(username="sql.admin", password="adminpassword")
        response = self.client.post(
            self.url,
            {
                "query_key": "block_risky_profiles",
                "max_score": "60",
                "min_rejections": "2",
                "days": "30",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.active_profile.refresh_from_db()
        self.assertEqual(self.active_profile.status, BiometricProfile.Status.BLOCKED)
        self.assertContains(response, "1 row(s) affected")

    def test_invalid_parameter_shows_an_error_instead_of_a_result(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.post(
            self.url, {"query_key": "audit_journal", "row_limit": "nonsense"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context.get("report"))

    def test_unknown_key_from_the_form_is_reported(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.post(self.url, {"query_key": "'; DROP TABLE --"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context.get("report"))

    def test_csv_export(self):
        self.client.login(username="sql.auditor", password="auditorpassword")
        response = self.client.post(
            self.url, {"query_key": "employee_risk", "export": "csv"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("employee_risk.csv", response["Content-Disposition"])
        self.assertIn("username", response.content.decode("utf-8"))
