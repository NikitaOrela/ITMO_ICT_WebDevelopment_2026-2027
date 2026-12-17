from django.contrib.messages import get_messages
from django.templatetags.static import static
from django.urls import reverse
from django.utils.timezone import localtime
from jinja2 import Environment


def environment(**options: object) -> Environment:
    env = Environment(**options)
    env.globals.update(static=static, url=reverse, get_messages=get_messages)
    env.filters["localtime"] = localtime
    return env
