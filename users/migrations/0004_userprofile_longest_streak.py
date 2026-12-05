from django.db import migrations, models


def initialize_longest_streak(apps, schema_editor):
    UserProfile = apps.get_model("users", "UserProfile")
    UserProfile.objects.update(longest_streak=models.F("streak_count"))


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0003_userprofile_streak_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="longest_streak",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.RunPython(initialize_longest_streak, migrations.RunPython.noop),
    ]
