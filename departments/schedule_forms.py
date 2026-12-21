from django import forms

from accounts.models import DoctorProfile
from .models import DoctorSchedule


class DoctorScheduleForm(forms.ModelForm):

    doctor = forms.ModelChoiceField(
        queryset=DoctorProfile.objects.none(),
        empty_label="Select Doctor",
        required=True
    )

    class Meta:

        model = DoctorSchedule

        fields = [
            "doctor",
            "weekday",
            "start_time",
            "end_time",
            "max_tokens",
            "consultation_mode",
            "is_active",
        ]

        labels = {
            "weekday": "Working Day",
            "start_time": "Start Time",
            "end_time": "End Time",
            "max_tokens": "Maximum Tokens",
            "consultation_mode": "Consultation Mode",
            "is_active": "Active Schedule",
        }

        widgets = {
            "start_time": forms.TimeInput(
                attrs={"type": "time"},
                format="%H:%M"
            ),

            "end_time": forms.TimeInput(
                attrs={"type": "time"},
                format="%H:%M"
            ),

            "max_tokens": forms.NumberInput(
                attrs={"min": 1}
            ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["doctor"].queryset = (
            DoctorProfile.objects.filter(
                user__role="doctor",
                user__is_active=True,
                department__is_active=True,
                is_available=True
            )
            .select_related("user", "department")
            .order_by("user__first_name")
        )

        self.fields["doctor"].label_from_instance = (
            lambda doctor:
            f"Dr. {doctor.user.get_full_name()} "
            f"- {doctor.department.name}"
        )

        for field in self.fields.values():

            if isinstance(
                field.widget,
                forms.CheckboxInput
            ):
                field.widget.attrs["class"] = (
                    "form-checkbox"
                )

            else:
                field.widget.attrs["class"] = (
                    "form-control"
                )

    def clean(self):

        cleaned_data = super().clean()

        doctor = cleaned_data.get("doctor")
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        max_tokens = cleaned_data.get("max_tokens")

        if not all([
            doctor,
            start_time,
            end_time,
            max_tokens
        ]):
            return cleaned_data

        if end_time <= start_time:

            self.add_error(
                "end_time",
                "End time must be after start time."
            )

            return cleaned_data

        start_seconds = (
            start_time.hour * 3600
            + start_time.minute * 60
            + start_time.second
        )

        end_seconds = (
            end_time.hour * 3600
            + end_time.minute * 60
            + end_time.second
        )

        total_seconds = end_seconds - start_seconds

        duration = doctor.consultation_duration_minutes

        if duration <= 0:

            self.add_error(
                "doctor",
                "Invalid consultation duration."
            )

            return cleaned_data

        maximum_capacity = (
            total_seconds // (duration * 60)
        )

        if maximum_capacity < 1:

            self.add_error(
                "end_time",
                "The schedule is too short for "
                "one consultation."
            )

        elif max_tokens > maximum_capacity:

            self.add_error(
                "max_tokens",
                f"Maximum allowed tokens for this "
                f"schedule is {maximum_capacity}."
            )

        return cleaned_data