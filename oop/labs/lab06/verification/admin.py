from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    BenchmarkRun,
    CustomUser,
    BiometricProfile,
    BiometricTemplate,
    AccessPoint,
    SensorDevice,
    SystemSettings,
    VerificationEvent,
)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "position",
        "department",
        "is_staff",
    )
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    search_fields = ("username", "first_name", "last_name", "email", "position")
    fieldsets = UserAdmin.fieldsets + (
        (
            "Biometric Verification Info",
            {
                "fields": (
                    "role",
                    "position",
                    "department",
                    "pin_code",
                )
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Biometric Verification Info",
            {
                "fields": (
                    "role",
                    "position",
                    "department",
                    "pin_code",
                )
            },
        ),
    )


class BiometricTemplateInline(admin.TabularInline):
    model = BiometricTemplate
    extra = 1
    fields = ("template_code", "biometry_type", "quality_score")


@admin.register(BiometricProfile)
class BiometricProfileAdmin(admin.ModelAdmin):
    list_display = ("profile_code", "user", "status", "updated_at")
    list_filter = ("status", "updated_at")
    search_fields = ("profile_code", "user__username", "user__last_name")
    inlines = [BiometricTemplateInline]


@admin.register(BiometricTemplate)
class BiometricTemplateAdmin(admin.ModelAdmin):
    list_display = (
        "template_code",
        "profile",
        "biometry_type",
        "quality_score",
    )
    list_filter = ("biometry_type",)
    search_fields = ("template_code", "profile__profile_code")


class SensorDeviceInline(admin.TabularInline):
    model = SensorDevice
    extra = 1
    fields = ("sensor_code", "sensor_type", "is_online")


@admin.register(AccessPoint)
class AccessPointAdmin(admin.ModelAdmin):
    list_display = (
        "point_code",
        "name",
        "location",
        "status",
    )
    list_filter = ("status",)
    search_fields = ("point_code", "name", "location")
    inlines = [SensorDeviceInline]


@admin.register(SensorDevice)
class SensorDeviceAdmin(admin.ModelAdmin):
    list_display = (
        "sensor_code",
        "access_point",
        "sensor_type",
        "is_online",
    )
    list_filter = ("sensor_type", "is_online", "access_point")
    search_fields = ("sensor_code", "access_point__name")


@admin.register(VerificationEvent)
class VerificationEventAdmin(admin.ModelAdmin):
    list_display = (
        "event_code",
        "timestamp",
        "user",
        "access_point",
        "sensor",
        "status",
        "match_score",
        "success",
    )
    list_filter = ("status", "success", "access_point", "timestamp")
    search_fields = (
        "event_code",
        "user__username",
        "user__last_name",
        "access_point__name",
    )
    readonly_fields = ("timestamp",)


@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = (
        "approve_threshold",
        "pin_threshold",
        "min_scan_quality",
        "max_scan_attempts",
        "updated_at",
    )

    def has_add_permission(self, request):
        return not SystemSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BenchmarkRun)
class BenchmarkRunAdmin(admin.ModelAdmin):
    list_display = (
        "created_at", "dataset", "rows", "strategy", "workers",
        "median_ms", "startup_ms", "speedup", "identical",
    )
    list_filter = ("dataset", "strategy")
