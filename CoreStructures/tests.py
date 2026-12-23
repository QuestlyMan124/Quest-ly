from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch

from anymail.exceptions import AnymailError
from classes.models import (
    ClassMembership,
    ClassModel,
    ClassTask,
    FamilyTaskTemplate,
    TaskCompletion,
)
from users.models import ParentChildLink, UserProfile


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class GuestLandingPageTests(TestCase):
    def test_guest_home_keeps_navigation_and_shows_delayed_quiz_prompt(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome to Questly")
        self.assertContains(response, f'href="{reverse("class_list")}"')
        self.assertContains(response, f'href="{reverse("profile")}"')
        self.assertContains(response, f'href="{reverse("games")}"')
        self.assertContains(response, 'id="preview-intro" class="modal-backdrop" aria-hidden="true"')
        self.assertContains(response, "setTimeout")
        self.assertContains(response, "2000")
        self.assertContains(response, "Question 1 of 5")
        self.assertContains(
            response,
            f'href="{reverse("register_form")}?type=student"',
        )
        self.assertContains(response, f'href="{reverse("login")}"')

    def test_guest_signup_link_opens_registration_with_turnstile(self):
        with override_settings(TURNSTILE_SITE_KEY="test-site-key"):
            response = self.client.get(
                reverse("register_form"),
                {"type": "student"},
            )

        self.assertContains(response, "Selected account type: Student")
        self.assertContains(response, 'class="cf-turnstile"')
        self.assertContains(response, 'data-sitekey="test-site-key"')

    def test_authenticated_home_keeps_existing_study_navigation(self):
        user = User.objects.create_user(username="home-student")
        UserProfile.objects.create(user=user)
        self.client.force_login(user)

        response = self.client.get(reverse("home"))

        self.assertContains(response, "Classes")
        self.assertContains(response, "Profile")
        self.assertContains(response, "Games")
        self.assertNotContains(response, "preview-intro")


class RegistrationRoleTests(TestCase):
    @patch("CoreStructures.forms.verify_turnstile_token")
    def test_registration_rejects_an_invalid_account_type(self, verify_token):
        response = self.client.post(
            reverse("register_form"),
            {
                "username": "invalid-role",
                "email": "invalid@example.com",
                "password1": "a-long-random-password-987!",
                "password2": "a-long-random-password-987!",
                "user_type": "administrator",
                "captcha_response": "test-token",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="invalid-role").exists())
        self.assertContains(response, "Choose a valid account type.")

    @patch("CoreStructures.forms.verify_turnstile_token")
    def test_registration_saves_the_selected_valid_account_type(self, verify_token):
        response = self.client.post(
            reverse("register_form"),
            {
                "username": "valid-parent",
                "email": "parent@example.com",
                "password1": "a-long-random-password-987!",
                "password2": "a-long-random-password-987!",
                "user_type": "parent",
                "captcha_response": "test-token",
            },
            follow=True,
        )

        self.assertEqual(response.redirect_chain, [(reverse("home"), 302)])
        user = User.objects.get(username="valid-parent")
        self.assertEqual(user.profile.user_type, "parent")
        self.assertContains(response, "Stay in the loop?")

    @override_settings(TURNSTILE_SECRET_KEY="test-secret")
    def test_registration_rejects_missing_captcha_response(self):
        response = self.client.post(
            reverse("register_form"),
            {
                "username": "missing-captcha",
                "email": "missing@example.com",
                "password1": "a-long-random-password-987!",
                "password2": "a-long-random-password-987!",
                "user_type": "student",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="missing-captcha").exists())
        self.assertContains(response, "Complete the CAPTCHA")


class LoginAlertTests(TestCase):
    @patch("CoreStructures.forms.verify_turnstile_token")
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_login_sends_email_when_login_alerts_are_enabled(self, verify_token):
        user = User.objects.create_user(
            username="login-alert-user",
            password="a-long-random-password-987!",
            email="login-alert@example.com",
        )
        UserProfile.objects.create(user=user, login_email_notifications=True)

        response = self.client.post(
            reverse("login"),
            {
                "username": user.username,
                "password": "a-long-random-password-987!",
                "captcha_response": "test-token",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["login-alert@example.com"])
        self.assertEqual(
            mail.outbox[0].subject,
            "New login to your Quest-ly account",
        )

    @patch("CoreStructures.forms.verify_turnstile_token")
    @patch(
        "CoreStructures.signals.send_mail",
        side_effect=AnymailError("provider unavailable"),
    )
    def test_email_provider_error_does_not_prevent_login(
        self,
        send_mail_mock,
        verify_token,
    ):
        user = User.objects.create_user(
            username="mail-error-user",
            password="a-long-random-password-987!",
            email="mail-error@example.com",
        )
        UserProfile.objects.create(user=user, login_email_notifications=True)

        with self.assertLogs("CoreStructures.signals", level="ERROR"):
            response = self.client.post(
                reverse("login"),
                {
                    "username": user.username,
                    "password": "a-long-random-password-987!",
                    "captcha_response": "test-token",
                },
            )

        self.assertRedirects(response, reverse("home"))
        send_mail_mock.assert_called_once()

    @patch("CoreStructures.forms.verify_turnstile_token")
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_login_does_not_send_email_when_alerts_are_disabled(self, verify_token):
        user = User.objects.create_user(
            username="quiet-login-user",
            password="a-long-random-password-987!",
            email="quiet-login@example.com",
        )
        UserProfile.objects.create(user=user)

        response = self.client.post(
            reverse("login"),
            {
                "username": user.username,
                "password": "a-long-random-password-987!",
                "captcha_response": "test-token",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(mail.outbox, [])


class ParentFamilyTests(TestCase):
    def setUp(self):
        self.parent = User.objects.create_user(username="parent")
        UserProfile.objects.create(user=self.parent, user_type="parent")
        self.child = User.objects.create_user(username="child")
        UserProfile.objects.create(user=self.child, user_type="student")

    def test_child_must_accept_parent_request_before_parent_access(self):
        self.client.force_login(self.parent)
        response = self.client.post(
            reverse("family_classes"),
            {
                "action": "request_child",
                "username": self.child.username,
                "full_control": "on",
            },
        )
        self.assertRedirects(response, reverse("family_classes"))
        link = ParentChildLink.objects.get(parent=self.parent, child=self.child)
        self.assertEqual(link.status, "pending")
        self.assertTrue(link.requested_full_control)
        self.assertFalse(link.full_control)

        self.client.force_login(self.child)
        request_page = self.client.get(reverse("family_classes"))
        self.assertContains(request_page, self.parent.username)
        self.assertContains(request_page, "view your profile")
        self.assertContains(request_page, "create or edit family classes")
        self.assertContains(request_page, "regular classes")
        accept_response = self.client.post(
            reverse("respond_to_parent_request", args=[link.pk]),
            {"response": "accept"},
        )
        self.assertRedirects(accept_response, reverse("family_classes"))
        link.refresh_from_db()
        self.assertEqual(link.status, "accepted")
        self.assertTrue(link.full_control)

    def test_family_requests_url_redirects_to_family_classes(self):
        self.client.force_login(self.child)
        self.assertRedirects(
            self.client.get(reverse("family_requests")),
            reverse("family_classes"),
        )

    def test_parent_can_create_private_family_class_from_admin_templates(self):
        link = ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
        )
        task_template = FamilyTaskTemplate.objects.create(title="Blank practice")
        self.client.force_login(self.parent)
        self.assertRedirects(
            self.client.get(reverse("parents_page")),
            reverse("family_classes"),
        )

        response = self.client.post(
            reverse("family_classes"),
            {
                "action": "create_class",
                "name": "Family math",
                "description": "Practice together",
                "child": str(self.child.pk),
                "task_templates": [str(task_template.pk)],
            },
        )

        self.assertRedirects(response, reverse("family_classes"))
        family_class = ClassModel.objects.get(owner=self.parent)
        self.assertEqual(family_class.family_child, self.child)
        self.assertTrue(family_class.is_private)
        self.assertTrue(family_class.students.filter(pk=self.child.pk).exists())
        self.assertTrue(
            ClassMembership.objects.filter(
                class_model=family_class,
                user=self.child,
                role="student",
            ).exists()
        )
        parent_classes_page = self.client.get(reverse("class_list"))
        self.assertNotContains(parent_classes_page, family_class.name)
        task = ClassTask.objects.get(class_model=family_class)
        self.assertEqual(task.title, task_template.title)
        self.assertFalse(task.questions.exists())

        self.client.force_login(self.child)
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[family_class.pk])).status_code,
            200,
        )
        child_family_page = self.client.get(reverse("family_classes"))
        self.assertContains(child_family_page, "Family Classes")
        self.assertContains(child_family_page, family_class.name)
        child_classes_page = self.client.get(reverse("class_list"))
        self.assertNotContains(child_classes_page, family_class.name)
        task_page = self.client.get(reverse("task_detail", args=[task.pk]))
        self.assertContains(task_page, "Mark task complete")
        self.client.post(reverse("task_detail", args=[task.pk]))
        self.assertTrue(TaskCompletion.objects.filter(user=self.child, task=task).exists())
        self.client.force_login(self.parent)
        progress_page = self.client.get(reverse("class_detail", args=[family_class.pk]))
        self.assertContains(progress_page, "100%")
        parent_family_page = self.client.get(reverse("family_classes"))
        self.assertContains(parent_family_page, "100%")
        outsider = User.objects.create_user(username="outsider")
        UserProfile.objects.create(user=outsider, user_type="student")
        self.client.force_login(outsider)
        outsider_family_page = self.client.get(reverse("family_classes"))
        self.assertNotContains(outsider_family_page, family_class.name)
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[family_class.pk])).status_code,
            404,
        )

    def test_parent_can_assign_future_classes_and_view_child_progress_in_members(self):
        ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
            requested_full_control=False,
            full_control=False,
        )
        family_class = ClassModel.objects.create(
            name="Family foundations",
            owner=self.parent,
            family_child=self.child,
            audience="student",
            is_private=True,
        )
        family_class.students.add(self.child)
        ClassMembership.objects.create(
            class_model=family_class,
            user=self.child,
            role="student",
        )
        lesson = ClassTask.objects.create(
            class_model=family_class,
            title="Number practice",
        )
        TaskCompletion.objects.create(user=self.child, task=lesson)
        future_class = ClassModel.objects.create(
            name="Next math class",
            audience="student",
            is_visible=True,
            is_private=False,
        )

        self.client.force_login(self.parent)
        assignment_response = self.client.post(
            reverse("class_future", args=[family_class.pk]),
            {"future_class_ids": [str(future_class.pk)]},
        )

        self.assertRedirects(
            assignment_response,
            reverse("class_future", args=[family_class.pk]),
        )
        self.assertTrue(family_class.future_classes.filter(pk=future_class.pk).exists())
        self.assertTrue(future_class.students.filter(pk=self.child.pk).exists())
        self.assertTrue(
            ClassMembership.objects.filter(
                class_model=future_class,
                user=self.child,
                role="student",
            ).exists()
        )
        self.assertContains(
            self.client.get(reverse("class_members", args=[family_class.pk])),
            "Progress report",
        )
        self.assertContains(
            self.client.get(reverse("class_members", args=[family_class.pk])),
            "Number practice",
        )

        self.client.force_login(self.child)
        child_future_page = self.client.get(
            reverse("class_future", args=[family_class.pk])
        )
        self.assertContains(child_future_page, "Next math class")
        self.assertContains(
            child_future_page,
            reverse("class_detail", args=[future_class.pk]),
        )
        child_classes_page = self.client.get(reverse("class_list"))
        self.assertNotContains(child_classes_page, "Family foundations")
        self.assertContains(child_classes_page, "Next math class")

    def test_parent_full_control_can_unfollow_or_block_only_when_granted(self):
        link = ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
            requested_full_control=True,
            full_control=True,
        )
        friend = User.objects.create_user(username="friend")
        friend_profile = UserProfile.objects.create(user=friend)
        child_profile = UserProfile.objects.get(user=self.child)
        child_profile.following.add(friend_profile)
        friend_profile.following.add(child_profile)
        self.client.force_login(self.parent)

        response = self.client.post(
            reverse("manage_child_social", args=[link.pk]),
            {"username": friend.username, "action": "block"},
        )
        self.assertRedirects(
            response,
            reverse("family_child_detail", args=[self.child.username]),
        )
        self.assertTrue(child_profile.blocked_users.filter(pk=friend_profile.pk).exists())
        self.assertFalse(child_profile.following.filter(pk=friend_profile.pk).exists())
        self.assertFalse(friend_profile.following.filter(pk=child_profile.pk).exists())
        dashboard = self.client.get(
            reverse("family_child_detail", args=[self.child.username])
        )
        self.assertContains(dashboard, "Blocked accounts")
        self.assertContains(dashboard, friend.username)

        self.client.force_login(self.child)
        self.client.post(
            reverse("toggle_follow", args=[friend.username]),
        )
        self.assertFalse(child_profile.following.filter(pk=friend_profile.pk).exists())

    def test_parent_without_accepted_full_control_cannot_manage_social_accounts(self):
        link = ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
            requested_full_control=False,
            full_control=False,
        )
        friend = User.objects.create_user(username="friend")
        self.client.force_login(self.parent)

        response = self.client.post(
            reverse("manage_child_social", args=[link.pk]),
            {"username": friend.username, "action": "block"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            UserProfile.objects.get(user=self.child).blocked_users.exists()
        )

    def test_child_overview_requires_accepted_full_control(self):
        link = ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
            requested_full_control=False,
            full_control=False,
        )
        self.client.force_login(self.parent)

        self.assertEqual(
            self.client.get(
                reverse("family_child_detail", args=[self.child.username])
            ).status_code,
            404,
        )
        link.full_control = True
        link.save(update_fields=["full_control"])
        response = self.client.get(
            reverse("family_child_detail", args=[self.child.username])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.child.username)
        self.assertContains(response, "Profile")
        self.assertContains(response, "Family classes")

    def test_parent_can_edit_family_class_but_not_regular_child_classes(self):
        ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
            full_control=False,
        )
        family_class = ClassModel.objects.create(
            name="Family only",
            owner=self.parent,
            family_child=self.child,
            audience="student",
            is_private=True,
        )
        regular_class = ClassModel.objects.create(
            name="Regular class",
            audience="student",
        )
        regular_class.students.add(self.child)
        self.client.force_login(self.parent)

        family_page = self.client.get(
            reverse("class_detail", args=[family_class.pk])
        )
        self.assertContains(family_page, "Create lesson")
        family_response = self.client.post(
            reverse("create_path_item", args=[family_class.pk]),
            {
                "item_type": "task",
                "title": "Family task",
                "questions-TOTAL_FORMS": "1",
                "questions-INITIAL_FORMS": "0",
                "questions-MIN_NUM_FORMS": "1",
                "questions-MAX_NUM_FORMS": "1000",
                "questions-0-prompt": "Question?",
                "questions-0-option_a": "A",
                "questions-0-option_b": "B",
                "questions-0-option_c": "C",
                "questions-0-option_d": "D",
                "questions-0-correct_option": "a",
            },
        )
        self.assertRedirects(
            family_response,
            reverse("class_detail", args=[family_class.pk]),
        )
        self.assertTrue(
            ClassTask.objects.filter(class_model=family_class, title="Family task").exists()
        )
        task_template = FamilyTaskTemplate.objects.create(title="Extra practice")
        add_task_response = self.client.post(
            reverse("add_family_class_task", args=[family_class.pk]),
            {"template_id": task_template.pk},
        )
        self.assertRedirects(
            add_task_response,
            reverse("class_detail", args=[family_class.pk]),
        )
        self.assertTrue(
            ClassTask.objects.filter(
                class_model=family_class,
                title="Extra practice",
            ).exists()
        )

        regular_response = self.client.post(
            reverse("create_path_item", args=[regular_class.pk]),
            {"item_type": "task", "title": "Not allowed"},
        )
        self.assertEqual(regular_response.status_code, 404)

    def test_parent_cannot_access_family_class_until_child_accepts_link(self):
        ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="pending",
            requested_full_control=True,
            full_control=True,
        )
        family_class = ClassModel.objects.create(
            name="Permission required",
            owner=self.parent,
            family_child=self.child,
            audience="student",
            is_private=True,
        )
        task = ClassTask.objects.create(class_model=family_class, title="Private lesson")
        task_template = FamilyTaskTemplate.objects.create(title="Pending lesson")
        self.client.force_login(self.parent)

        page = self.client.get(reverse("class_detail", args=[family_class.pk]))
        response = self.client.post(
            reverse("create_path_item", args=[family_class.pk]),
            {"item_type": "task", "title": "Not allowed"},
        )
        future_response = self.client.post(
            reverse("class_future", args=[family_class.pk]),
            {"future_class_ids": []},
        )
        task_response = self.client.get(reverse("task_detail", args=[task.pk]))
        delete_response = self.client.post(reverse("delete_class", args=[family_class.pk]))
        add_task_response = self.client.post(
            reverse("add_family_class_task", args=[family_class.pk]),
            {"template_id": task_template.pk},
        )

        self.assertEqual(page.status_code, 404)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(future_response.status_code, 404)
        self.assertEqual(task_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertEqual(add_task_response.status_code, 404)

    def test_parents_page_redirects_to_family_classes(self):
        self.client.force_login(self.parent)
        response = self.client.get(reverse("parents_page"))

        self.assertRedirects(response, reverse("family_classes"))
        self.assertNotContains(
            self.client.get(reverse("family_classes")),
            ">Parents</a>",
        )

    def test_family_class_members_child_name_opens_approved_overview(self):
        ParentChildLink.objects.create(
            parent=self.parent,
            child=self.child,
            status="accepted",
            requested_full_control=True,
            full_control=True,
        )
        family_class = ClassModel.objects.create(
            name="Family members",
            owner=self.parent,
            family_child=self.child,
            audience="student",
            is_private=True,
        )
        family_class.students.add(self.child)
        ClassMembership.objects.create(
            class_model=family_class,
            user=self.child,
            role="student",
        )
        self.client.force_login(self.parent)

        response = self.client.get(reverse("class_members", args=[family_class.pk]))

        self.assertContains(
            response,
            reverse("family_child_detail", args=[self.child.username]),
        )
