from django import forms
from django.contrib import admin

from .models import AboutPageContent


@admin.register(AboutPageContent)
class AboutPageContentAdmin(admin.ModelAdmin):
    list_display = ("heading",)
    fieldsets = (
        ("Page heading", {"fields": ("heading", "intro")}),
        (
            "Header colors",
            {"fields": ("header_start_color", "header_end_color")},
        ),
        (
            "About sections",
            {
                "fields": (
                    "present_paragraph",
                    "future_paragraph",
                    "why_it_matters_paragraph",
                )
            },
        ),
    )

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name in {"header_start_color", "header_end_color"}:
            kwargs["widget"] = forms.TextInput(attrs={"type": "color"})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def has_add_permission(self, request):
        return not AboutPageContent.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
