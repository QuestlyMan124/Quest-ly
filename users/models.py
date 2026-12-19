from datetime import timedelta

from django.contrib.auth.models import User as DjangoUser
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


def current_league_week_start():
    today = timezone.localdate()
    return today - timedelta(days=today.weekday())


class User(DjangoUser):
    class Meta:
        proxy = True
        app_label = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"


class UserProfile(models.Model):
    USER_TYPES = [
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("parent", "Parent"),
    ]
    AVATAR_CHOICES = [
        ("explorer", "Explorer"),
        ("fox", "Fox"),
        ("dragon", "Dragon"),
        ("star", "Star"),
    ]
    SITE_THEMES = [
        ("none", "No theme"),
        ("earth", "Earth"),
        ("fire", "Fire"),
        ("water", "Water"),
        ("air", "Air"),
    ]
    LEAGUE_CHOICES = [
        ("bronze", "Bronze"),
        ("silver", "Silver"),
        ("gold", "Gold"),
        ("platinum", "Platinum"),
        ("diamond", "Diamond"),
    ]

    user = models.OneToOneField(DjangoUser, on_delete=models.CASCADE, related_name="profile")
    following = models.ManyToManyField(
        "self",
        symmetrical=False,
        related_name="followers",
        blank=True,
    )
    blocked_users = models.ManyToManyField(
        "self",
        symmetrical=False,
        related_name="blocked_by",
        blank=True,
    )
    user_type = models.CharField(max_length=20, choices=USER_TYPES, default="student")
    display_name = models.CharField(max_length=40, blank=True)
    bio = models.CharField(max_length=160, blank=True)
    avatar = models.CharField(max_length=20, choices=AVATAR_CHOICES, default="explorer")
    login_email_notifications = models.BooleanField(default=False)
    site_theme = models.CharField(
        max_length=10,
        choices=SITE_THEMES,
        default="none",
    )
    STREAK_THEMES = [
        ("fire", "Fire"),
        ("water", "Water"),
        ("earth", "Earth"),
    ]
    streak_count = models.PositiveIntegerField(default=0)
    longest_streak = models.PositiveIntegerField(default=0)
    streak_last_date = models.DateField(null=True, blank=True)
    streak_theme = models.CharField(max_length=10, choices=STREAK_THEMES, default="fire")
    streak_goal = models.PositiveIntegerField(default=25)
    streak_goal_completed = models.BooleanField(default=False)
    streak_goal_notice_pending = models.BooleanField(default=False)
    league = models.CharField(max_length=10, choices=LEAGUE_CHOICES, default="bronze")
    league_week_start = models.DateField(default=current_league_week_start)

    def __str__(self):
        return f"{self.user.username} ({self.user_type})"


class ParentChildLink(models.Model):
    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("declined", "Declined"),
    )

    parent = models.ForeignKey(
        DjangoUser,
        on_delete=models.CASCADE,
        related_name="parent_child_links",
    )
    child = models.ForeignKey(
        DjangoUser,
        on_delete=models.CASCADE,
        related_name="child_parent_links",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    requested_full_control = models.BooleanField(default=False)
    full_control = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("parent", "child"),
                name="unique_parent_child_link",
            ),
            models.CheckConstraint(
                condition=~Q(parent=F("child")),
                name="parent_child_users_must_differ",
            ),
        ]
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.parent.username} - {self.child.username} ({self.status})"
