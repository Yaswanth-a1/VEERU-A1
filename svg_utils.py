"""Shared SVG helpers, lavender dreamy backdrop, and text-fitting utilities."""

from __future__ import annotations

import random
from xml.sax.saxutils import escape


PALETTE = {
    "bg_1": "#0d0a18",
    "bg_2": "#18112e",
    "bg_3": "#110d22",
    "lav_bright": "#e6e0ff",
    "lav_light": "#cbbef9",
    "lav_primary": "#b8a9f5",
    "lav_soft": "#9582e8",
    "lav_muted": "#9c90c9",
    "text_main": "#f5f2ff",
    "text_sub": "#c9bfe8",
    "card_bg": "#1a1434",
    "card_border": "#3f316d",
    # 3 colour-blind-safe chart colours (Okabe-Ito harmonized with lavender)
    "chart_1": "#b8a9f5",
    "chart_2": "#56b4e9",
    "chart_3": "#e69f00",
}

FONT_SANS = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"


def esc(value: object) -> str:
    """Escape text for safe XML/SVG embedding (& -> &amp;, etc.)."""
    return escape(str(value), {'"': "&quot;", "'": "&apos;"})


def fit_font_size(
    text: str,
    max_width_px: float,
    base_size: float,
    min_size: float = 12.0,
    char_width_ratio: float = 0.58,
) -> float:
    """Compute a font size that fits text inside max_width_px."""
    if not text:
        return base_size
    est_width = len(text) * base_size * char_width_ratio
    if est_width <= max_width_px:
        return base_size
    scaled = base_size * (max_width_px / est_width)
    return round(max(min_size, scaled), 1)


def truncate_to_width(text: str, max_width_px: float, font_size: float, char_width_ratio: float = 0.54) -> str:
    """Truncate text with ellipsis if it would exceed max_width_px."""
    max_chars = max(4, int(max_width_px / (font_size * char_width_ratio)))
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def backdrop_css() -> str:
    """Shared CSS keyframes for aurora drift, bokeh float, and twinkling stars."""
    return """
    .aurora-a { animation: auroraA 16s ease-in-out infinite alternate; transform-origin: center; }
    .aurora-b { animation: auroraB 20s ease-in-out infinite alternate; transform-origin: center; }
    .aurora-c { animation: auroraC 18s ease-in-out infinite alternate; transform-origin: center; }
    .bokeh { animation: bokehFloat 12s ease-in-out infinite alternate; }
    .twinkle { animation: twinklePulse 4.5s ease-in-out infinite alternate; }
    @keyframes auroraA {
      0% { transform: translate(0px, 0px) scale(1); opacity: 0.48; }
      100% { transform: translate(34px, -22px) scale(1.08); opacity: 0.65; }
    }
    @keyframes auroraB {
      0% { transform: translate(0px, 0px) scale(1.04); opacity: 0.42; }
      100% { transform: translate(-38px, 24px) scale(0.96); opacity: 0.60; }
    }
    @keyframes auroraC {
      0% { transform: translate(0px, 0px) scale(1); opacity: 0.35; }
      100% { transform: translate(22px, 28px) scale(1.1); opacity: 0.52; }
    }
    @keyframes bokehFloat {
      0% { transform: translateY(0px) scale(1); }
      100% { transform: translateY(-10px) scale(1.06); }
    }
    @keyframes twinklePulse {
      0% { opacity: 0.18; }
      50% { opacity: 0.85; }
      100% { opacity: 0.25; }
    }
    """


