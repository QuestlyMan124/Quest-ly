from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="display_name",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="bio",
            field=models.CharField(blank=True, max_length=160),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="avatar",
            field=models.CharField(
                choices=[
                    ("explorer", "Explorer"),
                    ("fox", "Fox"),
                    ("dragon", "Dragon"),
                    ("star", "Star"),
                ],
                default="explorer",
                max_length=20,
            ),
        ),
    ]