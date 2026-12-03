from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

# Спільні валідатори (лабораторна робота 5, властивість Consistency).
PERCENT_VALIDATORS = [MinValueValidator(0.0), MaxValueValidator(100.0)]
PIN_VALIDATOR = RegexValidator(
    regex=r"^\d{4,10}$",
    message="The PIN must consist of 4 to 10 digits.",
)


class VersionedModel(models.Model):
    """Номер версії запису для оптимістичного блокування (Isolation).

    Форма редагування пам'ятає версію, з якою запис було відкрито. Під час
    збереження версія звіряється і збільшується одним оператором UPDATE, тож
    дві паралельні правки одного запису не можуть мовчки затерти одна одну.
    """

    version = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        abstract = True


class CustomUser(VersionedModel, AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        AUDITOR = "AUDITOR", "Security Auditor"
        TECHNICIAN = "TECHNICIAN", "Technician"
        EMPLOYEE = "EMPLOYEE", "Employee"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
    )
    position = models.CharField(max_length=255, blank=True)
    department = models.CharField(max_length=255, blank=True)
    pin_code = models.CharField(
        max_length=10, blank=True, default="1234", validators=[PIN_VALIDATOR]
    )

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.first_name} {self.last_name})"

    def get_absolute_url(self):
        return reverse("verification:employee-detail", kwargs={"pk": self.pk})

    # --- ролі: єдине місце, де описано, хто що може ------------------------
    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_auditor_role(self):
        return self.role == self.Role.AUDITOR

    @property
    def is_technician_role(self):
        return self.role == self.Role.TECHNICIAN

    @property
    def can_audit(self):
        """Журнал подій та аналітика: аудитор і адміністратор."""
        return self.is_admin_role or self.is_auditor_role

    @property
    def can_service_equipment(self):
        """Калібрування та редагування сенсорів: технік і адміністратор."""
        return self.is_admin_role or self.is_technician_role

    @property
    def can_view_all_biometrics(self):
        """Чужі біометричні дані бачать лише адміністратор та аудитор."""
        return self.can_audit

    @classmethod
    def active_admins(cls):
        return cls.objects.filter(is_active=True).filter(
            Q(role=cls.Role.ADMIN) | Q(is_superuser=True)
        )

    def is_last_active_admin(self):
        """True, якщо після зникнення цього запису адміністраторів не лишиться."""
        return (
            self.is_active
            and self.is_admin_role
            and not self.active_admins().exclude(pk=self.pk).exists()
        )


class BiometricProfile(VersionedModel):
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
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["ACTIVE", "BLOCKED", "PENDING"]),
                name="profile_status_is_known",
            ),
        ]

    def __str__(self):
        return f"{self.profile_code} - {self.user.username} ({self.status})"

    def get_absolute_url(self):
        return reverse("verification:biometric-profile-detail", kwargs={"pk": self.pk})


class BiometricTemplate(VersionedModel):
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
    quality_score = models.FloatField(default=95.0, validators=PERCENT_VALIDATORS)

    class Meta:
        ordering = ["template_code"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quality_score__gte=0) & Q(quality_score__lte=100),
                name="template_quality_between_0_and_100",
                violation_error_message="Quality score must be between 0 and 100.",
            ),
            models.UniqueConstraint(
                fields=["profile", "biometry_type"],
                name="one_template_per_type_in_profile",
                violation_error_message=(
                    "This profile already has a template of this biometry type."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.template_code} ({self.biometry_type})"

    def get_absolute_url(self):
        return reverse("verification:biometric-template-detail", kwargs={"pk": self.pk})


class AccessPoint(VersionedModel):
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
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["ACTIVE", "MAINTENANCE", "BLOCKED"]),
                name="access_point_status_is_known",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.location})"

    def get_absolute_url(self):
        return reverse("verification:access-point-detail", kwargs={"pk": self.pk})


