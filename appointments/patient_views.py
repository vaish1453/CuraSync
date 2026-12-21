from datetime import date
from functools import wraps

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.cache import never_cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.urls import reverse

from rest_framework.exceptions import ValidationError

from accounts.models import PatientProfile, DoctorProfile
from departments.models import Department, DoctorSlot

from .models import Appointment, Token

from .services import (
    create_appointment_with_token,
    get_compatible_slots,
    get_initial_estimates,
    _estimate_wait,
    ACTIVE_STATUSES
)


# ==========================================
# 1. PATIENT ACCESS PROTECTION
# ==========================================

def patient_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect("patient_login")

        if (
            request.user.role != "patient"
            or not request.user.is_active
        ):
            return HttpResponseForbidden(
                "Patient access required."
            )

        patient = PatientProfile.objects.filter(
            user=request.user
        ).first()

        if patient is None:
            return redirect("patient_register")

        request.patient = patient

        return view_func(request, *args, **kwargs)

    return wrapper


# ==========================================
# 2. AVAILABLE DOCTORS
# ==========================================

def available_doctors():

    return DoctorProfile.objects.filter(
        is_available=True,
        user__is_active=True,
        user__role="doctor",
        department__is_active=True
    ).select_related(
        "user",
        "department"
    )


# ==========================================
# 3. ESTIMATION HELPERS
# ==========================================

def format_estimated_time(value):

    if value is None:
        return None

    return timezone.localtime(value).strftime(
        "%I:%M %p"
    )


def get_estimation_status(selected_date):

    if selected_date > timezone.localdate():

        return {
            "estimate_type": "preliminary",
            "queue_status": "not_started",
            "queue_status_label": "Not started",
            "estimate_message": (
                "This is an initial estimate. "
                "Timings may change when the live queue starts."
            )
        }

    if selected_date == timezone.localdate():

        return {
            "estimate_type": "preliminary",
            "queue_status": "tracking_unavailable",
            "queue_status_label": "Live tracking unavailable",
            "estimate_message": (
                "This is a preliminary estimate. "
                "Live queue tracking is not yet available."
            )
        }

    return {
        "estimate_type": "historical",
        "queue_status": "past_date",
        "queue_status_label": "Past visit date",
        "estimate_message": (
            "These are the original booking estimates."
        )
    }


# ==========================================
# 4. BOOK TOKEN PAGE
# ==========================================

@never_cache
@patient_required
@require_GET
def book_appointment(request):

    departments = Department.objects.filter(
        is_active=True
    ).order_by("name")

    context = {
        "patient": request.patient,
        "departments": departments,
        "today": timezone.localdate()
    }

    return render(
        request,
        "patient/book_appointment.html",
        context
    )


# ==========================================
# 5. GET DOCTORS BY DEPARTMENT
# ==========================================

@never_cache
@patient_required
@require_GET
def get_department_doctors(request):

    try:

        department_id = int(
            request.GET.get("department_id", "")
        )

    except (ValueError, TypeError):

        return JsonResponse({
            "success": False,
            "message": "Select a valid department."
        }, status=400)

    doctors = available_doctors().filter(
        department_id=department_id
    ).order_by("user__first_name")

    doctor_list = []

    for doctor in doctors:

        doctor_list.append({
            "id": doctor.id,
            "name": doctor.user.get_full_name()
                    or doctor.user.username,
            "specialization": doctor.specialization,
            "qualification": doctor.qualification,
            "experience": doctor.experience_years,
            "duration": doctor.consultation_duration_minutes,
            "fee": str(doctor.consultation_fee)
        })

    return JsonResponse({
        "success": True,
        "doctors": doctor_list
    })


# ==========================================
# 6. SMART TOKEN RECOMMENDATION
# ==========================================

