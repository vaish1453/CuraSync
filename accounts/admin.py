from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    User,
    PatientProfile,
    DoctorProfile,
    MedicalRecord
)


# 1. User Management
@admin.register(User)
class CustomUserAdmin(UserAdmin):

    list_display = (
        "username",
        "phone",
        "role",
        "is_active",
        "is_staff"
    )

    list_filter = (
        "role",
        "is_active",
        "is_staff"
    )

    search_fields = (
        "username",
        "phone",
        "first_name",
        "last_name"
    )

    fieldsets = UserAdmin.fieldsets + (
        (
            "CuraSync Details",
            {
                "fields": (
                    "role",
                    "phone"
                )
            }
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "CuraSync Details",
            {
                "fields": (
                    "role",
                    "phone"
                )
            }
        ),
    )


# 2. Patient Management
@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):

    list_display = (
        "patient_id",
        "full_name",
        "age",
        "gender"
    )

    search_fields = (
        "patient_id",
        "full_name",
        "user__phone"
    )

    list_filter = ("gender",)

    readonly_fields = ("patient_id",)


# 3. Doctor Management
@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "department",
        "specialization",
        "experience_years",
        "consultation_fee",
        "consultation_duration_minutes",
        "is_available"
    )

    list_filter = (
        "department",
        "is_available"
    )

    search_fields = (
        "user__first_name",
        "user__last_name",
        "specialization"
    )


# 4. Medical Record Management
@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "patient",
        "uploaded_at"
    )

    search_fields = (
        "title",
        "patient__full_name",
        "patient__patient_id"
    )

    readonly_fields = ("uploaded_at",)