class SensorDevice(VersionedModel):
    class SensorType(models.TextChoices):
        FACE_CAMERA = "FACE_CAMERA", "3D Face Camera"
        FINGERPRINT = "FINGERPRINT", "Fingerprint Scanner"
        IRIS_SCANNER = "IRIS_SCANNER", "Iris Scanner"

    # Який тип біометричного шаблону зчитує сенсор кожного типу.
    BIOMETRY_BY_SENSOR = {
        "FACE_CAMERA": "FACE",
        "FINGERPRINT": "FINGERPRINT",
        "IRIS_SCANNER": "IRIS",
    }

    access_point = models.ForeignKey(
        AccessPoint, on_delete=models.CASCADE, related_name="sensors"
    )
    sensor_code = models.CharField(max_length=50, unique=True)
    sensor_type = models.CharField(
        max_length=30, choices=SensorType.choices, default=SensorType.FACE_CAMERA
    )
    resolution = models.PositiveIntegerField(
        default=500,
        validators=[MinValueValidator(100), MaxValueValidator(10000)],
        help_text="Optical resolution of the sensor, dpi (100 - 10000).",
    )
    is_online = models.BooleanField(default=True)
    last_calibrated_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["sensor_code"]
        constraints = [
            models.CheckConstraint(
                condition=Q(resolution__gte=100) & Q(resolution__lte=10000),
                name="sensor_resolution_between_100_and_10000",
                violation_error_message="Resolution must be between 100 and 10000 dpi.",
            ),
        ]

    def __str__(self):
        return f"{self.sensor_code} ({self.sensor_type})"

    def get_absolute_url(self):
        return reverse("verification:sensor-device-detail", kwargs={"pk": self.pk})

    @property
    def biometry_type(self):
        return self.BIOMETRY_BY_SENSOR[self.sensor_type]


class VerificationEvent(VersionedModel):
    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Access granted"
        SUCCESS_PIN = "SUCCESS_PIN", "Access granted after PIN check"
        REJECTED_LOW_MATCH = "REJECTED_LOW_MATCH", "Rejected: low match score"
        REJECTED_WRONG_PIN = "REJECTED_WRONG_PIN", "Rejected: wrong PIN"
        REJECTED_SENSOR_OFFLINE = "REJECTED_SENSOR_OFFLINE", "Rejected: sensor is offline"
        REJECTED_POINT_CLOSED = "REJECTED_POINT_CLOSED", "Rejected: access point is closed"
        REJECTED_NO_PROFILE = "REJECTED_NO_PROFILE", "Rejected: no biometric profile"
        REJECTED_PROFILE_INACTIVE = "REJECTED_PROFILE_INACTIVE", "Rejected: profile is not active"
        REJECTED_NO_TEMPLATE = "REJECTED_NO_TEMPLATE", "Rejected: no template of this type"
        CANCELLED_LOW_QUALITY = "CANCELLED_LOW_QUALITY", "Cancelled: scan quality too low"

    SUCCESS_STATUSES = (Status.SUCCESS, Status.SUCCESS_PIN)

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
    match_score = models.FloatField(default=0.0, validators=PERCENT_VALIDATORS)
    status = models.CharField(
        max_length=50, choices=Status.choices, default=Status.SUCCESS
    )

    class Meta:
        ordering = ["-timestamp"]
        constraints = [
            models.CheckConstraint(
                condition=Q(match_score__gte=0) & Q(match_score__lte=100),
                name="event_match_score_between_0_and_100",
                violation_error_message="Match score must be between 0 and 100.",
            ),
            models.CheckConstraint(
                condition=(
                    Q(success=True, status__in=["SUCCESS", "SUCCESS_PIN"])
                    | (Q(success=False) & ~Q(status__in=["SUCCESS", "SUCCESS_PIN"]))
                ),
                name="event_success_matches_status",
                violation_error_message=(
                    "The 'success' flag contradicts the status of the event."
                ),
            ),
        ]

    def __str__(self):
        outcome = "Success" if self.success else "Denied"
        return f"{self.event_code} - {self.user} ({outcome})"

    def get_absolute_url(self):
        return reverse("verification:verification-event-detail", kwargs={"pk": self.pk})

    def clean(self):
        """Правила, які не виразити одним обмеженням стовпця."""
        super().clean()
        errors = {}
        if (
            self.sensor_id
            and self.access_point_id
            and self.sensor.access_point_id != self.access_point_id
        ):
            errors["sensor"] = (
                "The selected sensor is not installed at the selected access point."
            )
        if self.success != (self.status in self.SUCCESS_STATUSES):
            errors["status"] = (
                "A successful event must have a SUCCESS status and a denied one "
                "must not."
            )
        if errors:
            raise ValidationError(errors)