@never_cache
@patient_required
@require_POST
def get_doctor_slots(request):

    try:

        doctor_id = int(
            request.POST.get("doctor_id", "")
        )

        selected_date = date.fromisoformat(
            request.POST.get("date", "")
        )

        consult_type = request.POST.get(
            "consult_type",
            "in_person"
        )

    except (ValueError, TypeError):

        return JsonResponse({
            "success": False,
            "message": "Select a valid doctor and date."
        }, status=400)

    # Prevent past-date bookings

    if selected_date < timezone.localdate():

        return JsonResponse({
            "success": False,
            "message": "Cannot book a token in the past."
        }, status=400)

    # Validate consultation mode

    if consult_type not in ["in_person", "video"]:

        return JsonResponse({
            "success": False,
            "message": "Invalid consultation mode."
        }, status=400)

    doctor = available_doctors().filter(
        id=doctor_id
    ).first()

    if doctor is None:

        return JsonResponse({
            "success": False,
            "message": "Doctor is not available."
        }, status=400)

    # Prevent duplicate bookings

    duplicate = Appointment.objects.filter(
        patient=request.patient,
        doctor=doctor,
        scheduled_date=selected_date,
        status__in=ACTIVE_STATUSES
    ).exists()

    if duplicate:

        return JsonResponse({
            "success": False,
            "message": (
                "You already have an active appointment "
                "with this doctor on the selected date."
            )
        }, status=400)

    # --------------------------------------
    # Get available internal service positions
    # --------------------------------------

    try:

        slots = get_compatible_slots(
            patient=request.patient,
            doctor=doctor,
            scheduled_date=selected_date,
            consult_type=consult_type
        )

    except DjangoValidationError as error:

        return JsonResponse({
            "success": False,
            "message": " ".join(error.messages)
        }, status=400)

    estimation_status = get_estimation_status(
        selected_date
    )

    slot_list = []

    # --------------------------------------
    # Calculate initial estimates
    # --------------------------------------

    for index, slot in enumerate(slots):

        estimates = get_initial_estimates(slot)

        estimated_start = format_estimated_time(
            estimates["estimated_start"]
        )

        estimated_end = format_estimated_time(
            estimates["estimated_end"]
        )

        recommended_arrival = format_estimated_time(
            estimates["recommended_arrival"]
        )

        slot_list.append({

            "id": slot.id,

            # Existing fields retained for compatibility

            "start_time": estimated_start,

            "end_time": estimated_end,

            "slot_number": slot.slot_number,

            "is_recommended": index == 0,

            # New estimation fields

            "estimated_consultation": estimated_start,

            "estimated_completion": estimated_end,

            "recommended_arrival": recommended_arrival,

            "estimated_wait_minutes": _estimate_wait(slot),

            "estimate_type": estimation_status[
                "estimate_type"
            ],

            "queue_status": estimation_status[
                "queue_status"
            ],

            "queue_status_label": estimation_status[
                "queue_status_label"
            ],

            "estimate_message": estimation_status[
                "estimate_message"
            ]
        })

    # No compatible service positions

    if not slot_list:

        return JsonResponse({
            "success": True,
            "slots": [],
            "recommended_slot": None,
            "alternative_slots": [],
            "total_available": 0,
            "message": (
                "No compatible tokens are available. "
                "Please select another doctor or date."
            ),
            **estimation_status
        })

    # Recommend earliest compatible service position

    recommended_slot = slot_list[0]

    alternative_slots = slot_list[1:]

    return JsonResponse({

        "success": True,

        "slots": slot_list,

        "recommended_slot": recommended_slot,

        "alternative_slots": alternative_slots,

        "total_available": len(slot_list),

        "message": (
            "Your initial consultation estimate "
            "has been calculated. Confirm to generate "
            "your digital token."
        ),

        **estimation_status
    })


# ==========================================
# 7. CONFIRM TOKEN BOOKING
# ==========================================

