import json
import logging
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ValidationError


logger = logging.getLogger(__name__)
TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_turnstile_token(token):
    secret_key = settings.TURNSTILE_SECRET_KEY
    if not secret_key:
        raise ValidationError(
            "CAPTCHA is not configured. Please contact the site administrator."
        )
    if not token:
        raise ValidationError("Complete the CAPTCHA before continuing.")

    request = Request(
        TURNSTILE_VERIFY_URL,
        data=urlencode({"secret": secret_key, "response": token}).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (OSError, TimeoutError, ValueError):
        logger.exception("Turnstile verification request failed.")
        raise ValidationError(
            "CAPTCHA verification is unavailable. Please try again."
        ) from None

    if not isinstance(result, dict) or result.get("success") is not True:
        raise ValidationError("CAPTCHA verification failed. Please try again.")
