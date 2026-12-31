"""Translate UI text without loading plugin dependencies during database imports."""


def tr(message, *values):
    from .plugins.languages import tr as translate
    return translate(message, *values)