@never_cache
@patient_required
@require_POST
def confirm_appointment(request):

    try:

        department_id = int(
            request.POST.get("department_id", "")
        )

        doctor_id = int(
            request.POST.get("doctor_id", "")
        )

        slot_id = int(
            request.POST.get("slot_id", "")
        )

        selected_date = date.fromisoformat(
            request.POST.get("date", "")
        )

        consult_type = request.POST.get(
            "consult_type",
            "in_person"
        )

        reason = request.POST.get(
            "reason", ""
        ).strip()

    except (ValueError, TypeError):

        return JsonResponse({
            "success": False,
            "message": "Complete all required fields."
        }, status=400)

    if consult_type not in ["in_person", "video"]:

        return JsonResponse({
            "success": False,
            "message": "Invalid consultation mode."
        }, status=400)

    if len(reason) > 1000:

        return JsonResponse({
            "success": False,
            "message": "Reason must not exceed 1000 characters."
        }, status=400)

    try:

        with transaction.atomic():

            # Lock department

            department = Department.objects.select_for_update().get(
                id=department_id,
                is_active=True
            )

            doctor = available_doctors().get(
                id=doctor_id,
                department=department
            )

            # Validate recommended service position

            slot = DoctorSlot.objects.get(
                id=slot_id,
                schedule__doctor=doctor,
                slot_date=selected_date
            )

            # Create appointment and digital token

            appointment = create_appointment_with_token(
                patient=request.patient,
                doctor=doctor,
                department=department,
                scheduled_date=selected_date,
                scheduled_time=slot.start_time,
                consult_type=consult_type,
                reason=reason,
                slot_id=slot.id
            )

            token = Token.objects.get(
                appointment=appointment
            )

    except (
        Department.DoesNotExist,
        DoctorProfile.DoesNotExist,
        DoctorSlot.DoesNotExist
    ):

        return JsonResponse({
            "success": False,
            "message": (
                "The selected department, doctor or "
                "recommended token position is no longer available."
            )
        }, status=400)

    except ValidationError as error:

        detail = error.detail

        if isinstance(detail, dict):

            messages = []

            for value in detail.values():

                if isinstance(value, list):

                    messages.extend(
                        str(item) for item in value
                    )

                else:

                    messages.append(str(value))

            message = " ".join(messages)

        elif isinstance(detail, list):

            message = " ".join(
                str(item) for item in detail
            )

        else:

            message = str(detail)

        return JsonResponse({
            "success": False,
            "message": message
        }, status=400)

    estimation_status = get_estimation_status(
        selected_date
    )

    return JsonResponse({

        "success": True,

        "message": "Digital token generated successfully.",

        "appointment_id": appointment.id,

        "token_number": token.token_number,

        "token_code": token.display_code,

        "estimated_consultation": format_estimated_time(
            appointment.estimated_start_at
        ),

        "recommended_arrival": format_estimated_time(
            appointment.visit.recommended_arrival_at
        ),

        "estimated_wait_minutes":
            token.estimated_wait_minutes,

        **estimation_status,

        "redirect_url": reverse(
            "patient_booking_success",
            args=[appointment.id]
        )
    })


# ==========================================
# 8. BOOKING SUCCESS AND DIGITAL TOKEN
# ==========================================

@never_cache
@patient_required
@require_GET
def booking_success(request, appointment_id):

    appointment = get_object_or_404(
        Appointment.objects.select_related(
            "doctor__user",
            "department",
            "patient",
            "slot",
            "visit"
        ),
        id=appointment_id,
        patient=request.patient
    )

    token = get_object_or_404(
        Token,
        appointment=appointment
    )

    estimated_start = appointment.estimated_start_at

    estimated_end = appointment.estimated_end_at

    recommended_arrival = None

    if appointment.visit:

        recommended_arrival = (
            appointment.visit.recommended_arrival_at
        )

    # Support previously generated bookings

    if appointment.slot_id:

        estimates = get_initial_estimates(
            appointment.slot
        )

        if estimated_start is None:

            estimated_start = estimates[
                "estimated_start"
            ]

        if estimated_end is None:

            estimated_end = estimates[
                "estimated_end"
            ]

        if recommended_arrival is None:

            recommended_arrival = estimates[
                "recommended_arrival"
            ]

    estimation_status = get_estimation_status(
        appointment.scheduled_date
    )

    context = {

        "patient": request.patient,

        "appointment": appointment,

        "token": token,

        "estimated_consultation": format_estimated_time(
            estimated_start
        ),

        "estimated_completion": format_estimated_time(
            estimated_end
        ),

        "recommended_arrival": format_estimated_time(
            recommended_arrival
        ),

        "estimated_wait_minutes":
            token.estimated_wait_minutes,

        **estimation_status
    }

    return render(
        request,
        "patient/booking_success.html",
        context
    )