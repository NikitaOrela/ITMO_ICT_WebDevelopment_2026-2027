from django import forms
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import Car, CarOwner


class OwnerCreationForm(UserCreationForm):
    birth_date = forms.DateTimeField(
        label="Дата рождения",
        required=False,
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
        ),
    )

    class Meta(UserCreationForm.Meta):
        model = CarOwner
        fields = (
            "username",
            "first_name",
            "last_name",
            "birth_date",
            "email",
            "passport_number",
            "home_address",
            "nationality",
        )

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        for name in ("passport_number", "home_address", "nationality"):
            self.fields[name].required = True


class OwnerChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = CarOwner
        fields = "__all__"


class CarForm(forms.ModelForm):
    class Meta:
        model = Car
        fields = ["registration_number", "brand", "model_name", "color"]

    def clean_registration_number(self) -> str:
        number = str(self.cleaned_data["registration_number"]).strip().upper()
        duplicates = Car.objects.filter(registration_number=number).exclude(
            pk=self.instance.pk
        )
        if duplicates.exists():
            raise forms.ValidationError("Автомобиль с таким номером уже существует.")
        return number
