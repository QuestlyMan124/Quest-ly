from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from classes.models import ClassGroup, ClassModel, ClassTask, TaskCompletion
from users.models import UserProfile
from .models import Achievement


class ProfileViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="quester", password="test-password")
        self.client.force_login(self.user)

    def test_profile_shows_character_and_social_sections(self):
        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Adventurer profile")
        self.assertContains(response, "Streaks")
        self.assertContains(response, "Achievements")
        self.assertContains(response, "Friends")
        self.assertContains(response, "Following")
        self.assertContains(response, reverse("friends"))
        self.assertContains(response, reverse("following"))
        self.assertContains(response, reverse("edit_character"))
        self.assertContains(response, reverse("streak"))
        self.assertContains(response, reverse("achievements"))
        self.assertContains(response, reverse("leaderboard"))

    def test_account_settings_save_email_notifications_and_website_theme(self):
        response = self.client.post(
            reverse("account_settings"),
            {
                "email": "new-address@example.com",
                "login_email_notifications": "on",
                "site_theme": "water",
            },
        )

        self.assertRedirects(response, reverse("account_settings"))
        self.user.refresh_from_db()
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(self.user.email, "new-address@example.com")
        self.assertTrue(profile.login_email_notifications)
        self.assertEqual(profile.site_theme, "water")
        self.assertContains(self.client.get(reverse("home")), 'data-theme="water"')

    def test_anonymous_visitor_is_redirected_to_login_from_own_profile(self):
        self.client.logout()

        response = self.client.get(reverse("profile"))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("profile")}',
        )

    def test_achievements_show_progress_for_classes_with_completed_tasks(self):
        group = ClassGroup.objects.create(name="Math")
        class_item = ClassModel.objects.create(name="Algebra", group=group)
        class_item.students.add(self.user)
        completed_task = ClassTask.objects.create(
            class_model=class_item,
            title="First task",
        )
        ClassTask.objects.create(class_model=class_item, title="Second task", order=1)
        TaskCompletion.objects.create(user=self.user, task=completed_task)

        response = self.client.get(reverse("achievements"))

        self.assertContains(response, "Class progress")
        self.assertContains(response, "Algebra")
        self.assertContains(response, "50%")
        self.assertContains(response, reverse("class_detail", args=[class_item.id]))

        self.client.post(reverse("remove_class", args=[class_item.id]))
        response = self.client.get(reverse("achievements"))
        self.assertContains(response, "Algebra")
        self.assertContains(response, "50%")
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[class_item.id])).status_code,
            200,
        )

    def test_following_page_searches_users_and_toggles_follow(self):
        rival = User.objects.create_user(username="rival")
        UserProfile.objects.create(user=rival, display_name="River")

        response = self.client.get(reverse("following"), {"q": "River"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "River")
        self.assertContains(response, reverse("user_profile", args=["rival"]))
        self.assertContains(response, "People you follow")
        self.assertContains(response, "Find people to follow")
        self.assertNotIn(
            self.user.username,
            response.context["search_results"].values_list("user__username", flat=True),
        )

        own_name_response = self.client.get(reverse("following"), {"q": self.user.username})
        self.assertNotIn(
            self.user.username,
            own_name_response.context["search_results"].values_list("user__username", flat=True),
        )

        response = self.client.post(
            reverse("toggle_follow", args=["rival"]),
            {"next": f'{reverse("following")}?q=River'},
        )
        self.assertRedirects(response, f'{reverse("following")}?q=River')
        self.assertTrue(UserProfile.objects.get(user=self.user).following.filter(user=rival).exists())

        search_response = self.client.get(reverse("following"), {"q": "River"})
        self.assertContains(search_response, "Unfollow")
        self.assertIn(
            UserProfile.objects.get(user=rival).pk,
            search_response.context["followed_ids"],
        )

        response = self.client.get(reverse("following"))
        self.assertContains(response, "Unfollow")
        self.client.post(reverse("toggle_follow", args=["rival"]), {"next": reverse("following")})
        self.assertFalse(UserProfile.objects.get(user=self.user).following.filter(user=rival).exists())

    def test_profile_follow_button_and_friends_list_show_followers(self):
        rival = User.objects.create_user(username="rival")
        rival_profile = UserProfile.objects.create(user=rival, avatar="dragon")
        current_profile, _ = UserProfile.objects.get_or_create(user=self.user)
        current_profile.following.add(rival_profile)
        rival_profile.following.add(current_profile)

        response = self.client.get(reverse("user_profile", args=["rival"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unfollow")
        self.assertContains(response, reverse("toggle_follow", args=["rival"]))

        response = self.client.get(reverse("friends"))
        self.assertContains(response, "People who follow you")
        self.assertContains(response, "rival")
        self.assertContains(response, reverse("user_profile", args=["rival"]))

        own_profile_response = self.client.get(reverse("profile"))
        self.assertNotContains(own_profile_response, "Unfollow")
        self.assertNotContains(own_profile_response, "Follow</button>")

    def test_user_cannot_follow_themselves(self):
        response = self.client.post(reverse("toggle_follow", args=["quester"]))
        self.assertRedirects(response, reverse("profile"))
        self.assertFalse(UserProfile.objects.get(user=self.user).following.exists())

    def test_streak_week_tracks_today_and_advances_once_per_day(self):
        today = date(2026, 10, 3)
        with patch("Profile.middleware.timezone.localdate", return_value=today):
            response = self.client.get(reverse("streak"))
            profile_data = UserProfile.objects.get(user=self.user)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([day["date"] for day in response.context["days"]], [
                today + timedelta(days=offset) for offset in range(-3, 4)
            ])
            self.assertContains(response, "10/3")
            self.assertContains(response, 'value="1" max="25"')
            self.assertContains(response, "4%")
            self.assertContains(response, 'name="theme" value="fire"')
            self.assertContains(response, 'name="theme" value="water"')
            self.assertContains(response, 'name="theme" value="earth"')
            self.assertEqual(profile_data.streak_count, 1)
            self.assertEqual(profile_data.longest_streak, 1)

            self.client.get(reverse("profile"))
            profile_data.refresh_from_db()
            self.assertEqual(profile_data.streak_count, 1)

        with patch("Profile.middleware.timezone.localdate", return_value=today + timedelta(days=1)):
            self.client.get(reverse("streak"))
        profile_data.refresh_from_db()
        self.assertEqual(profile_data.streak_count, 2)
        self.assertEqual(profile_data.longest_streak, 2)

        with patch("Profile.middleware.timezone.localdate", return_value=today + timedelta(days=3)):
            self.client.get(reverse("streak"))
        profile_data.refresh_from_db()
        self.assertEqual(profile_data.streak_count, 1)
        self.assertEqual(profile_data.longest_streak, 2)

    def test_streak_advances_on_next_calendar_day_even_after_more_than_24_hours(self):
        first_visit = timezone.make_aware(datetime(2026, 10, 3, 8, 0))
        next_visit = timezone.make_aware(datetime(2026, 10, 4, 20, 0))

        with patch("Profile.middleware.timezone.now", return_value=first_visit):
            self.client.get(reverse("home"))

        with patch("Profile.middleware.timezone.now", return_value=next_visit):
            self.client.get(reverse("home"))

        profile_data = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile_data.streak_count, 2)
        self.assertEqual(profile_data.streak_last_date, date(2026, 10, 4))

    def test_streak_remains_the_logged_in_users_across_profile_tabs(self):
        today = timezone.localdate()
        own_profile, _ = UserProfile.objects.get_or_create(user=self.user)
        own_profile.streak_count = 7
        own_profile.streak_last_date = today
        own_profile.save()

        other_user = User.objects.create_user(username="other_adventurer")
        other_profile = UserProfile.objects.create(
            user=other_user,
            streak_count=19,
            streak_last_date=today,
        )

        self.client.get(reverse("profile"))
        other_tab = Client()
        other_tab.cookies.update(self.client.cookies)

        other_profile_response = other_tab.get(
            reverse("user_profile", args=[other_user.username])
        )
        self.assertEqual(
            other_profile_response.context["profile_data"].user_id,
            other_user.id,
        )

        streak_response = self.client.get(reverse("streak"))

        self.assertEqual(streak_response.context["profile_data"].user_id, self.user.id)
        self.assertEqual(streak_response.context["profile_data"].streak_count, 7)
        self.assertContains(streak_response, "7 of 25 days")
        other_profile.refresh_from_db()
        self.assertEqual(other_profile.streak_count, 19)

    def test_achievements_page_shows_points_leaderboard_and_admin_badges(self):
        profile_data, _ = UserProfile.objects.get_or_create(user=self.user)
        profile_data.streak_count = 5
        profile_data.longest_streak = 12
        profile_data.streak_last_date = timezone.localdate()
        profile_data.save()

        rival = User.objects.create_user(username="rival", password="test-password")
        rival_profile = UserProfile.objects.create(
            user=rival,
            streak_count=8,
            longest_streak=8,
            streak_last_date=timezone.localdate(),
        )
        class_item = ClassModel.objects.create(name="Leaderboard tasks")
        quester_task = ClassTask.objects.create(class_model=class_item, title="Quest")
        rival_task = ClassTask.objects.create(
            class_model=class_item,
            title="Test",
            is_test=True,
        )
        TaskCompletion.objects.create(user=self.user, task=quester_task)
        TaskCompletion.objects.create(user=rival, task=rival_task)
        Achievement.objects.create(name="Quest starter", image="achievements/quest-starter.png")

        response = self.client.get(reverse("achievements"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["profile_data"].longest_streak, 12)
        self.assertEqual(
            [profile.user.username for profile in response.context["leaderboard"]],
            ["rival", "quester"],
        )
        self.assertEqual(response.context["leaderboard"][0].pk, rival_profile.pk)
        self.assertContains(response, "longest streak")
        self.assertContains(response, "Leaderboard")
        self.assertContains(response, "Bronze League · points earned this week")
        self.assertContains(response, "35 points")
        self.assertContains(response, reverse("leaderboard"))
        self.assertContains(response, "Quest starter")
        self.assertContains(response, "achievements/quest-starter.png")

    def test_full_leaderboard_shows_weekly_points_within_the_users_league(self):
        own_profile, _ = UserProfile.objects.get_or_create(user=self.user)
        rival = User.objects.create_user(username="point-rival")
        UserProfile.objects.create(user=rival, league=own_profile.league)
        class_item = ClassModel.objects.create(name="Weekly points")
        own_task = ClassTask.objects.create(class_model=class_item, title="Task")
        rival_task = ClassTask.objects.create(
            class_model=class_item,
            title="Test",
            is_test=True,
        )
        TaskCompletion.objects.create(user=self.user, task=own_task)
        TaskCompletion.objects.create(user=rival, task=rival_task)

        response = self.client.get(reverse("leaderboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [entry.user.username for entry in response.context["leaderboard"]],
            ["point-rival", "quester"],
        )
        self.assertEqual(response.context["leaderboard"][0].weekly_points, 35)
        self.assertContains(response, "Bronze League")
        self.assertContains(response, "top 10% move up")

    def test_leaderboard_and_achievement_leaderboard_only_include_the_same_role(self):
        rival = User.objects.create_user(username="teacher-rival")
        UserProfile.objects.create(user=rival, user_type="teacher")
        task_class = ClassModel.objects.create(name="Role leaderboard tasks")
        own_task = ClassTask.objects.create(class_model=task_class, title="Student task")
        rival_task = ClassTask.objects.create(class_model=task_class, title="Teacher task")
        TaskCompletion.objects.create(user=self.user, task=own_task)
        TaskCompletion.objects.create(user=rival, task=rival_task)

        full_board = self.client.get(reverse("leaderboard"))
        achievements = self.client.get(reverse("achievements"))

        self.assertEqual(
            [entry.user.username for entry in full_board.context["leaderboard"]],
            ["quester"],
        )
        self.assertEqual(
            [entry.user.username for entry in achievements.context["leaderboard"]],
            ["quester"],
        )

        other_profile_page = self.client.get(
            reverse("user_achievements", args=[rival.username])
        )
        self.assertEqual(
            [entry.user.username for entry in other_profile_page.context["leaderboard"]],
            ["quester"],
        )

    def test_weekly_league_rollover_promotes_and_relegates_ten_percent(self):
        current_week = timezone.localdate()
        current_week -= timedelta(days=current_week.weekday())
        previous_week = current_week - timedelta(days=7)
        class_item = ClassModel.objects.create(name="League points")
        tasks = [
            ClassTask.objects.create(
                class_model=class_item,
                title=f"Task {index}",
            )
            for index in range(9)
        ]
        profiles = []
        for index in range(10):
            user = User.objects.create_user(username=f"league-{index:02}")
            profile_data = UserProfile.objects.create(
                user=user,
                league="gold",
                league_week_start=previous_week,
            )
            profiles.append(profile_data)
            for task in tasks[:index]:
                completion = TaskCompletion.objects.create(user=user, task=task)
                TaskCompletion.objects.filter(pk=completion.pk).update(
                    completed_at=timezone.make_aware(
                        datetime.combine(previous_week, datetime.min.time())
                    )
                )

        response = self.client.get(reverse("leaderboard"))

        self.assertEqual(response.status_code, 200)
        profiles[0].refresh_from_db()
        profiles[-1].refresh_from_db()
        self.assertEqual(profiles[0].league, "silver")
        self.assertEqual(profiles[-1].league, "platinum")
        self.assertEqual(profiles[0].league_week_start, current_week)
        response = self.client.get(reverse("leaderboard"))
        profiles[0].refresh_from_db()
        profiles[-1].refresh_from_db()
        self.assertEqual(profiles[0].league, "silver")
        self.assertEqual(profiles[-1].league, "platinum")

    def test_streak_achievements_show_locked_and_unlocked_requirements(self):
        profile_data, _ = UserProfile.objects.get_or_create(user=self.user)
        profile_data.longest_streak = 12
        profile_data.save()
        unlocked = Achievement.objects.create(
            name="Twelve-day streak",
            streak_days=12,
        )
        locked = Achievement.objects.create(
            name="Thirteen-day streak",
            streak_days=13,
        )

        response = self.client.get(reverse("achievements"))

        self.assertEqual(response.status_code, 200)
        achievement_states = {
            achievement.pk: achievement.is_unlocked
            for achievement in response.context["achievements"]
        }
        self.assertTrue(achievement_states[unlocked.pk])
        self.assertFalse(achievement_states[locked.pk])
        self.assertContains(response, "12-day streak required")
        self.assertContains(response, "13-day streak required")
        self.assertContains(response, "Unlocked")
        self.assertContains(response, "Locked")

    def test_admin_can_create_and_edit_streak_achievement_with_slider(self):
        admin_user = User.objects.create_superuser(
            username="admin",
            password="test-pass",
        )
        self.client.force_login(admin_user)
        add_url = reverse("admin:Profile_achievement_add")

        response = self.client.get(add_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="range"')
        self.assertContains(response, 'max="365"')
        self.assertRegex(
            response.content.decode(),
            r"Profile/achievement_admin(?:\.[a-f0-9]+)?\.js",
        )

        response = self.client.post(
            add_url,
            {
                "name": "Seven-day streak",
                "achievement_type": "streak",
                "streak_days": "7",
            },
        )
        self.assertEqual(response.status_code, 302)
        achievement = Achievement.objects.get(name="Seven-day streak")
        self.assertEqual(achievement.streak_days, 7)

        response = self.client.post(
            reverse("admin:Profile_achievement_change", args=[achievement.pk]),
            {
                "name": "Two-week streak",
                "achievement_type": "streak",
                "streak_days": "14",
            },
        )
        self.assertEqual(response.status_code, 302)
        achievement.refresh_from_db()
        self.assertEqual(achievement.name, "Two-week streak")
        self.assertEqual(achievement.streak_days, 14)

    def test_other_users_profile_links_to_their_achievements(self):
        UserProfile.objects.create(user=self.user, longest_streak=12)
        rival = User.objects.create_user(username="rival", password="test-password")
        rival_profile = UserProfile.objects.create(user=rival, longest_streak=19)

        profile_response = self.client.get(reverse("user_profile", args=["rival"]))

        self.assertContains(
            profile_response,
            reverse("user_achievements", args=["rival"]),
        )

        response = self.client.get(reverse("user_achievements", args=["rival"]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["profile_data"].user_id, rival.id)
        self.assertEqual(response.context["profile_data"].longest_streak, 19)
        self.assertFalse(response.context["is_own_profile"])
        self.assertContains(response, "RIVAL'S QUESTLY MILESTONES")
        self.assertContains(response, "rival")
        self.assertContains(response, "longest streak")
        self.assertContains(response, reverse("user_profile", args=["rival"]))
        self.assertEqual(UserProfile.objects.get(user=self.user).longest_streak, 12)

    def test_achievements_page_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("achievements"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], f"/accounts/login/?next={reverse('achievements')}")

    def test_streak_settings_can_change_element_and_next_goal(self):
        profile_data, _ = UserProfile.objects.get_or_create(user=self.user)
        profile_data.streak_count = 25
        profile_data.streak_last_date = timezone.localdate()
        profile_data.streak_goal_completed = True
        profile_data.save()

        response = self.client.post(reverse("streak"), {"theme": "water", "goal_increment": "50"})

        self.assertRedirects(response, reverse("streak"))
        profile_data.refresh_from_db()
        self.assertEqual(profile_data.streak_theme, "water")
        self.assertEqual(profile_data.streak_goal, 75)
        self.assertFalse(profile_data.streak_goal_completed)

    def test_goal_completion_is_announced_on_the_next_authenticated_visit(self):
        today = date(2026, 10, 3)
        profile_data, _ = UserProfile.objects.get_or_create(user=self.user)
        profile_data.streak_count = 24
        profile_data.streak_last_date = today - timedelta(days=1)
        profile_data.streak_goal = 25
        profile_data.save()

        with patch("Profile.middleware.timezone.localdate", return_value=today):
            self.client.get(reverse("profile"))
        profile_data.refresh_from_db()
        self.assertEqual(profile_data.streak_count, 25)
        self.assertTrue(profile_data.streak_goal_completed)
        self.assertTrue(profile_data.streak_goal_notice_pending)

        with patch("Profile.middleware.timezone.localdate", return_value=today + timedelta(days=1)):
            response = self.client.get(reverse("profile"))

        self.assertContains(response, "Good job! You reached your streak goal.")
        profile_data.refresh_from_db()
        self.assertFalse(profile_data.streak_goal_notice_pending)

    def test_character_editor_saves_profile_fields(self):
        editor_response = self.client.get(reverse("edit_character"))
        self.assertEqual(editor_response.status_code, 200)
        self.assertContains(editor_response, "Character editor")

        response = self.client.post(
            reverse("edit_character"),
            {"display_name": "Sky", "bio": "I love quests", "avatar": "dragon"},
        )

        self.assertRedirects(response, reverse("profile"))
        profile_data = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile_data.display_name, "Sky")
        self.assertEqual(profile_data.bio, "I love quests")
        self.assertEqual(profile_data.avatar, "dragon")
