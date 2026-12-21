from django.urls import path
from .views import (
    BookAppointmentView, 
    MyAppointmentsView, 
    DoctorAppointmentsView, # 👈 New
    UpdateStatusView        # 👈 New
)

urlpatterns = [
    path("book/", BookAppointmentView.as_view(), name="book-appointment"),
    path("my/", MyAppointmentsView.as_view(), name="my-appointments"),
    path("doctor/", DoctorAppointmentsView.as_view(), name="doctor-appointments"), # 👈 New
    path("<int:pk>/status/", UpdateStatusView.as_view(), name="update-status"),    # 👈 New
]