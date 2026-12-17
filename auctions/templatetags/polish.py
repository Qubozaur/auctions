from django import template

register = template.Library()


@register.filter
def plural_pl(count, forms):
    one, few, many = forms.split(",")
    count = int(count)
    if count == 1:
        return f"{count} {one}"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return f"{count} {few}"
    return f"{count} {many}"
