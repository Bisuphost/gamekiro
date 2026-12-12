from django.contrib.auth.decorators import login_required
from django.db.models import Avg
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.seo import absolute_media_url, absolute_url
from moderation.models import Report
from moderation.services import hidden_object_ids
from reactions.services import has_reacted, reaction_counts_for

from .forms import ReviewForm
from .models import Game, Platform, Review

SEARCH_RESULTS_LIMIT = 8


def _has_verified_purchase(user, game):
    try:
        from marketplace.models import Entitlement
    except ImportError:
        return False
    return Entitlement.objects.filter(
        user=user, product__game=game, revoked_at__isnull=True
    ).exists()


@login_required
def game_search_autocomplete(request):
    query = request.GET.get("q", "").strip()
    games = Game.objects.none()
    if query:
        games = Game.objects.filter(title__icontains=query).order_by("title")[:SEARCH_RESULTS_LIMIT]
    return render(request, "games/_game_search_results.html", {"games": games, "query": query})


def game_list(request):
    games = Game.objects.prefetch_related("platforms", "tags")
    platforms = Platform.objects.all()
    selected_platform = request.GET.get("platform", "")
    selected_tag = request.GET.get("tag", "")

    if selected_platform:
        games = games.filter(platforms__slug=selected_platform)
    if selected_tag:
        games = games.filter(tags__slug=selected_tag)

    active_filter_count = sum(bool(value) for value in (selected_platform, selected_tag))

    return render(
        request,
        "games/game_list.html",
        {
            "games": games.distinct(),
            "platforms": platforms,
            "selected_platform": selected_platform,
            "selected_tag": selected_tag,
            "active_filter_count": active_filter_count,
        },
    )


def game_detail(request, slug):
    game = get_object_or_404(Game.objects.prefetch_related("platforms", "tags"), slug=slug)
    return _game_review_context(request, game)


def game_review(request, game_id):
    game = get_object_or_404(Game.objects.prefetch_related("platforms", "tags"), pk=game_id)
    return _game_review_context(request, game)


def _game_review_context(request, game):
    reviews = (
        Review.objects.filter(game=game)
        .exclude(pk__in=hidden_object_ids(Review))
        .select_related("user")
    )
    review_list = list(reviews)
    review_counts = reaction_counts_for(review_list)
    for review in review_list:
        review.helpful_count = review_counts.get(review.pk, 0)
        review.user_has_helpful = has_reacted(request.user, review)

    average_rating = reviews.aggregate(avg=Avg("rating"))["avg"]
    if average_rating is None:
        average_rating = 0
    average_rating = round(average_rating, 1)

    user_review = None
    review_form = None
    if request.user.is_authenticated:
        user_review = reviews.filter(user=request.user).first()
        if request.method == "POST":
            review_form = ReviewForm(request.POST, instance=user_review)
            if review_form.is_valid():
                review = review_form.save(commit=False)
                review.game = game
                review.user = request.user
                review.is_verified_purchase = _has_verified_purchase(request.user, game)
                review.save()
                return redirect("games:detail", slug=game.slug)
        else:
            review_form = ReviewForm(instance=user_review)

    if request.method == "POST" and not request.user.is_authenticated:
        return redirect("login")

    return render(
        request,
        "games/game_detail.html",
        {
            "game": game,
            "reviews": review_list,
            "average_rating": average_rating,
            "review_count": len(review_list),
            "review_form": review_form,
            "user_review": user_review,
            "report_reasons": Report.Reason.choices,
            "structured_data": _game_structured_data(game, len(review_list), average_rating),
        },
    )


def _game_structured_data(game, review_count, average_rating):
    data = {
        "@context": "https://schema.org",
        "@type": "VideoGame",
        "name": game.title,
        "url": absolute_url(reverse("games:detail", args=[game.slug])),
    }
    if game.cover_image:
        data["image"] = absolute_media_url(game.cover_image.url)
    if game.description:
        data["description"] = game.description
    if review_count:
        data["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": average_rating,
            "reviewCount": review_count,
            "bestRating": 5,
            "worstRating": 1,
        }
    return data
