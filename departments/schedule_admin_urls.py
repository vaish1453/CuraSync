from django.urls import path

from .schedule_admin_views import (
    schedule_list,
    schedule_create,
    schedule_edit,
)

urlpatterns = [

    path(
        "",
        schedule_list,
        name="admin_schedule_list"
    ),

    path(
        "create/",
        schedule_create,
        name="admin_schedule_create"
    ),

    path(
        "<int:schedule_id>/edit/",
        schedule_edit,
        name="admin_schedule_edit"
    ),

]