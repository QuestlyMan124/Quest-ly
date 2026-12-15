from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("classes", "0012_letter_sound_templates"),
    ]

    operations = [
        migrations.CreateModel(
            name="ClassUnit",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=150)),
                ("description", models.TextField(blank=True)),
                ("order", models.PositiveIntegerField(default=0)),
                ("class_model", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="units", to="classes.classmodel")),
            ],
            options={
                "verbose_name": "Class unit",
                "verbose_name_plural": "Class units",
                "ordering": ("order", "id"),
                "unique_together": {("class_model", "name")},
            },
        ),
        migrations.AddField(
            model_name="classtask",
            name="unit",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="tasks", to="classes.classunit"),
        ),
        migrations.AddField(
            model_name="lessonactivity",
            name="words",
            field=models.TextField(blank=True, help_text="Optional comma-separated words for word-fill and word-to-letter activities, for example: apple,ball,cat."),
        ),
        migrations.AlterField(
            model_name="lessonactivity",
            name="activity_type",
            field=models.CharField(choices=[("abc_bubble_match", "ABC bubble match (sound and match letters)"), ("letter_trace", "Letter tracing (trace uppercase and lowercase letters)"), ("letter_word_fill", "Letter word fill (drag a letter into a word)")], max_length=50),
        ),
    ]
