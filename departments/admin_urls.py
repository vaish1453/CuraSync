
from django.urls import path

from .admin_views import (
    department_list,
    department_add,
    department_edit,
    department_toggle,
)


urlpatterns = [

    path(
        "",
        department_list,
        name="admin_department_list"
    ),

    path(
        "add/",
        department_add,
        name="admin_department_add"
    ),

    path(
        "<int:department_id>/edit/",
        department_edit,
        name="admin_department_edit"
    ),

    path(
        "<int:department_id>/toggle/",
        department_toggle,
        name="admin_department_toggle"
    ),

]
