# apps/restaurants/models.py
from django.db import models
from django.utils import timezone


class Restaurant(models.Model):
    logo = models.TextField(
        blank=True, null=True,
        help_text="Base64 encoded image string"
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=50, unique=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.name
