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


class EmployeeCreationForm(UserCreationForm):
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


class EmployeeUpdateForm(forms.ModelForm):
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


class EmployeeAdminUpdateForm(forms.ModelForm):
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


class BiometricProfileForm(forms.ModelForm):
    class Meta:
        model = BiometricProfile
        fields = ("user", "profile_code", "status")


class BiometricTemplateForm(forms.ModelForm):
    class Meta:
        model = BiometricTemplate
        fields = (
            "profile",
            "template_code",
            "biometry_type",
            "template_data",
            "quality_score",
        )


class AccessPointForm(forms.ModelForm):
    class Meta:
        model = AccessPoint
        fields = ("point_code", "name", "location", "status")


class SensorDeviceForm(forms.ModelForm):
    class Meta:
        model = SensorDevice
        fields = ("access_point", "sensor_code", "sensor_type", "is_online")


# Search forms (matching taxi service search pattern)
class EmployeeSearchForm(forms.Form):
    username = forms.CharField(
        max_length=255,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by username...", "class": "form-control"}
        ),
    )


class BiometricProfileSearchForm(forms.Form):
    profile_code = forms.CharField(
        max_length=50,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by profile code...", "class": "form-control"}
        ),
    )


class BiometricTemplateSearchForm(forms.Form):
    template_code = forms.CharField(
        max_length=50,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by template code...", "class": "form-control"}
        ),
    )


class AccessPointSearchForm(forms.Form):
    name = forms.CharField(
        max_length=255,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by name or code...", "class": "form-control"}
        ),
    )


class SensorDeviceSearchForm(forms.Form):
    sensor_code = forms.CharField(
        max_length=50,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by sensor code...", "class": "form-control"}
        ),
    )


class VerificationEventSearchForm(forms.Form):
    event_code = forms.CharField(
        max_length=60,
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={"placeholder": "Search by event code...", "class": "form-control"}
        ),
    )
