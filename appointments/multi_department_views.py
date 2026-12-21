from datetime import date

from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.cache import never_cache

from rest_framework.exceptions import ValidationError

from accounts.models import DoctorProfile
from departments.models import Department

from .models import Visit, Appointment

from .patient_views import (
    patient_required,
    format_estimated_time,
    get_estimation_status
)

from .services import get_initial_estimates

from .multi_department_service import (
    recommend_multi_department_slots,
    confirm_multi_department_booking
)


# ==========================================
# 1. MULTI-DEPARTMENT BOOKING PAGE
# ==========================================

@never_cache
@patient_required
@require_GET
def multi_department_booking(request):

    departments = Department.objects.filter(
        is_active=True
    ).order_by("name")

    return render(
        request,
        "patient/multi_department_booking.html",
        {
            "patient": request.patient,
            "departments": departments,
            "today": timezone.localdate().isoformat()
        }
    )


# ==========================================
# 2. VALIDATE BOOKING INPUT
# ==========================================

def get_booking_inputs(request):

    patient = request.patient

    try:

        doctor1_id = int(
            request.POST.get("doctor1_id", "")
        )

        doctor2_id = int(
            request.POST.get("doctor2_id", "")
        )

        scheduled_date = date.fromisoformat(
            request.POST.get("date", "")
        )

    except (ValueError, TypeError):

        raise ValidationError(
            "Please select both doctors and a valid date."
        )

    doctor1 = DoctorProfile.objects.filter(
        pk=doctor1_id,
        is_available=True,
        user__is_active=True,
        user__role="doctor",
        department__is_active=True
    ).first()

    doctor2 = DoctorProfile.objects.filter(
        pk=doctor2_id,
        is_available=True,
        user__is_active=True,
        user__role="doctor",
        department__is_active=True
    ).first()

    if not doctor1 or not doctor2:

        raise ValidationError(
            "One or both doctors are unavailable."
        )

    if doctor1.department_id == doctor2.department_id:

        raise ValidationError(
            "Please select two different departments."
        )

    if scheduled_date < timezone.localdate():

        raise ValidationError(
            "Cannot book tokens in the past."
        )

    mode1 = request.POST.get(
        "consult_type1",
        "in_person"
    )

    mode2 = request.POST.get(
        "consult_type2",
        "in_person"
    )

    if mode1 not in ["in_person", "video"]:

        raise ValidationError(
            "Invalid first consultation mode."
        )

    if mode2 not in ["in_person", "video"]:

        raise ValidationError(
            "Invalid second consultation mode."
        )

    return (
        patient,
        doctor1,
        doctor2,
        scheduled_date,
        mode1,
        mode2
    )


# ==========================================
# 3. FORMAT VALIDATION ERRORS
# ==========================================

def error_response(error):

    detail = error.detail

    if isinstance(detail, list):

        message = " ".join(
            str(item) for item in detail
        )

    elif isinstance(detail, dict):

        messages = []

        for value in detail.values():

            if isinstance(value, list):

                messages.extend(
                    str(item) for item in value
                )

            else:

                messages.append(str(value))

        message = " ".join(messages)

    else:

        message = str(detail)

    return JsonResponse(
        {
            "success": False,
            "message": message
        },
        status=400
    )


# ==========================================
# 4. FORMAT CONSULTATION ESTIMATES
# ==========================================

def format_plan_appointment(
    doctor,
    slot,
    mode,
    order
):

    estimates = get_initial_estimates(slot)

    estimated_start = format_estimated_time(
        estimates["estimated_start"]
    )

    estimated_end = format_estimated_time(
        estimates["estimated_end"]
    )

    recommended_arrival = None

    if mode == "in_person":

        recommended_arrival = format_estimated_time(
            estimates["recommended_arrival"]
        )

    return {

        "order": order,

        "department": doctor.department.name,

        "doctor": (
            doctor.user.get_full_name()
            or doctor.user.username
        ),

        "mode": mode,

        "slot_id": slot.pk,

        # Existing fields retained for compatibility

        "start_time": estimated_start,

        "end_time": estimated_end,

        # New estimation fields

        "estimated_consultation": estimated_start,

        "estimated_completion": estimated_end,

        "recommended_arrival": recommended_arrival,

        "estimate_type": "preliminary"
    }


