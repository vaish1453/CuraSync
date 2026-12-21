from django.urls import path
from .views import DepartmentListView, DoctorListView

urlpatterns = [
    path("", DepartmentListView.as_view(), name="department-list"),
    path("doctors/", DoctorListView.as_view(), name="doctor-list"),
]