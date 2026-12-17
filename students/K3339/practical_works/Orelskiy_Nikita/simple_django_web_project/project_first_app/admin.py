from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import CarForm, OwnerChangeForm, OwnerCreationForm
from .models import Car, CarOwner, DrivingLicense, Ownership


@admin.register(CarOwner)
class CarOwnerAdmin(UserAdmin):
    form = OwnerChangeForm
    add_form = OwnerCreationForm
    list_display = ("username", "first_name", "last_name", "nationality", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        (
            "Данные автовладельца",
            {
                "fields": (
                    "birth_date",
                    "passport_number",
                    "home_address",
                    "nationality",
                )
            },
        ),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "first_name",
                    "last_name",
                    "birth_date",
                    "email",
                    "passport_number",
                    "home_address",
                    "nationality",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    form = CarForm
    list_display = ("registration_number", "brand", "model_name", "color")
    search_fields = ("registration_number", "brand", "model_name")


@admin.register(Ownership)
class OwnershipAdmin(admin.ModelAdmin):
    list_display = ("owner", "car", "start_date", "end_date")
    list_select_related = ("owner", "car")


@admin.register(DrivingLicense)
class DrivingLicenseAdmin(admin.ModelAdmin):
    list_display = ("number", "owner", "license_type", "issued_at")
    list_select_related = ("owner",)
