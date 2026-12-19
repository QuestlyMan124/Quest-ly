from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0007_userprofile_blocked_users_parentchildlink"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="login_email_notifications",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="site_theme",
            field=models.CharField(
                choices=[
                    ("none", "No theme"),
                    ("earth", "Earth"),
                    ("fire", "Fire"),
                    ("water", "Water"),
                    ("air", "Air"),
                ],
                default="none",
                max_length=10,
            ),
        ),
    ]
