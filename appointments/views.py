from django.utils import timezone
from django.utils.dateparse import parse_date
from django.db import transaction

from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from accounts.models import DoctorProfile, PatientProfile
from departments.models import Department

from .models import Appointment, Token

from .serializers import (
    AppointmentSerializer,
    BookAppointmentSerializer,
)

from .services import create_appointment_with_token


# ==========================================
# 1. PATIENT PERMISSION
# ==========================================

class IsPatient(permissions.BasePermission):

    message = "Complete your patient registration first."

    def has_permission(self, request, view):

        return (
            request.user.is_authenticated
            and request.user.is_active
            and request.user.role == "patient"
            and PatientProfile.objects.filter(
                user=request.user
            ).exists()
        )


# ==========================================
# 2. DOCTOR PERMISSION
# ==========================================

class IsDoctor(permissions.BasePermission):

    message = "Doctor access required."

    def has_permission(self, request, view):

        return (
            request.user.is_authenticated
            and request.user.is_active
            and request.user.role == "doctor"
            and DoctorProfile.objects.filter(
                user=request.user
            ).exists()
        )


# ==========================================
# 3. BOOK SINGLE APPOINTMENT
# ==========================================

class BookAppointmentView(APIView):

    permission_classes = [IsPatient]

    def post(self, request):

        payload = BookAppointmentSerializer(
            data=request.data
        )

        payload.is_valid(raise_exception=True)

        data = payload.validated_data

        # Check department availability
        try:

            department = Department.objects.get(
                id=data["department_id"],
                is_active=True
            )

        except Department.DoesNotExist:

            raise ValidationError({
                "department_id":
                    "Department is not available."
            })

        # Check doctor availability
        try:

            doctor = DoctorProfile.objects.get(
                id=data["doctor_id"],
                department=department,
                is_available=True,
                user__is_active=True,
                user__role="doctor"
            )

        except DoctorProfile.DoesNotExist:

            raise ValidationError({
                "doctor_id":
                    "Doctor is not available in this department."
            })

        # Create appointment and token
        appointment = create_appointment_with_token(
            patient=request.user.patient_profile,
            doctor=doctor,
            department=department,
            scheduled_date=data["scheduled_date"],
            scheduled_time=data.get("scheduled_time"),
            consult_type=data["consult_type"],
            reason=data["reason"]
        )

        return Response(
            AppointmentSerializer(appointment).data,
            status=status.HTTP_201_CREATED
        )


# ==========================================
# 4. PATIENT APPOINTMENT HISTORY
# ==========================================

class MyAppointmentsView(generics.ListAPIView):

    serializer_class = AppointmentSerializer

    permission_classes = [IsPatient]

    def get_queryset(self):

        return Appointment.objects.filter(
            patient=self.request.user.patient_profile
        ).select_related(
            "patient",
            "doctor__user",
            "department",
            "visit",
            "token"
        ).order_by(
            "-scheduled_date",
            "-created_at"
        )


# ==========================================
# 5. DOCTOR APPOINTMENT LIST
# ==========================================

class DoctorAppointmentsView(generics.ListAPIView):

    serializer_class = AppointmentSerializer

    permission_classes = [IsDoctor]

    def get_queryset(self):

        queryset = Appointment.objects.filter(
            doctor=self.request.user.doctor_profile
        ).select_related(
            "patient",
            "doctor__user",
            "department",
            "visit",
            "token"
        )

        date_param = self.request.query_params.get(
            "date"
        )

        if date_param:

            try:
                selected_date = parse_date(date_param)
            except ValueError:
                selected_date = None

            if selected_date is None:

                raise ValidationError({
                    "date":
                        "Use YYYY-MM-DD date format."
                })

            queryset = queryset.filter(
                scheduled_date=selected_date
            )

        return queryset.order_by(
            "scheduled_date",
            "scheduled_time",
            "id"
        )


# ==========================================
# 6. UPDATE APPOINTMENT STATUS
# ==========================================

class UpdateStatusView(APIView):

    permission_classes = [IsDoctor]

    ALLOWED_TRANSITIONS = {

        "booked": {
            "checked_in",
            "no_show"
        },

        "checked_in": {
            "in_progress",
            "no_show"
        },

        "in_progress": {
            "completed"
        },

        "completed": set(),

        "cancelled": set(),

        "no_show": set()
    }

    @transaction.atomic
    def patch(self, request, pk):

        # Lock doctor to prevent simultaneous consultations
        doctor = DoctorProfile.objects.select_for_update().get(
            user=request.user
        )

        try:

            appointment = (
                Appointment.objects
                .select_for_update()
                .get(
                    pk=pk,
                    doctor=doctor
                )
            )

        except Appointment.DoesNotExist:

            return Response(
                {"detail": "Appointment not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        new_status = request.data.get("status")

        allowed = self.ALLOWED_TRANSITIONS.get(
            appointment.status,
            set()
        )

        if (
            not isinstance(new_status, str)
            or new_status not in allowed
        ):

            raise ValidationError({
                "status": "Invalid status transition.",
                "current_status": appointment.status,
                "allowed_statuses": sorted(allowed)
            })

        now = timezone.now()

        # Check-in
        if new_status == "checked_in":

            if appointment.scheduled_date != timezone.localdate():

                raise ValidationError({
                    "status":
                        "Check-in is allowed only on the appointment date."
                })

            appointment.checked_in_at = now

        # Start consultation
        elif new_status == "in_progress":

            if appointment.scheduled_date != timezone.localdate():

                raise ValidationError({
                    "status":
                        "Appointment is not scheduled for today."
                })

            # Lock patient to prevent consultation conflicts
            PatientProfile.objects.select_for_update().get(
                pk=appointment.patient_id
            )

            doctor_busy = Appointment.objects.filter(
                doctor=doctor,
                status="in_progress"
            ).exclude(
                pk=appointment.pk
            ).exists()

            if doctor_busy:

                raise ValidationError({
                    "status":
                        "Doctor is already attending another patient."
                })

            patient_busy = Appointment.objects.filter(
                patient=appointment.patient,
                status="in_progress"
            ).exclude(
                pk=appointment.pk
            ).exists()

            if patient_busy:

                raise ValidationError({
                    "status":
                        "Patient is currently attending another consultation."
                })

            appointment.started_at = now

        # Complete consultation
        elif new_status == "completed":

            appointment.completed_at = now

        # No show
        elif new_status == "no_show":

            if appointment.scheduled_date > timezone.localdate():

                raise ValidationError({
                    "status":
                        "Cannot mark a future appointment as no-show."
                })

        appointment.status = new_status

        appointment.save()

        # Deactivate token after consultation or no-show
        if new_status in ["completed", "no_show"]:

            Token.objects.filter(
                appointment=appointment
            ).update(
                is_active=False,
                estimated_wait_minutes=0
            )

        return Response(
            AppointmentSerializer(appointment).data,
            status=status.HTTP_200_OK
        )