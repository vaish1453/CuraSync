from django.urls import path

from .patient_admin_views import patient_list


urlpatterns = [

    path(
        "",
        patient_list,
        name="admin_patient_list"
    ),

]