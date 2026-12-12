from django import template

from reputation.models import KarmaEvent, KarmaScore

register = template.Library()

_SPARKLINE_WIDTH = 56
_SPARKLINE_HEIGHT = 18
_SPARKLINE_PAD = 2


def _sparkline_points(values):
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = hi - lo or 1
    step = (_SPARKLINE_WIDTH - 2 * _SPARKLINE_PAD) / (len(values) - 1)
    points = []
    for i, value in enumerate(values):
        x = _SPARKLINE_PAD + i * step
        y = _SPARKLINE_PAD + (_SPARKLINE_HEIGHT - 2 * _SPARKLINE_PAD) * (1 - (value - lo) / span)
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


@register.inclusion_tag("reputation/_karma.html")
def karma_badge(user):
    score = KarmaScore.objects.filter(user=user).values_list("score", flat=True).first() or 0

    recent_events = list(
        KarmaEvent.objects.filter(user=user).order_by("-created_at")[:12].values_list("points", flat=True)
    )
    recent_events.reverse()
    trend = []
    if recent_events:
        running = score - sum(recent_events)
        trend.append(running)
        for points in recent_events:
            running += points
            trend.append(running)

    return {
        "score": score,
        "trend_svg_points": _sparkline_points(trend),
        "sparkline_width": _SPARKLINE_WIDTH,
        "sparkline_height": _SPARKLINE_HEIGHT,
    }


@register.simple_tag
def karma_score(user):
    return KarmaScore.objects.filter(user=user).values_list("score", flat=True).first() or 0
