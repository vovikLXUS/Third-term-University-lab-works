from django.urls import path

from .views import (
    DoctorCreateView,
    DoctorDeleteView,
    DoctorDetailView,
    DoctorListView,
    DoctorUpdateView,
    OperationCreateView,
    OperationDeleteView,
    OperationDetailView,
    OperationListView,
    OperationUpdateView,
    PatientCreateView,
    PatientDeleteView,
    PatientDetailView,
    PatientListView,
    PatientUpdateView,
    TreatmentCreateView,
    TreatmentDeleteView,
    TreatmentDetailView,
    TreatmentListView,
    TreatmentUpdateView,
    index,
)

app_name = "hospital"

urlpatterns = [
    path("", index, name="index"),
    # Лікарі (таблиця Doctors)
    path("doctors/", DoctorListView.as_view(), name="doctor-list"),
    path("doctors/create/", DoctorCreateView.as_view(), name="doctor-create"),
    path("doctors/<int:pk>/", DoctorDetailView.as_view(), name="doctor-detail"),
    path("doctors/<int:pk>/update/", DoctorUpdateView.as_view(), name="doctor-update"),
    path("doctors/<int:pk>/delete/", DoctorDeleteView.as_view(), name="doctor-delete"),
    # Пацієнти (таблиця Patients)
    path("patients/", PatientListView.as_view(), name="patient-list"),
    path("patients/create/", PatientCreateView.as_view(), name="patient-create"),
    path("patients/<int:pk>/", PatientDetailView.as_view(), name="patient-detail"),
    path("patients/<int:pk>/update/", PatientUpdateView.as_view(), name="patient-update"),
    path("patients/<int:pk>/delete/", PatientDeleteView.as_view(), name="patient-delete"),
    # Лікування (таблиця Treatments)
    path("treatments/", TreatmentListView.as_view(), name="treatment-list"),
    path("treatments/create/", TreatmentCreateView.as_view(), name="treatment-create"),
    path("treatments/<int:pk>/", TreatmentDetailView.as_view(), name="treatment-detail"),
    path("treatments/<int:pk>/update/", TreatmentUpdateView.as_view(), name="treatment-update"),
    path("treatments/<int:pk>/delete/", TreatmentDeleteView.as_view(), name="treatment-delete"),
    # Операції (таблиця Operations)
    path("operations/", OperationListView.as_view(), name="operation-list"),
    path("operations/create/", OperationCreateView.as_view(), name="operation-create"),
    path("operations/<int:pk>/", OperationDetailView.as_view(), name="operation-detail"),
    path("operations/<int:pk>/update/", OperationUpdateView.as_view(), name="operation-update"),
    path("operations/<int:pk>/delete/", OperationDeleteView.as_view(), name="operation-delete"),
]
