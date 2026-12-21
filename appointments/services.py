from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import ValidationError

from accounts.models import DoctorProfile, PatientProfile
from departments.models import DoctorSlot
from departments.services import get_available_slots

from .models import Appointment, Token, Visit


# ==========================================
# SCHEDULING RULES
# ==========================================

TRANSITION_BUFFER_MINUTES = 10
ARRIVAL_BUFFER_MINUTES = 20

ACTIVE_STATUSES = [
    "booked",
    "checked_in",
    "in_progress"
]


# ==========================================
# 1. GENERATE TOKEN NUMBER
# ==========================================

def _next_token_number(
    doctor,
    token_date,
    consult_type
):

    last_number = Token.objects.filter(
        doctor=doctor,
        token_date=token_date,
        consult_type=consult_type
    ).aggregate(
        maximum=Max("token_number")
    )["maximum"]

    return (last_number or 0) + 1


# ==========================================
# 2. GENERATE TOKEN DISPLAY CODE
# ==========================================

def _generate_display_code(
    doctor,
    consult_type,
    number
):

    prefix = (
        "P" if consult_type == "in_person"
        else "V"
    )

    return (
        f"D{doctor.pk:02d}-"
        f"{prefix}{number:03d}"
    )


# ==========================================
# 3. INITIAL CONSULTATION ESTIMATION
# ==========================================

def get_initial_estimates(slot):

    estimated_start = timezone.make_aware(
        datetime.combine(
            slot.slot_date,
            slot.start_time
        )
    )

    estimated_end = timezone.make_aware(
        datetime.combine(
            slot.slot_date,
            slot.end_time
        )
    )

    recommended_arrival = estimated_start - timedelta(
        minutes=ARRIVAL_BUFFER_MINUTES
    )

    return {
        "estimated_start": estimated_start,
        "estimated_end": estimated_end,
        "recommended_arrival": recommended_arrival
    }


# ==========================================
# 4. INITIAL WAITING TIME ESTIMATION
# ==========================================

def _estimate_wait(slot):

    estimates = get_initial_estimates(slot)

    session_start = timezone.make_aware(
        datetime.combine(
            slot.slot_date,
            slot.schedule.start_time
        )
    )

    reference_time = max(
        session_start,
        timezone.now()
    )

    waiting_minutes = (
        estimates["estimated_start"] - reference_time
    ).total_seconds() / 60

    return max(0, int(waiting_minutes))


# ==========================================
# 5. GET EXISTING PATIENT APPOINTMENTS
# ==========================================

def get_patient_appointments(
    patient,
    scheduled_date
):

    return list(
        Appointment.objects.filter(
            patient=patient,
            scheduled_date=scheduled_date,
            status__in=ACTIVE_STATUSES
        ).select_related("slot", "doctor")
    )


# ==========================================
# 6. CHECK SLOT COMPATIBILITY
# ==========================================

def is_slot_compatible(
    slot,
    existing_appointments,
    consult_type="in_person"
):

    candidate_start = datetime.combine(
        slot.slot_date,
        slot.start_time
    )

    candidate_end = datetime.combine(
        slot.slot_date,
        slot.end_time
    )

    for appointment in existing_appointments:

        if appointment.slot_id:

            existing_start = datetime.combine(
                appointment.scheduled_date,
                appointment.slot.start_time
            )

            existing_end = datetime.combine(
                appointment.scheduled_date,
                appointment.slot.end_time
            )

        elif appointment.scheduled_time:

            existing_start = datetime.combine(
                appointment.scheduled_date,
                appointment.scheduled_time
            )

            existing_end = existing_start + timedelta(
                minutes=appointment.doctor.consultation_duration_minutes
            )

        else:

            return False

        buffer_minutes = 0

        if (
            consult_type == "in_person"
            and appointment.consult_type == "in_person"
        ):

            buffer_minutes = TRANSITION_BUFFER_MINUTES

        buffer = timedelta(
            minutes=buffer_minutes
        )

        conflict = (
            candidate_start < existing_end + buffer
            and candidate_end + buffer > existing_start
        )

        if conflict:

            return False

    return True


