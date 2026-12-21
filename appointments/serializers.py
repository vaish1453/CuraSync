from rest_framework import serializers
from django.utils import timezone

from .models import Appointment, Token, Visit


# 1. Digital Token Serializer
class TokenSerializer(serializers.ModelSerializer):

    class Meta:
        model = Token

        fields = [
            "id",
            "token_number",
            "display_code",
            "token_date",
            "estimated_wait_minutes",
            "is_active",
            "created_at"
        ]

        read_only_fields = fields


# 2. Appointment Serializer
class AppointmentSerializer(serializers.ModelSerializer):

    token = TokenSerializer(read_only=True)

    patient_name = serializers.CharField(
        source="patient.full_name",
        read_only=True
    )

    doctor_name = serializers.SerializerMethodField()

    department_name = serializers.CharField(
        source="department.name",
        read_only=True
    )

    def get_doctor_name(self, obj):
        return (
            obj.doctor.user.get_full_name()
            or obj.doctor.user.username
        )

    class Meta:
        model = Appointment

        fields = [
            "id",
            "visit",
            "patient",
            "patient_name",
            "doctor",
            "doctor_name",
            "department",
            "department_name",
            "scheduled_date",
            "scheduled_time",
            "consult_type",
            "status",
            "reason",
            "token",
            "checked_in_at",
            "started_at",
            "completed_at",
            "created_at",
            "updated_at"
        ]

        read_only_fields = fields


# 3. Single Appointment Booking Serializer
class BookAppointmentSerializer(serializers.Serializer):

    doctor_id = serializers.IntegerField(
        min_value=1
    )

    department_id = serializers.IntegerField(
        min_value=1
    )

    scheduled_date = serializers.DateField()

    scheduled_time = serializers.TimeField(
        required=False,
        allow_null=True
    )

    consult_type = serializers.ChoiceField(
        choices=["in_person", "video"],
        default="in_person"
    )

    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000
    )

    def validate_scheduled_date(self, value):

        if value < timezone.localdate():

            raise serializers.ValidationError(
                "Cannot book an appointment in the past."
            )

        return value

    def validate(self, attrs):

        if (
            attrs["consult_type"] == "video"
            and not attrs.get("scheduled_time")
        ):

            raise serializers.ValidationError({
                "scheduled_time":
                    "Select a time for virtual consultation."
            })

        return attrs


# 4. Individual Department Selection
class DepartmentSelectionSerializer(serializers.Serializer):

    department_id = serializers.IntegerField(
        min_value=1
    )

    doctor_id = serializers.IntegerField(
        min_value=1,
        required=False
    )

    consult_type = serializers.ChoiceField(
        choices=["in_person", "video"],
        default="in_person"
    )

    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000
    )


# 5. Multi-Department Booking Serializer
class MultiDepartmentBookingSerializer(serializers.Serializer):

    scheduled_date = serializers.DateField()

    departments = DepartmentSelectionSerializer(
        many=True
    )

    def validate_scheduled_date(self, value):

        if value < timezone.localdate():

            raise serializers.ValidationError(
                "Cannot select a past date."
            )

        return value

    def validate_departments(self, value):

        if len(value) < 2:

            raise serializers.ValidationError(
                "Select at least two departments."
            )

        department_ids = [
            item["department_id"]
            for item in value
        ]

        if len(department_ids) != len(set(department_ids)):

            raise serializers.ValidationError(
                "Duplicate departments are not allowed."
            )

        return value


# 6. Hospital Visit Serializer
class VisitSerializer(serializers.ModelSerializer):

    appointments = AppointmentSerializer(
        many=True,
        read_only=True
    )

    patient_name = serializers.CharField(
        source="patient.full_name",
        read_only=True
    )

    class Meta:
        model = Visit

        fields = [
            "id",
            "patient",
            "patient_name",
            "visit_date",
            "status",
            "appointments",
            "created_at"
        ]

        read_only_fields = fields