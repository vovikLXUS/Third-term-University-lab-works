"""Реєстрація моделей у стандартній адмінпанелі Django (/admin/)."""

from django.contrib import admin

from .models import Doctor, Operation, Patient, Treatment


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("id", "last_name", "first_name", "speciality", "title", "hospital_name")
    list_filter = ("speciality", "hospital_name")
    search_fields = ("last_name", "first_name", "speciality", "hospital_name")


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("id", "last_name", "first_name", "age", "gender", "city", "doctor")
    list_filter = ("gender", "city", "doctor")
    search_fields = ("last_name", "first_name", "city", "address")


@admin.register(Treatment)
class TreatmentAdmin(admin.ModelAdmin):
    list_display = ("id", "diagnosis", "treatment_type")
    list_filter = ("treatment_type",)
    search_fields = ("diagnosis", "treatment_type")


@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ("id", "operation_name", "operation_date", "doctor", "patient", "result")
    list_filter = ("operation_date", "doctor")
    search_fields = ("operation_name", "result", "doctor__last_name", "patient__last_name")
    date_hierarchy = "operation_date"
