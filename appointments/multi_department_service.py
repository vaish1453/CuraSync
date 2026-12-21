from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import ValidationError

from accounts.models import DoctorProfile, PatientProfile
from departments.models import Department

from .models import Appointment, Visit, Token

from .services import (
    get_compatible_slots,
    get_initial_estimates,
    TRANSITION_BUFFER_MINUTES,
    ACTIVE_STATUSES,
    _create_appointment_with_token
)


# ==========================================
# 1. INTELLIGENT MULTI-DEPARTMENT SCHEDULING
# ==========================================

def recommend_multi_department_slots(
    patient,
    doctor1,
    doctor2,
    scheduled_date,
    consult_type1="in_person",
    consult_type2="in_person"
):

    # Validate booking date

    if scheduled_date < timezone.localdate():

        raise ValidationError(
            "Cannot book tokens in the past."
        )

    # Validate doctor and department availability

    for doctor in [doctor1, doctor2]:

        if (
            not doctor.is_available
            or not doctor.user.is_active
            or doctor.user.role != "doctor"
            or not doctor.department_id
            or not doctor.department.is_active
        ):

            raise ValidationError(
                "One or both doctors are unavailable."
            )

    # Validate consultation modes

    for mode in [consult_type1, consult_type2]:

        if mode not in ["in_person", "video"]:

            raise ValidationError(
                "Invalid consultation type."
            )

    # Prevent same department selection

    if doctor1.department_id == doctor2.department_id:

        raise ValidationError(
            "Please select two different departments."
        )

    # Prevent duplicate active bookings

    for doctor in [doctor1, doctor2]:

        if Appointment.objects.filter(
            patient=patient,
            doctor=doctor,
            scheduled_date=scheduled_date,
            status__in=ACTIVE_STATUSES
        ).exists():

            raise ValidationError(
                f"You already have an active appointment "
                f"with {doctor.department.name} "
                f"on the selected date."
            )

    # --------------------------------------
    # Get available service positions
    # --------------------------------------

    try:

        slots1 = get_compatible_slots(
            patient=patient,
            doctor=doctor1,
            scheduled_date=scheduled_date,
            consult_type=consult_type1
        )

        slots2 = get_compatible_slots(
            patient=patient,
            doctor=doctor2,
            scheduled_date=scheduled_date,
            consult_type=consult_type2
        )

    except DjangoValidationError as error:

        raise ValidationError(error.messages)

    # --------------------------------------
    # Check token availability
    # --------------------------------------

    if not slots1 and not slots2:

        raise ValidationError(
            "Both departments are unavailable "
            "on the selected date."
        )

    if not slots1:

        raise ValidationError(
            f"{doctor1.department.name} has no "
            "compatible tokens. You can visit "
            f"{doctor2.department.name} on this date."
        )

    if not slots2:

        raise ValidationError(
            f"{doctor2.department.name} has no "
            "compatible tokens. You can visit "
            f"{doctor1.department.name} on this date."
        )

    # --------------------------------------
    # Physical transition allowance
    # --------------------------------------

    buffer_minutes = 0

    if (
        consult_type1 == "in_person"
        and consult_type2 == "in_person"
    ):

        buffer_minutes = TRANSITION_BUFFER_MINUTES

    buffer = timedelta(minutes=buffer_minutes)

    best_plan = None
    best_score = None

    # --------------------------------------
    # Calculate initial service estimates
    # --------------------------------------

    estimates1 = {
        slot.pk: get_initial_estimates(slot)
        for slot in slots1
    }

    estimates2 = {
        slot.pk: get_initial_estimates(slot)
        for slot in slots2
    }

    # --------------------------------------
    # Compare possible token combinations
    # --------------------------------------

    for slot1 in slots1:

        for slot2 in slots2:

            estimate1 = estimates1[slot1.pk]
            estimate2 = estimates2[slot2.pk]

            start1 = estimate1["estimated_start"]
            end1 = estimate1["estimated_end"]

            start2 = estimate2["estimated_start"]
            end2 = estimate2["estimated_end"]

            # Option 1: Doctor 1 followed by Doctor 2

            if end1 + buffer <= start2:

                first_slot = slot1
                second_slot = slot2

                first_doctor = doctor1
                second_doctor = doctor2

                first_mode = consult_type1
                second_mode = consult_type2

                first_estimate = estimate1
                second_estimate = estimate2

            # Option 2: Doctor 2 followed by Doctor 1

            elif end2 + buffer <= start1:

                first_slot = slot2
                second_slot = slot1

                first_doctor = doctor2
                second_doctor = doctor1

                first_mode = consult_type2
                second_mode = consult_type1

                first_estimate = estimate2
                second_estimate = estimate1

            else:

                # Reject conflicting estimated timings

                continue

            first_start = first_estimate["estimated_start"]
            first_end = first_estimate["estimated_end"]

            second_start = second_estimate["estimated_start"]
            second_end = second_estimate["estimated_end"]

            # --------------------------------------
            # Calculate recommended arrival
            # --------------------------------------

            arrival = first_estimate["recommended_arrival"]

            completion = second_end

            gap = second_start - first_end

            total_duration = second_end - first_start

            gap_minutes = int(
                gap.total_seconds() / 60
            )

            duration_minutes = int(
                total_duration.total_seconds() / 60
            )

            # --------------------------------------
            # Optimization priorities
            # --------------------------------------
            # 1. Minimum estimated gap
            # 2. Minimum consultation span
            # 3. Earliest estimated completion
            # --------------------------------------

            score = (
                gap_minutes,
                duration_minutes,
                completion
            )

            if best_score is None or score < best_score:

                best_score = score

                best_plan = {

                    "scheduled_date": scheduled_date,

                    "first_doctor": first_doctor,
                    "first_slot": first_slot,
                    "first_mode": first_mode,

                    "second_doctor": second_doctor,
                    "second_slot": second_slot,
                    "second_mode": second_mode,

                    "first_estimated_start": first_start,
                    "first_estimated_end": first_end,

                    "second_estimated_start": second_start,
                    "second_estimated_end": second_end,

                    "recommended_arrival": (
                        timezone.make_naive(arrival)
                    ),

                    "estimated_completion": (
                        timezone.make_naive(completion)
                    ),

                    "gap_minutes": gap_minutes,

                    "total_duration_minutes":
                        duration_minutes,

                    "transition_buffer_minutes":
                        buffer_minutes,

                    "estimate_type": "preliminary"
                }

    # --------------------------------------
    # Handle unavailable combined plans
    # --------------------------------------

    if best_plan is None:

        raise ValidationError(
            "No suitable combined token plan "
            "is available. Please select another date "
            "or book a single department."
        )

    return best_plan


