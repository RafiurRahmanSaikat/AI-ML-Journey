from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def blank(value, width="24"):
    """Value, or a dotted blank line when empty (used by blank / fill-in-by-hand documents)."""
    if value in (None, ""):
        return format_html('<span class="blank" style="min-width:{}ch"></span>', width)
    return value


@register.filter
def get_item(d, key):
    try:
        return d.get(key)
    except AttributeError:
        return None


@register.filter
def mark(v):
    if v is None or v == "":
        return ""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(v)) if v.is_integer() else str(round(v, 1))


@register.filter
def pad(v, n):
    return str(v).zfill(int(n))


@register.simple_tag
def blank_lines(n):
    return mark_safe("".join('<div class="line"></div>' for _ in range(int(n))))
