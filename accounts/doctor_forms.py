from django import forms
from django.db.models import Q

from accounts.models import DoctorProfile
from departments.models import Department


# ==========================================
# REGISTER DOCTOR FORM
# ==========================================

class DoctorRegistrationForm(forms.ModelForm):

    first_name = forms.CharField(
        max_length=150,
        required=True,
        label="First Name"
    )

    last_name = forms.CharField(
        max_length=150,
        required=False,
        label="Last Name"
    )

    department = forms.ModelChoiceField(
        queryset=Department.objects.none(),
        empty_label="Select Department",
        required=True
    )

    class Meta:

        model = DoctorProfile

        fields = [
            "first_name",
            "last_name",
            "department",
            "specialization",
            "qualification",
            "experience_years",
            "consultation_fee",
            "consultation_duration_minutes",
        ]

        labels = {
            "experience_years": "Experience (Years)",
            "consultation_fee": "Consultation Fee (₹)",
            "consultation_duration_minutes":
                "Consultation Duration (Minutes)",
        }

        widgets = {
            "experience_years": forms.NumberInput(
                attrs={"min": 0}
            ),

            "consultation_fee": forms.NumberInput(
                attrs={"min": 0, "step": "0.01"}
            ),

            "consultation_duration_minutes":
                forms.NumberInput(
                    attrs={"min": 1}
                ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["department"].queryset = (
            Department.objects.filter(
                is_active=True
            ).order_by("name")
        )

        self.fields["specialization"].required = True
        self.fields["qualification"].required = True

        for field in self.fields.values():

            field.widget.attrs.update({
                "class": "form-control"
            })

    def clean_consultation_fee(self):

        fee = self.cleaned_data["consultation_fee"]

        if fee < 0:
            raise forms.ValidationError(
                "Consultation fee cannot be negative."
            )

        return fee


# ==========================================
# EDIT DOCTOR FORM
# ==========================================

class DoctorEditForm(DoctorRegistrationForm):

    class Meta(DoctorRegistrationForm.Meta):

        fields = DoctorRegistrationForm.Meta.fields + [
            "is_available"
        ]

        labels = {
            **DoctorRegistrationForm.Meta.labels,
            "is_available": "Available for Booking",
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        if self.instance.pk:

            self.fields["first_name"].initial = (
                self.instance.user.first_name
            )

            self.fields["last_name"].initial = (
                self.instance.user.last_name
            )

            self.fields["department"].queryset = (
                Department.objects.filter(
                    Q(is_active=True)
                    | Q(pk=self.instance.department_id)
                ).order_by("name")
            )

        self.fields["is_available"].widget.attrs.update({
            "class": "form-checkbox"
        })