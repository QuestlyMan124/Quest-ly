from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Max, Prefetch, Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from Games.views import race as race_game
from Games.models import Game
from users.models import ParentChildLink, UserProfile

from .forms import ClassCreationForm, ClassTaskCreationForm, TaskQuestionFormSet
from .models import (
    ActivityTemplate,
    ClassGroup,
    ClassMembership,
    ClassModel,
    ClassTask,
    ClassUnit,
    CourseWaitlistEntry,
    Deck,
    TaskCompletion,
)

User = get_user_model()

COURSE_CATALOG = (
    {
        "slug": "fractions-and-decimals",
        "title": "Fractions & Decimals",
        "subject": "Math",
        "is_core": True,
        "syllabus": (
            "Equivalent fractions and visual models",
            "Adding and subtracting fractions",
            "Decimals, place value, and fraction conversions",
        ),
        "preview_title": "Fractions on a number line",
        "preview_content": (
            "A fraction names equal parts of a whole. On a number line from 0 to 1, "
            "divide the space into equal parts; 3/4 is the third mark when the line "
            "is split into four equal sections."
        ),
    },
    {
        "slug": "earth-and-space",
        "title": "Earth & Space Science",
        "subject": "Science",
        "is_core": True,
        "syllabus": (
            "The solar system and orbital patterns",
            "Earth's systems and changing surface",
            "Using evidence to explain day and night",
        ),
        "preview_title": "Why we have day and night",
        "preview_content": (
            "Earth spins on its axis. The side facing the Sun has daytime, while the "
            "side turned away has nighttime. One full rotation takes about 24 hours."
        ),
    },
    {
        "slug": "ancient-civilizations",
        "title": "Ancient Civilizations",
        "subject": "History",
        "is_core": False,
        "syllabus": (
            "Early river valley communities",
            "Government, trade, and daily life",
            "Primary sources and historical evidence",
        ),
    },
    {
        "slug": "reading-and-writing",
        "title": "Reading & Writing Workshop",
        "subject": "Reading",
        "is_core": False,
        "syllabus": (
            "Finding evidence and identifying main ideas",
            "Building vocabulary from context",
            "Planning and revising an explanatory paragraph",
        ),
    },
)


def _course_previews_for_role(role):
    is_educator = role in {"parent", "teacher"}
    previews = []
    for index, course in enumerate(COURSE_CATALOG):
        preview = dict(course)
        if is_educator:
            preview["is_locked"] = index >= 2
            preview["tier"] = (
                "Free preview lesson"
                if not preview["is_locked"]
                else (
                    "Family Plan ($35/mo)"
                    if role == "parent"
                    else "Educator / Parent ($20/mo)"
                )
            )
        else:
            preview["is_locked"] = not course["is_core"]
            preview["tier"] = (
                "Free core class"
                if course["is_core"]
                else "Student Pro ($12/mo)"
            )
        previews.append(preview)
    return previews


