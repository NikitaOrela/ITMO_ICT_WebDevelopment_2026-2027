from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Comment, DriverProfile, Heat, Race, Registration, Result


class SignupForm(UserCreationForm):
    email = forms.EmailField(label="Электронная почта", required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "email", "password1", "password2"]

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = (
            "До 150 символов. Разрешены буквы, цифры и символы @ . + - _."
        )
        self.fields["password1"].help_text = (
            "Не менее 8 символов. Пароль не должен совпадать с личными данными, "
            "быть слишком распространённым или состоять только из цифр."
        )


class DriverProfileForm(forms.ModelForm):
    class Meta:
        model = DriverProfile
        fields = [
            "full_name",
            "team",
            "car_description",
            "bio",
            "experience_years",
            "driver_class",
        ]
        widgets = {
            "car_description": forms.Textarea(attrs={"rows": 3}),
            "bio": forms.Textarea(attrs={"rows": 3}),
        }


class RegistrationForm(forms.ModelForm):
    class Meta:
        model = Registration
        fields = ["race_number", "team", "car_description"]
        widgets = {"car_description": forms.Textarea(attrs={"rows": 3})}

    def clean_race_number(self) -> int:
        number = self.cleaned_data["race_number"]
        occupied = Registration.objects.filter(
            race_id=self.instance.race_id, race_number=number
        ).exclude(pk=self.instance.pk)
        if occupied.exists():
            raise forms.ValidationError("Этот стартовый номер уже занят.")
        return number


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["race_date", "kind", "rating", "text"]
        widgets = {
            "race_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "text": forms.Textarea(attrs={"rows": 4}),
        }


class RaceForm(forms.ModelForm):
    class Meta:
        model = Race
        fields = ["title", "place", "date", "description", "registration_open"]
        widgets = {
            "date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 4}),
        }


class HeatForm(forms.ModelForm):
    class Meta:
        model = Heat
        fields = ["title", "starts_at"]
        widgets = {
            "starts_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
            )
        }


class ResultForm(forms.ModelForm):
    class Meta:
        model = Result
        fields = ["registration", "position", "duration", "note"]
        help_texts = {"duration": "Формат чч:мм:сс, например 00:02:15.450"}

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.fields["registration"].queryset = Registration.objects.filter(
            race_id=self.instance.heat.race_id
        ).select_related("driver")
