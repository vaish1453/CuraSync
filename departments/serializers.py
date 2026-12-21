from rest_framework import serializers

from .models import Department, DoctorSchedule
from accounts.models import DoctorProfile


# 1. Department Serializer
class DepartmentSerializer(serializers.ModelSerializer):

    class Meta:
        model = Department

        fields = [
            "id",
            "name",
            "description",
            "floor_location"
        ]


# 2. Doctor Schedule Serializer
class DoctorScheduleSerializer(serializers.ModelSerializer):

    day_name = serializers.CharField(
        source="get_weekday_display",
        read_only=True
    )

    class Meta:
        model = DoctorSchedule

        fields = [
            "id",
            "weekday",
            "day_name",
            "start_time",
            "end_time",
            "max_tokens",
            "is_active"
        ]


# 3. Doctor List Serializer
class DoctorListSerializer(serializers.ModelSerializer):

    full_name = serializers.SerializerMethodField()

    department_name = serializers.CharField(
        source="department.name",
        read_only=True
    )

    schedules = DoctorScheduleSerializer(
        source="active_schedules",
        many=True,
        read_only=True
    )

    def get_full_name(self, obj):
        return (
            obj.user.get_full_name()
            or obj.user.username
        )

    class Meta:
        model = DoctorProfile

        fields = [
            "id",
            "full_name",
            "department",
            "department_name",
            "specialization",
            "qualification",
            "experience_years",
            "consultation_fee",
            "consultation_duration_minutes",
            "is_available",
            "schedules"
        ]