class SystemSettings(VersionedModel):
    """Налаштування системи - єдиний рядок таблиці (прецедент адміністратора).

    Пороги беруться з діаграм діяльності та станів лабораторної роботи 1:
    збіг >= 95 % - доступ надано, 80-94 % - додаткова перевірка PIN-кодом,
    < 80 % - відмова.
    """

    SINGLETON_PK = 1

    approve_threshold = models.FloatField(
        default=95.0,
        validators=PERCENT_VALIDATORS,
        help_text="Match score (%) from which access is granted at once.",
    )
    pin_threshold = models.FloatField(
        default=80.0,
        validators=PERCENT_VALIDATORS,
        help_text="Match score (%) from which the PIN check is offered; below it access is denied.",
    )
    min_scan_quality = models.FloatField(
        default=70.0,
        validators=PERCENT_VALIDATORS,
        help_text="Minimum quality (%) of a scan; a worse scan has to be repeated.",
    )
    max_scan_attempts = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="How many low-quality scans are allowed before the session is cancelled.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "system settings"
        verbose_name_plural = "system settings"
        constraints = [
            models.CheckConstraint(
                condition=Q(pk=1),
                name="settings_single_row",
            ),
            models.CheckConstraint(
                condition=Q(pin_threshold__lt=F("approve_threshold")),
                name="settings_pin_below_approve_threshold",
                violation_error_message=(
                    "The PIN threshold must be lower than the approval threshold."
                ),
            ),
            models.CheckConstraint(
                condition=(
                    Q(approve_threshold__gte=0) & Q(approve_threshold__lte=100)
                    & Q(pin_threshold__gte=0) & Q(pin_threshold__lte=100)
                    & Q(min_scan_quality__gte=0) & Q(min_scan_quality__lte=100)
                ),
                name="settings_percentages_between_0_and_100",
            ),
            models.CheckConstraint(
                condition=Q(max_scan_attempts__gte=1) & Q(max_scan_attempts__lte=10),
                name="settings_attempts_between_1_and_10",
            ),
        ]

    def __str__(self):
        return "System settings"

    def save(self, *args, **kwargs):
        self.pk = self.SINGLETON_PK
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=cls.SINGLETON_PK)
        return obj


class BenchmarkRun(models.Model):
    """Один рядок таблиці результатів вимірювання (лабораторна робота 6).

    Рядки одного запуску вимірювань мають спільний ``batch``. Зберігаються в
    робочій базі, а не в базах вимірювань: це результат роботи застосунку.
    """

    class Strategy(models.TextChoices):
        SEQUENTIAL = "SEQUENTIAL", "Sequential"
        THREADS = "THREADS", "Threads (threading.Thread)"
        TASKS = "TASKS", "Task pool (ThreadPoolExecutor)"
        PROCESSES = "PROCESSES", "Processes (ProcessPoolExecutor)"

    batch = models.CharField(max_length=32, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    dataset = models.CharField(max_length=30)
    rows = models.PositiveIntegerField()
    strategy = models.CharField(max_length=20, choices=Strategy.choices)
    workers = models.PositiveSmallIntegerField(default=1)
    repeats = models.PositiveSmallIntegerField(default=1)
    median_ms = models.FloatField()
    best_ms = models.FloatField()
    startup_ms = models.FloatField(default=0.0)
    speedup = models.FloatField(default=1.0)
    identical = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(median_ms__gte=0) & Q(best_ms__gte=0) & Q(startup_ms__gte=0),
                name="benchmark_times_not_negative",
            ),
            models.CheckConstraint(
                condition=Q(workers__gte=1), name="benchmark_at_least_one_worker"
            ),
        ]

    def __str__(self):
        return f"{self.dataset}: {self.strategy} x{self.workers} - {self.median_ms:.1f} ms"
