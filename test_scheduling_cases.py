import os
import django

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "curasync.settings"
)

django.setup()

from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone
from django.db import transaction
from rest_framework.exceptions import ValidationError

from accounts.models import PatientProfile, DoctorProfile

from appointments.models import Visit, Appointment, Token

from appointments.services import get_compatible_slots

from appointments.multi_department_service import (
    recommend_multi_department_slots
)


def test_case(name, function, expected_message):

    try:
        function()
        print(name, ": FAILED - Booking accepted")

    except ValidationError as error:

        if expected_message.lower() in str(error).lower():
            print(name, ": PASSED")
        else:
            print(name, ": FAILED - Unexpected error")

        print("Message:", error)

    print("-" * 55)


def counts():
    return (
        Visit.objects.count(),
        Appointment.objects.count(),
        Token.objects.count()
    )


before = counts()

with transaction.atomic():

    patient = PatientProfile.objects.get(
        full_name="Rohan Nair"
    )

    doctor1 = DoctorProfile.objects.get(pk=1)
    doctor2 = DoctorProfile.objects.get(pk=3)

    selected_date = timezone.localdate() + timedelta(days=28)

    selected_date += timedelta(
        days=(0 - selected_date.weekday()) % 7
    )

    def recommend(d1=doctor1, d2=doctor2,
                  day=selected_date, mode="in_person"):

        return recommend_multi_department_slots(
            patient=patient,
            doctor1=d1,
            doctor2=d2,
            scheduled_date=day,
            consult_type1=mode,
            consult_type2="in_person"
        )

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

    if not slots1 or not slots2:
        raise RuntimeError("Test date has insufficient availability.")

    print("\nCURASYNC NEGATIVE-CASE TESTING")
    print("=" * 55)

    # Test 1: Same department

    test_case(
        "Same department selection",
        lambda: recommend(d2=doctor1),
        "two different departments"
    )

    # Test 2: Past date

    test_case(
        "Past date booking",
        lambda: recommend(
            day=timezone.localdate() - timedelta(days=1)
        ),
        "past"
    )

    # Test 3: Invalid consultation mode

    test_case(
        "Invalid consultation mode",
        lambda: recommend(mode="invalid"),
        "Invalid consultation type"
    )

    # Test 4: Both departments unavailable

    with patch(
        "appointments.multi_department_service.get_compatible_slots",
        return_value=[]
    ):

        test_case(
            "Both departments unavailable",
            recommend,
            "Both departments are unavailable"
        )

    # Test 5: One department unavailable

    with patch(
        "appointments.multi_department_service.get_compatible_slots",
        side_effect=[[], slots2]
    ):

        test_case(
            "One department unavailable",
            recommend,
            "has no compatible tokens"
        )

    # Test 6: Conflicting consultation timings

    with patch(
        "appointments.multi_department_service.get_compatible_slots",
        side_effect=[slots1[:1], slots2[:1]]
    ):

        test_case(
            "Overlapping consultations",
            recommend,
            "No suitable combined token plan"
        )

    transaction.set_rollback(True)


after = counts()

print("\nDATABASE VERIFICATION")
print("Records before:", before)
print("Records after:", after)
print("Booking records unchanged:", before == after)