def _user_role(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile.user_type


def _can_manage_class(user, class_item):
    return class_item.owner_id == user.id or ClassMembership.objects.filter(
        class_model=class_item,
        user=user,
        role="admin",
        user_id__in=class_item.students.values("pk"),
    ).exists()


def _get_manageable_class(user, class_id):
    return get_object_or_404(
        ClassModel.objects.filter(
            Q(
                owner=user,
                family_child__isnull=True,
            )
            | Q(
                family_child__isnull=True,
                memberships__user=user,
                memberships__role="admin",
                students=user,
            )
            | Q(
                owner=user,
                family_child__child_parent_links__parent=user,
                family_child__child_parent_links__status="accepted",
            )
        )
        .distinct(),
        id=class_id,
    )


def _get_class_administered_by(user, class_id):
    return get_object_or_404(
        ClassModel.objects.filter(
            Q(
                owner=user,
                family_child__isnull=True,
            )
            | Q(
                owner=user,
                family_child__child_parent_links__parent=user,
                family_child__child_parent_links__status="accepted",
            )
            | Q(
                family_child__isnull=True,
                memberships__user=user,
                memberships__role="admin",
                students=user,
            )
        ).distinct(),
        id=class_id,
    )


def _classes_for_user(user):
    return (
        ClassModel.objects.filter(
            is_visible=True,
        )
        .filter(
            Q(audience=_user_role(user), is_private=False)
            | Q(students=user)
            | Q(owner=user)
        )
        .filter(
            Q(family_child__isnull=True)
            | Q(students=user)
            | Q(
                family_child__child_parent_links__parent=user,
                family_child__child_parent_links__status="accepted",
            )
        )
        .distinct()
    )


def class_list(request):
    available_classes = ClassModel.objects.none()
    if request.user.is_authenticated:
        available_classes = _classes_for_user(request.user).filter(
            Q(students=request.user) | Q(owner=request.user),
            family_child__isnull=True,
        ).select_related("group")
    classes = list(available_classes.order_by("group__name", "name"))
    class_ids = {class_item.pk for class_item in classes}
    can_delete_class_ids = set()
    can_leave_class_ids = set()
    if request.user.is_authenticated:
        can_delete_class_ids = set(
            ClassMembership.objects.filter(user=request.user, role="admin")
            .values_list("class_model_id", flat=True)
        )
        can_delete_class_ids.update(
            ClassModel.objects.filter(owner=request.user).values_list("pk", flat=True)
        )
        can_delete_class_ids.intersection_update(class_ids)
        can_leave_class_ids = set(
            request.user.enrolled_classes.exclude(owner=request.user)
            .values_list("pk", flat=True)
        )
        can_leave_class_ids.intersection_update(class_ids)
    public_classes = [class_item for class_item in classes if not class_item.is_private]
    private_classes = [class_item for class_item in classes if class_item.is_private]
    groups = (
        ClassGroup.objects.filter(classes__in=public_classes)
        .distinct()
        .prefetch_related(
            Prefetch(
                "classes",
                queryset=available_classes.filter(is_private=False).order_by("name"),
            )
        )
    )
    ungrouped_classes = [
        class_item for class_item in public_classes if class_item.group_id is None
    ]
    course_previews = []
    course_waitlist_slugs = set()
    if request.user.is_authenticated:
        course_previews = _course_previews_for_role(_user_role(request.user))
        course_waitlist_slugs = set(
            CourseWaitlistEntry.objects.filter(user=request.user).values_list(
                "course_slug",
                flat=True,
            )
        )
    return render(
        request,
        "class_list.html",
        {
            "groups": groups,
            "classes": classes,
            "ungrouped_classes": ungrouped_classes,
            "private_classes": private_classes,
            "can_delete_class_ids": can_delete_class_ids,
            "can_leave_class_ids": can_leave_class_ids,
            "course_previews": course_previews,
            "course_waitlist_slugs": course_waitlist_slugs,
        },
    )


@login_required(login_url="login")
def study_help(request):
    decks = list(
        Deck.objects.prefetch_related("questions").order_by("subject", "title")
    )
    deck_content = {
        str(deck.pk): [
            {
                "question": question.question,
                "choices": question.choices,
                "answer": question.answer,
                "hint": question.hint,
            }
            for question in deck.questions.all()
        ]
        for deck in decks
    }
    return render(
        request,
        "study_help.html",
        {"decks": decks, "deck_content": deck_content},
    )


@login_required(login_url="login")
@require_POST
def join_course_waitlist(request, course_slug):
    role = _user_role(request.user)
    previews = {
        course["slug"]: course for course in _course_previews_for_role(role)
    }
    course = previews.get(course_slug)
    if course is None or not course["is_locked"]:
        raise Http404("Course waitlist is not available.")

    _, created = CourseWaitlistEntry.objects.get_or_create(
        user=request.user,
        course_slug=course_slug,
    )
    if created:
        messages.success(
            request,
            f"You’re on the notification list for {course['title']}.",
        )
    else:
        messages.info(request, f"You’re already on the list for {course['title']}.")
    return redirect(f"{reverse('class_list')}#course-previews")


@login_required(login_url="login")
def manage_classes(request):
    available_classes = _classes_for_user(request.user).select_related("group")
    classes = list(available_classes.order_by("group__name", "name"))
    selected_ids = set(
        request.user.enrolled_classes.values_list("pk", flat=True)
    )
    public_classes = [class_item for class_item in classes if not class_item.is_private]
    private_classes = [class_item for class_item in classes if class_item.is_private]
    groups = (
        ClassGroup.objects.filter(classes__in=public_classes)
        .distinct()
        .prefetch_related(
            Prefetch(
                "classes",
                queryset=available_classes.filter(is_private=False).order_by("name"),
            )
        )
    )
    ungrouped_classes = [
        class_item for class_item in public_classes if class_item.group_id is None
    ]
    return render(
        request,
        "manage_classes.html",
        {
            "groups": groups,
            "selected_class_ids": selected_ids,
            "ungrouped_classes": ungrouped_classes,
            "private_classes": private_classes,
        },
    )


@login_required(login_url="login")
def create_class(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.user_type != "teacher":
        messages.error(request, "Only teachers can create classes.")
        return redirect("class_list")

    form = ClassCreationForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            class_item = form.save(commit=False)
            profile, _ = UserProfile.objects.get_or_create(user=request.user)
            class_item.owner = request.user
            class_item.audience = profile.user_type
            class_item.is_private = True
            class_item.is_visible = True
            class_item.creator = profile.display_name or request.user.username
            class_item.save()
            form.save_m2m()
            class_item.students.add(request.user)
            ClassMembership.objects.update_or_create(
                class_model=class_item,
                user=request.user,
                defaults={"role": "admin"},
            )
        messages.success(request, "Your private class has been created.")
        return redirect("class_list")
    return render(request, "create_class.html", {"form": form})


@login_required(login_url="login")
@require_POST
def add_class(request, class_id):
    class_item = get_object_or_404(_classes_for_user(request.user), id=class_id)
    class_item.students.add(request.user)
    ClassMembership.objects.get_or_create(
        class_model=class_item,
        user=request.user,
        defaults={"role": "student"},
    )
    return redirect("class_list")


@login_required(login_url="login")
@require_POST
def remove_class(request, class_id):
    class_item = get_object_or_404(
        _classes_for_user(request.user).filter(students=request.user),
        id=class_id,
    )
    if class_item.owner_id == request.user.id:
        return HttpResponseBadRequest("The class owner must delete the class for everyone.")
    class_item.students.remove(request.user)
    ClassMembership.objects.filter(
        class_model=class_item,
        user=request.user,
    ).delete()
    return redirect("class_list")


@login_required(login_url="login")
@require_POST
def delete_class(request, class_id):
    class_item = _get_class_administered_by(request.user, class_id)
    class_name = class_item.name
    class_item.delete()
    messages.success(request, f"{class_name} was deleted for everyone.")
    return redirect("class_list")


@login_required(login_url="login")
def search_class_members(request, class_id):
    class_item = (
        ClassModel.objects.filter(audience="teacher")
        .filter(
            Q(owner=request.user)
            | Q(
                memberships__user=request.user,
                memberships__role="admin",
                students=request.user,
            )
        )
        .distinct()
        .filter(id=class_id)
        .first()
    )
    if class_item is None:
        return JsonResponse({"error": "You cannot manage members in this class."}, status=404)

    search_term = request.GET.get("query", request.GET.get("email", "")).strip()
    members = []
    if search_term:
        users = list(
            User.objects.filter(
                Q(username__icontains=search_term)
                | Q(email__iexact=search_term)
            )
            .exclude(pk=request.user.pk)
            .exclude(pk__in=class_item.students.values("pk"))
            .order_by("username")[:10]
        )
        profiles = UserProfile.objects.filter(user__in=users).in_bulk(field_name="user_id")
        for user in users:
            member_profile = profiles.get(user.pk)
            members.append(
                {
                    "id": user.pk,
                    "username": user.username,
                    "email": user.email,
                    "name": (
                        member_profile.display_name
                        if member_profile and member_profile.display_name
                        else user.username
                    ),
                    "role": member_profile.get_user_type_display()
                    if member_profile
                    else "Student",
                }
            )
    return JsonResponse({"members": members})


@login_required(login_url="login")
@require_POST
def add_class_member(request, class_id):
    class_item = _get_manageable_class(request.user, class_id)
    if class_item.family_child_id:
        return HttpResponseBadRequest("Family classes can only include their linked child.")
    try:
        member_id = int(request.POST.get("member_id", ""))
    except ValueError:
        return HttpResponseBadRequest("Choose a valid class member.")
    member = get_object_or_404(User, pk=member_id)
    if member.pk == request.user.pk:
        return HttpResponseBadRequest("You are already a member of this class.")
    role = request.POST.get("role", "student")
    if role not in dict(ClassMembership.ROLE_CHOICES):
        return HttpResponseBadRequest("Choose a valid class role.")

    with transaction.atomic():
        class_item.students.add(member)
        ClassMembership.objects.update_or_create(
            class_model=class_item,
            user=member,
            defaults={"role": role},
        )
    messages.success(request, f"{member.get_username()} was added to {class_item.name}.")
    return redirect("class_detail", class_id=class_item.id)


@login_required(login_url="login")
@require_POST
def remove_class_member(request, class_id):
    class_item = _get_manageable_class(request.user, class_id)
    try:
        member_id = int(request.POST.get("member_id", ""))
    except ValueError:
        return HttpResponseBadRequest("Choose a valid class member.")
    if member_id == class_item.owner_id:
        return HttpResponseBadRequest("The class owner cannot be removed.")
    if member_id == class_item.family_child_id:
        return HttpResponseBadRequest("The linked child cannot be removed from a family class.")
    member = get_object_or_404(class_item.students, pk=member_id)
    with transaction.atomic():
        class_item.students.remove(member)
        ClassMembership.objects.filter(class_model=class_item, user=member).delete()
    messages.success(request, f"{member.get_username()} was removed from {class_item.name}.")
    return redirect("class_detail", class_id=class_item.id)


def _get_accessible_class(request, class_id):
    return get_object_or_404(
        _classes_for_user(request.user)
        .select_related("group", "owner", "family_child")
        .prefetch_related("future_classes__group")
        .filter(
            Q(students=request.user)
            | Q(tasks__completions__user=request.user)
            | Q(
                owner=request.user,
                family_child__isnull=True,
            )
            | Q(
                owner=request.user,
                family_child__child_parent_links__parent=request.user,
                family_child__child_parent_links__status="accepted",
            ),
            id=class_id,
        ).distinct()
    )


def _class_progress(request, class_item):
    progress_user = (
        class_item.family_child
        if class_item.family_child_id and class_item.owner_id == request.user.id
        else request.user
    )
    tasks = list(
        class_item.tasks.select_related("game", "unit").prefetch_related("questions")
    )
    learning_tasks = [task for task in tasks if not task.is_game]
    completed_ids = set(
        TaskCompletion.objects.filter(
            user=progress_user,
            task__class_model=class_item,
        ).values_list("task_id", flat=True)
    )
    for task in tasks:
        task.is_completed = task.id in completed_ids

    completed_tasks = sum(task.is_completed for task in learning_tasks)
    total_points = sum(task.points for task in learning_tasks)
    completed_points = sum(
        task.points for task in learning_tasks if task.is_completed
    )
    progress = (
        round(completed_tasks * 100 / len(learning_tasks))
        if learning_tasks
        else 0
    )
    return {
        "tasks": tasks,
        "completed_tasks": completed_tasks,
        "learning_task_count": len(learning_tasks),
        "completed_points": completed_points,
        "total_points": total_points,
        "progress": progress,
    }


def _can_manage_class_path(user, class_item):
    can_manage_path = _can_manage_class(user, class_item)
    if class_item.family_child_id:
        can_manage_path = can_manage_path and ParentChildLink.objects.filter(
            parent=class_item.owner,
            child_id=class_item.family_child_id,
            status="accepted",
        ).exists()
    return can_manage_path


def _class_page_context(request, class_item):
    can_manage_path = _can_manage_class_path(request.user, class_item)
    context = {
        "class_item": class_item,
        "can_manage_path": can_manage_path,
        **_class_progress(request, class_item),
    }
    if can_manage_path:
        context["class_members"] = (
            class_item.memberships.select_related("user__profile")
            .order_by("user__username")
        )
        context["task_form"] = ClassTaskCreationForm()
        context["task_form"].fields["unit"].queryset = class_item.units.all()
        context["question_formset"] = TaskQuestionFormSet(instance=ClassTask())
        context["selected_item_type"] = "task"
    return context


def _next_path_order(class_item):
    last_order = class_item.tasks.aggregate(max_order=Max("order"))["max_order"]
    return (last_order or 0) + 1


def _next_unit_order(class_item):
    last_order = class_item.units.aggregate(max_order=Max("order"))["max_order"]
    return (last_order or 0) + 1


@login_required(login_url="login")
def class_detail(request, class_id):
    class_item = _get_accessible_class(request, class_id)
    return render(request, "class_detail.html", _class_page_context(request, class_item))


@login_required(login_url="login")
def class_game(request, class_id, task_id):
    class_item = _get_accessible_class(request, class_id)
    path_item = get_object_or_404(
        ClassTask.objects.select_related("game").filter(
            class_model=class_item,
            game__isnull=False,
        ),
        id=task_id,
    )
    if path_item.game.category == "racing":
        return race_game(
            request,
            path_item.game_id,
            return_url=reverse("class_detail", args=[class_item.id]),
            return_label=f"Back to {class_item.name}",
        )
    if path_item.game.url:
        return redirect(path_item.game.url)
    return render(
        request,
        "class_game_unavailable.html",
        {"class_item": class_item, "path_item": path_item},
    )


@login_required(login_url="login")
@require_POST
def create_path_item(request, class_id):
    class_item = _get_manageable_class(request.user, class_id)
    item_type = request.POST.get("item_type", "")
    task_form = ClassTaskCreationForm(request.POST)
    task_form.fields["unit"].queryset = class_item.units.all()
    question_formset = TaskQuestionFormSet(
        request.POST,
        instance=ClassTask(),
    )

    if item_type == "unit":
        name = request.POST.get("unit_name", "").strip()
        description = request.POST.get("unit_description", "").strip()
        if name:
            if class_item.units.filter(name__iexact=name).exists():
                task_form.add_error(None, "A unit with that name already exists.")
            else:
                unit = ClassUnit.objects.create(
                    class_model=class_item,
                    name=name,
                    description=description,
                    order=_next_unit_order(class_item),
                )
                messages.success(request, f"{unit.name} was created.")
                return redirect("class_detail", class_id=class_item.id)
        else:
            task_form.add_error(None, "Enter a unit name.")
    elif item_type == "game":
        task_form.fields["title"].required = False
        if task_form.is_valid() and task_form.cleaned_data.get("game"):
            game = task_form.cleaned_data["game"]
            ClassTask.objects.create(
                class_model=class_item,
                title=game.title,
                game=game,
                order=_next_path_order(class_item),
            )
            messages.success(request, f"{game.title} was added to the class path.")
            return redirect("class_detail", class_id=class_item.id)
        if task_form.is_valid():
            task_form.add_error("game", "Choose a game to add.")
    elif item_type in ("task", "test"):
        if task_form.is_valid() and question_formset.is_valid():
            with transaction.atomic():
                task = task_form.save(commit=False)
                task.class_model = class_item
                task.game = None
                task.is_test = item_type == "test"
                task.order = _next_path_order(class_item)
                task.save()
                question_formset.instance = task
                question_formset.save()
            messages.success(request, f"{task.title} was added to the class path.")
            return redirect("class_detail", class_id=class_item.id)
    else:
        task_form.add_error(None, "Choose a task, test, or game to add.")

    context = _class_page_context(request, class_item)
    context.update(
        {
            "task_form": task_form,
            "question_formset": question_formset,
            "selected_item_type": item_type or "task",
            "editor_open": True,
        }
    )
    return render(request, "class_detail.html", context, status=400)


@login_required(login_url="login")
@require_POST
def reorder_path_items(request, class_id):
    class_item = _get_manageable_class(request.user, class_id)
    submitted_ids = request.POST.getlist("task_ids")
    current_ids = list(
        class_item.tasks.order_by("order", "id").values_list("id", flat=True)
    )
    try:
        ordered_ids = [int(task_id) for task_id in submitted_ids]
    except ValueError:
        return HttpResponseBadRequest("Invalid path item order.")
    if len(ordered_ids) != len(set(ordered_ids)) or set(ordered_ids) != set(current_ids):
        return HttpResponseBadRequest("Path items must include every class item exactly once.")

    with transaction.atomic():
        for order, task_id in enumerate(ordered_ids, start=1):
            ClassTask.objects.filter(class_model=class_item, id=task_id).update(
                order=order
            )
    return HttpResponse(status=204)


@login_required(login_url="login")
@require_POST
def delete_path_item(request, class_id, task_id):
    class_item = _get_manageable_class(request.user, class_id)
    path_item = get_object_or_404(
        ClassTask,
        id=task_id,
        class_model=class_item,
    )
    title = path_item.title
    path_item.delete()
    messages.success(request, f"{title} was deleted from the class path.")
    return redirect("class_detail", class_id=class_item.id)


@login_required(login_url="login")
def class_activities(request, class_id):
    class_item = _get_accessible_class(request, class_id)
    can_manage_path = _can_manage_class_path(request.user, class_item)

    if request.method == "POST":
        if not can_manage_path:
            raise Http404
        template_id = request.POST.get("activity_template_id")
        activity_template = get_object_or_404(
            ActivityTemplate.objects.select_related("game"),
            pk=template_id,
            is_active=True,
        )
        with transaction.atomic():
            ClassTask.objects.create(
                class_model=class_item,
                title=activity_template.title,
                game=activity_template.game,
                order=_next_path_order(class_item),
            )
        messages.success(
            request,
            f"{activity_template.title} was added to {class_item.name}.",
        )
        return redirect("class_activities", class_id=class_item.id)

    activities = list(
        class_item.tasks.filter(game__isnull=False)
        .select_related("game")
        .order_by("order", "id")
    )
    activity_templates = ActivityTemplate.objects.filter(is_active=True).select_related("game")
    return render(
        request,
        "class_activities.html",
        {
            "class_item": class_item,
            "activities": activities,
            "can_manage_path": can_manage_path,
            "activity_templates": activity_templates,
        },
    )


@login_required(login_url="login")
def class_about(request, class_id):
    class_item = _get_accessible_class(request, class_id)
    return render(request, "class_about.html", {"class_item": class_item})


@login_required(login_url="login")
def class_future(request, class_id):
    class_item = _get_accessible_class(request, class_id)
    can_manage_future = False
    future_options = ClassModel.objects.none()
    if class_item.family_child_id and class_item.owner_id == request.user.pk:
        can_manage_future = ParentChildLink.objects.filter(
            parent=request.user,
            child_id=class_item.family_child_id,
            status="accepted",
        ).exists()
        future_options = (
            ClassModel.objects.filter(
                Q(is_visible=True, audience="student", is_private=False)
                | Q(owner=request.user, family_child_id=class_item.family_child_id)
                | Q(pk__in=class_item.future_classes.values("pk"))
            )
            .exclude(pk=class_item.pk)
            .select_related("group")
            .distinct()
        )
        if request.method == "POST":
            if not can_manage_future:
                raise Http404
            submitted_ids = request.POST.getlist("future_class_ids")
            try:
                future_ids = [int(value) for value in submitted_ids]
            except ValueError:
                return HttpResponseBadRequest("Choose valid future classes.")
            if len(future_ids) != len(set(future_ids)):
                return HttpResponseBadRequest("Choose each future class only once.")
            selected_classes = list(future_options.filter(pk__in=future_ids))
            if len(selected_classes) != len(future_ids):
                return HttpResponseBadRequest("Choose valid future classes.")

            with transaction.atomic():
                class_item.future_classes.set(selected_classes)
                for future_class in selected_classes:
                    future_class.students.add(class_item.family_child)
                    ClassMembership.objects.get_or_create(
                        class_model=future_class,
                        user=class_item.family_child,
                        defaults={"role": "student"},
                    )
            messages.success(request, "The child's future classes were updated.")
            return redirect("class_future", class_id=class_item.id)

        future_classes = class_item.future_classes.filter(
            pk__in=_classes_for_user(class_item.family_child).values("pk")
        ).select_related("group")
    else:
        future_classes = class_item.future_classes.filter(
            pk__in=_classes_for_user(request.user).values("pk")
        ).select_related("group")
    return render(
        request,
        "class_future.html",
        {
            "class_item": class_item,
            "future_classes": future_classes,
            "future_options": future_options,
            "selected_future_class_ids": set(
                class_item.future_classes.values_list("pk", flat=True)
            ),
            "can_manage_future": can_manage_future,
        },
    )


@login_required(login_url="login")
def class_members_page(request, class_id):
    class_item = _get_accessible_class(request, class_id)
    if not class_item.is_private or (
        class_item.owner_id != request.user.pk
        and not class_item.students.filter(pk=request.user.pk).exists()
    ):
        raise Http404

    member_ids = list(class_item.students.values_list("pk", flat=True))
    if class_item.owner_id and class_item.owner_id not in member_ids:
        member_ids.append(class_item.owner_id)

    memberships = {
        membership.user_id: membership
        for membership in class_item.memberships.all()
    }
    profiles = UserProfile.objects.filter(user_id__in=member_ids).in_bulk(
        field_name="user_id"
    )
    child_detail_url = None
    if class_item.family_child_id and class_item.owner_id == request.user.pk:
        has_full_control = ParentChildLink.objects.filter(
            parent=request.user,
            child_id=class_item.family_child_id,
            status="accepted",
            full_control=True,
        ).exists()
        if has_full_control:
            child_detail_url = reverse(
                "family_child_detail",
                args=[class_item.family_child.username],
            )
    members = []
    for member in User.objects.filter(pk__in=member_ids).order_by("username"):
        membership = memberships.get(member.pk)
        profile = profiles.get(member.pk)
        family_progress = None
        if class_item.family_child_id and member.pk == class_item.family_child_id:
            has_accepted_parent_link = request.user.pk == class_item.family_child_id or (
                class_item.owner_id == request.user.pk
                and ParentChildLink.objects.filter(
                    parent=request.user,
                    child_id=class_item.family_child_id,
                    status="accepted",
                ).exists()
            )
            if has_accepted_parent_link:
                family_progress = _class_progress(request, class_item)
        members.append(
            {
                "name": (
                    profile.display_name
                    if profile and profile.display_name
                    else member.get_username()
                ),
                "role": (
                    "Owner"
                    if member.pk == class_item.owner_id
                    else membership.get_role_display()
                    if membership
                    else "Student"
                ),
                "detail_url": child_detail_url if member.pk == class_item.family_child_id else None,
                "family_progress": family_progress,
            }
        )

    return render(
        request,
        "class_members.html",
        {"class_item": class_item, "members": members},
    )


@login_required(login_url="login")
def task_detail(request, task_id):
    task = get_object_or_404(
        ClassTask.objects.select_related("class_model")
        .prefetch_related(
            "questions",
            "paragraphs",
            "images",
            "lesson_activities__letter_sound_template__clips",
        )
        .filter(
            Q(class_model__students=request.user)
            | Q(completions__user=request.user)
            | Q(class_model__owner=request.user),
            game__isnull=True,
            class_model__in=_classes_for_user(request.user).filter(
                Q(students=request.user)
                | Q(tasks__completions__user=request.user)
                | Q(owner=request.user)
            ),
            id=task_id,
        ).distinct()
    )
    questions = list(task.questions.all())
    paragraphs = list(task.paragraphs.all())
    pictures = list(task.images.all())
    lesson_activities = list(task.lesson_activities.all())
    lesson_payload = []
    for activity in lesson_activities:
        letter_sounds = {}
        template = getattr(activity, "letter_sound_template", None)
        if template and template.is_active:
            for clip in template.clips.all():
                if not clip.letter or not clip.audio:
                    continue
                url = clip.audio.url
                raw = clip.letter.strip()
                if not raw:
                    continue
                letter_sounds[raw] = url
                letter_sounds[raw.upper()] = url
                letter_sounds[raw.lower()] = url
        lesson_payload.append(
            {
                "id": activity.id,
                "title": activity.title,
                "type": activity.activity_type,
                "letters": activity.letter_list,
                "words": [word.strip() for word in (getattr(activity, "words", "") or "").split(",") if word.strip()],
                "instructions": activity.instructions,
                "letter_sounds": letter_sounds,
            }
        )
    has_lesson_content = bool(
        paragraphs or pictures or lesson_activities or task.did_you_know
    )
    is_completed = TaskCompletion.objects.filter(user=request.user, task=task).exists()
    incorrect_question_ids = set()
    required_activity_ids = {str(activity.id) for activity in lesson_activities}
    completed_activity_ids = set(request.POST.getlist("completed_activities"))
    activities_complete = required_activity_ids.issubset(completed_activity_ids)

    if request.method == "POST" and not is_completed:
        action = request.POST.get("action", "")
        if action == "complete_lesson":
            if not activities_complete:
                messages.error(
                    request,
                    "Complete every lesson activity before finishing this lesson.",
                )
            elif (
                lesson_activities
                or has_lesson_content
                or task.class_model.family_child_id == request.user.id
            ):
                TaskCompletion.objects.get_or_create(user=request.user, task=task)
                messages.success(request, "Lesson completed!")
                return redirect("class_detail", class_id=task.class_model_id)
            messages.error(request, "This lesson cannot be completed yet.")
        elif not questions:
            if task.class_model.family_child_id == request.user.id:
                TaskCompletion.objects.get_or_create(user=request.user, task=task)
                messages.success(request, "Task completed!")
                return redirect("class_detail", class_id=task.class_model_id)
            messages.error(request, "This task does not have any questions yet.")
        else:
            is_single_question_step = False
            if len(questions) > 1:
                answered_ids = {
                    qid
                    for qid in (
                        request.POST.get(f"question_{question.id}") for question in questions
                    )
                    if qid
                }
                is_single_question_step = len(answered_ids) == 1

            for question in questions:
                question.selected_option = request.POST.get(f"question_{question.id}", "")

            if is_single_question_step:
                # Support step-by-step question flow while keeping all-at-once submissions compatible.
                selected_question = next(
                    (
                        question
                        for question in questions
                        if request.POST.get(f"question_{question.id}")
                    ),
                    questions[0],
                )
                if selected_question.selected_option == selected_question.correct_option:
                    # Treat a correct single-step answer as progress; complete only when the final
                    # question is answered in this step-by-step interaction.
                    if selected_question.id == questions[-1].id:
                        if activities_complete:
                            TaskCompletion.objects.get_or_create(user=request.user, task=task)
                            messages.success(request, "Task completed!")
                            return redirect("class_detail", class_id=task.class_model_id)
                        messages.error(
                            request,
                            "Complete every lesson activity before finishing this task.",
                        )
                else:
                    incorrect_question_ids = {selected_question.id}
                    messages.error(request, "Answer every question correctly to complete this task.")
            else:
                incorrect_question_ids = {
                    question.id
                    for question in questions
                    if question.selected_option != question.correct_option
                }
                if incorrect_question_ids:
                    messages.error(request, "Answer every question correctly to complete this task.")
                elif not activities_complete:
                    messages.error(
                        request,
                        "Complete every lesson activity before finishing this task.",
                    )
                else:
                    TaskCompletion.objects.get_or_create(user=request.user, task=task)
                    messages.success(request, "Task completed!")
                    return redirect("class_detail", class_id=task.class_model_id)

    for question in questions:
        if not hasattr(question, "selected_option"):
            question.selected_option = ""

    return render(
        request,
        "task_detail.html",
        {
            "task": task,
            "questions": questions,
            "paragraphs": paragraphs,
            "pictures": pictures,
            "lesson_activities": lesson_activities,
            "lesson_payload": lesson_payload,
            "has_lesson_content": has_lesson_content,
            "incorrect_question_ids": incorrect_question_ids,
            "is_completed": is_completed,
            "can_complete_blank": (
                task.class_model.family_child_id == request.user.id
            ),
        },
    )
