import csv
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.conf import settings as django_settings
from django.contrib.auth import login
from django.db import connection, transaction
from django.db.models import F, Q
from django.db.models.deletion import Collector
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import generic
from django.views.decorators.http import require_POST

from .forms import (
    AccessPointForm,
    AccessPointSearchForm,
    BenchmarkForm,
    BiometricProfileForm,
    BiometricProfileSearchForm,
    BiometricTemplateForm,
    BiometricTemplateSearchForm,
    EmployeeAdminUpdateForm,
    EmployeeCreationForm,
    EmployeeSearchForm,
    EmployeeUpdateForm,
    EnrolTemplateForm,
    GuestRegistrationForm,
    PinForm,
    SensorDeviceForm,
    SensorDeviceSearchForm,
    SensorServiceForm,
    SystemSettingsForm,
    VerificationEventForm,
    VerificationEventSearchForm,
    VerificationStartForm,
)
from .orm_queries import ORM_QUERIES, QueryError, get_query, grouped_queries
from .orm_runner import run_query
from .models import (
    AccessPoint,
    BiometricProfile,
    BiometricTemplate,
    CustomUser,
    SensorDevice,
    SystemSettings,
    VerificationEvent,
)
from .parallel import latest_runs, run_benchmark, save_measurements
from .services import (
    EnrolmentError,
    calibrate_sensor,
    confirm_pin,
    enrol_template,
    register_guest,
    verify_identity,
)


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Запис у реєстри - лише адміністратор."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.is_admin_role


class AuditorOrAdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Журнал подій - аудитор безпеки та адміністратор."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.can_audit


class TechnicianOrAdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Обслуговування сенсорів - технік та адміністратор."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.can_service_equipment


class OptimisticLockMixin:
    """Оптимістичне блокування для UpdateView (Isolation, ЛР 5).

    Версія, з якою форму було відкрито, звіряється і збільшується одним
    оператором ``UPDATE ... WHERE id = ? AND version = ?``. Якщо рядок за цей
    час змінив хтось інший, оператор не зачіпає жодного рядка, і збереження
    відхиляється - "втраченого оновлення" не стається.
    """

    conflict_message = (
        "This record was changed by another user while you were editing it. "
        "Reload the page to see the current data and repeat your changes."
    )

    def form_valid(self, form):
        expected = form.cleaned_data.get("version")
        if expected is None:
            expected = self.object.version
        with transaction.atomic():
            updated = (
                type(self.object)
                ._default_manager.filter(pk=self.object.pk, version=expected)
                .update(version=F("version") + 1)
            )
            if not updated:
                form.add_error(None, self.conflict_message)
                return self.form_invalid(form)
            form.instance.version = expected + 1
            return super().form_valid(form)


