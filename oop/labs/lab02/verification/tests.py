from django.test import TestCase, Client
from django.urls import reverse
from verification.models import (
    CustomUser,
    BiometricProfile,
    BiometricTemplate,
    AccessPoint,
    SensorDevice,
    VerificationEvent,
)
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
