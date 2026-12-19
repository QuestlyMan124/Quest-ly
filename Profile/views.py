from datetime import datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.db.models import Case, IntegerField, Q, Sum, Value, When
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST

from users.models import UserProfile
from classes.models import ClassModel, TaskCompletion
from .forms import AccountPreferencesForm, ProfileEditorForm
from .models import Achievement


def _week_start(day):
    return day - timedelta(days=day.weekday())


def _week_bounds(week_start):
    current_timezone = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(week_start, time.min), current_timezone)
    end = timezone.make_aware(
        datetime.combine(week_start + timedelta(days=7), time.min),
        current_timezone,
    )
    return start, end


def _points_earned(week_start):
    start, end = _week_bounds(week_start)
    points = (
        TaskCompletion.objects.filter(completed_at__gte=start, completed_at__lt=end)
        .values("user_id")
        .annotate(
            total=Sum(
                Case(
                    When(task__is_test=True, then=Value(35)),
                    default=Value(20),
                    output_field=IntegerField(),
                )
            )
        )
    )
    return {entry["user_id"]: entry["total"] for entry in points}


def _advance_leagues():
    current_week = _week_start(timezone.localdate())
    league_order = [value for value, _ in UserProfile.LEAGUE_CHOICES]

    with transaction.atomic():
        profiles = list(
            UserProfile.objects.select_for_update()
            .select_related("user")
            .order_by("pk")
        )
        if not profiles:
            return

        week = min(profile.league_week_start for profile in profiles)
        while week < current_week:
            cohort = [profile for profile in profiles if profile.league_week_start == week]
            if cohort:
                points = _points_earned(week)
                updates = {}
                for user_type, _ in UserProfile.USER_TYPES:
                    role_members = [
                        profile for profile in cohort
                        if profile.user_type == user_type
                    ]
                    for league_index, league in enumerate(league_order):
                        members = [
                            profile for profile in role_members
                            if profile.league == league
                        ]
                        members.sort(
                            key=lambda profile: (
                                -points.get(profile.user_id, 0),
                                profile.user.username.casefold(),
                            )
                        )
                        moving_count = len(members) // 10
                        if moving_count:
                            if league_index < len(league_order) - 1:
                                for profile in members[:moving_count]:
                                    updates[profile.pk] = league_order[league_index + 1]
                            if league_index > 0:
                                for profile in members[-moving_count:]:
                                    updates[profile.pk] = league_order[league_index - 1]

                for profile in cohort:
                    profile.league = updates.get(profile.pk, profile.league)
                    profile.league_week_start = week + timedelta(days=7)
                UserProfile.objects.bulk_update(
                    cohort,
                    ("league", "league_week_start"),
                )
            week += timedelta(days=7)


def _weekly_leaderboard(profile_data, limit=None):
    _advance_leagues()
    profile_data.refresh_from_db()
    week_start = _week_start(timezone.localdate())
    points = _points_earned(week_start)
    entries = list(
        UserProfile.objects.filter(
            league=profile_data.league,
            user_type=profile_data.user_type,
        )
        .select_related("user")
    )
    entries.sort(
        key=lambda profile: (
            -points.get(profile.user_id, 0),
            profile.user.username.casefold(),
        )
    )
    for position, entry in enumerate(entries, start=1):
        entry.weekly_points = points.get(entry.user_id, 0)
        entry.league_position = position
    if limit is not None:
        entries = entries[:limit]
    return entries, week_start


def profile(request, username=None):
    if username is None and not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), login_url="login")

    viewed_user = request.user if username is None and request.user.is_authenticated else None
    if username is not None:
        viewed_user = get_object_or_404(User, username=username, is_active=True)

    viewer_profile = None
    if request.user.is_authenticated:
        viewer_profile, _ = UserProfile.objects.get_or_create(user=request.user)

    profile_data = None
    if viewed_user is not None:
        profile_data, _ = UserProfile.objects.get_or_create(user=viewed_user)

    is_own_profile = viewed_user is not None and request.user == viewed_user
    following_count = profile_data.following.count() if profile_data else 0
    friends_count = profile_data.followers.count() if profile_data else 0
    is_following = (
        request.user.is_authenticated
        and not is_own_profile
        and profile_data is not None
        and viewer_profile.following.filter(pk=profile_data.pk).exists()
    )

    return render(request, "profile.html", {
        "profile_data": profile_data,
        "viewed_user": viewed_user,
        "is_own_profile": is_own_profile,
        "is_following": is_following,
        "following_count": following_count,
        "friends_count": friends_count,
    })


@login_required
def following(request):
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    query = request.GET.get("q", "").strip()
    search_results = (
        UserProfile.objects.select_related("user")
        .filter(user__is_active=True)
        .exclude(pk=profile_data.pk)
    )
    if query:
        search_results = search_results.filter(
            Q(user__username__icontains=query) | Q(display_name__icontains=query)
        )

    return render(request, "following.html", {
        "profile_data": profile_data,
        "following_list": profile_data.following.select_related("user").order_by("user__username"),
        "search_results": search_results.order_by("user__username"),
        "query": query,
        "followed_ids": set(profile_data.following.values_list("pk", flat=True)),
    })


@login_required
def friends(request):
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    return render(request, "friends.html", {
        "profile_data": profile_data,
        "friends_list": profile_data.followers.select_related("user").order_by("user__username"),
    })


