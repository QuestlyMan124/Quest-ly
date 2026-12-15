from django import forms
from django.forms import inlineformset_factory

from Games.models import Game
from users.models import UserProfile

from .models import ClassGroup, ClassModel, ClassTask, ClassUnit, TaskQuestion


class ClassCreationForm(forms.ModelForm):
    class Meta:
        model = ClassModel
        fields = ("name", "group", "teacher", "description", "future_classes")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "future_classes": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        profile, _ = UserProfile.objects.get_or_create(user=user)
        self.user_role = profile.user_type
        self.fields["group"].queryset = ClassGroup.objects.order_by("name")
        self.fields["group"].required = False
        self.fields["future_classes"].queryset = ClassModel.objects.filter(
            is_visible=True,
            audience=self.user_role,
            is_private=False,
        ).order_by("name")


class GameChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, game):
        return f"{game.title} ({game.get_category_display()})"


class ClassTaskCreationForm(forms.ModelForm):
    game = GameChoiceField(
        queryset=Game.objects.all(),
        required=False,
        empty_label="Choose a game",
    )

    class Meta:
        model = ClassTask
        fields = ("title", "unit", "game")
        widgets = {"title": forms.TextInput(attrs={"maxlength": 150})}


class TaskQuestionForm(forms.ModelForm):
    class Meta:
        model = TaskQuestion
        fields = (
            "prompt",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
        )
        widgets = {"prompt": forms.Textarea(attrs={"rows": 2})}


TaskQuestionFormSet = inlineformset_factory(
    ClassTask,
    TaskQuestion,
    form=TaskQuestionForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
