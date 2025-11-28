from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class Route(models.Model):
    key = models.CharField(max_length=100, unique=True)  # used in /proxy/<key>/
    name = models.CharField(max_length=200)
    upstream = models.URLField(help_text="Base URL of upstream (no trailing slash)")
    enabled = models.BooleanField(default=True)
    allow_methods = models.CharField(max_length=200, default="GET,POST,PUT,DELETE")
    requires_api_key = models.BooleanField(default=True)

    def allowed_methods_list(self):
        return [m.strip().upper() for m in self.allow_methods.split(',')]

    def __str__(self):
        return f"{self.key} -> {self.upstream}"

class APIClient(models.Model):
    name = models.CharField(max_length=150)
    api_key = models.CharField(max_length=100, unique=True)
    rate_limit_per_min = models.IntegerField(default=60)  # requests per minute
    is_active = models.BooleanField(default=True)
    # optionally link to user
    owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.api_key[:6]}...)"
