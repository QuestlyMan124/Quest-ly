from django import forms
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
import logging
from smtplib import SMTPException

from classes.models import (
    ClassMembership,
    ClassModel,
    ClassTask,
    FamilyTaskTemplate,
    TaskCompletion,
)
from users.models import ParentChildLink, UserProfile

from .forms import (
    FamilyClassForm,
    TurnstileAuthenticationForm,
    TurnstileFormMixin,
)


logger = logging.getLogger(__name__)


def home(request):
    user_type = None
    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        user_type = profile.user_type if profile else request.session.get("user_type")

        if user_type not in {"student", "teacher", "parent"}:
            user_type = None

        if profile and user_type:
            profile.user_type = user_type
            profile.save()

        request.session["user_type"] = user_type

    show_notification_prompt = request.session.pop(
        "show_notification_prompt",
        False,
    )
    return render(
        request,
        "home.html",
        {
            "user_type": user_type,
            "show_notification_prompt": show_notification_prompt,
        },
    )


def choose_user_type(request):
    return render(request, "user_type.html")


def logout_confirm(request):
    if request.method == "POST":
        logout(request)
        return redirect("login")
    return render(request, "logout.html")


def register_view(request):
    valid_user_types = {value for value, _ in UserProfile.USER_TYPES}
    requested_user_type = (
        request.POST.get("user_type", "")
        if request.method == "POST"
        else request.GET.get("type", "student")
    )
    user_type = (
        requested_user_type
        if requested_user_type in valid_user_types
        else "student"
    )

    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if requested_user_type not in valid_user_types:
            form.add_error(None, "Choose a valid account type.")
        if form.is_valid():
            user = form.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.user_type = user_type
            profile.save()
            login(request, user)
            request.session["user_type"] = user_type
            request.session["show_notification_prompt"] = True
            return redirect("home")
    else:
        form = CustomUserCreationForm()

    return render(
        request,
        "register.html",
        {
            "form": form,
            "user_type": user_type,
            "turnstile_site_key": settings.TURNSTILE_SITE_KEY,
        },
    )


class CustomUserCreationForm(TurnstileFormMixin, UserCreationForm):
    email = forms.EmailField(required=True)
    captcha_response = forms.CharField(
        required=False,
        widget=forms.HiddenInput,
        label="CAPTCHA",
    )

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = ""
        self.fields["email"].help_text = ""
        self.fields["password1"].help_text = "Your password can't be too similar to your other personal information."
        self.fields["password2"].help_text = ""


class TurnstileLoginView(LoginView):
    template_name = "login.html"
    authentication_form = TurnstileAuthenticationForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["turnstile_site_key"] = settings.TURNSTILE_SITE_KEY
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        if profile.login_email_notifications:
            if not self.request.user.email:
                messages.error(
                    self.request,
                    "Add an email address in account settings to receive login alerts.",
                )
            else:
                try:
                    send_mail(
                        subject="New login to your Questly account",
                        message=(
                            f"A login to your Questly account ({self.request.user.username}) "
                            f"was detected at {timezone.localtime().strftime('%Y-%m-%d %H:%M %Z')}.\n\n"
                            "If this wasn't you, please change your password."
                        ),
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[self.request.user.email],
                        fail_silently=False,
                    )
                except (SMTPException, OSError):
                    logger.exception(
                        "Could not send login alert for user %s.",
                        self.request.user.pk,
                    )
                    messages.error(
                        self.request,
                        "You are logged in, but we couldn't send your login alert email.",
                    )
        return response


def register_form(request):
    return register_view(request)


