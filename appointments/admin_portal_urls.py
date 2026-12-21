from django.urls import path

from .admin_portal_views import appointment_list


urlpatterns = [

    path(
        "",
        appointment_list,
        name="admin_appointment_list"
    ),

]