import logging

from anymail.exceptions import AnymailError
from django.contrib.auth.signals import user_logged_in
from django.core.mail import send_mail
from django.dispatch import receiver
from django.utils import timezone

from users.models import UserProfile


logger = logging.getLogger(__name__)


def get_client_ip(request):
    if not request:
        return "Unknown IP"
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "Unknown IP")


@receiver(user_logged_in)
def send_login_alert(sender, request, user, **kwargs):
    alerts_on = UserProfile.objects.filter(
        user=user,
        login_email_notifications=True,
    ).exists()
    if not alerts_on or not user.email:
        return

    login_time = timezone.now().strftime("%Y-%m-%d %H:%M UTC")
    ip_address = get_client_ip(request)

    subject = "New login to your Quest-ly account"
    message = (
        f"Hi {user.username},\n\n"
        f"We noticed a new login to your Quest-ly account.\n\n"
        f"Time: {login_time}\n"
        f"IP Address: {ip_address}\n\n"
        f"If this was you, no action is needed."
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=None,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except AnymailError:
        logger.exception("Could not send login alert for user %s.", user.pk)
