from django.urls import path
from .views import (
    AccessPointCreateView,
    AccessPointDeleteView,
    AccessPointDetailView,
    AccessPointListView,
    AccessPointUpdateView,
    BiometricProfileCreateView,
    BiometricProfileDeleteView,
    BiometricProfileDetailView,
    BiometricProfileListView,
    BiometricProfileUpdateView,
    BiometricTemplateCreateView,
    BiometricTemplateDeleteView,
    BiometricTemplateDetailView,
    BiometricTemplateListView,
    BiometricTemplateUpdateView,
    EmployeeCreateView,
    EmployeeDeleteView,
    EmployeeDetailView,
    EmployeeListView,
    EmployeeUpdateView,
    SensorDeviceCreateView,
    SensorDeviceDeleteView,
    SensorDeviceDetailView,
    SensorDeviceListView,
    SensorDeviceUpdateView,
    VerificationEventCreateView,
    VerificationEventDeleteView,
    VerificationEventDetailView,
    VerificationEventListView,
    VerificationEventUpdateView,
    analytics,
    index,
)

app_name = "verification"

urlpatterns = [
    path("", index, name="index"),
    # Employees
    path("employees/", EmployeeListView.as_view(), name="employee-list"),
    path("employees/create/", EmployeeCreateView.as_view(), name="employee-create"),
    path("employees/<int:pk>/", EmployeeDetailView.as_view(), name="employee-detail"),
    path("employees/<int:pk>/update/", EmployeeUpdateView.as_view(), name="employee-update"),
    path("employees/<int:pk>/delete/", EmployeeDeleteView.as_view(), name="employee-delete"),
    # Biometric Profiles
    path("biometric-profiles/", BiometricProfileListView.as_view(), name="biometric-profile-list"),
    path("biometric-profiles/create/", BiometricProfileCreateView.as_view(), name="biometric-profile-create"),
    path("biometric-profiles/<int:pk>/", BiometricProfileDetailView.as_view(), name="biometric-profile-detail"),
    path("biometric-profiles/<int:pk>/update/", BiometricProfileUpdateView.as_view(), name="biometric-profile-update"),
    path("biometric-profiles/<int:pk>/delete/", BiometricProfileDeleteView.as_view(), name="biometric-profile-delete"),
    # Biometric Templates
    path("biometric-templates/", BiometricTemplateListView.as_view(), name="biometric-template-list"),
    path("biometric-templates/create/", BiometricTemplateCreateView.as_view(), name="biometric-template-create"),
    path("biometric-templates/<int:pk>/", BiometricTemplateDetailView.as_view(), name="biometric-template-detail"),
    path("biometric-templates/<int:pk>/update/", BiometricTemplateUpdateView.as_view(), name="biometric-template-update"),
    path("biometric-templates/<int:pk>/delete/", BiometricTemplateDeleteView.as_view(), name="biometric-template-delete"),
    # Access Points
    path("access-points/", AccessPointListView.as_view(), name="access-point-list"),
    path("access-points/create/", AccessPointCreateView.as_view(), name="access-point-create"),
    path("access-points/<int:pk>/", AccessPointDetailView.as_view(), name="access-point-detail"),
    path("access-points/<int:pk>/update/", AccessPointUpdateView.as_view(), name="access-point-update"),
    path("access-points/<int:pk>/delete/", AccessPointDeleteView.as_view(), name="access-point-delete"),
    # Sensor Devices
    path("sensor-devices/", SensorDeviceListView.as_view(), name="sensor-device-list"),
    path("sensor-devices/create/", SensorDeviceCreateView.as_view(), name="sensor-device-create"),
    path("sensor-devices/<int:pk>/", SensorDeviceDetailView.as_view(), name="sensor-device-detail"),
    path("sensor-devices/<int:pk>/update/", SensorDeviceUpdateView.as_view(), name="sensor-device-update"),
    path("sensor-devices/<int:pk>/delete/", SensorDeviceDeleteView.as_view(), name="sensor-device-delete"),
    # Verification Events (Audit Log) — full CRUD in Lab4
    path("verification-events/", VerificationEventListView.as_view(), name="verification-event-list"),
    path("verification-events/create/", VerificationEventCreateView.as_view(), name="verification-event-create"),
    path("verification-events/<int:pk>/", VerificationEventDetailView.as_view(), name="verification-event-detail"),
    path("verification-events/<int:pk>/update/", VerificationEventUpdateView.as_view(), name="verification-event-update"),
    path("verification-events/<int:pk>/delete/", VerificationEventDeleteView.as_view(), name="verification-event-delete"),
    # Analytics: the ORM queries of laboratory work 3
    path("analytics/", analytics, name="analytics"),
]
