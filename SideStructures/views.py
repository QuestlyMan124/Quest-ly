from datetime import datetime

from django.contrib.auth import get_user_model
from django.shortcuts import render
from django.utils import timezone

from .models import AboutPageContent


def about(request):
    now = timezone.localtime()
    year = now.year
    local_timezone = timezone.get_current_timezone()
    year_start = timezone.make_aware(datetime(year, 1, 1, 0, 0), local_timezone)
    next_year_start = timezone.make_aware(datetime(year + 1, 1, 1, 0, 0), local_timezone)
    user_model = get_user_model()

    stats = {
        "registered_count": user_model.objects.count(),
        "active_count": user_model.objects.filter(
            last_login__gte=year_start,
            last_login__lt=next_year_start,
            last_login__lte=now,
        ).count(),
        "new_register_count": user_model.objects.filter(
            date_joined__gte=year_start,
            date_joined__lt=next_year_start,
            date_joined__lte=now,
        ).count(),
    }
    page_content, _ = AboutPageContent.objects.get_or_create(pk=1)
    return render(
        request,
        "about.html",
        {
            "about_content": page_content,
            "calendar_year": year,
            **stats,
        },
    )