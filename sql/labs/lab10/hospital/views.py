"""
Подання (views) для CRUD-операцій над моделями лікарні.

Для кожної з чотирьох таблиць реалізовано повний набір операцій:
    список (Read)  -> ...ListView       з пошуком і пагінацією
    картка (Read)  -> ...DetailView
    створення (Create) -> ...CreateView
    редагування (Update) -> ...UpdateView
    видалення (Delete) -> ...DeleteView
Запити до бази виконує Django ORM (SELECT, INSERT, UPDATE, DELETE);
сама база — db.sqlite3, створена міграціями за моделями hospital/models.py.
"""

from django.contrib import messages
from django.db.models import Count, Max, Min, ProtectedError, Q
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views import generic

from .forms import (
    DoctorForm,
    DoctorSearchForm,
    OperationForm,
    OperationSearchForm,
    PatientForm,
    PatientSearchForm,
    TreatmentForm,
    TreatmentSearchForm,
)
from .models import Doctor, Operation, Patient, Treatment


# ----------------------------------------------------------------- базові класи
class SearchListView(generic.ListView):
    """Список записів з однією пошуковою стрічкою (параметр ?q=) і пагінацією."""

    paginate_by = 10
    search_form_class = None
    search_fields = ()

    def get_search_query(self):
        return self.request.GET.get("q", "").strip()

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.get_search_query()
        if query:
            condition = Q()
            for field in self.search_fields:
                condition |= Q(**{f"{field}__icontains": query})
            queryset = queryset.filter(condition)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.get_search_query()
        context["search_form"] = self.search_form_class(initial={"q": query})
        context["search_query"] = query
        context["total_count"] = self.get_queryset().count()
        return context


class CreatedMessageMixin:
    success_message = "Запис створено."

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"{self.success_message} (ID {self.object.pk})")
        return response


class UpdatedMessageMixin:
    success_message = "Зміни збережено."

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"{self.success_message} (ID {self.object.pk})")
        return response


class ProtectedDeleteMixin:
    """
    Видалення із захистом посилань. Зовнішні ключі моделей оголошено з
    on_delete=PROTECT, тому запис, на який посилаються інші таблиці,
    видалити не можна — замість помилки сервера користувач бачить
    зрозуміле повідомлення.
    """

    success_message = "Запис видалено."

    def form_valid(self, form):
        obj = self.get_object()
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                f"Неможливо видалити «{obj}»: на цей запис посилаються інші таблиці "
                f"бази даних. Спочатку видаліть або перепризначте пов'язані записи.",
            )
            return self.get(self.request, *self.args, **self.kwargs)
        messages.success(self.request, f"{self.success_message} (ID {obj.pk})")
        return response


# --------------------------------------------------------------------- головна
def index(request):
    """Головна сторінка: зведена статистика по всіх таблицях бази."""
    operations = Operation.objects.aggregate(
        total=Count("id"), first=Min("operation_date"), last=Max("operation_date")
    )
    top_doctors = (
        Doctor.objects.annotate(
            operation_count=Count("operations", distinct=True),
            patient_count=Count("patients", distinct=True),
        )
        .filter(Q(operation_count__gt=0) | Q(patient_count__gt=0))
        .order_by("-operation_count", "-patient_count", "last_name")[:5]
    )
    latest_operations = Operation.objects.select_related("doctor", "patient")[:5]

    context = {
        "num_doctors": Doctor.objects.count(),
        "num_patients": Patient.objects.count(),
        "num_treatments": Treatment.objects.count(),
        "num_operations": operations["total"],
        "first_operation": operations["first"],
        "last_operation": operations["last"],
        "top_doctors": top_doctors,
        "latest_operations": latest_operations,
    }
    return render(request, "hospital/index.html", context=context)


# ---------------------------------------------------------------------- лікарі
class DoctorListView(SearchListView):
    model = Doctor
    template_name = "hospital/doctor_list.html"
    context_object_name = "doctor_list"
    search_form_class = DoctorSearchForm
    search_fields = ("last_name", "first_name", "speciality", "hospital_name", "title")

    def get_queryset(self):
        # кількість пацієнтів і операцій кожного лікаря — одним запитом (GROUP BY);
        # сортування задаємо явно, бо з агрегацією Django не вважає набір упорядкованим
        return (
            super()
            .get_queryset()
            .annotate(
                patient_count=Count("patients", distinct=True),
                operation_count=Count("operations", distinct=True),
            )
            .order_by("last_name", "first_name")
        )


class DoctorDetailView(generic.DetailView):
    model = Doctor
    template_name = "hospital/doctor_detail.html"
    context_object_name = "doctor"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["patients"] = self.object.patients.all()
        context["operations"] = self.object.operations.select_related("patient")
        return context


class DoctorCreateView(CreatedMessageMixin, generic.CreateView):
    model = Doctor
    form_class = DoctorForm
    template_name = "hospital/doctor_form.html"
    success_url = reverse_lazy("hospital:doctor-list")
    success_message = "Лікаря додано."


