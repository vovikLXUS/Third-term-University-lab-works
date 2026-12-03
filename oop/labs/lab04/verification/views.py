import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views import generic

from .forms import (
    AccessPointForm,
    AccessPointSearchForm,
    BiometricProfileForm,
    BiometricProfileSearchForm,
    BiometricTemplateForm,
    BiometricTemplateSearchForm,
    EmployeeAdminUpdateForm,
    EmployeeCreationForm,
    EmployeeSearchForm,
    EmployeeUpdateForm,
    SensorDeviceForm,
    SensorDeviceSearchForm,
    VerificationEventForm,
    VerificationEventSearchForm,
)
from .orm_queries import ORM_QUERIES, QueryError, get_query, grouped_queries
from .orm_runner import run_query
from .models import (
    AccessPoint,
    BiometricProfile,
    BiometricTemplate,
    CustomUser,
    SensorDevice,
    VerificationEvent,
)


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        user = self.request.user
        return user.is_authenticated and (
            user.role == CustomUser.Role.ADMIN or user.is_superuser
        )


class AuditorOrAdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        user = self.request.user
        return user.is_authenticated and (
            user.role in [CustomUser.Role.ADMIN, CustomUser.Role.AUDITOR]
            or user.is_superuser
        )


class CreateMessageMixin(SuccessMessageMixin):
    """Повідомлення після успішного створення запису."""
    success_message = "Record created."


class UpdateMessageMixin(SuccessMessageMixin):
    """Повідомлення після успішного збереження змін."""
    success_message = "Changes saved."


class DeleteMessageMixin:
    """Повідомлення після видалення запису (DeleteView не має SuccessMessageMixin)."""
    success_message = "Record deleted."

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return response



@login_required
def index(request):
    """View function for the home page of the site."""
    num_employees = CustomUser.objects.count()
    num_biometric_profiles = BiometricProfile.objects.count()
    num_biometric_templates = BiometricTemplate.objects.count()
    num_access_points = AccessPoint.objects.count()
    num_sensor_devices = SensorDevice.objects.count()
    num_verification_events = VerificationEvent.objects.count()

    num_visits = request.session.get("num_visits", 0)
    request.session["num_visits"] = num_visits + 1

    context = {
        "num_employees": num_employees,
        "num_biometric_profiles": num_biometric_profiles,
        "num_biometric_templates": num_biometric_templates,
        "num_access_points": num_access_points,
        "num_sensor_devices": num_sensor_devices,
        "num_verification_events": num_verification_events,
        "num_visits": num_visits + 1,
    }
    return render(request, "verification/index.html", context=context)


# Employee (CustomUser) views
class EmployeeListView(LoginRequiredMixin, generic.ListView):
    model = CustomUser
    paginate_by = 10
    template_name = "verification/employee_list.html"
    context_object_name = "employee_list"

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        username = self.request.GET.get("username", "")
        context["search_form"] = EmployeeSearchForm(initial={"username": username})
        return context

    def get_queryset(self):
        queryset = CustomUser.objects.all()
        form = EmployeeSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(username__icontains=form.cleaned_data["username"])
        return queryset


class EmployeeDetailView(LoginRequiredMixin, generic.DetailView):
    model = CustomUser
    template_name = "verification/employee_detail.html"
    context_object_name = "employee"


class EmployeeCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = CustomUser
    form_class = EmployeeCreationForm
    template_name = "verification/employee_form.html"
    success_url = reverse_lazy("verification:employee-list")


class EmployeeUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateMessageMixin, generic.UpdateView):
    model = CustomUser
    template_name = "verification/employee_form.html"
    success_url = reverse_lazy("verification:employee-list")

    def test_func(self):
        user = self.request.user
        target = self.get_object()
        return user.is_authenticated and (
            user.pk == target.pk
            or user.role == CustomUser.Role.ADMIN
            or user.is_superuser
        )

    def get_form_class(self):
        user = self.request.user
        if user.role == CustomUser.Role.ADMIN or user.is_superuser:
            return EmployeeAdminUpdateForm
        return EmployeeUpdateForm


class EmployeeDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = CustomUser
    template_name = "verification/employee_confirm_delete.html"
    success_url = reverse_lazy("verification:employee-list")


# BiometricProfile views
class BiometricProfileListView(LoginRequiredMixin, generic.ListView):
    model = BiometricProfile
    paginate_by = 10
    template_name = "verification/biometric_profile_list.html"
    context_object_name = "biometric_profile_list"

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        profile_code = self.request.GET.get("profile_code", "")
        context["search_form"] = BiometricProfileSearchForm(
            initial={"profile_code": profile_code}
        )
        return context

    def get_queryset(self):
        queryset = BiometricProfile.objects.select_related("user")
        form = BiometricProfileSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(
                profile_code__icontains=form.cleaned_data["profile_code"]
            )
        return queryset


