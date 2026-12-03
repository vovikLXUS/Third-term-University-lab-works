"""Форми створення/редагування записів і форми пошуку (Bootstrap 5)."""

from django import forms

from .models import Doctor, Operation, Patient, Treatment

TEXT = {"class": "form-control"}
SELECT = {"class": "form-select"}


def search_widget(placeholder):
    return forms.TextInput(attrs={"class": "form-control", "placeholder": placeholder})


# ----------------------------------------------------------------- Лікарі
class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = (
            "last_name",
            "first_name",
            "middle_name",
            "speciality",
            "title",
            "hospital_name",
            "hospital_address",
        )
        widgets = {
            "last_name": forms.TextInput(attrs=TEXT),
            "first_name": forms.TextInput(attrs=TEXT),
            "middle_name": forms.TextInput(attrs=TEXT),
            "speciality": forms.TextInput(attrs=TEXT),
            "title": forms.TextInput(attrs=TEXT),
            "hospital_name": forms.TextInput(attrs=TEXT),
            "hospital_address": forms.TextInput(attrs=TEXT),
        }


class DoctorSearchForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="",
        widget=search_widget("Прізвище, спеціальність або лікарня"),
    )


# --------------------------------------------------------------- Пацієнти
class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = (
            "last_name",
            "first_name",
            "middle_name",
            "address",
            "city",
            "age",
            "gender",
            "doctor",
        )
        widgets = {
            "last_name": forms.TextInput(attrs=TEXT),
            "first_name": forms.TextInput(attrs=TEXT),
            "middle_name": forms.TextInput(attrs=TEXT),
            "address": forms.TextInput(attrs=TEXT),
            "city": forms.TextInput(attrs=TEXT),
            "age": forms.NumberInput(attrs={**TEXT, "min": 0, "max": 125}),
            "gender": forms.Select(attrs=SELECT),
            "doctor": forms.Select(attrs=SELECT),
        }
        help_texts = {"age": "Від 0 до 125 років (обмеження CHECK у базі даних)."}


class PatientSearchForm(forms.Form):
    q = forms.CharField(
        required=False, label="", widget=search_widget("Прізвище, ім'я або місто")
    )


# ------------------------------------------------------------- Лікування
class TreatmentForm(forms.ModelForm):
    class Meta:
        model = Treatment
        fields = ("diagnosis", "treatment_type")
        widgets = {
            "diagnosis": forms.TextInput(attrs=TEXT),
            "treatment_type": forms.TextInput(attrs=TEXT),
        }


class TreatmentSearchForm(forms.Form):
    q = forms.CharField(
        required=False, label="", widget=search_widget("Діагноз або вид лікування")
    )


# --------------------------------------------------------------- Операції
class OperationForm(forms.ModelForm):
    class Meta:
        model = Operation
        fields = ("operation_name", "doctor", "patient", "operation_date", "result")
        widgets = {
            "operation_name": forms.TextInput(attrs=TEXT),
            "doctor": forms.Select(attrs=SELECT),
            "patient": forms.Select(attrs=SELECT),
            "operation_date": forms.DateInput(attrs={**TEXT, "type": "date"}),
            "result": forms.TextInput(attrs=TEXT),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["doctor"].queryset = Doctor.objects.all()
        self.fields["patient"].queryset = Patient.objects.select_related("doctor")


class OperationSearchForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="",
        widget=search_widget("Назва операції, результат або прізвище"),
    )
