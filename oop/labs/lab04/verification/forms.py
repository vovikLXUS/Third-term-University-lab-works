from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import (
    CustomUser,
    BiometricProfile,
    BiometricTemplate,
    AccessPoint,
    SensorDevice,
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


class EmployeeUpdateForm(StyledFormMixin, forms.ModelForm):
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


class EmployeeAdminUpdateForm(StyledFormMixin, forms.ModelForm):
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


class BiometricProfileForm(StyledFormMixin, forms.ModelForm):
    placeholders = {"profile_code": "BP-1001"}

    class Meta:
        model = BiometricProfile
        fields = ("user", "profile_code", "status")


class BiometricTemplateForm(StyledFormMixin, forms.ModelForm):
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


class AccessPointForm(StyledFormMixin, forms.ModelForm):
    placeholders = {
        "point_code": "AP-MAIN-01",
        "name": "Main Entrance Turnstile",
        "location": "Central Lobby, 1st Floor",
    }

    class Meta:
        model = AccessPoint
        fields = ("point_code", "name", "location", "status")


class SensorDeviceForm(StyledFormMixin, forms.ModelForm):
    placeholders = {"sensor_code": "SN-CAM-01"}

    class Meta:
        model = SensorDevice
        fields = ("access_point", "sensor_code", "sensor_type", "is_online")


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


class VerificationEventForm(StyledFormMixin, forms.ModelForm):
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