# ==========================================
# 2. ATOMIC MULTI-DEPARTMENT TOKEN BOOKING
# ==========================================

@transaction.atomic
def confirm_multi_department_booking(
    patient,
    doctor1,
    doctor2,
    scheduled_date,
    first_slot_id,
    second_slot_id,
    consult_type1="in_person",
    consult_type2="in_person",
    reason1="",
    reason2=""
):

    # Validate department selection

    if (
        not doctor1.department_id
        or not doctor2.department_id
    ):

        raise ValidationError(
            "One or both doctors have no assigned department."
        )

    if doctor1.department_id == doctor2.department_id:

        raise ValidationError(
            "Please select two different departments."
        )

    # --------------------------------------
    # Lock departments in consistent order
    # --------------------------------------

    department_ids = sorted([
        doctor1.department_id,
        doctor2.department_id
    ])

    departments = list(
        Department.objects.select_for_update()
        .filter(pk__in=department_ids)
        .order_by("pk")
    )

    if len(departments) != 2 or any(
        not department.is_active
        for department in departments
    ):

        raise ValidationError(
            "One or both departments are unavailable."
        )

    # --------------------------------------
    # Lock doctors in consistent order
    # --------------------------------------

    doctor_ids = sorted([
        doctor1.pk,
        doctor2.pk
    ])

    locked_doctors = {
        doctor.pk: doctor
        for doctor in
        DoctorProfile.objects.select_for_update()
        .filter(pk__in=doctor_ids)
        .order_by("pk")
    }

    if len(locked_doctors) != 2:

        raise ValidationError(
            "One or both doctors are unavailable."
        )

    doctor1 = locked_doctors[doctor1.pk]
    doctor2 = locked_doctors[doctor2.pk]

    # Verify department assignments

    if (
        not doctor1.department_id
        or not doctor2.department_id
        or sorted([
            doctor1.department_id,
            doctor2.department_id
        ]) != department_ids
    ):

        raise ValidationError(
            "Doctor department details have changed."
        )

    # Lock patient

    patient = PatientProfile.objects.select_for_update().get(
        pk=patient.pk
    )

    # --------------------------------------
    # Regenerate recommended token plan
    # --------------------------------------

    plan = recommend_multi_department_slots(
        patient=patient,
        doctor1=doctor1,
        doctor2=doctor2,
        scheduled_date=scheduled_date,
        consult_type1=consult_type1,
        consult_type2=consult_type2
    )

    # Reject outdated recommendations

    if (
        plan["first_slot"].pk != first_slot_id
        or plan["second_slot"].pk != second_slot_id
    ):

        raise ValidationError(
            "The recommended token plan has changed. "
            "Please review the updated plan and confirm again."
        )

    # --------------------------------------
    # Create one shared hospital visit
    # --------------------------------------

    visit = Visit.objects.create(
        patient=patient,
        visit_date=scheduled_date,
        status="scheduled",

        recommended_arrival_at=timezone.make_aware(
            plan["recommended_arrival"]
        ),

        estimated_completion_at=timezone.make_aware(
            plan["estimated_completion"]
        )
    )

    # Match consultation reasons with doctors

    reasons = {
        doctor1.pk: reason1,
        doctor2.pk: reason2
    }

    # --------------------------------------
    # Create first appointment and token
    # --------------------------------------

    first_appointment = _create_appointment_with_token(
        patient=patient,
        doctor=plan["first_doctor"],
        department=plan["first_doctor"].department,
        scheduled_date=scheduled_date,
        scheduled_time=plan["first_slot"].start_time,
        consult_type=plan["first_mode"],
        reason=reasons[plan["first_doctor"].pk],
        slot_id=plan["first_slot"].pk,
        visit=visit,
        optimized_allocation=True
    )

    first_appointment.recommended_order = 1

    first_appointment.save()

    # --------------------------------------
    # Create second appointment and token
    # --------------------------------------

    second_appointment = _create_appointment_with_token(
        patient=patient,
        doctor=plan["second_doctor"],
        department=plan["second_doctor"].department,
        scheduled_date=scheduled_date,
        scheduled_time=plan["second_slot"].start_time,
        consult_type=plan["second_mode"],
        reason=reasons[plan["second_doctor"].pk],
        slot_id=plan["second_slot"].pk,
        visit=visit,
        optimized_allocation=True
    )

    second_appointment.recommended_order = 2

    second_appointment.save()

    # --------------------------------------
    # Retrieve generated digital tokens
    # --------------------------------------

    first_token = Token.objects.get(
        appointment=first_appointment
    )

    second_token = Token.objects.get(
        appointment=second_appointment
    )

    # --------------------------------------
    # Return confirmed token details
    # --------------------------------------

    return {

        "visit": visit,

        "first_appointment": first_appointment,

        "second_appointment": second_appointment,

        "first_token": first_token,

        "second_token": second_token,

        "recommended_arrival":
            plan["recommended_arrival"],

        "estimated_completion":
            plan["estimated_completion"],

        "gap_minutes": plan["gap_minutes"],

        "total_duration_minutes":
            plan["total_duration_minutes"],

        "estimate_type": "preliminary"
    }