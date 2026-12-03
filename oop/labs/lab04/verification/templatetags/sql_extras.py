"""Template helpers for the Analytics page."""

from django import template

register = template.Library()


@register.filter
def dict_get(mapping, key):
    """Look up ``key`` in a dict from a template: ``{{ values|dict_get:name }}``.

    Used to put the value the user submitted back into its input field after
    a statement has been executed.
    """
    if not mapping:
        return ""
    try:
        return mapping.get(key, "")
    except AttributeError:
        return ""
