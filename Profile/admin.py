from django.contrib import admin
from django import forms

from .models import Achievement


class AchievementAdminForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = "__all__"
        widgets = {
            "streak_days": forms.NumberInput(attrs={
                "type": "range",
                "min": Achievement.STREAK_DAYS_MIN,
                "max": Achievement.STREAK_DAYS_MAX,
                "step": 1,
            }),
        }

    class Media:
        js = ("Profile/achievement_admin.js",)


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    form = AchievementAdminForm
    list_display = ("name", "achievement_type", "streak_days")
    search_fields = ("name",)