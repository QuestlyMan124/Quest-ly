from django.db import models


class Game(models.Model):
    CATEGORY_CHOICES = [
        ("strategy", "Strategy"),
        ("racing", "Racing"),
        ("puzzle", "Puzzle"),
        ("adventure", "Adventure"),
        ("sports", "Sports"),
        ("arcade", "Arcade"),
    ]
    CAR_TYPE_CHOICES = [
        ("f1", "Formula 1 car"),
        ("road", "Normal road car"),
    ]
    ANSWER_CHOICES = [
        ("a", "Answer A"),
        ("b", "Answer B"),
        ("c", "Answer C"),
        ("d", "Answer D"),
    ]

    title = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    description = models.TextField(blank=True)
    url = models.URLField(blank=True, help_text="Optional link to play the game.")
    car_type = models.CharField(
        max_length=10,
        choices=CAR_TYPE_CHOICES,
        default="f1",
        help_text="Used by the built-in game when this game's category is Racing.",
    )
    end_question = models.CharField(
        "Race-end question",
        max_length=250,
        default="How did the air affect your car during the race?",
    )
    answer_a = models.CharField(
        max_length=200,
        default="It pushed the car down and helped it grip the track.",
    )
    answer_b = models.CharField(
        max_length=200,
        default="It lifted the car up and made it grip more.",
    )
    answer_c = models.CharField(
        max_length=200,
        default="It had no effect on the car.",
    )
    answer_d = models.CharField(
        max_length=200,
        default="It only made the car slower on the straight.",
    )
    correct_answer = models.CharField(
        max_length=1,
        choices=ANSWER_CHOICES,
        default="a",
        help_text="The answer used for the race-end feedback.",
    )

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title
