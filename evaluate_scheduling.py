import os
import django

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "curasync.settings"
)

django.setup()

from datetime import timedelta
from time import perf_counter
from statistics import mean
from unittest.mock import patch

from django.db import transaction
from django.utils import timezone

from accounts.models import PatientProfile, DoctorProfile
from appointments.models import Visit, Appointment, Token

from appointments.services import (
    get_compatible_slots,
    get_initial_estimates,
    TRANSITION_BUFFER_MINUTES
)

from appointments.multi_department_service import (
    recommend_multi_department_slots
)


# ==========================================
# 1. ORDINARY INDEPENDENT BOOKING
# ==========================================

def ordinary_booking(slots1, slots2):

    if not slots1 or not slots2:
        return None

    first = get_initial_estimates(slots1[0])
    second = get_initial_estimates(slots2[0])

    if first["estimated_start"] > second["estimated_start"]:
        first, second = second, first

    gap = (
        second["estimated_start"] -
        first["estimated_end"]
    ).total_seconds() / 60

    duration = (
        second["estimated_end"] -
        first["estimated_start"]
    ).total_seconds() / 60

    return {
        "gap": gap,
        "duration": duration,
        "valid": gap >= TRANSITION_BUFFER_MINUTES
    }


# ==========================================
# 2. EVALUATE ONE SCENARIO
# ==========================================

def evaluate_case(name, patient, doctor1, doctor2,
                  selected_date, slots1, slots2):

    print("\n" + "=" * 55)
    print(name)
    print("=" * 55)

    print("Department 1 available positions:", len(slots1))
    print("Department 2 available positions:", len(slots2))

    ordinary = ordinary_booking(slots1, slots2)

    if ordinary is None:
        print("Ordinary booking: Unavailable")

    elif not ordinary["valid"]:
        print("Ordinary booking: Conflict detected")

    else:
        print("Ordinary gap:", ordinary["gap"], "minutes")
        print("Ordinary span:", ordinary["duration"], "minutes")

    # Supply identical availability to the actual engine

    def controlled_availability(*args, **kwargs):

        doctor = kwargs["doctor"]

        if doctor.pk == doctor1.pk:
            return slots1

        return slots2

    with patch(
        "appointments.multi_department_service.get_compatible_slots",
        side_effect=controlled_availability
    ):

        start = perf_counter()

        plan = recommend_multi_department_slots(
            patient=patient,
            doctor1=doctor1,
            doctor2=doctor2,
            scheduled_date=selected_date,
            consult_type1="in_person",
            consult_type2="in_person"
        )

        elapsed = (perf_counter() - start) * 1000

    optimized_gap = plan["gap_minutes"]
    optimized_duration = plan["total_duration_minutes"]

    print("\nCuraSync result:")

    print(
        "First department:",
        plan["first_doctor"].department.name
    )

    print(
        "Second department:",
        plan["second_doctor"].department.name
    )

    print(
        "First consultation:",
        plan["first_slot"].start_time
    )

    print(
        "Second consultation:",
        plan["second_slot"].start_time
    )

    print("Optimized gap:", optimized_gap, "minutes")

    print(
        "Optimized span:",
        optimized_duration,
        "minutes"
    )

    print(
        "Execution time:",
        round(elapsed, 3),
        "ms"
    )

    assert optimized_gap >= TRANSITION_BUFFER_MINUTES

    print("Transition buffer test: PASSED")

    if ordinary and ordinary["valid"]:

        gap_reduction = (
            (ordinary["gap"] - optimized_gap)
            / ordinary["gap"]
        ) * 100

        duration_reduction = (
            (ordinary["duration"] - optimized_duration)
            / ordinary["duration"]
        ) * 100

        print(
            "Gap reduction:",
            round(gap_reduction, 2),
            "%"
        )

        print(
            "Span reduction:",
            round(duration_reduction, 2),
            "%"
        )

        return gap_reduction, duration_reduction

    print("Percentage comparison: Not applicable")

    return None


# ==========================================
# 3. DATABASE RECORD COUNTS
# ==========================================

def record_counts():

    return (
        Visit.objects.count(),
        Appointment.objects.count(),
        Token.objects.count()
    )


# ==========================================
# 4. RUN PERFORMANCE EVALUATION
# ==========================================

def run_evaluation():

    before = record_counts()

    results = []

    with transaction.atomic():

        patient = PatientProfile.objects.get(
            full_name="Rohan Nair"
        )

        doctor1 = DoctorProfile.objects.get(pk=1)
        doctor2 = DoctorProfile.objects.get(pk=3)

        # Select a future Monday

        selected_date = (
            timezone.localdate() + timedelta(days=28)
        )

        selected_date += timedelta(
            days=(0 - selected_date.weekday()) % 7
        )

        print("CURASYNC SCHEDULING EVALUATION")
        print("Test date:", selected_date)

        slots1 = list(get_compatible_slots(
            patient=patient,
            doctor=doctor1,
            scheduled_date=selected_date,
            consult_type="in_person"
        ))

        slots2 = list(get_compatible_slots(
            patient=patient,
            doctor=doctor2,
            scheduled_date=selected_date,
            consult_type="in_person"
        ))

        if len(slots1) < 10 or len(slots2) < 9:

            raise RuntimeError(
                "Insufficient availability for evaluation."
            )

        scenarios = [

            (
                "TEST 1: Normal availability",
                slots1,
                slots2
            ),

            (
                "TEST 2: Moderate availability difference",
                slots1,
                slots2[4:]
            ),

            (
                "TEST 3: High availability difference",
                slots1,
                slots2[8:]
            ),

            (
                "TEST 4: Reverse availability difference",
                slots1[9:],
                slots2
            )
        ]

        for name, available1, available2 in scenarios:

            result = evaluate_case(
                name,
                patient,
                doctor1,
                doctor2,
                selected_date,
                available1,
                available2
            )

            if result is not None:
                results.append(result)

        # Roll back temporary service positions

        transaction.set_rollback(True)

    after = record_counts()

    print("\n" + "=" * 55)
    print("FINAL EVALUATION SUMMARY")
    print("=" * 55)

    print("Total scenarios:", len(scenarios))

    print("Comparable scenarios:", len(results))

    if results:

        print(
            "Average gap reduction:",
            round(mean(r[0] for r in results), 2),
            "%"
        )

        print(
            "Average span reduction:",
            round(mean(r[1] for r in results), 2),
            "%"
        )

    print("Records before:", before)
    print("Records after:", after)
    print("Booking records unchanged:", before == after)


if __name__ == "__main__":
    run_evaluation()