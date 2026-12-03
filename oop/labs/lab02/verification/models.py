from django.db import models
from django.contrib.auth.models import AbstractUser
from django.urls import reverse


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        AUDITOR = "AUDITOR", "Security Auditor"
        EMPLOYEE = "EMPLOYEE", "Employee"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
    )
    position = models.CharField(max_length=255, blank=True)
    department = models.CharField(max_length=255, blank=True)
    pin_code = models.CharField(max_length=10, blank=True, default="1234")

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.first_name} {self.last_name})"

    def get_absolute_url(self):
        return reverse("verification:employee-detail", kwargs={"pk": self.pk})


class BiometricProfile(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        BLOCKED = "BLOCKED", "Blocked"
        PENDING = "PENDING", "Pending"

    user = models.OneToOneField(
        CustomUser, on_delete=models.CASCADE, related_name="biometric_profile"
    )
    profile_code = models.CharField(max_length=50, unique=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["profile_code"]

    def __str__(self):
        return f"{self.profile_code} - {self.user.username} ({self.status})"

    def get_absolute_url(self):
        return reverse("verification:biometric-profile-detail", kwargs={"pk": self.pk})


class BiometricTemplate(models.Model):
    class BiometryType(models.TextChoices):
        FACE = "FACE", "Face Recognition"
        FINGERPRINT = "FINGERPRINT", "Fingerprint Scan"
        IRIS = "IRIS", "Iris Scan"

    profile = models.ForeignKey(
        BiometricProfile, on_delete=models.CASCADE, related_name="templates"
    )
    template_code = models.CharField(max_length=50, unique=True)
    biometry_type = models.CharField(
        max_length=30, choices=BiometryType.choices, default=BiometryType.FACE
    )
    template_data = models.TextField()
    quality_score = models.FloatField(default=95.0)

    class Meta:
        ordering = ["template_code"]

    def __str__(self):
        return f"{self.template_code} ({self.biometry_type})"

    def get_absolute_url(self):
        return reverse("verification:biometric-template-detail", kwargs={"pk": self.pk})


class AccessPoint(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        MAINTENANCE = "MAINTENANCE", "Under Maintenance"
        BLOCKED = "BLOCKED", "Blocked"

    point_code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.location})"

    def get_absolute_url(self):
        return reverse("verification:access-point-detail", kwargs={"pk": self.pk})


class SensorDevice(models.Model):
    class SensorType(models.TextChoices):
        FACE_CAMERA = "FACE_CAMERA", "3D Face Camera"
        FINGERPRINT = "FINGERPRINT", "Fingerprint Scanner"
        IRIS_SCANNER = "IRIS_SCANNER", "Iris Scanner"

    access_point = models.ForeignKey(
        AccessPoint, on_delete=models.CASCADE, related_name="sensors"
    )
    sensor_code = models.CharField(max_length=50, unique=True)
    sensor_type = models.CharField(
        max_length=30, choices=SensorType.choices, default=SensorType.FACE_CAMERA
    )
    is_online = models.BooleanField(default=True)

    class Meta:
        ordering = ["sensor_code"]

    def __str__(self):
        return f"{self.sensor_code} ({self.sensor_type})"

    def get_absolute_url(self):
        return reverse("verification:sensor-device-detail", kwargs={"pk": self.pk})


class VerificationEvent(models.Model):
    event_code = models.CharField(max_length=60, unique=True)
    user = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name="events"
    )
    access_point = models.ForeignKey(
        AccessPoint, on_delete=models.SET_NULL, null=True, related_name="events"
    )
    sensor = models.ForeignKey(
        SensorDevice, on_delete=models.SET_NULL, null=True, blank=True, related_name="events"
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    success = models.BooleanField(default=False)
    match_score = models.FloatField(default=0.0)
    status = models.CharField(max_length=50, default="SUCCESS")

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        outcome = "Success" if self.success else "Denied"
        return f"{self.event_code} - {self.user} ({outcome})"

    def get_absolute_url(self):
        return reverse("verification:verification-event-detail", kwargs={"pk": self.pk})
