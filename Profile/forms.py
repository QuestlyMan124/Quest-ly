from django import forms

from users.models import UserProfile


class ProfileEditorForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ("display_name", "bio", "avatar")
        widgets = {
            "display_name": forms.TextInput(attrs={"placeholder": "What should friends call you?"}),
            "bio": forms.Textarea(attrs={"rows": 3, "placeholder": "A little about your adventures..."}),
            "avatar": forms.RadioSelect,
        }