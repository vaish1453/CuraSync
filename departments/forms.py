from django import forms
from .models import Department


class DepartmentForm(forms.ModelForm):

    class Meta:

        model = Department

        fields = [
            "name",
            "description",
            "floor_location",
            "room_number",
        ]

        labels = {
            "floor_location": "Floor Location",
            "room_number": "Room Number",
        }

        widgets = {

            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. General Medicine",
                "maxlength": 100,
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Enter department description",
                "rows": 4,
            }),

            "floor_location": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. First Floor",
                "maxlength": 50,
            }),

            "room_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. 101 or G02",
                "maxlength": 20,
            }),

        }

    def clean_name(self):

        name = self.cleaned_data["name"].strip()

        if not name:

            raise forms.ValidationError(
                "Department name is required."
            )

        departments = Department.objects.filter(
            name__iexact=name
        )

        if self.instance.pk:

            departments = departments.exclude(
                pk=self.instance.pk
            )

        if departments.exists():

            raise forms.ValidationError(
                "A department with this name already exists."
            )

        return name