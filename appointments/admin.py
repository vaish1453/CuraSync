
from django.contrib import admin
from .models import (
    Visit,
    Appointment,
    Token,
    VirtualConsultation,
)


# Prevent manual changes to system-generated records
class ReadOnlyAdmin(admin.ModelAdmin):

    def get_readonly_fields(self, request, obj=None):
        return tuple(
            field.name
            for field in self.model._meta.fields
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# 1. Visit Management
@admin.register(Visit)
class VisitAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "patient",
        "visit_date",
        "status",
        "recommended_arrival_at",
        "estimated_completion_at",
    )

    list_filter = ("status", "visit_date")

    search_fields = (
        "patient__full_name",
        "patient__patient_id",
    )

    ordering = ("-visit_date",)


# 2. Appointment Management
@admin.register(Appointment)
class AppointmentAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "patient",
        "doctor",
        "department",
        "scheduled_date",
        "scheduled_time",
        "consult_type",
        "status",
    )

    list_filter = (
        "department",
        "consult_type",
        "status",
        "scheduled_date",
    )

    search_fields = (
        "patient__full_name",
        "patient__patient_id",
        "doctor__user__first_name",
        "doctor__user__last_name",
    )

    ordering = (
        "-scheduled_date",
        "scheduled_time",
    )


# 3. Token Management
@admin.register(Token)
class TokenAdmin(ReadOnlyAdmin):

    list_display = (
        "display_code",
        "doctor",
        "token_date",
        "token_number",
        "estimated_wait_minutes",
        "is_active",
    )

    list_filter = (
        "token_date",
        "is_active",
        "doctor__department",
    )

    search_fields = (
        "display_code",
        "appointment__patient__full_name",
        "appointment__patient__patient_id",
    )

    ordering = (
        "-token_date",
        "token_number",
    )


# 4. Virtual Consultation Management
@admin.register(VirtualConsultation)
class VirtualConsultationAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "appointment",
        "room_id",
        "status",
        "started_at",
        "ended_at",
    )

    list_filter = ("status",)

    search_fields = (
        "room_id",
        "appointment__patient__full_name",
    )


# CuraSync Admin Branding
admin.site.site_header = "CuraSync Administration"
admin.site.site_title = "CuraSync Admin"
admin.site.index_title = "Hospital Management Dashboard"
