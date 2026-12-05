from datetime import timedelta

from django.contrib import messages
from django.utils import timezone

from users.models import UserProfile


class DailyStreakMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            profile, _ = UserProfile.objects.get_or_create(user=request.user)
            today = timezone.localdate()

            if profile.streak_goal_notice_pending:
                messages.success(request, "Good job! You reached your streak goal. Choose a new goal on your streak page.")
                profile.streak_goal_notice_pending = False
                profile.save(update_fields=["streak_goal_notice_pending"])

            if profile.streak_last_date != today:
                if profile.streak_last_date == today - timedelta(days=1):
                    profile.streak_count += 1
                else:
                    profile.streak_count = 1
                profile.longest_streak = max(profile.longest_streak, profile.streak_count)
                profile.streak_last_date = today
                if profile.streak_count >= profile.streak_goal and not profile.streak_goal_completed:
                    profile.streak_goal_completed = True
                    profile.streak_goal_notice_pending = True
                profile.save(update_fields=[
                    "streak_count",
                    "longest_streak",
                    "streak_last_date",
                    "streak_goal_completed",
                    "streak_goal_notice_pending",
                ])

        return self.get_response(request)