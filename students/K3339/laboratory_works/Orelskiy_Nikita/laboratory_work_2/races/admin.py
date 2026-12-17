from django.contrib import admin
from django.http import HttpRequest

from .models import Comment, DriverProfile, Heat, Race, Registration, Result


@admin.register(Race)
class RaceAdmin(admin.ModelAdmin):
    list_display = ("title", "place", "date", "registration_open")
    list_filter = ("registration_open", "date")
    search_fields = ("title", "place")


@admin.register(DriverProfile)
class DriverProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "team", "experience_years", "driver_class")
    search_fields = ("full_name", "team")
    list_filter = ("driver_class",)


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("race", "driver", "race_number", "team")
    list_filter = ("race",)
    search_fields = ("driver__full_name", "team")

    def get_readonly_fields(
        self, request: HttpRequest, obj: Registration | None = None
    ) -> tuple[str, ...]:
        if obj and obj.results.exists():
            return ("driver",)
        return ()


@admin.register(Heat)
class HeatAdmin(admin.ModelAdmin):
    list_display = ("title", "race", "starts_at")
    list_filter = ("race",)


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ("heat", "registration", "start_number", "position", "duration")
    readonly_fields = ("start_number",)
    list_filter = ("heat__race",)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("race", "author", "race_date", "kind", "rating")
    list_filter = ("kind", "rating")
    search_fields = ("text", "author__username")


admin.site.site_header = "Управление автогонками"
admin.site.site_title = "Табло автогонок"
admin.site.index_title = "Данные соревнований"
