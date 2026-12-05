import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Achievement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("image", models.FileField(
                    help_text="Upload a JPG, PNG, GIF, or WebP image.",
                    upload_to="achievements/",
                    validators=[django.core.validators.FileExtensionValidator(allowed_extensions=["gif", "jpg", "jpeg", "png", "webp"])],
                )),
            ],
            options={
                "verbose_name": "Achievement",
                "verbose_name_plural": "Achievements",
                "ordering": ("name",),
            },
        ),
    ]
