from django.urls import path
from apps.core.views import health, readiness

urlpatterns = [
    path("api/health/", health, name="health"),
    path("api/ready/", readiness, name="readiness"),
]
