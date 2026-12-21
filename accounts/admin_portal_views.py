
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponseForbidden
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect
from django.utils import timezone

from accounts.models import PatientProfile, DoctorProfile
from departments.models import Department, DoctorSchedule
from appointments.models import Appointment, Token


# ==========================================
# ADMIN LOGIN
# ==========================================

@never_cache
@csrf_protect
def admin_login(request):

    if (
        request.user.is_authenticated
        and request.user.role == "admin"
        and request.user.is_active
    ):
        return redirect("admin_dashboard")

    error = ""
    username = ""

    if request.method == "POST":

        username = request.POST.get(
            "username", ""
        ).strip()

        password = request.POST.get(
            "password", ""
        )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if (
            user is not None
            and user.role == "admin"
            and user.is_active
        ):

            login(request, user)

            return redirect("admin_dashboard")

        error = "Invalid administrator credentials."

    return render(
        request,
        "admin_portal/login.html",
        {
            "error": error,
            "username": username,
        }
    )


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@never_cache
def admin_dashboard(request):

    if not request.user.is_authenticated:
        return redirect("admin_login")

    if (
        request.user.role != "admin"
        or not request.user.is_active
    ):
        return HttpResponseForbidden(
            "Access denied. Administrator account required."
        )

    today = timezone.localdate()

    admin_name = (
        request.user.get_full_name()
        or request.user.username
    )

    initials = "".join(
        word[0].upper()
        for word in admin_name.split()[:2]
    )

    if len(initials) == 1:
        initials = admin_name[:2].upper()

    recent_appointments = (
        Appointment.objects
        .select_related(
            "patient",
            "doctor__user",
            "department"
        )
        .order_by("-created_at")[:5]
    )

    context = {

        "admin_name": admin_name,

        "initials": initials,

        "today": today,

        "active_page": "dashboard",

        "department_count":
            Department.objects.count(),

        "active_department_count":
            Department.objects.filter(
                is_active=True
            ).count(),

        "doctor_count":
            DoctorProfile.objects.count(),

        "available_doctor_count":
            DoctorProfile.objects.filter(
                is_available=True,
                user__is_active=True,
                user__role="doctor",
                department__is_active=True
            ).count(),

        "patient_count":
            PatientProfile.objects.count(),

        "schedule_count":
            DoctorSchedule.objects.filter(
                is_active=True
            ).count(),

        "appointment_count":
            Appointment.objects.count(),

        "today_appointments":
            Appointment.objects.filter(
                scheduled_date=today
            ).count(),

        "active_tokens":
            Token.objects.filter(
                token_date=today,
                is_active=True
            ).count(),

        "completed_today":
            Appointment.objects.filter(
                completed_at__date=today,
                status="completed"
            ).count(),

        "recent_appointments":
            recent_appointments,

    }

    return render(
        request,
        "admin_portal/dashboard.html",
        context
    )


# ==========================================
# ADMIN LOGOUT
# ==========================================

@require_POST
@csrf_protect
def admin_logout(request):

    if not request.user.is_authenticated:
        return redirect("admin_login")

    if request.user.role != "admin":
        return HttpResponseForbidden(
            "Access denied."
        )

    logout(request)

    return redirect("admin_login")
