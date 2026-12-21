from django.db.models import Prefetch

from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError

from .models import Department, DoctorSchedule

from .serializers import (
    DepartmentSerializer,
    DoctorListSerializer
)

from accounts.models import DoctorProfile


# 1. List Active Departments
class DepartmentListView(generics.ListAPIView):

    queryset = Department.objects.filter(
        is_active=True
    ).order_by("name")

    serializer_class = DepartmentSerializer

    permission_classes = [
        permissions.AllowAny
    ]


# 2. List Available Doctors
class DoctorListView(generics.ListAPIView):

    serializer_class = DoctorListSerializer

    permission_classes = [
        permissions.AllowAny
    ]

    def get_queryset(self):

        queryset = DoctorProfile.objects.filter(
            is_available=True,
            user__is_active=True,
            user__role="doctor",
            department__is_active=True
        ).select_related(
            "user",
            "department"
        ).prefetch_related(
            Prefetch(
                "schedules",
                queryset=DoctorSchedule.objects.filter(
                    is_active=True
                ).order_by("weekday", "start_time"),
                to_attr="active_schedules"
            )
        ).order_by(
            "user__first_name",
            "id"
        )

        department_id = self.request.query_params.get(
            "department"
        )

        if department_id is not None:

            try:
                department_id = int(department_id)

                if department_id <= 0:
                    raise ValueError

            except ValueError:
                raise ValidationError({
                    "department": "Invalid department ID."
                })

            queryset = queryset.filter(
                department_id=department_id
            )

        return queryset