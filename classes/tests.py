from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Games.models import Game
from users.models import UserProfile

from .management.commands.load_decks import Command as LoadDecksCommand
from .models import (
    ClassGroup,
    ClassMembership,
    ClassModel,
    ClassTask,
    ClassUnit,
    CourseWaitlistEntry,
    Deck,
    LessonActivity,
    Question,
    TaskCompletion,
    TaskQuestion,
)


class ClassSelectionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student", password="test-password")
        self.other_user = User.objects.create_user(username="another-student", password="test-password")
        self.client.force_login(self.user)
        self.math = ClassGroup.objects.create(name="Math")
        self.science = ClassGroup.objects.create(name="Science")
        self.algebra = ClassModel.objects.create(name="Algebra", group=self.math)
        self.biology = ClassModel.objects.create(name="Biology", group=self.science)

    def test_classes_page_shows_only_the_students_chosen_sections(self):
        self.algebra.students.add(self.user)

        response = self.client.get(reverse("class_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Math")
        self.assertContains(response, "Algebra")
        self.assertNotContains(response, 'aria-labelledby="group-2"')
        self.assertNotContains(response, "Biology")

    def test_class_selection_is_individual_and_only_visible_classes_can_be_chosen(self):
        self.biology.is_visible = False
        self.biology.save(update_fields=["is_visible"])

        response = self.client.post(reverse("add_class", args=[self.algebra.id]))

        self.assertRedirects(response, reverse("class_list"))
        self.assertTrue(self.algebra.students.filter(pk=self.user.pk).exists())
        self.assertFalse(self.algebra.students.filter(pk=self.other_user.pk).exists())
        self.assertEqual(
            self.client.post(reverse("add_class", args=[self.biology.id])).status_code,
            404,
        )


    def test_student_can_remove_a_class_without_changing_global_visibility(self):
        self.algebra.students.add(self.user)
        other_student = User.objects.create_user(username="still-enrolled")
        self.algebra.students.add(other_student)

        response = self.client.post(reverse("remove_class", args=[self.algebra.id]))

        self.assertRedirects(response, reverse("class_list"))
        self.assertFalse(self.algebra.students.filter(pk=self.user.pk).exists())
        self.assertTrue(self.algebra.students.filter(pk=other_student.pk).exists())
        self.algebra.refresh_from_db()
        self.assertTrue(self.algebra.is_visible)

    def test_owner_can_delete_a_class_for_everyone(self):
        private_class = ClassModel.objects.create(
            name="Class to delete",
            owner=self.user,
            is_private=True,
        )
        member = User.objects.create_user(username="class-member")
        private_class.students.add(member)
        ClassMembership.objects.create(
            class_model=private_class,
            user=member,
            role="student",
        )
        task = ClassTask.objects.create(
            class_model=private_class,
            title="Class task",
        )
        delete_url = reverse("delete_class", args=[private_class.pk])

        get_response = self.client.get(delete_url)
        self.assertEqual(get_response.status_code, 405)
        delete_response = self.client.post(delete_url)

        self.assertRedirects(delete_response, reverse("class_list"))
        self.assertFalse(ClassModel.objects.filter(pk=private_class.pk).exists())
        self.assertFalse(ClassMembership.objects.filter(class_model=private_class).exists())
        self.assertFalse(ClassTask.objects.filter(pk=task.pk).exists())

        self.client.force_login(member)
        self.assertNotContains(self.client.get(reverse("class_list")), "Class to delete")
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[private_class.pk])).status_code,
            404,
        )

    def test_non_admin_member_cannot_delete_a_class_for_everyone(self):
        private_class = ClassModel.objects.create(
            name="Protected class",
            owner=self.other_user,
            is_private=True,
        )
        private_class.students.add(self.user)
        ClassMembership.objects.create(
            class_model=private_class,
            user=self.user,
            role="student",
        )

        response = self.client.post(reverse("delete_class", args=[private_class.pk]))

        self.assertEqual(response.status_code, 404)
        self.assertTrue(ClassModel.objects.filter(pk=private_class.pk).exists())

    def test_my_classes_shows_remove_to_members_and_global_delete_to_owner(self):
        private_class = ClassModel.objects.create(
            name="Action visibility class",
            owner=self.other_user,
            is_private=True,
        )
        private_class.students.add(self.user)
        ClassMembership.objects.create(
            class_model=private_class,
            user=self.user,
            role="student",
        )

        member_page = self.client.get(reverse("class_list"))
        self.assertContains(member_page, "Remove from my classes")
        self.assertNotContains(member_page, "Delete class for everyone")

        owner_profile, _ = UserProfile.objects.get_or_create(user=self.other_user)
        owner_profile.user_type = "teacher"
        owner_profile.save(update_fields=["user_type"])
        self.client.force_login(self.other_user)
        owner_page = self.client.get(reverse("class_list"))
        self.assertContains(owner_page, "Delete class for everyone")

    def test_class_chooser_only_lists_visible_classes(self):
        self.biology.is_visible = False
        self.biology.save(update_fields=["is_visible"])

        response = self.client.get(reverse("manage_classes"))

        self.assertContains(response, "Algebra")
        self.assertNotContains(response, "Biology")
        self.assertContains(response, "Choose class")

    def test_ungrouped_classes_can_be_chosen_and_appear_in_their_own_section(self):
        independent_class = ClassModel.objects.create(name="Questly Basics")
        chooser = self.client.get(reverse("manage_classes"))

        self.assertContains(chooser, "Other classes")
        self.assertContains(chooser, "Questly Basics")
        self.client.post(reverse("add_class", args=[independent_class.id]))

        class_page = self.client.get(reverse("class_list"))
        self.assertContains(class_page, "Other classes")
        self.assertContains(class_page, "Questly Basics")

    def test_class_chooser_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("manage_classes"))

        self.assertRedirects(response, f'{reverse("login")}?next={reverse("manage_classes")}')

    def test_classes_are_filtered_and_direct_access_is_denied_for_other_roles(self):
        teacher = User.objects.create_user(username="teacher")
        UserProfile.objects.create(user=teacher, user_type="teacher")
        teacher_class = ClassModel.objects.create(
            name="Teacher workshop",
            audience="teacher",
        )
        teacher_class.students.add(teacher)
        teacher_task = ClassTask.objects.create(
            class_model=teacher_class,
            title="Teacher-only task",
        )

        chooser = self.client.get(reverse("manage_classes"))

        self.assertNotContains(chooser, "Teacher workshop")
        self.assertEqual(
            self.client.post(reverse("add_class", args=[teacher_class.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[teacher_class.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("task_detail", args=[teacher_task.pk])).status_code,
            404,
        )

    def test_private_class_is_visible_to_its_creator_and_invited_members(self):
        private_class = ClassModel.objects.create(
            name="My private class",
            owner=self.user,
            is_private=True,
        )
        other_student = User.objects.create_user(username="other-student")
        private_class.students.add(other_student)

        self.assertContains(self.client.get(reverse("class_list")), "My private class")

        self.client.force_login(other_student)
        self.assertContains(self.client.get(reverse("class_list")), "My private class")
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[private_class.pk])).status_code,
            200,
        )

    def test_explicit_member_can_access_class_regardless_of_class_audience(self):
        teacher_class = ClassModel.objects.create(
            name="Teacher audience class",
            audience="teacher",
            is_private=False,
        )
        student = User.objects.create_user(username="invited-cross-audience")
        UserProfile.objects.create(user=student, user_type="student")
        teacher_class.students.add(student)
        ClassMembership.objects.create(
            class_model=teacher_class,
            user=student,
            role="student",
        )

        self.client.force_login(student)

        self.assertContains(
            self.client.get(reverse("class_list")),
            "Teacher audience class",
        )
        self.assertEqual(
            self.client.get(reverse("class_detail", args=[teacher_class.pk])).status_code,
            200,
        )

    def test_user_created_classes_are_private_and_use_the_users_role(self):
        profile, _ = UserProfile.objects.get_or_create(user=self.user)
        profile.user_type = "teacher"
        profile.save(update_fields=["user_type"])
        created_before = timezone.now()

        response = self.client.post(
            reverse("create_class"),
            {
                "name": "Teacher private class",
                "teacher": "Teacher creator",
                "description": "Private class description",
                "future_classes": [],
            },
        )

        self.assertRedirects(response, reverse("class_list"))
        class_item = ClassModel.objects.get(name="Teacher private class")
        self.assertEqual(class_item.audience, "teacher")
        self.assertTrue(class_item.is_private)
        self.assertEqual(class_item.owner, self.user)
        self.assertGreaterEqual(class_item.created_at, created_before)
        self.assertTrue(class_item.students.filter(pk=self.user.pk).exists())
        self.assertNotContains(
            self.client.get(reverse("create_class")),
            'name="time"',
        )

    def test_students_and_parents_cannot_open_or_submit_class_creation(self):
        response_data = {
            "name": "Unauthorized class",
            "teacher": "",
            "description": "",
            "future_classes": [],
        }
        for user_type in ("student", "parent"):
            profile, _ = UserProfile.objects.get_or_create(user=self.user)
            profile.user_type = user_type
            profile.save(update_fields=["user_type"])

            get_response = self.client.get(reverse("create_class"))
            post_response = self.client.post(reverse("create_class"), response_data)

            self.assertRedirects(get_response, reverse("class_list"))
            self.assertRedirects(post_response, reverse("class_list"))

        self.assertFalse(ClassModel.objects.filter(name="Unauthorized class").exists())


class ClassLearningTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student", password="test-password")
        self.client.force_login(self.user)
        group = ClassGroup.objects.create(name="Math")
        self.class_item = ClassModel.objects.create(
            name="Algebra",
            group=group,
            creator="Questly Team",
            description="Build algebra skills.",
        )
        self.class_item.students.add(self.user)
        self.test_task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Algebra test",
            order=1,
            is_test=True,
        )
        self.question_one = TaskQuestion.objects.create(
            task=self.test_task,
            prompt="What is 2 + 2?",
            option_a="4",
            option_b="3",
            option_c="5",
            option_d="6",
            correct_option="a",
        )
        self.question_two = TaskQuestion.objects.create(
            task=self.test_task,
            prompt="What is 3 × 3?",
            option_a="6",
            option_b="9",
            option_c="12",
            option_d="3",
            correct_option="b",
        )
        self.other_task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Practice",
            order=2,
        )

    def test_word_fill_activity_payload_includes_letters_and_words(self):
        task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Word fill",
            order=3,
        )
        LessonActivity.objects.create(
            task=task,
            title="Complete the words",
            activity_type="letter_word_fill",
            letters="A,P",
            words="apple,pear",
        )

        response = self.client.get(reverse("task_detail", args=[task.id]))

        self.assertEqual(response.status_code, 200)
        payload = response.context["lesson_payload"]
        self.assertEqual(payload[0]["type"], "letter_word_fill")
        self.assertEqual(payload[0]["letters"], ["A", "P"])
        self.assertEqual(payload[0]["words"], ["apple", "pear"])

    def test_word_to_starting_letter_activity_payload_is_available(self):
        task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Starting letters",
            order=3,
        )
        LessonActivity.objects.create(
            task=task,
            title="Match words to their starting letters",
            activity_type="word_letter_fill",
            letters="B,C,D",
            words="ball,cat,dog",
        )

        response = self.client.get(reverse("task_detail", args=[task.id]))

        self.assertEqual(response.status_code, 200)
        payload = response.context["lesson_payload"]
        self.assertEqual(payload[0]["type"], "word_letter_fill")
        self.assertEqual(payload[0]["words"], ["ball", "cat", "dog"])

    def test_class_page_shows_winding_task_path_and_points(self):
        response = self.client.get(reverse("class_detail", args=[self.class_item.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Algebra test")
        self.assertContains(response, "35 points")
        self.assertContains(response, "Practice")
        self.assertContains(response, "Points: 0 / 55")
        self.assertContains(response, 'aria-valuenow="0"')

    def test_task_is_completed_only_after_every_question_is_correct(self):
        response = self.client.post(
            reverse("task_detail", args=[self.test_task.id]),
            {
                f"question_{self.question_one.id}": "a",
                f"question_{self.question_two.id}": "a",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            TaskCompletion.objects.filter(user=self.user, task=self.test_task).exists()
        )

        response = self.client.post(
            reverse("task_detail", args=[self.test_task.id]),
            {
                f"question_{self.question_one.id}": "a",
                f"question_{self.question_two.id}": "b",
            },
        )

        self.assertRedirects(
            response,
            reverse("class_detail", args=[self.class_item.id]),
        )
        self.assertTrue(
            TaskCompletion.objects.filter(user=self.user, task=self.test_task).exists()
        )
        class_response = self.client.get(
            reverse("class_detail", args=[self.class_item.id])
        )
        self.assertContains(class_response, "Points: 35 / 55")
        self.assertContains(class_response, 'aria-valuenow="50"')

    def test_lesson_cannot_be_completed_until_every_activity_is_completed(self):
        lesson_task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Letter practice",
            order=3,
        )
        first_activity = LessonActivity.objects.create(
            task=lesson_task,
            title="Match letters",
            activity_type="abc_bubble_match",
        )
        second_activity = LessonActivity.objects.create(
            task=lesson_task,
            title="Draw letters",
            activity_type="letter_draw",
        )
        url = reverse("task_detail", args=[lesson_task.id])

        response = self.client.post(
            url,
            {
                "action": "complete_lesson",
                "completed_activities": str(first_activity.id),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            TaskCompletion.objects.filter(user=self.user, task=lesson_task).exists()
        )

        response = self.client.post(
            url,
            {
                "action": "complete_lesson",
                "completed_activities": [
                    str(first_activity.id),
                    str(second_activity.id),
                ],
            },
        )

        self.assertRedirects(
            response,
            reverse("class_detail", args=[self.class_item.id]),
        )
        self.assertTrue(
            TaskCompletion.objects.filter(user=self.user, task=lesson_task).exists()
        )

    def test_quiz_task_requires_all_activities_as_well_as_correct_answers(self):
        activity = LessonActivity.objects.create(
            task=self.test_task,
            title="Draw letters",
            activity_type="letter_draw",
        )
        answers = {
            f"question_{self.question_one.id}": "a",
            f"question_{self.question_two.id}": "b",
        }

        response = self.client.post(reverse("task_detail", args=[self.test_task.id]), answers)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            TaskCompletion.objects.filter(user=self.user, task=self.test_task).exists()
        )

        answers["completed_activities"] = str(activity.id)
        response = self.client.post(
            reverse("task_detail", args=[self.test_task.id]),
            answers,
        )

        self.assertRedirects(
            response,
            reverse("class_detail", args=[self.class_item.id]),
        )
        self.assertTrue(
            TaskCompletion.objects.filter(user=self.user, task=self.test_task).exists()
        )

    def test_task_points_follow_test_toggle_and_cannot_be_awarded_twice(self):
        self.assertEqual(self.test_task.points, 35)
        self.test_task.is_test = False
        self.test_task.save(update_fields=["is_test"])
        self.assertEqual(self.test_task.points, 20)

        self.test_task.is_test = True
        self.test_task.save(update_fields=["is_test"])
        answers = {
            f"question_{self.question_one.id}": "a",
            f"question_{self.question_two.id}": "b",
        }
        for _ in range(2):
            self.client.post(reverse("task_detail", args=[self.test_task.id]), answers)

        self.assertEqual(
            TaskCompletion.objects.filter(user=self.user, task=self.test_task).count(),
            1,
        )

    def test_about_and_future_pages_show_admin_managed_class_information(self):
        future_class = ClassModel.objects.create(name="Geometry", group=self.class_item.group)
        self.class_item.future_classes.add(future_class)

        about_response = self.client.get(
            reverse("class_about", args=[self.class_item.id])
        )
        future_response = self.client.get(
            reverse("class_future", args=[self.class_item.id])
        )

        self.assertContains(about_response, "Created by")
        self.assertContains(about_response, "Questly Team")
        self.assertContains(about_response, "Build algebra skills.")
        self.assertContains(future_response, "Future page")
        self.assertContains(future_response, "Geometry")

    def test_private_class_members_page_shows_owner_and_enrolled_members(self):
        private_class = ClassModel.objects.create(
            name="Private roster",
            owner=self.user,
            is_private=True,
        )
        member = User.objects.create_user(
            username="roster-student",
            email="roster-student@example.com",
        )
        private_class.students.add(member)
        UserProfile.objects.create(user=member, display_name="Roster Student")

        response = self.client.get(reverse("class_members", args=[private_class.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Members")
        self.assertContains(response, "Student")
        self.assertContains(response, "Roster Student")
        self.assertContains(response, "Owner")
        self.assertNotContains(response, member.email)

    def test_private_class_members_page_is_only_available_to_current_class_members(self):
        owner = User.objects.create_user(username="private-roster-owner")
        private_class = ClassModel.objects.create(
            name="Private roster access",
            owner=owner,
            is_private=True,
        )
        private_class.students.add(self.user)
        outsider = User.objects.create_user(username="roster-outsider")
        completed_task = ClassTask.objects.create(
            class_model=private_class,
            title="Completed before removal",
        )
        TaskCompletion.objects.create(user=outsider, task=completed_task)
        self.client.force_login(outsider)

        response = self.client.get(reverse("class_members", args=[private_class.pk]))

        self.assertEqual(response.status_code, 404)

    def test_members_page_is_not_available_for_public_classes(self):
        response = self.client.get(
            reverse("class_members", args=[self.class_item.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_class_pages_are_only_available_to_enrolled_students(self):
        other_user = User.objects.create_user(username="other", password="test-password")
        self.client.force_login(other_user)

        response = self.client.get(
            reverse("class_detail", args=[self.class_item.id])
        )

        self.assertEqual(response.status_code, 404)


class ClassPathManagementTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username="path-teacher")
        profile, _ = UserProfile.objects.get_or_create(user=self.teacher)
        profile.user_type = "teacher"
        profile.save(update_fields=["user_type"])
        self.client.force_login(self.teacher)
        self.class_item = ClassModel.objects.create(
            name="Teacher algebra",
            owner=self.teacher,
            audience="teacher",
            is_private=True,
        )

    def question_data(self):
        return {
            "questions-TOTAL_FORMS": "1",
            "questions-INITIAL_FORMS": "0",
            "questions-MIN_NUM_FORMS": "1",
            "questions-MAX_NUM_FORMS": "1000",
            "questions-0-prompt": "What is 2 + 2?",
            "questions-0-option_a": "4",
            "questions-0-option_b": "3",
            "questions-0-option_c": "5",
            "questions-0-option_d": "6",
            "questions-0-correct_option": "a",
        }

    def test_owning_teacher_sees_path_management_controls(self):
        task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Existing task",
            order=1,
        )
        response = self.client.get(reverse("class_detail", args=[self.class_item.pk]))

        self.assertContains(response, "Create task")
        self.assertContains(response, 'id="open-test-editor">Create test</button>')
        self.assertContains(response, 'id="open-game-editor">Add game</button>')
        self.assertContains(response, 'data-add-type="task">Add task</button>')
        self.assertContains(response, 'data-add-type="test">Add test</button>')
        self.assertContains(response, 'data-add-type="game">Add game</button>')
        self.assertContains(response, "right-click the path")
        self.assertContains(response, 'id="delete-path-item"')
        self.assertContains(
            response,
            f'data-delete-url="{reverse("delete_path_item", args=[self.class_item.pk, task.pk])}"',
        )

    def test_teacher_can_create_a_unit_and_assign_a_task_to_it(self):
        unit_response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {
                "item_type": "unit",
                "unit_name": "Unit 1",
                "unit_description": "Letters and sounds",
            },
        )
        unit = ClassUnit.objects.get(class_model=self.class_item, name="Unit 1")
        task_response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {
                "item_type": "task",
                "title": "Letter practice",
                "unit": str(unit.pk),
                **self.question_data(),
            },
        )

        self.assertRedirects(unit_response, reverse("class_detail", args=[self.class_item.pk]))
        self.assertRedirects(task_response, reverse("class_detail", args=[self.class_item.pk]))
        self.assertEqual(ClassTask.objects.get(title="Letter practice").unit, unit)

    def test_teacher_can_create_a_task_with_questions_for_their_class(self):
        response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {
                "item_type": "task",
                "title": "Addition practice",
                **self.question_data(),
            },
        )

        self.assertRedirects(response, reverse("class_detail", args=[self.class_item.pk]))
        task = ClassTask.objects.get(class_model=self.class_item)
        self.assertFalse(task.is_test)
        self.assertEqual(task.questions.count(), 1)

    def test_owner_can_create_tasks_and_add_games_to_a_class_with_student_audience(self):
        self.class_item.audience = "student"
        self.class_item.save(update_fields=["audience"])

        task_response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {
                "item_type": "task",
                "title": "Owner-created lesson",
                **self.question_data(),
            },
        )
        game = Game.objects.create(title="Owner game", category="racing")
        game_response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {"item_type": "game", "game": game.pk},
        )

        self.assertRedirects(
            task_response,
            reverse("class_detail", args=[self.class_item.pk]),
        )
        self.assertRedirects(
            game_response,
            reverse("class_detail", args=[self.class_item.pk]),
        )
        self.assertTrue(
            ClassTask.objects.filter(
                class_model=self.class_item,
                title="Owner-created lesson",
            ).exists()
        )
        self.assertTrue(
            ClassTask.objects.filter(
                class_model=self.class_item,
                game=game,
            ).exists()
        )

    def test_class_admin_can_create_tasks_and_add_games_regardless_of_audience(self):
        owner = User.objects.create_user(username="student-audience-owner")
        admin_class = ClassModel.objects.create(
            name="Student audience class",
            owner=owner,
            audience="student",
            is_private=True,
        )
        admin_class.students.add(self.teacher)
        ClassMembership.objects.create(
            class_model=admin_class,
            user=self.teacher,
            role="admin",
        )

        task_response = self.client.post(
            reverse("create_path_item", args=[admin_class.pk]),
            {
                "item_type": "task",
                "title": "Admin-created lesson",
                **self.question_data(),
            },
        )
        game = Game.objects.create(title="Admin game", category="racing")
        game_response = self.client.post(
            reverse("create_path_item", args=[admin_class.pk]),
            {"item_type": "game", "game": game.pk},
        )

        self.assertRedirects(
            task_response,
            reverse("class_detail", args=[admin_class.pk]),
        )
        self.assertRedirects(
            game_response,
            reverse("class_detail", args=[admin_class.pk]),
        )
        self.assertTrue(
            ClassTask.objects.filter(
                class_model=admin_class,
                title="Admin-created lesson",
            ).exists()
        )
        self.assertTrue(ClassTask.objects.filter(class_model=admin_class, game=game).exists())

    def test_owner_can_search_by_email_and_add_members_to_their_class(self):
        student = User.objects.create_user(
            username="invited-student",
            email="student@example.com",
        )
        student_profile, _ = UserProfile.objects.get_or_create(user=student)
        student_profile.display_name = "Invited Learner"
        student_profile.save(update_fields=["display_name"])

        search_response = self.client.get(
            reverse("search_class_members", args=[self.class_item.pk]),
            {"email": "STUDENT@example.com"},
        )

        self.assertEqual(search_response.status_code, 200)
        self.assertEqual(search_response["Content-Type"], "application/json")
        self.assertEqual(
            search_response.json()["members"],
            [{
                "id": student.pk,
                "username": "invited-student",
                "email": "student@example.com",
                "name": "Invited Learner",
                "role": "Student",
            }],
        )
        add_response = self.client.post(
            reverse("add_class_member", args=[self.class_item.pk]),
            {"member_id": student.pk},
        )

        self.assertRedirects(
            add_response,
            reverse("class_detail", args=[self.class_item.pk]),
        )
        self.assertTrue(self.class_item.students.filter(pk=student.pk).exists())
        self.assertEqual(
            ClassMembership.objects.get(class_model=self.class_item, user=student).role,
            "student",
        )
        self.assertContains(self.client.get(reverse("class_list")), self.class_item.name)
        self.assertEqual(
            self.client.get(
                reverse("class_detail", args=[self.class_item.pk])
            ).status_code,
            200,
        )

    def test_owner_can_search_for_members_by_partial_username(self):
        user = User.objects.create_user(
            username="math-helper-2026",
            email="helper@example.com",
        )

        response = self.client.get(
            reverse("search_class_members", args=[self.class_item.pk]),
            {"query": "HELPER-20"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [member["id"] for member in response.json()["members"]],
            [user.pk],
        )
        self.assertEqual(
            response.json()["members"][0]["username"],
            "math-helper-2026",
        )

    def test_members_with_any_profile_role_can_be_added(self):
        for username, role in (
            ("invited-teacher", "teacher"),
            ("invited-parent", "parent"),
        ):
            member = User.objects.create_user(
                username=username,
                email=f"{username}@example.com",
            )
            UserProfile.objects.create(user=member, user_type=role)

            response = self.client.post(
                reverse("add_class_member", args=[self.class_item.pk]),
                {"member_id": member.pk},
            )

            self.assertRedirects(
                response,
                reverse("class_detail", args=[self.class_item.pk]),
            )
            self.client.force_login(member)
            self.assertContains(self.client.get(reverse("class_list")), self.class_item.name)
            self.assertEqual(
                self.client.get(
                    reverse("class_detail", args=[self.class_item.pk])
                ).status_code,
                200,
            )
            self.client.force_login(self.teacher)

    def test_only_the_owning_teacher_can_search_or_add_class_members(self):
        member = User.objects.create_user(
            username="private-member",
            email="private@example.com",
        )
        another_teacher = User.objects.create_user(username="not-the-owner")
        other_profile, _ = UserProfile.objects.get_or_create(user=another_teacher)
        other_profile.user_type = "teacher"
        other_profile.save(update_fields=["user_type"])
        self.client.force_login(another_teacher)

        search_response = self.client.get(
            reverse("search_class_members", args=[self.class_item.pk]),
            {"email": member.email},
        )
        add_response = self.client.post(
            reverse("add_class_member", args=[self.class_item.pk]),
            {"member_id": member.pk},
        )

        self.assertEqual(search_response.status_code, 404)
        self.assertEqual(search_response["Content-Type"], "application/json")
        self.assertIn("error", search_response.json())
        self.assertEqual(add_response.status_code, 404)
        self.assertFalse(self.class_item.students.filter(pk=member.pk).exists())

    def test_class_admin_can_manage_content_and_members_without_teacher_account_role(self):
        admin = User.objects.create_user(username="class-admin")
        UserProfile.objects.create(user=admin, user_type="student")
        self.class_item.students.add(admin)
        ClassMembership.objects.create(
            class_model=self.class_item,
            user=admin,
            role="admin",
        )
        self.client.force_login(admin)

        page = self.client.get(reverse("class_detail", args=[self.class_item.pk]))
        self.assertContains(page, "Create task")
        self.assertContains(page, "Add member")
        self.assertContains(page, "Class admin (can manage content and members)")

        create_response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {
                "item_type": "task",
                "title": "Admin-created task",
                **self.question_data(),
            },
        )
        self.assertRedirects(
            create_response,
            reverse("class_detail", args=[self.class_item.pk]),
        )
        self.assertTrue(
            ClassTask.objects.filter(
                class_model=self.class_item,
                title="Admin-created task",
            ).exists()
        )

        other_member = User.objects.create_user(
            username="admin-added-member",
            email="member@example.com",
        )
        search_response = self.client.get(
            reverse("search_class_members", args=[self.class_item.pk]),
            {"email": other_member.email},
        )
        self.assertEqual(search_response.status_code, 200)
        self.assertEqual(
            search_response.json()["members"][0]["email"],
            other_member.email,
        )
        add_response = self.client.post(
            reverse("add_class_member", args=[self.class_item.pk]),
            {"member_id": other_member.pk, "role": "admin"},
        )
        self.assertRedirects(
            add_response,
            reverse("class_detail", args=[self.class_item.pk]),
        )
        self.assertEqual(
            ClassMembership.objects.get(
                class_model=self.class_item,
                user=other_member,
            ).role,
            "admin",
        )

        remove_response = self.client.post(
            reverse("remove_class_member", args=[self.class_item.pk]),
            {"member_id": other_member.pk},
        )
        self.assertRedirects(
            remove_response,
            reverse("class_detail", args=[self.class_item.pk]),
        )
        self.assertFalse(self.class_item.students.filter(pk=other_member.pk).exists())
        self.assertFalse(
            ClassMembership.objects.filter(
                class_model=self.class_item,
                user=other_member,
            ).exists()
        )

    def test_class_admin_can_delete_class_for_everyone(self):
        admin = User.objects.create_user(username="deleting-class-admin")
        UserProfile.objects.create(user=admin, user_type="student")
        self.class_item.students.add(admin)
        ClassMembership.objects.create(
            class_model=self.class_item,
            user=admin,
            role="admin",
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("delete_class", args=[self.class_item.pk])
        )

        self.assertRedirects(response, reverse("class_list"))
        self.assertFalse(ClassModel.objects.filter(pk=self.class_item.pk).exists())

    def test_student_member_cannot_manage_class_content_or_members(self):
        student = User.objects.create_user(username="class-student")
        self.class_item.students.add(student)
        ClassMembership.objects.create(
            class_model=self.class_item,
            user=student,
            role="student",
        )
        self.client.force_login(student)

        page = self.client.get(reverse("class_detail", args=[self.class_item.pk]))
        create_response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {"item_type": "task", "title": "Not allowed", **self.question_data()},
        )
        add_member_response = self.client.post(
            reverse("add_class_member", args=[self.class_item.pk]),
            {"member_id": student.pk, "role": "admin"},
        )

        self.assertNotContains(page, "Add member")
        self.assertEqual(create_response.status_code, 404)
        self.assertEqual(add_member_response.status_code, 404)
        self.assertFalse(ClassTask.objects.filter(title="Not allowed").exists())

    def test_owning_teacher_can_delete_a_path_item_with_post(self):
        task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Old task",
            order=1,
        )
        question = TaskQuestion.objects.create(
            task=task,
            prompt="Question",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option="a",
        )
        completion = TaskCompletion.objects.create(user=self.teacher, task=task)

        response = self.client.post(
            reverse("delete_path_item", args=[self.class_item.pk, task.pk])
        )

        self.assertRedirects(response, reverse("class_detail", args=[self.class_item.pk]))
        self.assertFalse(ClassTask.objects.filter(pk=task.pk).exists())
        self.assertFalse(TaskQuestion.objects.filter(pk=question.pk).exists())
        self.assertFalse(TaskCompletion.objects.filter(pk=completion.pk).exists())

    def test_path_item_deletion_requires_post_and_class_ownership(self):
        task = ClassTask.objects.create(
            class_model=self.class_item,
            title="Protected task",
            order=1,
        )
        delete_url = reverse("delete_path_item", args=[self.class_item.pk, task.pk])

        get_response = self.client.get(delete_url)
        self.assertEqual(get_response.status_code, 405)

        another_teacher = User.objects.create_user(username="another-path-owner")
        other_profile, _ = UserProfile.objects.get_or_create(user=another_teacher)
        other_profile.user_type = "teacher"
        other_profile.save(update_fields=["user_type"])
        self.client.force_login(another_teacher)
        post_response = self.client.post(delete_url)

        self.assertEqual(post_response.status_code, 404)
        self.assertTrue(ClassTask.objects.filter(pk=task.pk).exists())

        student = User.objects.create_user(username="path-item-student")
        self.client.force_login(student)
        student_response = self.client.post(delete_url)

        self.assertEqual(student_response.status_code, 404)
        self.assertTrue(ClassTask.objects.filter(pk=task.pk).exists())

    def test_teacher_can_create_a_test_and_add_a_selected_game(self):
        self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {
                "item_type": "test",
                "title": "Addition test",
                **self.question_data(),
            },
        )
        game = Game.objects.create(title="Space race", category="racing")
        response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {"item_type": "game", "game": game.pk},
        )

        self.assertRedirects(response, reverse("class_detail", args=[self.class_item.pk]))
        test_task = ClassTask.objects.get(title="Addition test")
        game_item = ClassTask.objects.get(game=game)
        self.assertTrue(test_task.is_test)
        self.assertEqual(game_item.title, game.title)
        self.assertEqual(game_item.points, 0)
        self.assertEqual(list(self.class_item.tasks.values_list("order", flat=True)), [1, 2])

    def test_game_circle_opens_race_with_return_link_to_its_class(self):
        game = Game.objects.create(title="Space race", category="racing")
        game_item = ClassTask.objects.create(
            class_model=self.class_item,
            title=game.title,
            game=game,
        )

        path_response = self.client.get(
            reverse("class_detail", args=[self.class_item.pk])
        )
        game_response = self.client.get(
            reverse("class_game", args=[self.class_item.pk, game_item.pk])
        )

        self.assertContains(
            path_response,
            reverse("class_game", args=[self.class_item.pk, game_item.pk]),
        )
        self.assertEqual(game_response.status_code, 200)
        self.assertContains(
            game_response,
            f'href="{reverse("class_detail", args=[self.class_item.pk])}"',
        )
        self.assertContains(game_response, f"Back to {self.class_item.name}")

    def test_external_game_opens_in_same_tab_and_unavailable_game_has_return_link(self):
        external_game = Game.objects.create(
            title="Puzzle",
            category="puzzle",
            url="https://example.com/puzzle",
        )
        external_item = ClassTask.objects.create(
            class_model=self.class_item,
            title=external_game.title,
            game=external_game,
        )
        response = self.client.get(
            reverse("class_game", args=[self.class_item.pk, external_item.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], external_game.url)

        unavailable_game = Game.objects.create(title="Coming later", category="arcade")
        unavailable_item = ClassTask.objects.create(
            class_model=self.class_item,
            title=unavailable_game.title,
            game=unavailable_game,
        )
        response = self.client.get(
            reverse("class_game", args=[self.class_item.pk, unavailable_item.pk])
        )
        self.assertContains(response, "This game is not available yet.")
        self.assertContains(response, "Return to class path")

    def test_students_cannot_open_a_game_in_an_unenrolled_class(self):
        game = Game.objects.create(title="Space race", category="racing")
        game_item = ClassTask.objects.create(
            class_model=self.class_item,
            title=game.title,
            game=game,
        )
        student = User.objects.create_user(username="unenrolled-game-student")
        profile, _ = UserProfile.objects.get_or_create(user=student)
        profile.user_type = "teacher"
        profile.save(update_fields=["user_type"])
        self.client.force_login(student)

        response = self.client.get(
            reverse("class_game", args=[self.class_item.pk, game_item.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_teacher_can_reorder_every_path_item(self):
        first = ClassTask.objects.create(class_model=self.class_item, title="First", order=1)
        second = ClassTask.objects.create(class_model=self.class_item, title="Second", order=2)

        response = self.client.post(
            reverse("reorder_path_items", args=[self.class_item.pk]),
            {"task_ids": [str(second.pk), str(first.pk)]},
        )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(
            list(self.class_item.tasks.values_list("title", flat=True)),
            ["Second", "First"],
        )

    def test_only_the_owning_teacher_can_manage_a_class_path(self):
        another_teacher = User.objects.create_user(username="another-path-teacher")
        other_profile, _ = UserProfile.objects.get_or_create(user=another_teacher)
        other_profile.user_type = "teacher"
        other_profile.save(update_fields=["user_type"])
        self.client.force_login(another_teacher)

        response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {"item_type": "task", "title": "Not allowed", **self.question_data()},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(ClassTask.objects.filter(title="Not allowed").exists())

    def test_students_cannot_manage_class_paths(self):
        student = User.objects.create_user(username="path-student")
        self.client.force_login(student)

        response = self.client.post(
            reverse("create_path_item", args=[self.class_item.pk]),
            {"item_type": "task", "title": "Not allowed", **self.question_data()},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(ClassTask.objects.filter(title="Not allowed").exists())


class StudyHelpTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="study-student", password="test-password")
        UserProfile.objects.get_or_create(user=self.user)
        self.client.force_login(self.user)
        self.deck = Deck.objects.create(title="Fractions practice", subject="Math")
        Question.objects.create(
            deck=self.deck,
            question="Which decimal equals one half?",
            choices=["0.2", "0.5", "1.5", "2.0"],
            answer="0.5",
            hint="Half of one is 0.5.",
        )

    def test_study_help_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("study_help"))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("study_help")}',
        )

    def test_study_help_shows_deck_filters_and_both_practice_modes(self):
        response = self.client.get(reverse("study_help"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-filter="math"')
        self.assertContains(response, "Fractions practice")
        self.assertContains(response, "Flashcards")
        self.assertContains(response, "Practice quiz")
        self.assertContains(response, "Want full step-by-step lessons?")
        self.assertContains(response, reverse("class_list"))


class CoursePreviewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="course-user", password="test-password")
        self.profile, _ = UserProfile.objects.get_or_create(user=self.user)
        self.client.force_login(self.user)

    def test_student_sees_free_core_and_student_pro_course_tiers(self):
        response = self.client.get(reverse("class_list"))

        self.assertContains(response, "Free core class")
        self.assertContains(response, "Student Pro ($12/mo)")
        self.assertContains(response, "Coming Jan 1")
        self.assertContains(response, "Fractions on a number line")
        self.assertContains(response, "Notify Me on Jan 1")

    def test_parent_sees_free_previews_and_family_plan_tier(self):
        self.profile.user_type = "parent"
        self.profile.save(update_fields=["user_type"])

        response = self.client.get(reverse("class_list"))

        self.assertContains(response, "Free preview lesson")
        self.assertContains(response, "Family Plan ($35/mo)")
        self.assertContains(response, "What you’ll learn")

    def test_locked_course_waitlist_is_saved_once(self):
        url = reverse("join_course_waitlist", args=["ancient-civilizations"])

        first_response = self.client.post(url)
        second_response = self.client.post(url)

        self.assertRedirects(first_response, f'{reverse("class_list")}#course-previews')
        self.assertRedirects(second_response, f'{reverse("class_list")}#course-previews')
        self.assertEqual(
            CourseWaitlistEntry.objects.filter(
                user=self.user,
                course_slug="ancient-civilizations",
            ).count(),
            1,
        )
        self.assertContains(self.client.get(reverse("class_list")), 'data-joined="true"')

    def test_free_or_unknown_course_cannot_be_added_to_waitlist(self):
        free_course_response = self.client.post(
            reverse("join_course_waitlist", args=["fractions-and-decimals"])
        )
        unknown_course_response = self.client.post(
            reverse("join_course_waitlist", args=["not-a-course"])
        )

        self.assertEqual(free_course_response.status_code, 404)
        self.assertEqual(unknown_course_response.status_code, 404)
        self.assertFalse(CourseWaitlistEntry.objects.exists())


class DeckLoaderTests(TestCase):
    def test_load_decks_is_safe_to_run_more_than_once(self):
        command = LoadDecksCommand()
        command.handle()
        command.handle()

        self.assertEqual(Deck.objects.count(), 10)
        self.assertEqual(Question.objects.count(), 40)
        self.assertEqual(
            Question.objects.filter(
                deck__title="5th Grade Fractions & Decimals"
            ).count(),
            4,
        )
