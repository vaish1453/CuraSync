
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from accounts.models import DoctorProfile
from .models import DoctorSchedule, DoctorSlot


# ==========================================
# 1. GENERATE DOCTOR SLOTS
# ==========================================

@transaction.atomic
def generate_doctor_slots(doctor, slot_date):

    if slot_date < timezone.localdate():
        raise ValidationError(
            "Cannot generate slots for a past date."
        )

    # Lock doctor to prevent duplicate slot generation
    doctor = DoctorProfile.objects.select_for_update().get(
        pk=doctor.pk
    )

    if (
        not doctor.is_available
        or not doctor.user.is_active
        or doctor.user.role != "doctor"
        or not doctor.department_id
        or not doctor.department.is_active
    ):
        raise ValidationError("Doctor is not available.")

    schedules = DoctorSchedule.objects.filter(
        doctor=doctor,
        weekday=slot_date.weekday(),
        is_active=True
    ).order_by("start_time")

    duration = doctor.consultation_duration_minutes

    if duration <= 0:
        raise ValidationError(
            "Invalid consultation duration."
        )

    generated_slots = []

    for schedule in schedules:

        shift_start = datetime.combine(
            slot_date,
            schedule.start_time
        )

        shift_end = datetime.combine(
            slot_date,
            schedule.end_time
        )

        total_minutes = int(
            (shift_end - shift_start).total_seconds() / 60
        )

        time_capacity = total_minutes // duration

        actual_capacity = min(
            schedule.max_tokens,
            time_capacity
        )

        current_start = shift_start

        for number in range(1, actual_capacity + 1):

            current_end = current_start + timedelta(
                minutes=duration
            )

            slot = DoctorSlot.objects.filter(
                schedule=schedule,
                slot_date=slot_date,
                slot_number=number
            ).first()

            if slot is None:

                slot = DoctorSlot(
                    schedule=schedule,
                    slot_date=slot_date,
                    slot_number=number,
                    start_time=current_start.time(),
                    end_time=current_end.time()
                )

                slot.full_clean()
                slot.save()

            elif (
                slot.start_time != current_start.time()
                or slot.end_time != current_end.time()
            ):
                raise ValidationError(
                    "Existing slots conflict with the "
                    "updated doctor schedule."
                )

            generated_slots.append(slot)

            current_start = current_end

    return generated_slots


# ==========================================
# 2. GET AVAILABLE DOCTOR SLOTS
# ==========================================

def get_available_slots(
    doctor,
    slot_date,
    consult_type="in_person"
):

    from appointments.models import Appointment

    if consult_type not in ["in_person", "video"]:
        raise ValidationError(
            "Invalid consultation type."
        )

    slots = generate_doctor_slots(
        doctor=doctor,
        slot_date=slot_date
    )

    slot_ids = [slot.pk for slot in slots]

    # Slots already reserved by patients
    reserved_slots = Appointment.objects.filter(
        slot_id__in=slot_ids
    ).exclude(
        status__in=["cancelled", "no_show"]
    ).values_list(
        "slot_id",
        flat=True
    )

    available_slots = DoctorSlot.objects.filter(
        id__in=slot_ids,
        is_blocked=False,
        schedule__is_active=True,
        schedule__consultation_mode__in=[
            consult_type,
            "hybrid"
        ]
    ).exclude(
        id__in=reserved_slots
    )

    # Exclude slots whose start time has passed
    if slot_date == timezone.localdate():

        available_slots = available_slots.filter(
            start_time__gt=timezone.localtime().time()
        )

    return available_slots.select_related(
        "schedule",
        "schedule__doctor"
    ).order_by("start_time")
