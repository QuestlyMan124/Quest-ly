from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("classes", "0013_class_units_and_word_fill"),
    ]

    operations = [
        migrations.AlterField(
            model_name="lessonactivity",
            name="activity_type",
            field=models.CharField(
                choices=[
                    ("abc_bubble_match", "ABC bubble match (sound and match letters)"),
                    ("letter_trace", "Letter tracing (trace uppercase and lowercase letters)"),
                    ("letter_word_fill", "Letter word fill (drag a letter into a word)"),
                    ("word_letter_fill", "Word to starting letter (drag the starting letter)"),
                ],
                max_length=50,
            ),
        ),
        migrations.AlterField(
            model_name="lessonactivity",
            name="words",
            field=models.TextField(
                blank=True,
                help_text="Optional comma-separated words for word-fill and word-to-letter activities, for example: apple,ball,cat.",
            ),
        ),
    ]