class DoctorUpdateView(UpdatedMessageMixin, generic.UpdateView):
    model = Doctor
    form_class = DoctorForm
    template_name = "hospital/doctor_form.html"
    success_url = reverse_lazy("hospital:doctor-list")
    success_message = "Дані лікаря оновлено."


class DoctorDeleteView(ProtectedDeleteMixin, generic.DeleteView):
    model = Doctor
    template_name = "hospital/doctor_confirm_delete.html"
    success_url = reverse_lazy("hospital:doctor-list")
    context_object_name = "doctor"
    success_message = "Лікаря видалено."


# -------------------------------------------------------------------- пацієнти
class PatientListView(SearchListView):
    model = Patient
    queryset = Patient.objects.select_related("doctor")
    template_name = "hospital/patient_list.html"
    context_object_name = "patient_list"
    search_form_class = PatientSearchForm
    search_fields = ("last_name", "first_name", "city", "address", "doctor__last_name")


class PatientDetailView(generic.DetailView):
    model = Patient
    queryset = Patient.objects.select_related("doctor")
    template_name = "hospital/patient_detail.html"
    context_object_name = "patient"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["operations"] = self.object.operations.select_related("doctor")
        return context


class PatientCreateView(CreatedMessageMixin, generic.CreateView):
    model = Patient
    form_class = PatientForm
    template_name = "hospital/patient_form.html"
    success_url = reverse_lazy("hospital:patient-list")
    success_message = "Пацієнта додано."


class PatientUpdateView(UpdatedMessageMixin, generic.UpdateView):
    model = Patient
    form_class = PatientForm
    template_name = "hospital/patient_form.html"
    success_url = reverse_lazy("hospital:patient-list")
    success_message = "Дані пацієнта оновлено."


class PatientDeleteView(ProtectedDeleteMixin, generic.DeleteView):
    model = Patient
    template_name = "hospital/patient_confirm_delete.html"
    success_url = reverse_lazy("hospital:patient-list")
    context_object_name = "patient"
    success_message = "Пацієнта видалено."


# ------------------------------------------------------------------- лікування
class TreatmentListView(SearchListView):
    model = Treatment
    template_name = "hospital/treatment_list.html"
    context_object_name = "treatment_list"
    search_form_class = TreatmentSearchForm
    search_fields = ("diagnosis", "treatment_type")


class TreatmentDetailView(generic.DetailView):
    model = Treatment
    template_name = "hospital/treatment_detail.html"
    context_object_name = "treatment"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # інші види лікування того самого діагнозу
        context["same_diagnosis"] = Treatment.objects.filter(
            diagnosis=self.object.diagnosis
        ).exclude(pk=self.object.pk)
        return context


class TreatmentCreateView(CreatedMessageMixin, generic.CreateView):
    model = Treatment
    form_class = TreatmentForm
    template_name = "hospital/treatment_form.html"
    success_url = reverse_lazy("hospital:treatment-list")
    success_message = "Вид лікування додано."


class TreatmentUpdateView(UpdatedMessageMixin, generic.UpdateView):
    model = Treatment
    form_class = TreatmentForm
    template_name = "hospital/treatment_form.html"
    success_url = reverse_lazy("hospital:treatment-list")
    success_message = "Вид лікування оновлено."


class TreatmentDeleteView(ProtectedDeleteMixin, generic.DeleteView):
    model = Treatment
    template_name = "hospital/treatment_confirm_delete.html"
    success_url = reverse_lazy("hospital:treatment-list")
    context_object_name = "treatment"
    success_message = "Вид лікування видалено."


# -------------------------------------------------------------------- операції
class OperationListView(SearchListView):
    model = Operation
    queryset = Operation.objects.select_related("doctor", "patient")
    template_name = "hospital/operation_list.html"
    context_object_name = "operation_list"
    search_form_class = OperationSearchForm
    search_fields = (
        "operation_name",
        "result",
        "doctor__last_name",
        "patient__last_name",
    )


class OperationDetailView(generic.DetailView):
    model = Operation
    queryset = Operation.objects.select_related("doctor", "patient")
    template_name = "hospital/operation_detail.html"
    context_object_name = "operation"


class OperationCreateView(CreatedMessageMixin, generic.CreateView):
    model = Operation
    form_class = OperationForm
    template_name = "hospital/operation_form.html"
    success_url = reverse_lazy("hospital:operation-list")
    success_message = "Операцію додано."


class OperationUpdateView(UpdatedMessageMixin, generic.UpdateView):
    model = Operation
    form_class = OperationForm
    template_name = "hospital/operation_form.html"
    success_url = reverse_lazy("hospital:operation-list")
    success_message = "Дані операції оновлено."


class OperationDeleteView(ProtectedDeleteMixin, generic.DeleteView):
    model = Operation
    template_name = "hospital/operation_confirm_delete.html"
    success_url = reverse_lazy("hospital:operation-list")
    context_object_name = "operation"
    success_message = "Операцію видалено."