@login_required(login_url="login")
def parents_page(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.user_type != "parent":
        return redirect("family_classes")
    return redirect("family_classes")


@login_required(login_url="login")
def family_requests(request):
    return redirect("family_classes")


@login_required(login_url="login")
def family_classes(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    class_form = None
    pending_requests = ParentChildLink.objects.none()
    incoming_requests = ParentChildLink.objects.none()
    if profile.user_type == "parent":
        if request.method == "POST" and request.POST.get("action") == "request_child":
            username = request.POST.get("username", "").strip()
            child = User.objects.filter(username__iexact=username, is_active=True).first()
            if child is None:
                messages.error(request, "We couldn't find an active account with that username.")
            elif child.pk == request.user.pk:
                messages.error(request, "You cannot send a parent request to your own account.")
            else:
                child_profile, _ = UserProfile.objects.get_or_create(user=child)
                if child_profile.user_type != "student":
                    messages.error(request, "Parent links can only be sent to student accounts.")
                else:
                    requested_full_control = request.POST.get("full_control") == "on"
                    link, created = ParentChildLink.objects.get_or_create(
                        parent=request.user,
                        child=child,
                        defaults={"requested_full_control": requested_full_control},
                    )
                    if not created and link.status == "declined":
                        link.status = "pending"
                        link.requested_full_control = requested_full_control
                        link.full_control = False
                        link.save(
                            update_fields=[
                                "status",
                                "requested_full_control",
                                "full_control",
                            ]
                        )
                        messages.success(request, f"A new request was sent to {child.username}.")
                    elif not created:
                        messages.info(request, "A request or parent link already exists for that child.")
                    else:
                        messages.success(request, f"A request was sent to {child.username}.")
            return redirect("family_classes")

        class_form = FamilyClassForm(user=request.user)
        if request.method == "POST" and request.POST.get("action") == "create_class":
            class_form = FamilyClassForm(request.POST, user=request.user)
            if class_form.is_valid():
                with transaction.atomic():
                    child = class_form.cleaned_data["child"]
                    family_class = ClassModel.objects.create(
                        name=class_form.cleaned_data["name"],
                        description=class_form.cleaned_data["description"],
                        owner=request.user,
                        family_child=child,
                        audience="student",
                        is_private=True,
                        is_visible=True,
                        creator=profile.display_name or request.user.username,
                    )
                    family_class.students.add(child)
                    ClassMembership.objects.create(
                        class_model=family_class,
                        user=child,
                        role="student",
                    )
                    ClassTask.objects.bulk_create(
                        [
                            ClassTask(
                                class_model=family_class,
                                title=template.title,
                                is_test=template.is_test,
                                order=index,
                            )
                            for index, template in enumerate(
                                class_form.cleaned_data["task_templates"],
                                start=1,
                            )
                        ]
                    )
                messages.success(request, f"{family_class.name} was created for {child.username}.")
                return redirect("family_classes")

        links = ParentChildLink.objects.filter(
            parent=request.user,
            status="accepted",
        ).select_related("child")
        accepted_links = list(links.order_by("child__username"))
        links_by_child_id = {link.child_id: link for link in accepted_links}
        pending_requests = ParentChildLink.objects.filter(
            parent=request.user,
            status="pending",
        ).select_related("child")
        family_classes = ClassModel.objects.filter(
            owner=request.user,
            family_child__in=links.values("child_id"),
        ).select_related("family_child").order_by("family_child__username", "name")
    else:
        incoming_requests = ParentChildLink.objects.filter(
            child=request.user,
            status="pending",
        ).select_related("parent")
        links = ParentChildLink.objects.filter(
            child=request.user,
            status="accepted",
        ).select_related("parent")
        family_classes = ClassModel.objects.filter(
            family_child=request.user,
            owner__in=links.values("parent_id"),
        ).select_related("owner").order_by("name")

    classes = list(family_classes)
    for family_class in classes:
        task_count = family_class.tasks.filter(game__isnull=True).count()
        completed_count = TaskCompletion.objects.filter(
            user=family_class.family_child,
            task__class_model=family_class,
            task__game__isnull=True,
        ).count()
        family_class.completed_count = completed_count
        family_class.task_count = task_count
        family_class.progress = (
            round(completed_count * 100 / task_count) if task_count else 0
        )
        if profile.user_type == "parent":
            family_class.task_templates = FamilyTaskTemplate.objects.filter(is_active=True)
            family_class.parent_link = links_by_child_id.get(
                family_class.family_child_id
            )

    return render(
        request,
        "family_classes.html",
        {
            "family_classes": classes,
            "is_parent": profile.user_type == "parent",
            "accepted_links": accepted_links if profile.user_type == "parent" else links,
            "pending_requests": pending_requests,
            "incoming_requests": incoming_requests,
            "class_form": class_form,
        },
    )


@login_required(login_url="login")
def family_child_detail(request, username):
    link = get_object_or_404(
        ParentChildLink.objects.select_related("child"),
        parent=request.user,
        child__username=username,
        status="accepted",
        full_control=True,
    )
    child_profile, _ = UserProfile.objects.get_or_create(user=link.child)
    family_classes = list(
        ClassModel.objects.filter(
            owner=request.user,
            family_child=link.child,
        ).order_by("name")
    )
    for family_class in family_classes:
        family_class.task_templates = FamilyTaskTemplate.objects.filter(is_active=True)
        family_class.task_count = family_class.tasks.filter(game__isnull=True).count()
        family_class.completed_count = TaskCompletion.objects.filter(
            user=link.child,
            task__class_model=family_class,
            task__game__isnull=True,
        ).count()
        family_class.progress = (
            round(family_class.completed_count * 100 / family_class.task_count)
            if family_class.task_count
            else 0
        )
    return render(
        request,
        "family_child_detail.html",
        {
            "link": link,
            "child_profile": child_profile,
            "family_classes": family_classes,
            "following_profiles": child_profile.following.select_related("user").order_by(
                "user__username"
            ),
            "follower_profiles": child_profile.followers.select_related("user").order_by(
                "user__username"
            ),
            "blocked_profiles": child_profile.blocked_users.select_related("user").order_by(
                "user__username"
            ),
            "blocked_profile_ids": set(
                child_profile.blocked_users.values_list("pk", flat=True)
            ),
            "task_templates": FamilyTaskTemplate.objects.filter(is_active=True),
        },
    )


@login_required(login_url="login")
@require_POST
def respond_to_parent_request(request, link_id):
    link = get_object_or_404(
        ParentChildLink.objects.select_related("parent"),
        pk=link_id,
        child=request.user,
        status="pending",
    )
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.user_type != "student":
        messages.error(request, "Only student accounts can accept a parent request.")
        return redirect("family_classes")

    response = request.POST.get("response")
    if response not in {"accept", "decline"}:
        messages.error(request, "Choose whether to accept or decline the request.")
        return redirect("family_classes")

    if response == "accept":
        link.status = "accepted"
        link.full_control = link.requested_full_control
        messages.success(request, f"You accepted {link.parent.username}'s request.")
    else:
        link.status = "declined"
        link.full_control = False
        messages.success(request, f"You declined {link.parent.username}'s request.")
    link.save(update_fields=["status", "full_control"])
    return redirect("family_classes")


@login_required(login_url="login")
@require_POST
def manage_child_social(request, link_id):
    link = get_object_or_404(
        ParentChildLink,
        pk=link_id,
        parent=request.user,
        status="accepted",
        full_control=True,
    )
    username = request.POST.get("username", "").strip()
    target_user = get_object_or_404(User, username=username, is_active=True)
    if target_user.pk == link.child_id:
        messages.error(request, "A child cannot block or unfollow their own account.")
        return redirect("family_child_detail", username=link.child.username)

    child_profile, _ = UserProfile.objects.get_or_create(user=link.child)
    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)
    action = request.POST.get("action")
    if action == "unfollow":
        child_profile.following.remove(target_profile)
        messages.success(request, f"{link.child.username} unfollowed {target_user.username}.")
    elif action == "block":
        child_profile.blocked_users.add(target_profile)
        child_profile.following.remove(target_profile)
        target_profile.following.remove(child_profile)
        messages.success(request, f"{target_user.username} was blocked for {link.child.username}.")
    elif action == "unblock":
        child_profile.blocked_users.remove(target_profile)
        messages.success(request, f"{target_user.username} was unblocked.")
    else:
        messages.error(request, "Choose a valid account action.")
    return redirect("family_child_detail", username=link.child.username)


@login_required(login_url="login")
@require_POST
def add_family_class_task(request, class_id):
    family_class = get_object_or_404(
        ClassModel,
        pk=class_id,
        owner=request.user,
        family_child__child_parent_links__parent=request.user,
        family_child__child_parent_links__status="accepted",
    )
    template = get_object_or_404(
        FamilyTaskTemplate,
        pk=request.POST.get("template_id"),
        is_active=True,
    )
    order = family_class.tasks.count() + 1
    ClassTask.objects.create(
        class_model=family_class,
        title=template.title,
        is_test=template.is_test,
        order=order,
    )
    messages.success(request, f"{template.title} was added to {family_class.name}.")
    return redirect("class_detail", class_id=family_class.pk)
