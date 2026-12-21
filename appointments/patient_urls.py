from django.urls import path

from .patient_views import (
    book_appointment,
    get_department_doctors,
    get_doctor_slots,
    confirm_appointment,
    booking_success
)

from .multi_department_views import (
    multi_department_booking,
    generate_multi_department_plan,
    confirm_multi_department_plan,
    multi_department_success
)


urlpatterns = [

    # Single appointment booking

    path(
        "book/",
        book_appointment,
        name="patient_book_appointment"
    ),

    path(
        "doctors/",
        get_department_doctors,
        name="patient_department_doctors"
    ),

    path(
        "slots/",
        get_doctor_slots,
        name="patient_doctor_slots"
    ),

    path(
        "confirm/",
        confirm_appointment,
        name="patient_confirm_appointment"
    ),

    path(
        "success/<int:appointment_id>/",
        booking_success,
        name="patient_booking_success"
    ),


    # Multi-department booking

    path(
        "multi-department/",
        multi_department_booking,
        name="patient_multi_department_booking"
    ),

    path(
        "multi-department/plan/",
        generate_multi_department_plan,
        name="patient_multi_department_plan"
    ),

    path(
        "multi-department/confirm/",
        confirm_multi_department_plan,
        name="patient_multi_department_confirm"
    ),

    path(
        "multi-department/success/<int:visit_id>/",
        multi_department_success,
        name="patient_multi_department_success"
    ),

]