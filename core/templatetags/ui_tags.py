from django import template
from django.urls import Resolver404, resolve
from django.utils.html import format_html
from django.utils.safestring import mark_safe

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


def _render_attrs(attrs):
    """Render **kwargs as HTML attributes: hx_post="x" -> hx-post="x", flag=True -> bare attribute."""
    parts = []
    for key, value in attrs.items():
        if value is False or value is None:
            continue
        name = key.replace("_", "-")
        if value is True:
            parts.append(format_html(" {}", name))
        else:
            parts.append(format_html(' {}="{}"', name, value))
    return mark_safe("".join(parts))


@register.simple_block_tag
def button(content, variant="primary", size="md", href=None, type="button", disabled=False, css_class="", **attrs):
    """Render a <button> (or <a>, if href is given) using the shared .btn
    system — see /dev/buttons/ for every variant/size/state in both themes.

    {% button variant="primary" size="lg" css_class="w-full" type="submit" %}Sign up{% endbutton %}
    {% button variant="secondary" href=google_login_url %}Continue with Google{% endbutton %}
    {% button variant="ghost" size="sm" hx_post=toggle_url hx_swap="outerHTML" %}Add to wishlist{% endbutton %}
    """
    classes = f"btn btn-{variant} btn-{size}"
    if css_class:
        classes = f"{classes} {css_class}"
    extra = _render_attrs(attrs)

    if href is not None:
        aria_disabled = mark_safe(' aria-disabled="true" tabindex="-1"') if disabled else ""
        return format_html('<a href="{}" class="{}"{}{}>{}</a>', href, classes, aria_disabled, extra, content)

    disabled_attr = mark_safe(" disabled") if disabled else ""
    return format_html('<button type="{}" class="{}"{}{}>{}</button>', type, classes, disabled_attr, extra, content)


@register.simple_block_tag
def chip(content, href=None, selected=False, css_class="", **attrs):
    """Render a .chip pill (filters, Like, Helpful) as a <button> or <a>.

    {% chip href="?filter=pinned" selected=is_pinned_filter %}Pinned{% endchip %}
    """
    classes = "chip"
    if css_class:
        classes = f"{classes} {css_class}"
    extra = _render_attrs(attrs)
    pressed = mark_safe(' aria-pressed="true"') if selected else mark_safe(' aria-pressed="false"')

    if href is not None:
        return format_html('<a href="{}" class="{}"{}{}>{}</a>', href, classes, pressed, extra, content)
    return format_html('<button type="button" class="{}"{}{}>{}</button>', classes, pressed, extra, content)