# ==========================================
# 5. GENERATE INTELLIGENT TOKEN PLAN
# ==========================================

@never_cache
@patient_required
@require_POST
def generate_multi_department_plan(request):

    request.session.pop(
        "multi_department_plan",
        None
    )

    try:

        (
            patient,
            doctor1,
            doctor2,
            scheduled_date,
            mode1,
            mode2
        ) = get_booking_inputs(request)

        plan = recommend_multi_department_slots(
            patient=patient,
            doctor1=doctor1,
            doctor2=doctor2,
            scheduled_date=scheduled_date,
            consult_type1=mode1,
            consult_type2=mode2
        )

        first_doctor = plan["first_doctor"]
        second_doctor = plan["second_doctor"]

        first_slot = plan["first_slot"]
        second_slot = plan["second_slot"]

        # --------------------------------------
        # Store reviewed plan in session
        # --------------------------------------

        request.session["multi_department_plan"] = {

            "patient_id": patient.pk,

            "doctor1_id": doctor1.pk,
            "doctor2_id": doctor2.pk,

            "date": scheduled_date.isoformat(),

            "mode1": mode1,
            "mode2": mode2,

            "first_slot_id": first_slot.pk,
            "second_slot_id": second_slot.pk,

            "first_start": first_slot.start_time.isoformat(),
            "first_end": first_slot.end_time.isoformat(),

            "second_start": second_slot.start_time.isoformat(),
            "second_end": second_slot.end_time.isoformat()
        }

        # --------------------------------------
        # Prepare consultation estimates
        # --------------------------------------

        first_appointment = format_plan_appointment(
            doctor=first_doctor,
            slot=first_slot,
            mode=plan["first_mode"],
            order=1
        )

        second_appointment = format_plan_appointment(
            doctor=second_doctor,
            slot=second_slot,
            mode=plan["second_mode"],
            order=2
        )

        estimation_status = get_estimation_status(
            scheduled_date
        )

        # --------------------------------------
        # Determine hospital arrival
        # --------------------------------------

        has_physical_consultation = (
            plan["first_mode"] == "in_person"
            or plan["second_mode"] == "in_person"
        )

        recommended_arrival = None

        if plan["first_mode"] == "in_person":

            recommended_arrival = (
                first_appointment["recommended_arrival"]
            )

        elif plan["second_mode"] == "in_person":

            recommended_arrival = (
                second_appointment["recommended_arrival"]
            )

        # --------------------------------------
        # Return optimized token plan
        # --------------------------------------

        return JsonResponse({

            "success": True,

            "date": scheduled_date.strftime(
                "%d %B %Y"
            ),

            "first_appointment": first_appointment,

            "second_appointment": second_appointment,

            "recommended_arrival": recommended_arrival,

            "has_physical_consultation":
                has_physical_consultation,

            "estimated_completion":
                plan["estimated_completion"].strftime(
                    "%I:%M %p"
                ),

            "gap_minutes":
                plan["gap_minutes"],

            "total_duration_minutes":
                plan["total_duration_minutes"],

            "transition_buffer_minutes":
                plan["transition_buffer_minutes"],

            **estimation_status,

            "message": (
                "Your synchronized token plan has been "
                "generated. Review the preliminary "
                "estimates before confirming."
            )
        })

    except ValidationError as error:

        return error_response(error)


# ==========================================
# 6. CONFIRM BOTH DIGITAL TOKENS
# ==========================================