def backdrop_defs(uid: str, width: int, height: int) -> str:
    """Shared SVG <defs> for dark lavender gradient, dot grid, aurora blobs, and glow filter."""
    return f"""
    <linearGradient id="{uid}-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{PALETTE['bg_1']}"/>
      <stop offset="52%" stop-color="{PALETTE['bg_2']}"/>
      <stop offset="100%" stop-color="{PALETTE['bg_3']}"/>
    </linearGradient>
    <radialGradient id="{uid}-aur1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#9d8df1" stop-opacity="0.32"/>
      <stop offset="55%" stop-color="#6e56cf" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#18112e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}-aur2" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#cbbef9" stop-opacity="0.22"/>
      <stop offset="60%" stop-color="#7c66dc" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#18112e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}-aur3" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#b8a9f5" stop-opacity="0.24"/>
      <stop offset="60%" stop-color="#5e47b8" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#18112e" stop-opacity="0"/>
    </radialGradient>
    <pattern id="{uid}-dotgrid" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="11" cy="11" r="0.85" fill="#b8a9f5" fill-opacity="0.13"/>
    </pattern>
    <filter id="{uid}-glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="{uid}-softblur" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="8"/>
    </filter>
    <clipPath id="{uid}-clip">
      <rect x="0" y="0" width="{width}" height="{height}" rx="18"/>
    </clipPath>
    """


def backdrop_layers(uid: str, width: int, height: int, seed: int = 42, star_count: int = 34, bokeh_count: int = 10) -> str:
    """Render dark gradient, aurora blobs, faint dot grid, bokeh, and twinkling stars."""
    rng = random.Random(seed)
    parts: list[str] = [
        f'<rect width="{width}" height="{height}" rx="18" fill="url(#{uid}-bg)"/>',
        f'<ellipse class="aurora-a" cx="{int(width * 0.22)}" cy="{int(height * 0.28)}" rx="{int(width * 0.34)}" ry="{int(height * 0.45)}" fill="url(#{uid}-aur1)"/>',
        f'<ellipse class="aurora-b" cx="{int(width * 0.78)}" cy="{int(height * 0.68)}" rx="{int(width * 0.36)}" ry="{int(height * 0.46)}" fill="url(#{uid}-aur2)"/>',
        f'<ellipse class="aurora-c" cx="{int(width * 0.52)}" cy="{int(height * 0.16)}" rx="{int(width * 0.28)}" ry="{int(height * 0.34)}" fill="url(#{uid}-aur3)"/>',
        f'<rect width="{width}" height="{height}" rx="18" fill="url(#{uid}-dotgrid)"/>',
    ]

    for i in range(bokeh_count):
        bx = round(rng.uniform(30, width - 30), 1)
        by = round(rng.uniform(24, height - 24), 1)
        br = round(rng.uniform(14, 38), 1)
        op = round(rng.uniform(0.05, 0.12), 2)
        dl = round(rng.uniform(0, 6.0), 2)
        col = rng.choice(["#b8a9f5", "#d4c8ff", "#9582e8"])
        parts.append(
            f'<circle class="bokeh" cx="{bx}" cy="{by}" r="{br}" fill="{col}" fill-opacity="{op}" '
            f'filter="url(#{uid}-softblur)" style="animation-delay:{dl}s"/>'
        )

    for i in range(star_count):
        sx = round(rng.uniform(18, width - 18), 1)
        sy = round(rng.uniform(16, height - 16), 1)
        sr = round(rng.uniform(0.9, 2.2), 2)
        dl = round(rng.uniform(0, 4.5), 2)
        dur = round(rng.uniform(2.8, 5.4), 2)
        col = rng.choice(["#f5f2ff", "#d8ceff", "#b8a9f5"])
        parts.append(
            f'<circle class="twinkle" cx="{sx}" cy="{sy}" r="{sr}" fill="{col}" '
            f'style="animation-delay:{dl}s;animation-duration:{dur}s"/>'
        )

    # Subtle inner border
    parts.append(
        f'<rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="17.5" '
        f'fill="none" stroke="#46367a" stroke-opacity="0.65" stroke-width="1.5"/>'
    )
    return "\n  ".join(parts)


def wrap_svg(width: int, height: int, title: str, css: str, defs: str, body: str) -> str:
    """Wrap content in a standalone, GitHub-safe SVG document."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">\n'
        f"  <title>{esc(title)}</title>\n"
        f"  <defs>\n{defs}\n  </defs>\n"
        f"  <style>\n{css}\n  </style>\n"
        f"{body}\n"
        f"</svg>\n"
    )
