from django.core.validators import RegexValidator
from django.db import models


hex_color_validator = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="Enter a valid six-digit hex color, such as #7C3AED.",
)


class AboutPageContent(models.Model):
    heading = models.CharField(max_length=120, default="About Questly")
    intro = models.TextField(
        default="Discover the people, progress, and purpose behind Questly."
    )
    header_start_color = models.CharField(
        max_length=7, default="#7657E8", validators=[hex_color_validator]
    )
    header_end_color = models.CharField(
        max_length=7, default="#F06BA8", validators=[hex_color_validator]
    )
    present_paragraph = models.TextField(
        default="Questly brings learners, families, and teachers together to make every learning step count."
    )
    future_paragraph = models.TextField(
        default="We are building more ways to make learning feel rewarding, personal, and full of possibility."
    )
    why_it_matters_paragraph = models.TextField(
        default="Every learner deserves encouragement, meaningful progress, and a place where their effort is celebrated."
    )

    class Meta:
        verbose_name = "About page"
        verbose_name_plural = "About page"

    def __str__(self):
        return self.heading
