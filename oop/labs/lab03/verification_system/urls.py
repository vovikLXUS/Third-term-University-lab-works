from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("verification.urls", namespace="verification")),
    path("accounts/", include("django.contrib.auth.urls")),
]
