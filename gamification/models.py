from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Badge(models.Model):
    class CriteriaKey(models.TextChoices):
        KARMA_50 = "karma_50"
        POSTS_10 = "posts_10"
        FIRST_THREAD = "first_thread"

    RARITY_BY_CRITERIA = {
        CriteriaKey.FIRST_THREAD: "common",
        CriteriaKey.POSTS_10: "uncommon",
        CriteriaKey.KARMA_50: "rare",
    }

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True)
    criteria_key = models.CharField(max_length=30, choices=CriteriaKey.choices, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def rarity(self):
        return self.RARITY_BY_CRITERIA.get(self.criteria_key, "common")


class UserBadge(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="badges"
    )
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE, related_name="user_badges")
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-awarded_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "badge"], name="unique_user_badge"),
        ]

    def __str__(self):
        return f"{self.user}: {self.badge.name}"

    @property
    def is_recent(self):
        return timezone.now() - self.awarded_at < timedelta(hours=24)
