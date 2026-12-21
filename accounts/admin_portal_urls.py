from django.urls import path, include

from .admin_portal_views import (
    admin_login,
    admin_dashboard,
    admin_logout,
)

urlpatterns = [

    path(
        "login/",
        admin_login,
        name="admin_login"
    ),

    path(
        "dashboard/",
        admin_dashboard,
        name="admin_dashboard"
    ),

    path(
        "logout/",
        admin_logout,
        name="admin_logout"
    ),

    path(
        "departments/",
        include("departments.admin_urls")
    ),

    path(
        "doctors/",
        include("accounts.doctor_admin_urls")
    ),

    path(
        "schedules/",
        include("departments.schedule_admin_urls")
    ),
    path(
    "patients/",
    include("accounts.patient_admin_urls")
    ),
    path(
        "appointments/",
        include("appointments.admin_portal_urls")
    ),

]