from django.conf import settings
from django.db import models


class ClassGroup(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name = "Class Group"
        verbose_name_plural = "Class Groups"

    def __str__(self):
        return self.name


class Deck(models.Model):
    AUDIENCE_CHOICES = (
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("parent", "Parent"),
    )

    title = models.CharField(max_length=150, unique=True)
    subject = models.CharField(max_length=50, default="General")
    grade_level = models.CharField(max_length=30, default="5th Grade")
    audience = models.CharField(
        max_length=20,
        choices=AUDIENCE_CHOICES,
        default="student",
    )

    class Meta:
        ordering = ("subject", "title")

    def __str__(self):
        return self.title


class Question(models.Model):
    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="questions")
    question = models.TextField()
    choices = models.JSONField(default=list)
    answer = models.TextField()
    hint = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")

    def __str__(self):
        return self.question[:80]


class CourseWaitlistEntry(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="course_waitlist_entries",
    )
    course_slug = models.SlugField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "course_slug"),
                name="unique_user_course_waitlist_entry",
            ),
        ]
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.user} - {self.course_slug}"


class ClassModel(models.Model):
    AUDIENCE_CHOICES = (
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("parent", "Parent"),
    )

    group = models.ForeignKey(
        ClassGroup,
        on_delete=models.SET_NULL,
        related_name="classes",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=100)
    teacher = models.CharField(max_length=100, blank=True, null=True)
    time = models.CharField(max_length=100, blank=True, null=True)
    creator = models.CharField(max_length=100, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_classes",
        null=True,
        blank=True,
    )
    family_child = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="family_classes",
        null=True,
        blank=True,
    )
    audience = models.CharField(
        max_length=20,
        choices=AUDIENCE_CHOICES,
        default="student",
    )
    is_private = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_visible = models.BooleanField(default=True)
    students = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="enrolled_classes",
        blank=True,
    )
    future_classes = models.ManyToManyField(
        "self",
        related_name="prerequisite_classes",
        symmetrical=False,
        blank=True,
    )

    class Meta:
        verbose_name = "Class"
        verbose_name_plural = "Classes"
        ordering = ["group__name", "name"]
        unique_together = ("group", "name")

    def __str__(self):
        if self.group:
            return f"{self.group.name} - {self.name}"
        return self.name


class ClassUnit(models.Model):
    class_model = models.ForeignKey(
        ClassModel,
        on_delete=models.CASCADE,
        related_name="units",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Class unit"
        verbose_name_plural = "Class units"
        unique_together = ("class_model", "name")

    def __str__(self):
        return f"{self.class_model.name} - {self.name}"


class ClassMembership(models.Model):
    ROLE_CHOICES = (
        ("student", "Student"),
        ("admin", "Class admin"),
    )

    class_model = models.ForeignKey(
        ClassModel,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="class_memberships",
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="student")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("class_model", "user"),
                name="unique_class_membership",
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.class_model} ({self.get_role_display()})"


