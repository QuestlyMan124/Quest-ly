from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0002_userprofile_character_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="streak_count",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="streak_last_date",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="streak_theme",
            field=models.CharField(
                choices=[("fire", "Fire"), ("water", "Water"), ("earth", "Earth")],
                default="fire",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="streak_goal",
            field=models.PositiveIntegerField(default=25),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="streak_goal_completed",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="streak_goal_notice_pending",
            field=models.BooleanField(default=False),
        ),
    ]