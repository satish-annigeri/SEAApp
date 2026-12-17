from django import template

register = template.Library()


@register.filter
def getfield(form, name):
    return form[name]
