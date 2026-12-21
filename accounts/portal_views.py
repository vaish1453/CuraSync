
from django.shortcuts import render, redirect
from django.contrib.auth import logout
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.db import transaction
from django.utils import timezone

from .models import User, PatientProfile, MedicalRecord
from .serializers import RegisterSerializer

from appointments.models import Appointment, Token


# ==========================================
# PATIENT REGISTRATION
# ==========================================

@never_cache
def patient_register(request):

    if not request.user.is_authenticated:
        return redirect("patient_login")

    if request.user.role != "patient":
        return HttpResponseForbidden("Access denied.")

    if PatientProfile.objects.filter(
        user=request.user
    ).exists():

        return redirect("patient_dashboard")

    context = {
        "phone": request.user.phone,
        "errors": {},
        "values": {},
    }

    if request.method == "POST":

        data = {
            "full_name": request.POST.get(
                "full_name", ""
            ).strip(),

            "age": request.POST.get("age", ""),

            "gender": request.POST.get("gender", ""),
        }

        with transaction.atomic():

            user = User.objects.select_for_update().get(
                pk=request.user.pk
            )

            if not user.is_active or user.role != "patient":
                return HttpResponseForbidden("Access denied.")

            if PatientProfile.objects.filter(
                user=user
            ).exists():

                return redirect("patient_dashboard")

            serializer = RegisterSerializer(
                data=data,
                context={"request": request}
            )

            if serializer.is_valid():

                serializer.save()

                return redirect("patient_dashboard")

            context["errors"] = serializer.errors
            context["values"] = data

    return render(
        request,
        "auth/patient_register.html",
        context
    )


# ==========================================
# PATIENT DASHBOARD
# ==========================================

@never_cache
def patient_dashboard(request):

    if not request.user.is_authenticated:

        return redirect("patient_login")

    if (
        request.user.role != "patient"
        or not request.user.is_active
    ):

        return HttpResponseForbidden(
            "Access denied. Patient account required."
        )

    patient = PatientProfile.objects.filter(
        user=request.user
    ).first()

    if patient is None:

        return redirect("patient_register")

    today = timezone.localdate()

    # Retrieve only this patient's appointments

    appointments = Appointment.objects.filter(
        patient=patient
    )

    # Upcoming and ongoing appointments

    upcoming = appointments.filter(

        scheduled_date__gte=today,

        status__in=[
            "booked",
            "checked_in",
            "in_progress",
        ]

    )

    # Active digital tokens

    active_tokens = Token.objects.filter(

        appointment__patient=patient,

        token_date__gte=today,

        is_active=True,

        appointment__status__in=[
            "booked",
            "checked_in",
            "in_progress",
        ]

    ).count()

    # Upcoming video consultations

    video_count = upcoming.filter(
        consult_type="video"
    ).count()

    # Medical records

    records_count = MedicalRecord.objects.filter(
        patient=patient
    ).count()

    # Upcoming appointment list

    upcoming_appointments = upcoming.select_related(
        "doctor__user",
        "department"
    ).order_by(
        "scheduled_date",
        "scheduled_time"
    )[:5]

    # Patient initials

    initials = "".join(
        word[0].upper()
        for word in patient.full_name.split()[:2]
    )

    context = {

        "patient": patient,

        "first_name": patient.full_name.split()[0],

        "initials": initials,

        "today": today,

        "upcoming_count": upcoming.count(),

        "active_tokens": active_tokens,

        "video_count": video_count,

        "records_count": records_count,

        "upcoming_appointments": upcoming_appointments,

    }

    return render(
        request,
        "patient/dashboard.html",
        context
    )


# ==========================================
# PATIENT LOGOUT
# ==========================================

@require_POST
def patient_logout(request):

    if (
        request.user.is_authenticated
        and request.user.role != "patient"
    ):

        return HttpResponseForbidden("Access denied.")

    logout(request)

    return redirect("home")
