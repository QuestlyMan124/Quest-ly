from django import forms
from django.contrib.auth import get_user_model

from classes.models import FamilyTaskTemplate

User = get_user_model()


class FamilyClassForm(forms.Form):
    name = forms.CharField(max_length=100)
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    child = forms.ModelChoiceField(queryset=User.objects.none())
    task_templates = forms.ModelMultipleChoiceField(
        queryset=FamilyTaskTemplate.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Add tasks",
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["child"].queryset = User.objects.filter(
            child_parent_links__parent=user,
            child_parent_links__status="accepted",
        ).order_by("username").distinct()
        self.fields["task_templates"].queryset = FamilyTaskTemplate.objects.filter(
            is_active=True,
        )
