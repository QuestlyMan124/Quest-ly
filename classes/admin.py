from django.contrib import admin

from .models import (
    ActivityTemplate,
    ClassGroup,
    ClassMembership,
    ClassModel,
    ClassTask,
    ClassUnit,
    CourseWaitlistEntry,
    Deck,
    FamilyTaskTemplate,
    LessonActivity,
    LetterSoundClip,
    LetterSoundTemplate,
    TaskImage,
    TaskParagraph,
    TaskQuestion,
    Question,
)


@admin.register(ClassGroup)
class ClassGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "class_count")
    search_fields = ("name",)
    change_form_template = "admin/classes/classgroup/change_form.html"

    def class_count(self, obj):
        return obj.classes.count()

    class_count.short_description = "Classes"

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = extra_context or {}
        obj = self.get_object(request, object_id)
        if obj is not None:
            extra_context["group_classes"] = obj.classes.all()
        return super().change_view(request, object_id, form_url, extra_context=extra_context)

    def response_change(self, request, obj):
        if "_continue" in request.POST:
            return super().response_change(request, obj)
        return super().response_change(request, obj)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0


@admin.register(Deck)
class DeckAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "grade_level", "audience")
    list_filter = ("subject", "grade_level", "audience")
    search_fields = ("title",)
    inlines = (QuestionInline,)


@admin.register(CourseWaitlistEntry)
class CourseWaitlistEntryAdmin(admin.ModelAdmin):
    list_display = ("user", "course_slug", "created_at")
    list_filter = ("course_slug", "created_at")
    search_fields = ("user__username", "user__email", "course_slug")


@admin.register(ClassModel)
class ClassAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "group",
        "audience",
        "owner",
        "is_private",
        "is_visible",
        "created_at",
        "updated_at",
    )
    list_filter = ("audience", "group", "is_private", "is_visible")
    search_fields = ("name", "group__name", "teacher", "creator")
    filter_horizontal = ("future_classes", "students")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (None, {
            "fields": ("name", "group", "audience", "teacher", "is_visible"),
        }),
        ("Audience and privacy", {
            "fields": ("owner", "is_private"),
        }),
        ("About this class", {
            "fields": ("creator", "description", "created_at", "updated_at"),
        }),
        ("Future classes", {
            "fields": ("future_classes",),
        }),
        ("Enrolled students", {
            "fields": ("students",),
        }),
    )


@admin.register(ClassMembership)
class ClassMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "class_model", "role")
    list_filter = ("role", "class_model")
    search_fields = ("user__username", "user__email", "class_model__name")


@admin.register(ClassUnit)
class ClassUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "class_model", "order")
    list_filter = ("class_model",)
    search_fields = ("name", "class_model__name")


class TaskQuestionInline(admin.TabularInline):
    model = TaskQuestion
    extra = 0
    fields = (
        "prompt",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "correct_option",
        "order",
    )


class TaskParagraphInline(admin.StackedInline):
    model = TaskParagraph
    extra = 0
    fields = ("title", "body", "order")


class TaskImageInline(admin.StackedInline):
    model = TaskImage
    extra = 0
    fields = ("title", "image", "caption", "order")


class LessonActivityInline(admin.StackedInline):
    model = LessonActivity
    extra = 0
    fields = (
        "title",
        "activity_type",
        "letters",
        "words",
        "letter_sound_template",
        "instructions",
        "order",
    )


@admin.register(ClassTask)
class ClassTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "class_model", "unit", "order", "is_test", "game", "points")
    list_filter = ("class_model", "unit", "is_test")
    search_fields = ("title", "class_model__name")
    list_editable = ("is_test",)
    fields = ("class_model", "unit", "title", "order", "game", "is_test", "did_you_know")
    inlines = (
        TaskParagraphInline,
        TaskImageInline,
        LessonActivityInline,
        TaskQuestionInline,
    )


class LetterSoundClipInline(admin.TabularInline):
    model = LetterSoundClip
    extra = 0
    fields = ("letter", "audio")


@admin.register(LetterSoundTemplate)
class LetterSoundTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "clip_count")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    inlines = (LetterSoundClipInline,)

    def clip_count(self, obj):
        return obj.clips.count()

    clip_count.short_description = "Letter sounds"


@admin.register(FamilyTaskTemplate)
class FamilyTaskTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "is_test", "is_active")
    list_filter = ("is_test", "is_active")
    search_fields = ("title", "description")


@admin.register(ActivityTemplate)
class ActivityTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "game", "is_active")
    list_filter = ("is_active", "game__category")
    search_fields = ("title", "game__title")
