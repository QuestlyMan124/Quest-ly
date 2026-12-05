from django.core.validators import FileExtensionValidator
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Achievement(models.Model):
    ACHIEVEMENT_TYPES = [
        ("streak", "Streak"),
    ]
    STREAK_DAYS_MIN = 1
    STREAK_DAYS_MAX = 365

    name = models.CharField(max_length=100, verbose_name="Title")
    achievement_type = models.CharField(
        max_length=20,
        choices=ACHIEVEMENT_TYPES,
        default="streak",
        verbose_name="Type",
    )
    streak_days = models.PositiveSmallIntegerField(
        default=1,
        validators=[
            MinValueValidator(STREAK_DAYS_MIN),
            MaxValueValidator(STREAK_DAYS_MAX),
        ],
        help_text="Number of consecutive days required to earn this achievement.",
        verbose_name="Streak days required",
    )
    image = models.FileField(
        upload_to="achievements/",
        validators=[FileExtensionValidator(allowed_extensions=["gif", "jpg", "jpeg", "png", "webp"])],
        help_text="Upload a JPG, PNG, GIF, or WebP image.",
        blank=True,
    )

    class Meta:
        ordering = ("name",)
        verbose_name = "Achievement"
        verbose_name_plural = "Achievements"

    def __str__(self):
        return self.name