@never_cache
@patient_required
@require_POST
def confirm_multi_department_plan(request):

    saved_plan = request.session.get(
        "multi_department_plan"
    )

    if not saved_plan:

        return JsonResponse(
            {
                "success": False,
                "message":
                    "Please generate a token plan first."
            },
            status=400
        )

    try:

        (
            patient,
            doctor1,
            doctor2,
            scheduled_date,
            mode1,
            mode2
        ) = get_booking_inputs(request)

        # --------------------------------------
        # Verify booking inputs
        # --------------------------------------

        if (
            saved_plan["patient_id"] != patient.pk
            or saved_plan["doctor1_id"] != doctor1.pk
            or saved_plan["doctor2_id"] != doctor2.pk
            or saved_plan["date"] != scheduled_date.isoformat()
            or saved_plan["mode1"] != mode1
            or saved_plan["mode2"] != mode2
        ):

            raise ValidationError(
                "Booking details have changed. "
                "Please generate a new token plan."
            )

        reason1 = request.POST.get(
            "reason1", ""
        ).strip()

        reason2 = request.POST.get(
            "reason2", ""
        ).strip()

        if len(reason1) > 1000 or len(reason2) > 1000:

            raise ValidationError(
                "Consultation reasons cannot exceed "
                "1000 characters."
            )

        # --------------------------------------
        # Verify current recommendation
        # --------------------------------------

        current_plan = recommend_multi_department_slots(
            patient=patient,
            doctor1=doctor1,
            doctor2=doctor2,
            scheduled_date=scheduled_date,
            consult_type1=mode1,
            consult_type2=mode2
        )

        first_slot = current_plan["first_slot"]
        second_slot = current_plan["second_slot"]

        if (
            first_slot.pk != saved_plan["first_slot_id"]
            or second_slot.pk != saved_plan["second_slot_id"]
            or first_slot.start_time.isoformat()
                != saved_plan["first_start"]
            or first_slot.end_time.isoformat()
                != saved_plan["first_end"]
            or second_slot.start_time.isoformat()
                != saved_plan["second_start"]
            or second_slot.end_time.isoformat()
                != saved_plan["second_end"]
        ):

            raise ValidationError(
                "The recommended token plan has changed. "
                "Please generate a new plan."
            )

        # --------------------------------------
        # Confirm using atomic booking engine
        # --------------------------------------

        result = confirm_multi_department_booking(

            patient=patient,

            doctor1=doctor1,
            doctor2=doctor2,

            scheduled_date=scheduled_date,

            first_slot_id=saved_plan["first_slot_id"],
            second_slot_id=saved_plan["second_slot_id"],

            consult_type1=mode1,
            consult_type2=mode2,

            reason1=reason1,
            reason2=reason2
        )

        request.session.pop(
            "multi_department_plan",
            None
        )

        # --------------------------------------
        # Return generated digital tokens
        # --------------------------------------

        return JsonResponse({

            "success": True,

            "message":
                "Both digital tokens generated successfully.",

            "visit_id": result["visit"].pk,

            "first_token":
                result["first_token"].display_code,

            "second_token":
                result["second_token"].display_code,

            "estimate_type": "preliminary",

            "redirect_url": reverse(
                "patient_multi_department_success",
                args=[result["visit"].pk]
            )
        })

    except ValidationError as error:

        request.session.pop(
            "multi_department_plan",
            None
        )

        return error_response(error)


# ==========================================
# 7. MULTI-DEPARTMENT SUCCESS PAGE
# ==========================================

@never_cache
@patient_required
@require_GET
def multi_department_success(request, visit_id):

    patient = request.patient

    visit = get_object_or_404(
        Visit,
        pk=visit_id,
        patient=patient
    )

    appointments = list(
        Appointment.objects.filter(
            visit=visit,
            patient=patient
        ).select_related(
            "doctor__user",
            "department",
            "slot",
            "token"
        ).order_by(
            "recommended_order"
        )
    )

    estimation_status = get_estimation_status(
        visit.visit_date
    )

    recommended_arrival = None

    has_physical_consultation = False

    # --------------------------------------
    # Prepare individual consultation details
    # --------------------------------------

    for appointment in appointments:

        estimated_start = appointment.estimated_start_at

        estimated_end = appointment.estimated_end_at

        arrival = None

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

            if appointment.consult_type == "in_person":

                arrival = estimates[
                    "recommended_arrival"
                ]

        appointment.initial_consultation = (
            format_estimated_time(estimated_start)
        )

        appointment.initial_completion = (
            format_estimated_time(estimated_end)
        )

        appointment.initial_arrival = (
            format_estimated_time(arrival)
        )

        if appointment.consult_type == "in_person":

            has_physical_consultation = True

            if recommended_arrival is None:

                recommended_arrival = (
                    appointment.initial_arrival
                )

    # --------------------------------------
    # Render digital token confirmation
    # --------------------------------------

    return render(
        request,
        "patient/multi_department_success.html",
        {

            "patient": patient,

            "visit": visit,

            "appointments": appointments,

            "recommended_arrival":
                recommended_arrival,

            "estimated_completion":
                format_estimated_time(
                    visit.estimated_completion_at
                ),

            "has_physical_consultation":
                has_physical_consultation,

            **estimation_status
        }
    )