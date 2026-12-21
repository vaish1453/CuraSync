
from django.contrib import admin
from .models import Department, DoctorSchedule, DoctorSlot


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "name",
        "floor_location",
        "is_active",
    )

    search_fields = ("name", "floor_location")
    list_filter = ("is_active",)
    ordering = ("name",)


@admin.register(DoctorSchedule)
class DoctorScheduleAdmin(admin.ModelAdmin):

    list_display = (
        "doctor",
        "weekday",
        "start_time",
        "end_time",
        "max_tokens",
        "consultation_mode",
        "is_active",
    )

    list_filter = (
        "weekday",
        "consultation_mode",
        "is_active",
        "doctor__department",
    )

    search_fields = (
        "doctor__user__first_name",
        "doctor__user__last_name",
        "doctor__user__username",
        "doctor__department__name",
    )

    autocomplete_fields = ("doctor",)

    ordering = ("weekday", "start_time")


@admin.register(DoctorSlot)
class DoctorSlotAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "get_doctor",
        "slot_date",
        "slot_number",
        "start_time",
        "end_time",
        "is_blocked",
    )

    list_filter = (
        "slot_date",
        "is_blocked",
        "schedule__doctor__department",
    )

    search_fields = (
        "schedule__doctor__user__first_name",
        "schedule__doctor__user__last_name",
        "schedule__doctor__user__username",
    )

    ordering = ("slot_date", "start_time")

    readonly_fields = (
        "schedule",
        "slot_date",
        "slot_number",
        "start_time",
        "end_time",
        "is_blocked",
        "created_at",
    )

    @admin.display(description="Doctor")
    def get_doctor(self, obj):
        return obj.schedule.doctor

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