# ==========================================
# 7. FINAL PATIENT CONFLICT CHECK
# ==========================================

def _check_patient_conflict(
    patient,
    slot,
    consult_type="in_person"
):

    existing_appointments = get_patient_appointments(
        patient,
        slot.slot_date
    )

    if not is_slot_compatible(
        slot,
        existing_appointments,
        consult_type
    ):

        raise ValidationError({
            "appointment":
                "This consultation overlaps with an "
                "existing appointment or does not allow "
                "sufficient transition time."
        })


# ==========================================
# 8. SMART SERVICE POSITION RECOMMENDATION
# ==========================================

def get_compatible_slots(
    patient,
    doctor,
    scheduled_date,
    consult_type="in_person"
):

    available_slots = get_available_slots(
        doctor=doctor,
        slot_date=scheduled_date,
        consult_type=consult_type
    ).order_by("start_time", "pk")

    existing_appointments = get_patient_appointments(
        patient,
        scheduled_date
    )

    compatible_slots = []

    for slot in available_slots:

        if is_slot_compatible(
            slot,
            existing_appointments,
            consult_type
        ):

            compatible_slots.append(slot)

    return compatible_slots


# ==========================================
# 9. PUBLIC SINGLE APPOINTMENT SERVICE
# ==========================================

def create_appointment_with_token(
    patient,
    doctor,
    department,
    scheduled_date,
    scheduled_time=None,
    consult_type="in_person",
    reason="",
    slot_id=None,
    visit=None
):

    return _create_appointment_with_token(
        patient=patient,
        doctor=doctor,
        department=department,
        scheduled_date=scheduled_date,
        scheduled_time=scheduled_time,
        consult_type=consult_type,
        reason=reason,
        slot_id=slot_id,
        visit=visit,
        optimized_allocation=False
    )


# ==========================================
# 10. INTERNAL TOKEN BOOKING SERVICE
# ==========================================

