from django.conf import settings
from django.db.models import Avg, Count, Max, Q
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.generic import TemplateView

from forum.models import Category, Post, Thread
from games.models import Game, Review
from gamification.models import UserBadge
from marketplace.models import GameKey, Product
from marketplace.services import flags as marketplace_flags
from moderation.services import hidden_object_ids
from news.models import Article
from reputation.models import KarmaScore

KARMA_BADGE_THRESHOLD = 50


def robots_txt(request):
    # /store/cart/, /checkout/, /orders/, /manage/, etc. are deliberately left
    # crawlable: they already carry <meta name="robots" content="noindex">,
    # and disallowing them here would stop Googlebot from ever seeing that tag.
    lines = [
        "User-agent: *",
        "Disallow: /accounts/",
        f"Disallow: /{settings.ADMIN_URL}",
        "",
        f"Sitemap: {settings.SITE_URL.rstrip('/')}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


def home(request):
    if request.user.is_authenticated and request.session.get("onboarding_required"):
        return redirect("accounts:profile-setup")

    published_articles = Article.objects.filter(
        is_published=True, published_at__lte=timezone.now()
    ).select_related("author")
    featured_article = published_articles.first()
    latest_news = published_articles[1:4] if featured_article else published_articles[:3]

    recent_threads = Thread.objects.select_related("category", "author").order_by("-created_at")[:4]

    recent_discussions = list(
        Thread.objects.select_related("category", "author")
        .exclude(pk__in=hidden_object_ids(Thread))
        .annotate(
            post_count=Count("posts"),
            last_activity=Coalesce(Max("posts__created_at"), "created_at"),
        )
        .order_by("-last_activity")[:5]
    )
    for thread in recent_discussions:
        thread.reply_count = thread.post_count - 1

    game_deals = []
    if marketplace_flags.marketplace_enabled():
        game_deals = list(
            Product.objects.filter(
                status=Product.Status.ACTIVE,
                is_purchasable=True,
                compare_at_price_minor__isnull=False,
            )
            .select_related("game", "activation_platform")
            .annotate(
                available_count=Count(
                    "keys",
                    filter=Q(
                        keys__status=GameKey.Status.AVAILABLE,
                        keys__reserved_by_item__isnull=True,
                    ),
                )
            )
            .filter(available_count__gt=0)
            .order_by("-created_at")[:8]
        )

    popular_categories = Category.objects.annotate(thread_count=Count("threads")).order_by(
        "-thread_count", "order", "name"
    )[:6]

    top_contributors = (
        KarmaScore.objects.filter(score__gt=0)
        .select_related("user", "user__profile")
        .order_by("-score")[:4]
    )

    recent_reviews = (
        Review.objects.exclude(pk__in=hidden_object_ids(Review))
        .select_related("user", "user__profile", "game")
        .order_by("-created_at")[:4]
    )

    recent_badges = UserBadge.objects.select_related("user", "user__profile", "badge").order_by(
        "-awarded_at"
    )[:4]

    top_rated_games = list(
        Game.objects.annotate(avg_rating=Avg("reviews__rating"), review_count=Count("reviews"))
        .filter(review_count__gt=0)
        .order_by("-avg_rating", "-review_count")[:6]
    )
    for game in top_rated_games:
        game.rounded_rating = round(game.avg_rating)

    greeting_hour = timezone.localtime().hour
    if greeting_hour < 12:
        greeting = "Good morning"
    elif greeting_hour < 18:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    personal_stats = None
    profile_onboarding = None
    if request.user.is_authenticated:
        karma_score = (
            KarmaScore.objects.filter(user=request.user).values_list("score", flat=True).first()
            or 0
        )
        personal_stats = {
            "karma_score": karma_score,
            "karma_progress_percent": min(
                100, round(max(karma_score, 0) / KARMA_BADGE_THRESHOLD * 100)
            ),
            "karma_badge_threshold": KARMA_BADGE_THRESHOLD,
            "badge_count": UserBadge.objects.filter(user=request.user).count(),
            "thread_count": Thread.objects.filter(author=request.user).count(),
            "post_count": Post.objects.filter(author=request.user).count(),
        }

        profile = request.user.profile
        if not profile.onboarding_dismissed_at:
            steps = [
                {
                    "label": "Add an avatar",
                    "done": bool(profile.avatar),
                    "url": reverse("accounts:profile-edit"),
                },
                {
                    "label": "Write a bio",
                    "done": bool(profile.bio.strip()),
                    "url": reverse("accounts:profile-edit"),
                },
                {
                    "label": "Add games you play",
                    "done": profile.profile_games.exists(),
                    "url": reverse("accounts:profile", args=[request.user.username]),
                },
                {
                    "label": "Write your first post",
                    "done": personal_stats["post_count"] > 0,
                    "url": reverse("forum:thread_create_any"),
                },
            ]
            done_count = sum(1 for step in steps if step["done"])
            if done_count < len(steps):
                profile_onboarding = {
                    "steps": steps,
                    "done_count": done_count,
                    "total": len(steps),
                    "percent": round(done_count / len(steps) * 100),
                }

    return render(
        request,
        "core/home.html",
        {
            "featured_article": featured_article,
            "latest_news": latest_news,
            "recent_threads": recent_threads,
            "recent_discussions": recent_discussions,
            "game_deals": game_deals,
            "popular_categories": popular_categories,
            "top_contributors": top_contributors,
            "recent_reviews": recent_reviews,
            "recent_badges": recent_badges,
            "top_rated_games": top_rated_games,
            "personal_stats": personal_stats,
            "profile_onboarding": profile_onboarding,
            "greeting": greeting,
        },
    )


class PrivacyPolicyView(TemplateView):
    template_name = "core/privacy_policy.html"


class TermsOfServiceView(TemplateView):
    template_name = "core/terms_of_service.html"


class CookiePolicyView(TemplateView):
    template_name = "core/cookie_policy.html"


class RefundPolicyView(TemplateView):
    template_name = "core/refund_policy.html"
