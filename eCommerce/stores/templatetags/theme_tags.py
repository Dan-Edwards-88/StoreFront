"""Template tag to emit CSS vars and font links for a store theme."""

from django import template
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def render_theme_css(store):
    """Return HTML for theme fonts and CSS vars for a store.

    Returns empty string when no theme is attached.
    """
    theme = getattr(store, "theme", None)
    if not theme:
        return ""
    radius_map = {
        "none": "0px",
        "sm": "6px",
        "md": "12px",
        "lg": "16px",
        "xl": "24px",
    }
    shadow_map = {
        "none": "none",
        "sm": "0 2px 8px rgba(0,0,0,.05)",
        "md": "0 6px 20px rgba(0,0,0,.08)",
        "lg": "0 12px 40px rgba(0,0,0,.12)",
    }
    container_map = {
        "lg": "1140px",
        "xl": "1320px",
    }
    vars_map = {
        "--bg": theme.color_bg,
        "--surface": theme.color_surface,
        "--text": theme.color_text,
        "--muted": theme.color_muted,
        "--brand": theme.color_primary,
        "--brand-2": theme.color_secondary,
        "--nav-bg": theme.nav_bg,
        "--nav-text": theme.nav_text,
        "--font-body": theme.font_body,
        "--font-heading": theme.font_heading,
        "--radius": radius_map[theme.radius],
        "--shadow": shadow_map[theme.shadow],
        "--container-max": container_map[theme.container],
    }
    vars_css = "".join(f"{k}:{v};" for k, v in vars_map.items())
    gf = (
        f"&family={theme.font_body.replace(' ', '+')}:wght@400;600&family="
        f"{theme.font_heading.replace(' ', '+')}:wght@600;700&display=swap"
    )
    fonts = format_html(
        "<link rel='preconnect' href='https://fonts.googleapis.com'>"
        "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
        "<link rel='stylesheet' href='https://fonts.googleapis.com/css2?{}'>",
        gf,
    )
    style_vars = format_html("<style>:root{{{}}}</style>", vars_css)
    custom = (
        format_html("<style>{}</style>", theme.custom_css)
        if theme.custom_css
        else ""
    )
    return fonts + style_vars + custom
