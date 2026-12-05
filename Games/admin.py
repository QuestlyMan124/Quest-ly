from django.contrib import admin

from .models import Game


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("title", "category")
    list_filter = ("category",)
    search_fields = ("title", "description")
    fieldsets = (
        (None, {"fields": ("title", "category", "description", "url")}),
        (
            "Racing game settings",
            {
                "description": (
                    "These settings are used automatically when the category is Racing."
                ),
                "fields": (
                    "car_type",
                    "end_question",
                    ("answer_a", "answer_b"),
                    ("answer_c", "answer_d"),
                    "correct_answer",
                ),
            },
        ),
    )

    class Media:
        js = ("games/admin_game.js",)