class DeleteImpactMixin:
    """Показує на сторінці підтвердження, що ще зникне разом із записом."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        collector = Collector(using="default")
        collector.collect([self.object])
        counts = {}
        for model, instances in collector.data.items():
            counts[model] = counts.get(model, 0) + len(instances)
        # Записи без власних залежностей Django видаляє одним DELETE і тримає
        # окремо - як набори запитів.
        for queryset in collector.fast_deletes:
            counts[queryset.model] = counts.get(queryset.model, 0) + queryset.count()
        context["cascade_impact"] = [
            (model._meta.verbose_name_plural, count)
            for model, count in counts.items()
            if model is not type(self.object) and count
        ]
        events = getattr(self.object, "events", None)
        context["detached_events"] = events.count() if events is not None else 0
        return context


class OwnBiometricsMixin:
    """Працівник і технік бачать лише власні біометричні дані."""

    owner_lookup = "user"

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if user.can_view_all_biometrics:
            return queryset
        return queryset.filter(**{self.owner_lookup: user})


class CreateMessageMixin(SuccessMessageMixin):
    """Повідомлення після успішного створення запису."""
    success_message = "Record created."


class UpdateMessageMixin(SuccessMessageMixin):
    """Повідомлення після успішного збереження змін."""
    success_message = "Changes saved."


class DeleteMessageMixin(DeleteImpactMixin):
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


class EmployeeUpdateView(LoginRequiredMixin, UserPassesTestMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
    model = CustomUser
    template_name = "verification/employee_form.html"
    success_url = reverse_lazy("verification:employee-list")

    def test_func(self):
        user = self.request.user
        target = self.get_object()
        return user.is_authenticated and (user.pk == target.pk or user.is_admin_role)

    def get_form_class(self):
        if self.request.user.is_admin_role:
            return EmployeeAdminUpdateForm
        return EmployeeUpdateForm


class EmployeeDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = CustomUser
    template_name = "verification/employee_confirm_delete.html"
    success_url = reverse_lazy("verification:employee-list")

    def _refusal(self):
        """Причина, з якої обліковий запис видаляти не можна (або None)."""
        if self.object.pk == self.request.user.pk:
            return "You cannot delete your own account."
        if self.object.is_last_active_admin():
            return "The last active administrator cannot be deleted."
        return None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["refusal"] = self._refusal()
        return context

    def form_valid(self, form):
        refusal = self._refusal()
        if refusal:
            messages.error(self.request, refusal)
            return redirect("verification:employee-detail", pk=self.object.pk)
        return super().form_valid(form)


# BiometricProfile views
class BiometricProfileListView(LoginRequiredMixin, OwnBiometricsMixin, generic.ListView):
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
        queryset = super().get_queryset().select_related("user")
        form = BiometricProfileSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(
                profile_code__icontains=form.cleaned_data["profile_code"]
            )
        return queryset


class BiometricProfileDetailView(LoginRequiredMixin, OwnBiometricsMixin, generic.DetailView):
    model = BiometricProfile
    template_name = "verification/biometric_profile_detail.html"
    context_object_name = "biometric_profile"


class BiometricProfileCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = BiometricProfile
    form_class = BiometricProfileForm
    template_name = "verification/biometric_profile_form.html"
    success_url = reverse_lazy("verification:biometric-profile-list")


class BiometricProfileUpdateView(AdminRequiredMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
    model = BiometricProfile
    form_class = BiometricProfileForm
    template_name = "verification/biometric_profile_form.html"
    success_url = reverse_lazy("verification:biometric-profile-list")


class BiometricProfileDeleteView(AdminRequiredMixin, DeleteMessageMixin, generic.DeleteView):
    model = BiometricProfile
    template_name = "verification/biometric_profile_confirm_delete.html"
    success_url = reverse_lazy("verification:biometric-profile-list")


# BiometricTemplate views
class BiometricTemplateListView(LoginRequiredMixin, OwnBiometricsMixin, generic.ListView):
    owner_lookup = "profile__user"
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
        queryset = super().get_queryset().select_related("profile", "profile__user")
        form = BiometricTemplateSearchForm(self.request.GET)
        if form.is_valid():
            return queryset.filter(
                template_code__icontains=form.cleaned_data["template_code"]
            )
        return queryset


class BiometricTemplateDetailView(LoginRequiredMixin, OwnBiometricsMixin, generic.DetailView):
    owner_lookup = "profile__user"
    model = BiometricTemplate
    template_name = "verification/biometric_template_detail.html"
    context_object_name = "biometric_template"


class BiometricTemplateCreateView(AdminRequiredMixin, CreateMessageMixin, generic.CreateView):
    model = BiometricTemplate
    form_class = BiometricTemplateForm
    template_name = "verification/biometric_template_form.html"
    success_url = reverse_lazy("verification:biometric-template-list")


class BiometricTemplateUpdateView(AdminRequiredMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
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


class AccessPointUpdateView(AdminRequiredMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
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


class SensorDeviceUpdateView(TechnicianOrAdminRequiredMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
    model = SensorDevice

    def get_form_class(self):
        # Адміністратор редагує запис повністю, технік - лише робочі параметри.
        if self.request.user.is_admin_role:
            return SensorDeviceForm
        return SensorServiceForm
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


class VerificationEventUpdateView(AdminRequiredMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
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
    return user.is_authenticated and user.can_audit


def _can_write_analytics(user):
    """Only administrators may run the queries that modify data."""
    return user.is_authenticated and user.is_admin_role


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


# ---------------------------------------------------------------------------
# Лабораторна робота 5: функціонал, заявлений у діаграмах ЛР 1
# ---------------------------------------------------------------------------
VERIFY_ATTEMPTS_KEY = "verify_attempts"
VERIFY_PENDING_KEY = "verify_pending"


def _verify_context(request, form, outcome=None):
    return {
        "form": form,
        "outcome": outcome,
        "settings": SystemSettings.load(),
        "my_events": VerificationEvent.objects.filter(user=request.user).select_related(
            "access_point", "sensor"
        )[:10],
    }


@login_required
def verify(request):
    """Прецедент "Верифікація особистості" (діаграма діяльності ЛР 1).

    Користувач обирає сенсор на точці доступу та ініціює запит. Сервіс
    ``verify_identity`` проходить кроки діаграми і повертає стан сесії:
    повторне сканування, запит PIN-коду або остаточне рішення з записом події.
    """
    attempts = request.session.get(VERIFY_ATTEMPTS_KEY, 0)
    outcome = None
    form = VerificationStartForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        request.session.pop(VERIFY_PENDING_KEY, None)
        outcome = verify_identity(
            user=request.user,
            sensor=data["sensor"],
            scan_quality=data["scan_quality"],
            match_score=data["match_score"],
            attempt=attempts + 1,
        )
        request.session[VERIFY_ATTEMPTS_KEY] = (
            attempts + 1 if outcome.state == "RESCAN" else 0
        )
        if outcome.state == "PIN_REQUIRED":
            request.session[VERIFY_PENDING_KEY] = {
                "sensor_id": data["sensor"].pk,
                "match_score": data["match_score"],
            }
            messages.warning(request, outcome.message)
            return redirect("verification:verify-pin")

    return render(
        request, "verification/verify.html", _verify_context(request, form, outcome)
    )


@login_required
def verify_pin(request):
    """Стан "Додаткова перевірка": збіг 80-94 %, потрібен резервний PIN-код."""
    pending = request.session.get(VERIFY_PENDING_KEY)
    if not pending:
        messages.info(request, "There is no verification waiting for a PIN.")
        return redirect("verification:verify")
    sensor = (
        SensorDevice.objects.select_related("access_point")
        .filter(pk=pending["sensor_id"])
        .first()
    )
    if sensor is None:
        request.session.pop(VERIFY_PENDING_KEY, None)
        messages.error(request, "The sensor of this session no longer exists.")
        return redirect("verification:verify")

    form = PinForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        outcome = confirm_pin(
            user=request.user,
            sensor=sensor,
            match_score=pending["match_score"],
            pin=form.cleaned_data["pin"],
        )
        # Сесія верифікації одноразова: друга спроба PIN потребує нового запиту.
        request.session.pop(VERIFY_PENDING_KEY, None)
        return render(
            request,
            "verification/verify.html",
            _verify_context(request, VerificationStartForm(), outcome),
        )
    return render(
        request,
        "verification/verify_pin.html",
        {"form": form, "sensor": sensor, "match_score": pending["match_score"]},
    )


def register(request):
    """Прецедент "Реєстрація в системі" для гостя (без входу в систему)."""
    if request.user.is_authenticated:
        return redirect("verification:index")
    form = GuestRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            user = register_guest(
                form=form,
                biometry_type=data["biometry_type"],
                sample=data["sample"],
                scan_quality=data["scan_quality"],
            )
        except EnrolmentError as exc:
            # register_guest відкотив і користувача, і профіль.
            form.add_error("scan_quality", str(exc))
        else:
            login(request, user)
            messages.success(
                request,
                "Registration completed. Your biometric profile is pending "
                "activation by an administrator.",
            )
            return redirect("verification:index")
    return render(request, "registration/register.html", {"form": form})


@login_required
def my_biometrics(request):
    """Прецедент "Оновлення біоданих": користувач оновлює власні шаблони."""
    form = EnrolTemplateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            template = enrol_template(
                user=request.user,
                biometry_type=data["biometry_type"],
                sample=data["sample"],
                scan_quality=data["scan_quality"],
            )
        except EnrolmentError as exc:
            form.add_error(None, str(exc))
        else:
            messages.success(
                request,
                f"Template {template.template_code} saved with quality "
                f"{template.quality_score:.1f}%.",
            )
            return redirect("verification:my-biometrics")
    profile = (
        BiometricProfile.objects.filter(user=request.user)
        .prefetch_related("templates")
        .first()
    )
    return render(
        request,
        "verification/my_biometrics.html",
        {"form": form, "profile": profile, "settings": SystemSettings.load()},
    )


class SystemSettingsUpdateView(AdminRequiredMixin, OptimisticLockMixin, UpdateMessageMixin, generic.UpdateView):
    """Прецедент адміністратора "Налаштування системи"."""

    model = SystemSettings
    form_class = SystemSettingsForm
    template_name = "verification/system_settings_form.html"
    success_url = reverse_lazy("verification:system-settings")

    def get_object(self, queryset=None):
        return SystemSettings.load()


@login_required
@require_POST
def sensor_calibrate(request, pk):
    """Прецедент техніка "Калібрування обладнання"."""
    if not request.user.can_service_equipment:
        raise PermissionDenied("Only technicians and administrators calibrate sensors.")
    sensor = get_object_or_404(SensorDevice, pk=pk)
    calibrate_sensor(sensor)
    messages.success(request, f"Sensor {sensor.sensor_code} calibrated and set online.")
    return redirect("verification:sensor-device-detail", pk=sensor.pk)


# ---------------------------------------------------------------------------
# Лабораторна робота 6: паралельна обробка даних
# ---------------------------------------------------------------------------
@login_required
def parallel(request):
    """Порівняння послідовного і паралельного виконання одного запиту.

    GET показує останні збережені вимірювання для обох баз. POST виконує
    запит усіма стратегіями над обраною базою, зберігає час у таблицю
    ``BenchmarkRun`` і показує сам результат запиту.
    """
    if not request.user.can_audit:
        raise PermissionDenied(
            "The Parallel processing page is restricted to security auditors "
            "and administrators."
        )
    form = BenchmarkForm(request.POST or None)
    report, report_dataset = None, ""
    if request.method == "POST" and form.is_valid():
        alias = form.cleaned_data["dataset"]
        repeats = form.cleaned_data["repeats"]
        if not VerificationEvent.objects.using(alias).exists():
            form.add_error("dataset", "This database is empty: run seed_events first.")
        else:
            measurements, full_report = run_benchmark(
                alias, form.cleaned_data["workers"], repeats
            )
            save_measurements(alias, measurements, repeats)
            report, report_dataset = full_report[:10], django_settings.BENCH_DATABASES[alias]
            fastest = min(measurements, key=lambda item: item.median_ms)
            messages.success(
                request,
                f"Measured {len(measurements)} variants. Fastest: {fastest.label} "
                f"with {fastest.workers} worker(s) - {fastest.median_ms:.1f} ms.",
            )

    datasets = []
    for alias, label in django_settings.BENCH_DATABASES.items():
        runs = latest_runs(alias)
        datasets.append({
            "alias": alias,
            "label": label,
            "rows": VerificationEvent.objects.using(alias).count(),
            "runs": runs,
            "fastest_pk": min(runs, key=lambda run: run.median_ms).pk if runs else None,
        })
    return render(request, "verification/parallel.html", {
        "form": form,
        "datasets": datasets,
        "report": report,
        "report_dataset": report_dataset,
        "cores": os.cpu_count(),
    })