@login_required
@require_POST
def toggle_follow(request, username):
    target_user = get_object_or_404(User, username=username, is_active=True)
    if target_user == request.user:
        messages.error(request, "You cannot follow yourself.")
        return redirect("profile")

    current_profile, _ = UserProfile.objects.get_or_create(user=request.user)
    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)
    is_following_target = current_profile.following.filter(pk=target_profile.pk).exists()
    if not is_following_target and (
        current_profile.blocked_users.filter(pk=target_profile.pk).exists()
        or target_profile.blocked_users.filter(pk=current_profile.pk).exists()
    ):
        messages.error(request, "You cannot follow an account that is blocked.")
        next_url = request.POST.get("next", "")
        if url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return HttpResponseRedirect(next_url)
        return redirect("user_profile", username=target_user.username)

    if is_following_target:
        current_profile.following.remove(target_profile)
    else:
        current_profile.following.add(target_profile)

    next_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return HttpResponseRedirect(next_url)
    return redirect("user_profile", username=target_user.username)


@login_required
def edit_character(request):
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    form = ProfileEditorForm(request.POST or None, instance=profile_data)

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("profile")

    return render(request, "character_editor.html", {"form": form})


@login_required
def account_settings(request):
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    initial = {
        "email": request.user.email,
        "login_email_notifications": profile_data.login_email_notifications,
        "site_theme": profile_data.site_theme,
    }
    form = AccountPreferencesForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        request.user.email = form.cleaned_data["email"]
        request.user.save(update_fields=["email"])
        profile_data.login_email_notifications = form.cleaned_data[
            "login_email_notifications"
        ]
        profile_data.site_theme = form.cleaned_data["site_theme"]
        profile_data.save(
            update_fields=["login_email_notifications", "site_theme"]
        )
        messages.success(request, "Your account preferences were saved.")
        return redirect("account_settings")

    return render(request, "account_settings.html", {"form": form})


@login_required
@require_POST
def enable_login_alerts(request):
    if not request.user.email:
        messages.error(request, "Add an email address before enabling login alerts.")
        return redirect("account_settings")
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    profile_data.login_email_notifications = True
    profile_data.save(update_fields=["login_email_notifications"])
    messages.success(request, "Email login alerts are enabled.")
    return redirect("home")


@login_required
def streak(request):
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        theme = request.POST.get("theme")
        goal_increment = request.POST.get("goal_increment")
        valid_themes = dict(UserProfile.STREAK_THEMES)
        if theme in valid_themes:
            profile_data.streak_theme = theme
        if profile_data.streak_goal_completed and goal_increment in {"25", "50", "75", "100"}:
            profile_data.streak_goal = profile_data.streak_count + int(goal_increment)
            profile_data.streak_goal_completed = False
            profile_data.streak_goal_notice_pending = False
        profile_data.save()
        return redirect("streak")

    today = profile_data.streak_last_date or timezone.localdate()
    first_day = today - timedelta(days=3)
    days = []
    for offset in range(7):
        day = first_day + timedelta(days=offset)
        days.append({
            "date": day,
            "is_today": day == today,
            "is_complete": day <= today and (today - day).days < profile_data.streak_count,
        })

    return render(request, "streak.html", {
        "profile_data": profile_data,
        "days": days,
        "days_to_goal": max(profile_data.streak_goal - profile_data.streak_count, 0),
        "goal_progress": min(100, int(profile_data.streak_count * 100 / max(profile_data.streak_goal, 1))),
        "theme_icon": {"fire": "🔥", "water": "💧", "earth": "🌱"}[profile_data.streak_theme],
    })


@login_required
def achievements(request, username=None):
    viewed_user = request.user
    if username is not None:
        viewed_user = get_object_or_404(User, username=username, is_active=True)

    profile_data, _ = UserProfile.objects.get_or_create(user=viewed_user)
    viewer_profile, _ = UserProfile.objects.get_or_create(user=request.user)
    leaderboard, week_start = _weekly_leaderboard(viewer_profile, limit=10)
    achievements = list(Achievement.objects.all())
    for achievement in achievements:
        achievement.is_unlocked = (
            achievement.achievement_type == "streak"
            and profile_data.longest_streak >= achievement.streak_days
        )

    progressed_classes = list(
        ClassModel.objects.filter(
            tasks__completions__user=viewed_user,
            audience=viewer_profile.user_type,
        )
        .filter(Q(is_private=False) | Q(owner=request.user))
        .distinct()
        .prefetch_related("tasks")
    )
    completed_task_ids = set(
        TaskCompletion.objects.filter(
            user=viewed_user,
            task__class_model__in=progressed_classes,
        ).values_list("task_id", flat=True)
    )
    class_progress = []
    for class_item in progressed_classes:
        tasks = list(class_item.tasks.all())
        completed_count = sum(task.id in completed_task_ids for task in tasks)
        if not tasks or not completed_count:
            continue
        class_progress.append({
            "class_item": class_item,
            "percentage": round(completed_count * 100 / len(tasks)),
            "can_open": (
                request.user.is_authenticated
                and (
                    viewed_user == request.user
                    or class_item.students.filter(pk=request.user.pk).exists()
                )
            ),
        })

    return render(request, "achievements.html", {
        "profile_data": profile_data,
        "viewed_user": viewed_user,
        "is_own_profile": viewed_user == request.user,
        "achievements": achievements,
        "leaderboard": leaderboard,
        "league_name": viewer_profile.get_league_display(),
        "league_week_start": week_start,
        "class_progress": class_progress,
    })


@login_required
def leaderboard(request):
    profile_data, _ = UserProfile.objects.get_or_create(user=request.user)
    entries, week_start = _weekly_leaderboard(profile_data)
    return render(
        request,
        "leaderboard.html",
        {
            "profile_data": profile_data,
            "leaderboard": entries,
            "league_name": profile_data.get_league_display(),
            "league_week_start": week_start,
            "league_choices": UserProfile.LEAGUE_CHOICES,
        },
    )