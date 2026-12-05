# users/models.py
from django.contrib.auth.models import User as DjangoUser
from django.db import models

class User(DjangoUser):
    class Meta:
        proxy = True
        app_label = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"