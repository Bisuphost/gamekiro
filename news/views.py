import re

from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from core.seo import absolute_media_url, absolute_url
from forum.models import Category

from .models import Article

ARTICLES_PER_PAGE = 12
FEATURED_COUNT = 2
SECONDARY_COUNT = 3
OTHER_ARTICLES_COUNT = 3

_TITLE_STOPWORDS = {
    "a", "an", "the", "of", "and", "or", "to", "in", "on", "for",
    "with", "is", "are", "its", "new", "gets", "get", "set", "has",
    "have", "had", "was", "were", "this", "that", "these", "those",
    "off", "out", "up", "down", "into", "onto", "over", "under",
    "about", "after", "before", "back", "from", "by", "at", "as",
    "but", "not", "all", "game", "games", "gaming",
}


def _relevant_category(article):
    """The category to send \"Discuss in forum\" to when there's no linked thread."""
    if article.linked_category_id:
        return article.linked_category

    words = {
        word
        for word in re.findall(r"[a-z0-9]+", article.title.lower())
        if len(word) > 2 and word not in _TITLE_STOPWORDS
    }
    if not words:
        return None

    best_category, best_score = None, 0
    for category in Category.objects.all():
        name_words = set(re.findall(r"[a-z0-9]+", category.name.lower()))
        description_words = set(re.findall(r"[a-z0-9]+", category.description.lower()))
        score = 2 * len(words & name_words) + len(words & description_words)
        if score > best_score:
            best_category, best_score = category, score
    return best_category


def article_list(request):
    articles = Article.objects.filter(
        is_published=True, published_at__lte=timezone.now()
    ).select_related("author")

    query = request.GET.get("q", "").strip()
    if query:
        articles = articles.filter(title__icontains=query)

    hero_count = FEATURED_COUNT + SECONDARY_COUNT
    remaining = articles[hero_count:]
    paginator = Paginator(remaining, ARTICLES_PER_PAGE)
    page = paginator.get_page(request.GET.get("page"))

    context = {"articles": page, "query": query}
    if page.number == 1:
        hero_articles = list(articles[:hero_count])
        context["featured_articles"] = hero_articles[:FEATURED_COUNT]
        context["secondary_articles"] = hero_articles[FEATURED_COUNT:hero_count]

    return render(request, "news/list.html", context)


def article_detail(request, slug):
    article = get_object_or_404(
        Article.objects.select_related(
            "author", "linked_thread__category", "linked_category"
        ),
        slug=slug,
    )
    can_preview = request.user.is_authenticated and request.user.is_staff
    if not article.is_visible and not can_preview:
        raise Http404
    article_url = absolute_url(reverse("news:detail", args=[article.slug]))
    structured_data = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": article.title,
        "datePublished": article.published_at.isoformat(),
        "dateModified": article.updated_at.isoformat(),
        "mainEntityOfPage": article_url,
        "author": {
            "@type": "Person",
            "name": article.author.get_full_name() or article.author.username,
        }
        if article.author
        else {"@type": "Organization", "name": "GameKiro"},
        "publisher": {
            "@type": "Organization",
            "name": "GameKiro",
            "logo": {"@type": "ImageObject", "url": absolute_url(static("img/logo.png"))},
        },
    }
    if article.summary:
        structured_data["description"] = article.summary
    if article.cover_image:
        structured_data["image"] = absolute_media_url(article.cover_image.url)
    breadcrumb_data = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": 1,
                "name": "News",
                "item": absolute_url(reverse("news:list")),
            },
            {
                "@type": "ListItem",
                "position": 2,
                "name": article.title,
                "item": article_url,
            },
        ],
    }
    if article.linked_thread:
        discuss_url = reverse(
            "forum:thread_detail",
            args=[article.linked_thread.category.slug, article.linked_thread.slug],
        )
    else:
        category = _relevant_category(article)
        discuss_url = (
            reverse("forum:category_detail", args=[category.slug])
            if category
            else reverse("forum:category_list")
        )

    other_articles = (
        Article.objects.filter(is_published=True, published_at__lte=timezone.now())
        .exclude(pk=article.pk)
        .select_related("author")
        .order_by("-published_at")[:OTHER_ARTICLES_COUNT]
    )

    return render(
        request,
        "news/detail.html",
        {
            "article": article,
            "structured_data": structured_data,
            "breadcrumb_data": breadcrumb_data,
            "discuss_url": discuss_url,
            "other_articles": other_articles,
        },
    )