@transaction.atomic
def _create_appointment_with_token(
    patient,
    doctor,
    department,
    scheduled_date,
    scheduled_time=None,
    consult_type="in_person",
    reason="",
    slot_id=None,
    visit=None,
    *,
    optimized_allocation=False
):

    # Lock doctor

    doctor = DoctorProfile.objects.select_for_update().get(
        pk=doctor.pk
    )

    # Lock patient

    patient = PatientProfile.objects.select_for_update().get(
        pk=patient.pk
    )

    # Validate booking date

    if scheduled_date < timezone.localdate():

        raise ValidationError({
            "scheduled_date":
                "Cannot book an appointment in the past."
        })

    # Validate doctor availability

    if (
        not doctor.is_available
        or not doctor.user.is_active
        or doctor.user.role != "doctor"
    ):

        raise ValidationError({
            "doctor": "Doctor is not available."
        })

    # Validate department

    if (
        doctor.department_id != department.pk
        or not doctor.department.is_active
    ):

        raise ValidationError({
            "department":
                "Doctor is not available in this department."
        })

    # Validate consultation type

    if consult_type not in ["in_person", "video"]:

        raise ValidationError({
            "consult_type":
                "Invalid consultation type."
        })

    # Prevent duplicate appointments

    duplicate = Appointment.objects.filter(
        patient=patient,
        doctor=doctor,
        scheduled_date=scheduled_date,
        status__in=ACTIVE_STATUSES
    ).exists()

    if duplicate:

        raise ValidationError({
            "appointment":
                "You already have an active appointment "
                "with this doctor on the selected date."
        })

    # --------------------------------------
    # Find compatible service positions
    # --------------------------------------

    try:

        compatible_slots = get_compatible_slots(
            patient=patient,
            doctor=doctor,
            scheduled_date=scheduled_date,
            consult_type=consult_type
        )

    except DjangoValidationError as error:

        raise ValidationError({
            "schedule": error.messages
        })

    if not compatible_slots:

        raise ValidationError({
            "appointment":
                "No compatible consultation tokens are "
                "available. Please select another date."
        })

    # --------------------------------------
    # Intelligent allocation
    # --------------------------------------

    if optimized_allocation:

        # Internal multi-department allocation

        if slot_id is None or visit is None:

            raise ValidationError({
                "slot":
                    "An optimized service position and "
                    "shared visit are required."
            })

        slot = next(
            (
                available_slot
                for available_slot in compatible_slots
                if available_slot.pk == slot_id
            ),
            None
        )

        if slot is None:

            raise ValidationError({
                "slot":
                    "The recommended service position is "
                    "no longer available. "
                    "Please generate a new plan."
            })

    else:

        # Single-department allocation

        slot = compatible_slots[0]

        if (
            slot_id is not None
            and slot.pk != slot_id
        ):

            raise ValidationError({
                "slot":
                    "The recommended estimate has changed. "
                    "Please review the updated estimate."
            })

    # Validate previously recommended time

    if (
        scheduled_time is not None
        and slot.start_time != scheduled_time
    ):

        raise ValidationError({
            "scheduled_time":
                "The recommended estimate has changed. "
                "Please review and confirm again."
        })

    # --------------------------------------
    # Lock selected service position
    # --------------------------------------

    slot = DoctorSlot.objects.select_for_update().get(
        pk=slot.pk
    )

    already_reserved = Appointment.objects.filter(
        slot=slot
    ).exclude(
        status__in=["cancelled", "no_show"]
    ).exists()

    if already_reserved or slot.is_blocked:

        raise ValidationError({
            "slot":
                "This service position is no longer available."
        })

    # Final patient conflict check

    _check_patient_conflict(
        patient=patient,
        slot=slot,
        consult_type=consult_type
    )

    # --------------------------------------
    # Calculate initial estimates
    # --------------------------------------

    estimates = get_initial_estimates(slot)

    # --------------------------------------
    # Create or reuse hospital visit
    # --------------------------------------

    if visit is None:

        visit = Visit.objects.create(
            patient=patient,
            visit_date=scheduled_date,
            status="scheduled",
            recommended_arrival_at=(
                estimates["recommended_arrival"]
            ),
            estimated_completion_at=(
                estimates["estimated_end"]
            )
        )

    elif (
        visit.patient_id != patient.pk
        or visit.visit_date != scheduled_date
        or visit.status != "scheduled"
    ):

        raise ValidationError({
            "visit": "Invalid visit."
        })

    # --------------------------------------
    # Create appointment
    # --------------------------------------

    appointment = Appointment(
        visit=visit,
        patient=patient,
        doctor=doctor,
        department=department,
        slot=slot,
        scheduled_date=scheduled_date,
        scheduled_time=slot.start_time,
        consult_type=consult_type,
        reason=reason,
        status="booked",
        estimated_start_at=estimates["estimated_start"],
        estimated_end_at=estimates["estimated_end"]
    )

    try:

        appointment.full_clean()

    except DjangoValidationError as error:

        raise ValidationError({
            "appointment": error.messages
        })

    appointment.save()

    # --------------------------------------
    # Generate digital token
    # --------------------------------------

    number = _next_token_number(
        doctor=doctor,
        token_date=scheduled_date,
        consult_type=consult_type
    )

    display_code = _generate_display_code(
        doctor=doctor,
        consult_type=consult_type,
        number=number
    )

    token = Token(
        appointment=appointment,
        doctor=doctor,
        token_date=scheduled_date,
        consult_type=consult_type,
        token_number=number,
        display_code=display_code,
        estimated_wait_minutes=_estimate_wait(slot),
        is_active=True
    )

    try:

        token.full_clean()

    except DjangoValidationError as error:

        raise ValidationError({
            "token": error.messages
        })

    token.save()

    return appointment