class BiometricProfileDetailView(LoginRequiredMixin, generic.DetailView):
    model = BiometricProfile
    template_name = "verification/biometric_profile_detail.html"
    context_object_name = "biometric_profile"


class BiometricProfileCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = BiometricProfile
    form_class = BiometricProfileForm
    template_name = "verification/biometric_profile_form.html"
    success_url = reverse_lazy("verification:biometric-profile-list")


class BiometricProfileUpdateView(AdminRequiredMixin, UpdateMessageMixin, generic.UpdateView):
    model = BiometricProfile
    form_class = BiometricProfileForm
    template_name = "verification/biometric_profile_form.html"
    success_url = reverse_lazy("verification:biometric-profile-list")


class BiometricProfileDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = BiometricProfile
    template_name = "verification/biometric_profile_confirm_delete.html"
    success_url = reverse_lazy("verification:biometric-profile-list")


# BiometricTemplate views
class BiometricTemplateListView(LoginRequiredMixin, generic.ListView):
    model = BiometricTemplate
    paginate_by = 10
    template_name = "verification/biometric_template_list.html"
    context_object_name = "biometric_template_list"

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        template_code = self.request.GET.get("template_code", "")
        context["search_form"] = BiometricTemplateSearchForm(
            initial={"template_code": template_code}
        )
        return context

    def get_queryset(self):
        queryset = BiometricTemplate.objects.select_related("profile", "profile__user")
        form = BiometricTemplateSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(
                template_code__icontains=form.cleaned_data["template_code"]
            )
        return queryset


class BiometricTemplateDetailView(LoginRequiredMixin, generic.DetailView):
    model = BiometricTemplate
    template_name = "verification/biometric_template_detail.html"
    context_object_name = "biometric_template"


class BiometricTemplateCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = BiometricTemplate
    form_class = BiometricTemplateForm
    template_name = "verification/biometric_template_form.html"
    success_url = reverse_lazy("verification:biometric-template-list")


class BiometricTemplateUpdateView(AdminRequiredMixin, UpdateMessageMixin, generic.UpdateView):
    model = BiometricTemplate
    form_class = BiometricTemplateForm
    template_name = "verification/biometric_template_form.html"
    success_url = reverse_lazy("verification:biometric-template-list")


class BiometricTemplateDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = BiometricTemplate
    template_name = "verification/biometric_template_confirm_delete.html"
    success_url = reverse_lazy("verification:biometric-template-list")


# AccessPoint views
class AccessPointListView(LoginRequiredMixin, generic.ListView):
    model = AccessPoint
    paginate_by = 10
    template_name = "verification/access_point_list.html"
    context_object_name = "access_point_list"

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        name = self.request.GET.get("name", "")
        context["search_form"] = AccessPointSearchForm(initial={"name": name})
        return context

    def get_queryset(self):
        queryset = AccessPoint.objects.prefetch_related("sensors")
        form = AccessPointSearchForm(self.request.GET)
        if form.is_valid():
            val = form.cleaned_data["name"]
            return queryset.filter(Q(name__icontains=val) | Q(point_code__icontains=val))
        return queryset


class AccessPointDetailView(LoginRequiredMixin, generic.DetailView):
    model = AccessPoint
    template_name = "verification/access_point_detail.html"
    context_object_name = "access_point"


class AccessPointCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = AccessPoint
    form_class = AccessPointForm
    template_name = "verification/access_point_form.html"
    success_url = reverse_lazy("verification:access-point-list")


class AccessPointUpdateView(AdminRequiredMixin, UpdateMessageMixin, generic.UpdateView):
    model = AccessPoint
    form_class = AccessPointForm
    template_name = "verification/access_point_form.html"
    success_url = reverse_lazy("verification:access-point-list")


class AccessPointDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = AccessPoint
    template_name = "verification/access_point_confirm_delete.html"
    success_url = reverse_lazy("verification:access-point-list")


# SensorDevice views
class SensorDeviceListView(LoginRequiredMixin, generic.ListView):
    model = SensorDevice
    paginate_by = 10
    template_name = "verification/sensor_device_list.html"
    context_object_name = "sensor_device_list"

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        sensor_code = self.request.GET.get("sensor_code", "")
        context["search_form"] = SensorDeviceSearchForm(
            initial={"sensor_code": sensor_code}
        )
        return context

    def get_queryset(self):
        queryset = SensorDevice.objects.select_related("access_point")
        form = SensorDeviceSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(
                sensor_code__icontains=form.cleaned_data["sensor_code"]
            )
        return queryset


class SensorDeviceDetailView(LoginRequiredMixin, generic.DetailView):
    model = SensorDevice
    template_name = "verification/sensor_device_detail.html"
    context_object_name = "sensor_device"


class SensorDeviceCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = SensorDevice
    form_class = SensorDeviceForm
    template_name = "verification/sensor_device_form.html"
    success_url = reverse_lazy("verification:sensor-device-list")


class SensorDeviceUpdateView(AdminRequiredMixin, UpdateMessageMixin, generic.UpdateView):
    model = SensorDevice
    form_class = SensorDeviceForm
    template_name = "verification/sensor_device_form.html"
    success_url = reverse_lazy("verification:sensor-device-list")


class SensorDeviceDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = SensorDevice
    template_name = "verification/sensor_device_confirm_delete.html"
    success_url = reverse_lazy("verification:sensor-device-list")


# VerificationEvent views (restricted to Auditor and Admin)
class VerificationEventListView(AuditorOrAdminRequiredMixin, generic.ListView):
    model = VerificationEvent
    paginate_by = 10
    template_name = "verification/verification_event_list.html"
    context_object_name = "verification_event_list"

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)
        event_code = self.request.GET.get("event_code", "")
        context["search_form"] = VerificationEventSearchForm(
            initial={"event_code": event_code}
        )
        return context

    def get_queryset(self):
        queryset = VerificationEvent.objects.select_related(
            "user", "access_point", "sensor"
        )
        form = VerificationEventSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(
                event_code__icontains=form.cleaned_data["event_code"]
            )
        return queryset


class VerificationEventDetailView(AuditorOrAdminRequiredMixin, generic.DetailView):
    model = VerificationEvent
    template_name = "verification/verification_event_detail.html"
    context_object_name = "verification_event"


class VerificationEventCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = VerificationEvent
    form_class = VerificationEventForm
    template_name = "verification/verification_event_form.html"
    success_url = reverse_lazy("verification:verification-event-list")


class VerificationEventUpdateView(AdminRequiredMixin, UpdateMessageMixin, generic.UpdateView):
    model = VerificationEvent
    form_class = VerificationEventForm
    template_name = "verification/verification_event_form.html"
    success_url = reverse_lazy("verification:verification-event-list")


class VerificationEventDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = VerificationEvent
    template_name = "verification/verification_event_confirm_delete.html"
    success_url = reverse_lazy("verification:verification-event-list")


# ---------------------------------------------------------------------------
# Analytics page: the ORM queries of laboratory work 3 in the new interface
# ---------------------------------------------------------------------------
def _can_read_analytics(user):
    """Auditors and administrators may run the read-only queries."""
    return user.is_authenticated and (
        user.role in [CustomUser.Role.ADMIN, CustomUser.Role.AUDITOR]
        or user.is_superuser
    )


def _can_write_analytics(user):
    """Only administrators may run the queries that modify data."""
    return user.is_authenticated and (
        user.role == CustomUser.Role.ADMIN or user.is_superuser
    )


def _csv_response(query, result):
    """Stream one query result back as a CSV attachment."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{query.key}.csv"'
    response.write("﻿")  # BOM, so Excel opens Cyrillic data correctly
    writer = csv.writer(response, delimiter=";")
    writer.writerow(result.columns)
    writer.writerows(result.rows)
    return response


@login_required
def analytics(request):
    """Analytics page: every button runs one ORM query (the LINQ of Python).

    GET renders the catalogue of queries grouped by category; POST executes
    the query named by ``query_key`` with the parameters taken from the form,
    renders its result set below the buttons and, next to it, the SQL the ORM
    generated while the query ran.
    """
    if not _can_read_analytics(request.user):
        raise PermissionDenied(
            "The Analytics page is restricted to security auditors and administrators."
        )

    context = {
        "query_groups": grouped_queries(),
        "total_queries": len(ORM_QUERIES),
        "can_write": _can_write_analytics(request.user),
        "db_vendor": connection.vendor,
    }

    if request.method != "POST":
        return render(request, "verification/analytics.html", context)

    try:
        query = get_query(request.POST.get("query_key", ""))
    except QueryError as exc:
        messages.error(request, str(exc))
        return render(request, "verification/analytics.html", context)

    if query.requires_admin and not _can_write_analytics(request.user):
        raise PermissionDenied(
            f"Query '{query.title}' modifies data and is restricted to administrators."
        )

    try:
        values = query.coerce_params(request.POST)
        report = run_query(query, values)
    except QueryError as exc:
        messages.error(request, str(exc))
        context["active_query"] = query
        return render(request, "verification/analytics.html", context)

    if request.POST.get("export") == "csv" and report.result:
        return _csv_response(query, report.result)

    if query.is_dml:
        messages.success(
            request,
            f"{query.kind} executed successfully: {report.rows_affected} row(s) affected.",
        )

    context.update(
        {
            "report": report,
            "active_query": query,
            "param_values": values,
        }
    )
    return render(request, "verification/analytics.html", context)
