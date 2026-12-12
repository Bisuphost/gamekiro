from django import template
from django.urls import Resolver404, resolve

register = template.Library()

_AVATAR_GRADIENTS = ["avatar-grad-0", "avatar-grad-1", "avatar-grad-2", "avatar-grad-3"]
_THREAD_CREATE_VIEW_NAMES = {"forum:thread_create", "forum:thread_create_any"}


@register.filter
def avatar_gradient(value):
    """Deterministic gradient class for a letter-avatar fallback, picked from its id."""
    try:
        key = int(value)
    except (TypeError, ValueError):
        key = sum(ord(c) for c in str(value))
    return _AVATAR_GRADIENTS[key % len(_AVATAR_GRADIENTS)]


@register.filter
def is_thread_create_url(path):
    """Whether a path (e.g. a login ?next=) points at a new-thread page."""
    if not path:
        return False
    try:
        match = resolve(path)
    except Resolver404:
        return False
    return f"{match.namespace}:{match.url_name}" in _THREAD_CREATE_VIEW_NAMES
