from django.contrib import admin
from django.urls import path, include

from .views import (
    home,
    patient_login,
    doctor_login,
)

from accounts.portal_views import (
    patient_register,
    patient_dashboard,
    patient_logout,
)


urlpatterns = [

    # Public homepage

    path("", home, name="home"),

    # Patient portal

    path(
        "login/",
        patient_login,
        name="patient_login"
    ),

    path(
        "patient/register/",
        patient_register,
        name="patient_register"
    ),

    path(
        "patient/dashboard/",
        patient_dashboard,
        name="patient_dashboard"
    ),

    path(
        "patient/logout/",
        patient_logout,
        name="patient_logout"
    ),

    # Patient appointment booking

    path(
        "patient/appointments/",
        include("appointments.patient_urls")
    ),

    # Doctor portal

    path(
        "doctor/login/",
        doctor_login,
        name="doctor_login"
    ),

    # Custom hospital admin portal

    path(
        "admin-portal/",
        include("accounts.admin_portal_urls")
    ),

    # Default Django administration

    path(
        "admin/",
        admin.site.urls
    ),

    # Backend APIs

    path(
        "api/auth/",
        include("accounts.urls")
    ),

    path(
        "api/departments/",
        include("departments.urls")
    ),

    path(
        "api/appointments/",
        include("appointments.urls")
    ),

]