class ClassTask(models.Model):
    class_model = models.ForeignKey(
        ClassModel,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    unit = models.ForeignKey(
        ClassUnit,
        on_delete=models.SET_NULL,
        related_name="tasks",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=150)
    order = models.PositiveIntegerField(default=0)
    game = models.ForeignKey(
        "Games.Game",
        on_delete=models.PROTECT,
        related_name="class_path_items",
        null=True,
        blank=True,
    )
    is_test = models.BooleanField(
        default=False,
        help_text="Tests are worth 35 points, tasks 20 points, and games 0 points.",
    )
    did_you_know = models.TextField(
        blank=True,
        help_text="Optional 'Did you know?' fact shown in this lesson or task.",
    )

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Class task"
        verbose_name_plural = "Class tasks"

    @property
    def points(self):
        if self.game_id:
            return 0
        return 35 if self.is_test else 20

    @property
    def is_game(self):
        return self.game_id is not None

    @property
    def has_lesson_content(self):
        return (
            bool(self.did_you_know)
            or self.paragraphs.exists()
            or self.images.exists()
            or self.lesson_activities.exists()
        )

    def __str__(self):
        return f"{self.class_model.name} - {self.title}"


class FamilyTaskTemplate(models.Model):
    title = models.CharField(max_length=150)
    is_test = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("title",)

    def __str__(self):
        return self.title


class ActivityTemplate(models.Model):
    title = models.CharField(max_length=150)
    game = models.ForeignKey(
        "Games.Game",
        on_delete=models.PROTECT,
        related_name="activity_templates",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("title",)

    def __str__(self):
        return self.title


class TaskQuestion(models.Model):
    OPTION_CHOICES = (
        ("a", "Option A"),
        ("b", "Option B"),
        ("c", "Option C"),
        ("d", "Option D"),
    )

    task = models.ForeignKey(
        ClassTask,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    prompt = models.TextField()
    option_a = models.CharField(max_length=250)
    option_b = models.CharField(max_length=250)
    option_c = models.CharField(max_length=250)
    option_d = models.CharField(max_length=250)
    correct_option = models.CharField(max_length=1, choices=OPTION_CHOICES)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Task question"
        verbose_name_plural = "Task questions"

    @property
    def answer_options(self):
        return (
            ("a", self.option_a),
            ("b", self.option_b),
            ("c", self.option_c),
            ("d", self.option_d),
        )

    def __str__(self):
        return self.prompt[:80]


class TaskParagraph(models.Model):
    task = models.ForeignKey(
        ClassTask,
        on_delete=models.CASCADE,
        related_name="paragraphs",
    )
    title = models.CharField(max_length=150, blank=True)
    body = models.TextField()
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Paragraph"
        verbose_name_plural = "Paragraphs"

    def __str__(self):
        label = self.title or self.body[:40] or "Paragraph"
        return f"{self.task.title} - {label}"


class TaskImage(models.Model):
    task = models.ForeignKey(
        ClassTask,
        on_delete=models.CASCADE,
        related_name="images",
    )
    title = models.CharField(max_length=150, blank=True)
    image = models.FileField(
        upload_to="lesson_images/",
        help_text="Upload a picture for this lesson.",
    )
    caption = models.CharField(max_length=250, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Picture"
        verbose_name_plural = "Pictures"

    def __str__(self):
        label = self.title or self.caption or "Picture"
        return f"{self.task.title} - {label}"


class LetterSoundTemplate(models.Model):
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "Letter sound template"
        verbose_name_plural = "Letter sound templates"

    def __str__(self):
        return self.name


class LetterSoundClip(models.Model):
    template = models.ForeignKey(
        LetterSoundTemplate,
        on_delete=models.CASCADE,
        related_name="clips",
    )
    letter = models.CharField(
        max_length=4,
        help_text="Letter this sound is for, for example A or b.",
    )
    audio = models.FileField(
        upload_to="letter_sounds/",
        help_text="Upload the sound for this letter.",
    )

    class Meta:
        ordering = ("letter", "id")
        verbose_name = "Letter sound"
        verbose_name_plural = "Letter sounds"
        unique_together = ("template", "letter")

    def __str__(self):
        return f"{self.template.name} - {self.letter}"


class LessonActivity(models.Model):
    ACTIVITY_TYPE_CHOICES = (
        ("abc_bubble_match", "ABC bubble match (sound and match letters)"),
        ("letter_trace", "Letter tracing (trace uppercase and lowercase letters)"),
        ("letter_word_fill", "Letter word fill (drag a letter into a word)"),
        ("word_letter_fill", "Word to starting letter (drag the starting letter)"),
    )

    task = models.ForeignKey(
        ClassTask,
        on_delete=models.CASCADE,
        related_name="lesson_activities",
    )
    title = models.CharField(max_length=150)
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_TYPE_CHOICES)
    letters = models.CharField(
        max_length=120,
        default="A,B,C",
        help_text="Comma-separated letters used by this activity, for example: A,B,C or a,b,c.",
    )
    words = models.TextField(
        blank=True,
        help_text="Optional comma-separated words for word-fill and word-to-letter activities, for example: apple,ball,cat.",
    )
    letter_sound_template = models.ForeignKey(
        LetterSoundTemplate,
        on_delete=models.SET_NULL,
        related_name="lesson_activities",
        null=True,
        blank=True,
        help_text="Optional custom letter sounds to use instead of the generic voice.",
    )
    instructions = models.TextField(
        blank=True,
        help_text="Optional instructions shown above the activity.",
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Lesson activity"
        verbose_name_plural = "Lesson activities"

    @property
    def letter_list(self):
        values = []
        for raw in (self.letters or "").replace(" ", ",").split(","):
            letter = raw.strip()
            if not letter:
                continue
            values.append(letter[:1])
        return values or ["A", "B", "C"]

    @property
    def letters_text(self):
        return ",".join(self.letter_list)

    def __str__(self):
        return f"{self.task.title} - {self.get_activity_type_display()}"


class TaskCompletion(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    task = models.ForeignKey(
        ClassTask,
        on_delete=models.CASCADE,
        related_name="completions",
    )
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "task"),
                name="unique_user_task_completion",
            ),
        ]
        ordering = ("completed_at",)
