import os

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from .models import (
    CustomUser,
    BiometricProfile,
    BiometricTemplate,
    AccessPoint,
    SensorDevice,
    SystemSettings,
    VerificationEvent,
)


class StyledFormMixin:
    """Надає всім віджетам форми однаковий вигляд (лабораторна робота 4).

    Замість того щоб прописувати CSS-класи в кожному полі окремо, клас
    проходить полями форми і додає відповідний клас Bootstrap: ``form-select``
    для списків, ``form-check-input`` для прапорців і ``form-control`` для
    решти. Словник ``placeholders`` задає підказки в порожніх полях.
    """

    placeholders = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            elif isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            else:
                css = "form-control"
            widget.attrs["class"] = (
                widget.attrs.get("class", "") + " " + css
            ).strip()
            hint = self.placeholders.get(name)
            if hint and not isinstance(widget, (forms.Select, forms.CheckboxInput)):
                widget.attrs.setdefault("placeholder", hint)


class VersionedFormMixin:
    """Приховане поле з версією запису для оптимістичного блокування (ЛР 5).

    Форма запам'ятовує версію, з якою запис було відкрито на редагування;
    ``OptimisticLockMixin`` у views.py звіряє її під час збереження.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["version"] = forms.IntegerField(
            widget=forms.HiddenInput, required=False, min_value=0
        )
        if self.instance is not None and self.instance.pk:
            self.initial["version"] = self.instance.version


class EmployeeCreationForm(StyledFormMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "position",
            "department",
            "pin_code",
        )


class EmployeeUpdateForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = (
            "first_name",
            "last_name",
            "email",
            "position",
            "department",
            "pin_code",
        )


class EmployeeAdminUpdateForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "position",
            "department",
            "pin_code",
            "is_active",
        )

    def clean(self):
        """Система не повинна лишитися без жодного активного адміністратора."""
        cleaned = super().clean()
        if self.instance.pk:
            current = CustomUser.objects.get(pk=self.instance.pk)
            stays_admin = cleaned.get("is_active") and (
                cleaned.get("role") == CustomUser.Role.ADMIN or current.is_superuser
            )
            if current.is_last_active_admin() and not stays_admin:
                raise forms.ValidationError(
                    "This is the last active administrator: the role cannot be "
                    "changed and the account cannot be deactivated."
                )
        return cleaned


class BiometricProfileForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    placeholders = {"profile_code": "BP-1001"}

    class Meta:
        model = BiometricProfile
        fields = ("user", "profile_code", "status")


class BiometricTemplateForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    placeholders = {
        "template_code": "BT-1001-FACE",
        "template_data": "Biometric feature vector",
        "quality_score": "0 - 100",
    }

    class Meta:
        model = BiometricTemplate
        fields = (
            "profile",
            "template_code",
            "biometry_type",
            "template_data",
            "quality_score",
        )


class AccessPointForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    placeholders = {
        "point_code": "AP-MAIN-01",
        "name": "Main Entrance Turnstile",
        "location": "Central Lobby, 1st Floor",
    }

    class Meta:
        model = AccessPoint
        fields = ("point_code", "name", "location", "status")


class SensorDeviceForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    placeholders = {"sensor_code": "SN-CAM-01"}

    class Meta:
        model = SensorDevice
        fields = ("access_point", "sensor_code", "sensor_type", "resolution", "is_online")


class SensorServiceForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    """Форма техніка: лише робочі параметри сенсора, без переміщення і коду."""

    class Meta:
        model = SensorDevice
        fields = ("resolution", "is_online")


# Search forms (matching taxi service search pattern)
class EmployeeSearchForm(StyledFormMixin, forms.Form):
    username = forms.CharField(
        max_length=255,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by username...", "class": "form-control"}
        ),
    )


class BiometricProfileSearchForm(StyledFormMixin, forms.Form):
    profile_code = forms.CharField(
        max_length=50,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by profile code...", "class": "form-control"}
        ),
    )


class BiometricTemplateSearchForm(StyledFormMixin, forms.Form):
    template_code = forms.CharField(
        max_length=50,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by template code...", "class": "form-control"}
        ),
    )


class AccessPointSearchForm(StyledFormMixin, forms.Form):
    name = forms.CharField(
        max_length=255,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by name or code...", "class": "form-control"}
        ),
    )


class SensorDeviceSearchForm(StyledFormMixin, forms.Form):
    sensor_code = forms.CharField(
        max_length=50,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by sensor code...", "class": "form-control"}
        ),
    )


class VerificationEventForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    placeholders = {
        "event_code": "EV-2026-0001",
        "match_score": "0 - 100",
        "status": "SUCCESS / REJECTED_LOW_MATCH",
    }

    class Meta:
        model = VerificationEvent
        fields = (
            "event_code",
            "user",
            "access_point",
            "sensor",
            "success",
            "match_score",
            "status",
        )


class VerificationEventSearchForm(StyledFormMixin, forms.Form):
    event_code = forms.CharField(
        max_length=60,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by event code...", "class": "form-control"}
        ),
    )


# ---------------------------------------------------------------------------
# Лабораторна робота 5: процес верифікації, реєстрація, біодані, налаштування
# ---------------------------------------------------------------------------
PERCENT_ATTRS = {"min": 0, "max": 100, "step": "0.1"}


class SensorChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, sensor):
        state = "" if sensor.is_online else " [offline]"
        return (
            f"{sensor.access_point.name} - {sensor.sensor_code} "
            f"({sensor.get_sensor_type_display()}){state}"
        )


class VerificationStartForm(StyledFormMixin, forms.Form):
    """Запит на доступ. Два останні поля імітують показники сенсора."""

    sensor = SensorChoiceField(
        queryset=SensorDevice.objects.select_related("access_point").order_by(
            "access_point__name", "sensor_code"
        ),
        label="Access point and sensor",
        empty_label="Select a sensor...",
    )
    scan_quality = forms.FloatField(
        min_value=0, max_value=100, initial=90,
        label="Scan quality, % (simulated sensor reading)",
        widget=forms.NumberInput(attrs=PERCENT_ATTRS),
    )
    match_score = forms.FloatField(
        min_value=0, max_value=100, initial=97,
        label="Match score, % (simulated comparison result)",
        widget=forms.NumberInput(attrs=PERCENT_ATTRS),
    )


class PinForm(StyledFormMixin, forms.Form):
    pin = forms.CharField(
        max_length=10,
        label="Backup PIN",
        widget=forms.PasswordInput(attrs={"autocomplete": "off", "inputmode": "numeric"}),
    )


class BiometricSampleMixin(forms.Form):
    """Поля "сканування біометрії", спільні для реєстрації та оновлення біоданих."""

    biometry_type = forms.ChoiceField(
        choices=BiometricTemplate.BiometryType.choices, label="Biometry type"
    )
    sample = forms.CharField(
        max_length=500,
        label="Biometric sample (simulated scan)",
        help_text="Only the SHA-256 digest of the sample is stored.",
    )
    scan_quality = forms.FloatField(
        min_value=0, max_value=100, initial=90,
        label="Scan quality, % (simulated sensor reading)",
        widget=forms.NumberInput(attrs=PERCENT_ATTRS),
    )


class GuestRegistrationForm(StyledFormMixin, BiometricSampleMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "position",
            "department",
            "pin_code",
        )


class EnrolTemplateForm(StyledFormMixin, BiometricSampleMixin):
    pass


class SystemSettingsForm(VersionedFormMixin, StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = (
            "approve_threshold",
            "pin_threshold",
            "min_scan_quality",
            "max_scan_attempts",
        )


# ---------------------------------------------------------------------------
# Лабораторна робота 6: параметри вимірювання паралельного виконання
# ---------------------------------------------------------------------------
class BenchmarkForm(StyledFormMixin, forms.Form):
    MAX_WORKERS = 32

    dataset = forms.ChoiceField(label="Data set")
    workers = forms.CharField(
        label="Numbers of workers",
        help_text="Comma separated, for example: 2, 4, 8.",
    )
    repeats = forms.IntegerField(
        min_value=1, max_value=15, initial=5,
        label="Timed runs per strategy",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["dataset"].choices = list(settings.BENCH_DATABASES.items())
        cores = os.cpu_count() or 2
        counts = sorted({count for count in (2, 4, cores) if count <= cores})
        self.fields["workers"].initial = ", ".join(str(count) for count in counts)

    def clean_workers(self):
        raw = self.cleaned_data["workers"].replace(";", ",").split(",")
        try:
            counts = sorted({int(part) for part in raw if part.strip()})
        except ValueError:
            raise forms.ValidationError("Enter whole numbers separated by commas.")
        if not counts:
            raise forms.ValidationError("Enter at least one number of workers.")
        if counts[0] < 1 or counts[-1] > self.MAX_WORKERS:
            raise forms.ValidationError(
                f"Every number must be between 1 and {self.MAX_WORKERS}."
            )
        if len(counts) > 4:
            raise forms.ValidationError("Compare at most four numbers of workers at once.")
        return counts
