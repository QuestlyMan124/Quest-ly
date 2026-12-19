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


class AccountPreferencesForm(forms.Form):
    email = forms.EmailField(required=True)
    login_email_notifications = forms.BooleanField(required=False)
    site_theme = forms.ChoiceField(choices=UserProfile.SITE_THEMES)