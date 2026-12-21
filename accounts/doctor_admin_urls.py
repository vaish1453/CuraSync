from django.urls import path

from .doctor_admin_views import (
    doctor_list,
    doctor_register,
    doctor_edit,
)

urlpatterns = [

    path(
        "",
        doctor_list,
        name="admin_doctor_list"
    ),

    path(
        "register/",
        doctor_register,
        name="admin_doctor_register"
    ),

    path(
        "<int:doctor_id>/edit/",
        doctor_edit,
        name="admin_doctor_edit"
    ),

]