from django import template
from apps.subscriptions.models import has_feature

register = template.Library()

@register.filter
def feature_enabled(user, feature_name):
    """
    Usage in template:
    {% if request.user|feature_enabled:"finance_module" %}
        ...
    {% endif %}
    """
    return has_feature(user, feature_name)
