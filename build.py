"""One-command generator for the animated lavender GitHub profile README."""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any

from github_data import fetch_github_data
from portrait import process_portrait
from svg_utils import (
    FONT_MONO,
    FONT_SANS,
    PALETTE,
    backdrop_css,
    backdrop_defs,
    backdrop_layers,
    esc,
    fit_font_size,
    truncate_to_width,
    wrap_svg,
)

DEFAULT_PROFILE = {
    "name": "YASWANTH",
    "username": "veeru",
    "role": "Software Developer & Creative Coder",
    "extra": "Open Source & Systems Explorer",
    "phrases": [
        "Building clean, expressive interfaces",
        "Turning ideas into living pixels",
        "Always learning, always shipping",
    ],
    "tagline": "Crafted with code, light & curiosity.",
}


def _typed_tspans(
    text: str,
    start_delay: float,
    step_delay: float,
    cls: str = "ch",
) -> tuple[str, float]:
    """Return <tspan> elements per character and total end delay."""
    parts: list[str] = []
    t = start_delay
    for ch in text:
        parts.append(f'<tspan class="{cls}" style="animation-delay:{t:.2f}s">{esc(ch)}</tspan>')
        t += step_delay
    return "".join(parts), t


def build_hero_svg(profile: dict[str, Any], portrait: dict[str, Any]) -> str:
    """Build 1000x480 animated hero SVG with flying dot portrait & typed intro."""
    w, h = 1000, 480
    uid = "hero"
    rng = random.Random(101)

    # 1. Scattered intro dots (6,000-9,000 circles)
    dots_svg: list[str] = []
    for d in portrait["intro_dots"]:
        sx = rng.uniform(30, 970)
        sy = rng.uniform(25, 455)
        ox = round(sx - d["x"], 1)
        oy = round(sy - d["y"], 1)
        dl = round(rng.uniform(0.05, 0.95), 2)
        dots_svg.append(
            f'<circle class="pdot" cx="{d["x"]}" cy="{d["y"]}" r="{d["r"]}" fill="{d["c"]}" '
            f'style="--ox:{ox}px;--oy:{oy}px;--dl:{dl}s"/>'
        )

    # 2. Left column typed text (strictly inside x=56..518 so it never reaches portrait at x=545)
    max_text_w = 456.0
    hi_spans, t = _typed_tspans("HI, I'M", 0.20, 0.045)

    name_str = profile["name"]
    name_size = fit_font_size(name_str, max_text_w, 50.0, min_size=15.0, char_width_ratio=0.72)
    name_spans, t = _typed_tspans(name_str, t + 0.12, 0.055)

    role_str = profile["role"]
    role_size = fit_font_size(role_str, max_text_w, 20.5, min_size=10.5, char_width_ratio=0.58)
    role_spans, t = _typed_tspans(role_str, t + 0.12, 0.025)

    extra_str = profile["extra"]
    extra_size = fit_font_size(extra_str, max_text_w, 15.5, min_size=11.0, char_width_ratio=0.54)
    extra_spans, t = _typed_tspans(extra_str, t + 0.10, 0.022)

    tag_str = profile["tagline"]
    tag_size = fit_font_size(tag_str, max_text_w, 14.5, min_size=10.5, char_width_ratio=0.54)
    tag_spans, t = _typed_tspans(tag_str, t + 0.10, 0.020)

    # 3. Looping 3 phrases
    phrases_svg: list[str] = []
    for idx, ph in enumerate(profile["phrases"][:3]):
        ph_fit = truncate_to_width(f"> {ph}", 426.0, 14.5, 0.58)
        phrases_svg.append(
            f'<text class="phrase p{idx + 1}" x="74" y="395" font-family="{FONT_MONO}" '
            f'font-size="14.5" fill="{PALETTE["lav_bright"]}">{esc(ph_fit)}'
            f'<tspan class="cursor" fill="{PALETTE["lav_primary"]}">_</tspan></text>'
        )

    css = (
        backdrop_css()
        + """
    .pdot {
      opacity: 0;
      animation: dotFly 2.7s cubic-bezier(0.2, 0.9, 0.3, 1) var(--dl) forwards;
    }
    @keyframes dotFly {
      0% { opacity: 0; transform: translate(var(--ox), var(--oy)) scale(0.35); }
      22% { opacity: 0.92; }
      100% { opacity: 1; transform: translate(0px, 0px) scale(1); }
    }
    .portrait-img {
      opacity: 0;
      animation: portraitFade 1.1s ease-out 2.95s forwards;
    }
    @keyframes portraitFade {
      0% { opacity: 0; }
      100% { opacity: 1; }
    }
    .sweep {
      opacity: 0;
      animation: lightSweep 1.35s ease-in-out 3.05s forwards;
    }
    @keyframes lightSweep {
      0% { opacity: 0; transform: translateX(-180px); }
      35% { opacity: 0.75; }
      100% { opacity: 0; transform: translateX(420px); }
    }
    .ch {
      fill-opacity: 0;
      animation: charIn 0.08s ease-out forwards;
    }
    @keyframes charIn {
      0% { fill-opacity: 0; }
      100% { fill-opacity: 1; }
    }
    .phrase { opacity: 0; }
    .p1 { animation: phraseCycle 12s infinite 2.6s; }
    .p2 { animation: phraseCycle 12s infinite 6.6s; }
    .p3 { animation: phraseCycle 12s infinite 10.6s; }
    @keyframes phraseCycle {
      0% { opacity: 0; transform: translateY(6px); }
      5% { opacity: 1; transform: translateY(0px); }
      28% { opacity: 1; transform: translateY(0px); }
      33% { opacity: 0; transform: translateY(-6px); }
      100% { opacity: 0; }
    }
    .cursor { animation: blink 0.9s steps(2, start) infinite; }
    @keyframes blink {
      0%, 49% { opacity: 1; }
      50%, 100% { opacity: 0; }
    }
    """
    )

    defs = (
        backdrop_defs(uid, w, h)
        + f"""
    <linearGradient id="{uid}-sweep" x1="0%" y1="0%" x2="100%" y2="25%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#e8e0ff" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="{uid}-pclip">
      <rect x="545" y="15" width="420" height="450" rx="14"/>
    </clipPath>
    """
    )

    body = f"""
  <g clip-path="url(#{uid}-clip)">
    {backdrop_layers(uid, w, h, seed=11, star_count=38, bokeh_count=11)}

    <!-- Left column intro -->
    <g>
      <text x="56" y="88" font-family="{FONT_MONO}" font-size="14" font-weight="600" letter-spacing="3.5" fill="{PALETTE['lav_primary']}" filter="url(#{uid}-glow)">{hi_spans}</text>
      <text x="56" y="154" font-family="{FONT_SANS}" font-size="{name_size}" font-weight="800" letter-spacing="1.2" fill="{PALETTE['text_main']}" filter="url(#{uid}-glow)">{name_spans}</text>
      <text x="56" y="198" font-family="{FONT_SANS}" font-size="{role_size}" font-weight="600" fill="{PALETTE['lav_light']}">{role_spans}</text>
      <text x="56" y="232" font-family="{FONT_SANS}" font-size="{extra_size}" font-weight="500" fill="{PALETTE['lav_muted']}">{extra_spans}</text>
      <line x1="56" y1="258" x2="220" y2="258" stroke="{PALETTE['lav_soft']}" stroke-opacity="0.45" stroke-width="1.5"/>
      <text x="56" y="294" font-family="{FONT_SANS}" font-size="{tag_size}" font-style="italic" fill="{PALETTE['text_sub']}">{tag_spans}</text>

      <!-- Terminal phrase looper -->
      <rect x="56" y="360" width="458" height="54" rx="12" fill="{PALETTE['card_bg']}" fill-opacity="0.72" stroke="{PALETTE['card_border']}" stroke-width="1.2"/>
      {''.join(phrases_svg)}
    </g>

    <!-- Right column: flying intro dots + dot portrait WebP + light sweep -->
    <g clip-path="url(#{uid}-pclip)">
      <g>{''.join(dots_svg)}</g>
      <image class="portrait-img" x="545" y="15" width="420" height="450" preserveAspectRatio="xMidYMid meet" href="{portrait['portrait_b64']}"/>
      <rect class="sweep" x="545" y="0" width="140" height="480" fill="url(#{uid}-sweep)"/>
    </g>
  </g>"""

    return wrap_svg(w, h, f"{profile['name']} (@{profile['username']}) - Animated Hero", css, defs, body)


def _barcode_rects(seed_str: str, x0: float, y0: float, width: float, height: float) -> str:
    rng = random.Random(seed_str)
    rects: list[str] = []
    cx = x0
    while cx < x0 + width - 3:
        bw = rng.choice([1.6, 2.4, 3.6, 1.8])
        gap = rng.choice([1.5, 2.2, 3.0])
        if cx + bw > x0 + width:
            break
        op = round(rng.uniform(0.55, 0.95), 2)
        rects.append(
            f'<rect x="{cx:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{height:.1f}" '
            f'rx="0.6" fill="{PALETTE["lav_light"]}" fill-opacity="{op}"/>'
        )
        cx += bw + gap
    return "".join(rects)


def build_about_svg(profile: dict[str, Any], portrait: dict[str, Any], gh: dict[str, Any]) -> str:
    """Build 1000x540 About section with swinging ID card and public repo cards."""
    w, h = 1000, 540
    uid = "about"

    name_fit = fit_font_size(profile["name"], 242, 23.0, 9.0, 0.72)
    role_fit = fit_font_size(profile["role"], 242, 13.0, 8.0, 0.58)
    extra_fit = fit_font_size(profile["extra"], 242, 11.5, 8.0, 0.58)

    # Repo cards on the right (x=394..956)
    repos = gh.get("top_repos") or []
    repo_cards: list[str] = []
    if repos:
        card_w, card_h = 270, 194
        positions = [(394, 84), (684, 84), (394, 298), (684, 298)]
        for idx, r in enumerate(repos[:4]):
            rx, ry = positions[idx]
            rname = truncate_to_width(r["name"], 205, 16.0, 0.58)
            rdesc = truncate_to_width(r["description"], 236, 12.5, 0.53)
            lang = r["language"]
            repo_cards.append(
                f"""
      <g>
        <rect x="{rx}" y="{ry}" width="{card_w}" height="{card_h}" rx="14" fill="{PALETTE['card_bg']}" fill-opacity="0.82" stroke="{PALETTE['card_border']}" stroke-width="1.3"/>
        <circle cx="{rx + 24}" cy="{ry + 28}" r="7" fill="{PALETTE['lav_primary']}" fill-opacity="0.25" stroke="{PALETTE['lav_primary']}" stroke-width="1.3"/>
        <circle cx="{rx + 24}" cy="{ry + 28}" r="2.2" fill="{PALETTE['lav_bright']}"/>
        <text x="{rx + 40}" y="{ry + 33}" font-family="{FONT_SANS}" font-size="16" font-weight="700" fill="{PALETTE['text_main']}">{esc(rname)}</text>
        <text x="{rx + 18}" y="{ry + 68}" font-family="{FONT_SANS}" font-size="12.5" fill="{PALETTE['text_sub']}">{esc(rdesc)}</text>
        <line x1="{rx + 18}" y1="{ry + 146}" x2="{rx + card_w - 18}" y2="{ry + 146}" stroke="{PALETTE['card_border']}" stroke-opacity="0.6" stroke-width="1"/>
        <circle cx="{rx + 24}" cy="{ry + 170}" r="4.5" fill="{PALETTE['chart_1']}"/>
        <text x="{rx + 35}" y="{ry + 174}" font-family="{FONT_SANS}" font-size="12" fill="{PALETTE['lav_light']}">{esc(lang)}</text>
        <text x="{rx + 128}" y="{ry + 174}" font-family="{FONT_MONO}" font-size="11.5" fill="{PALETTE['text_sub']}">★ {r['stars']}  ⑂ {r['forks']}</text>
        <text x="{rx + card_w - 18}" y="{ry + 174}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{PALETTE['lav_muted']}">{esc(r['updated_at'])}</text>
      </g>"""
            )
    else:
        repo_cards.append(
            f"""
      <g>
        <rect x="394" y="92" width="560" height="398" rx="16" fill="{PALETTE['card_bg']}" fill-opacity="0.76" stroke="{PALETTE['card_border']}" stroke-width="1.3"/>
        <circle cx="674" cy="212" r="36" fill="{PALETTE['lav_primary']}" fill-opacity="0.14" stroke="{PALETTE['lav_primary']}" stroke-opacity="0.55" stroke-width="1.5"/>
        <circle cx="674" cy="212" r="10" fill="{PALETTE['lav_light']}" fill-opacity="0.8"/>
        <text x="674" y="284" text-anchor="middle" font-family="{FONT_SANS}" font-size="20" font-weight="700" fill="{PALETTE['text_main']}">0 Public Repositories Yet</text>
        <text x="674" y="316" text-anchor="middle" font-family="{FONT_SANS}" font-size="13.5" fill="{PALETTE['text_sub']}">@{esc(gh['login'])} currently has {gh['public_repos']} public non-fork repositories.</text>
        <text x="674" y="344" text-anchor="middle" font-family="{FONT_SANS}" font-size="12.5" fill="{PALETTE['lav_muted']}">This panel updates automatically via GitHub Actions as new repos launch.</text>
        <rect x="554" y="378" width="240" height="34" rx="17" fill="#231b42" stroke="{PALETTE['card_border']}" stroke-width="1"/>
        <text x="674" y="399" text-anchor="middle" font-family="{FONT_MONO}" font-size="12" fill="{PALETTE['lav_light']}">Followers: {gh['followers']}  ·  API: {esc(gh['source'].upper())}</text>
      </g>"""
        )

    css = (
        backdrop_css()
        + """
    .lanyard {
      transform-origin: 206px 0px;
      animation: swingCard 5.2s ease-in-out infinite alternate;
    }
    @keyframes swingCard {
      0% { transform: rotate(-2.2deg); }
      100% { transform: rotate(2.2deg); }
    }
    """
    )

    defs = (
        backdrop_defs(uid, w, h)
        + f"""
    <linearGradient id="{uid}-strap" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#6e56cf"/>
      <stop offset="100%" stop-color="#b8a9f5"/>
    </linearGradient>
    <clipPath id="{uid}-faceclip">
      <rect x="142" y="138" width="128" height="128" rx="20"/>
    </clipPath>
    """
    )

    body = f"""
  <g clip-path="url(#{uid}-clip)">
    {backdrop_layers(uid, w, h, seed=23, star_count=30, bokeh_count=9)}

    <!-- Swinging ID Card on Lanyard -->
    <g class="lanyard">
      <polygon points="186,0 226,0 218,74 194,74" fill="url(#{uid}-strap)" opacity="0.9"/>
      <rect x="190" y="68" width="32" height="18" rx="5" fill="#9c90c9" stroke="#e6e0ff" stroke-width="1"/>
      <rect x="66" y="84" width="280" height="416" rx="18" fill="{PALETTE['card_bg']}" fill-opacity="0.9" stroke="{PALETTE['lav_primary']}" stroke-opacity="0.55" stroke-width="1.6"/>
      <rect x="176" y="96" width="60" height="7" rx="3.5" fill="#0d0a18" stroke="{PALETTE['card_border']}" stroke-width="1"/>

      <!-- Headshot -->
      <rect x="139" y="135" width="134" height="134" rx="22" fill="none" stroke="{PALETTE['lav_primary']}" stroke-opacity="0.7" stroke-width="2"/>
      <image x="142" y="138" width="128" height="128" clip-path="url(#{uid}-faceclip)" preserveAspectRatio="xMidYMid slice" href="{portrait['face_b64']}"/>

      <!-- Identity -->
      <text x="206" y="302" text-anchor="middle" font-family="{FONT_SANS}" font-size="{name_fit}" font-weight="800" fill="{PALETTE['text_main']}" filter="url(#{uid}-glow)">{esc(profile['name'])}</text>
      <text x="206" y="330" text-anchor="middle" font-family="{FONT_SANS}" font-size="{role_fit}" font-weight="600" fill="{PALETTE['lav_light']}">{esc(profile['role'])}</text>
      <text x="206" y="354" text-anchor="middle" font-family="{FONT_SANS}" font-size="{extra_fit}" fill="{PALETTE['lav_muted']}">{esc(profile['extra'])}</text>

      <rect x="132" y="374" width="148" height="24" rx="12" fill="#261d47" stroke="{PALETTE['card_border']}" stroke-width="1"/>
      <text x="206" y="390" text-anchor="middle" font-family="{FONT_MONO}" font-size="11.5" fill="{PALETTE['lav_bright']}">@{esc(gh['login'])}</text>

      <!-- Barcode -->
      <g>
        {_barcode_rects(gh['login'] + profile['name'], 96, 422, 220, 38)}
      </g>
      <text x="206" y="476" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="2.4" fill="{PALETTE['lav_muted']}">ID · {esc(gh['login'].upper())}</text>
    </g>

    <!-- Right side header + repo cards -->
    <text x="394" y="56" font-family="{FONT_MONO}" font-size="13" font-weight="700" letter-spacing="2.4" fill="{PALETTE['lav_primary']}">PUBLIC REPOSITORIES</text>
    <rect x="576" y="39" width="44" height="22" rx="11" fill="#271d4a" stroke="{PALETTE['card_border']}" stroke-width="1"/>
    <text x="598" y="54" text-anchor="middle" font-family="{FONT_MONO}" font-size="11.5" fill="{PALETTE['lav_bright']}">{gh['public_repos']}</text>
    {''.join(repo_cards)}
  </g>"""

    return wrap_svg(w, h, f"About {profile['name']} (@{gh['login']})", css, defs, body)


def _build_line_chart(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    values: list[int],
    days: list[str],
    stroke_col: str,
    cls_name: str,
) -> str:
    pad_l, pad_r, pad_t, pad_b = 46, 20, 48, 34
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b
    max_v = max(1, max(values) if values else 1)
    n = max(2, len(values))

    pts: list[tuple[float, float]] = []
    for i, val in enumerate(values):
        px = x + pad_l + (i / (n - 1)) * pw
        py = y + pad_t + ph - (val / max_v) * ph
        pts.append((round(px, 1), round(py, 1)))

    path_d = "M " + " L ".join(f"{px},{py}" for px, py in pts)
    area_d = f"{path_d} L {pts[-1][0]},{y + pad_t + ph} L {pts[0][0]},{y + pad_t + ph} Z"

    # Approximate total polyline length for draw-in animation
    total_len = 0.0
    for i in range(1, len(pts)):
        total_len += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
    total_len = max(100.0, round(total_len + 20.0, 1))

    grid_lines = []
    for frac in (0.0, 0.5, 1.0):
        gy = y + pad_t + ph * (1.0 - frac)
        gval = int(round(max_v * frac))
        grid_lines.append(
            f'<line x1="{x + pad_l}" y1="{gy:.1f}" x2="{x + w - pad_r}" y2="{gy:.1f}" '
            f'stroke="{PALETTE["card_border"]}" stroke-opacity="0.45" stroke-dasharray="3 4"/>'
        )
        grid_lines.append(
            f'<text x="{x + pad_l - 8}" y="{gy + 4:.1f}" text-anchor="end" font-family="{FONT_MONO}" '
            f'font-size="10.5" fill="{PALETTE["lav_muted"]}">{gval}</text>'
        )

    d_start = days[0][5:] if days else ""
    d_end = days[-1][5:] if days else ""
    latest = values[-1] if values else 0

    return f"""
    <g>
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PALETTE['card_bg']}" fill-opacity="0.80" stroke="{PALETTE['card_border']}" stroke-width="1.2"/>
      <text x="{x + 18}" y="{y + 28}" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{PALETTE['text_main']}">{esc(title)}</text>
      <text x="{x + w - 18}" y="{y + 28}" text-anchor="end" font-family="{FONT_MONO}" font-size="12" fill="{stroke_col}">Latest: {latest}</text>
      {''.join(grid_lines)}
      <path d="{area_d}" fill="{stroke_col}" fill-opacity="0.14"/>
      <path class="{cls_name}" d="{path_d}" fill="none" stroke="{stroke_col}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{total_len}" stroke-dashoffset="{total_len}"/>
      <text x="{x + pad_l}" y="{y + h - 12}" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE['lav_muted']}">{esc(d_start)}</text>
      <text x="{x + w - pad_r}" y="{y + h - 12}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE['lav_muted']}">{esc(d_end)}</text>
    </g>"""


def _build_donut_chart(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    items: list[tuple[str, int]],
    empty_label: str,
) -> str:
    colors = [PALETTE["chart_1"], PALETTE["chart_2"], PALETTE["chart_3"]]
    cx, cy, r = x + 98, y + 132, 54
    circ = 2.0 * math.pi * r

    total = sum(v for _, v in items)
    slices_svg: list[str] = []
    legend_svg: list[str] = []

    if total > 0:
        # Group beyond top 2 into 3rd slice if >3 so we stay strictly within 3 colour-blind-safe colours
        top_items = items[:2]
        if len(items) > 3:
            other_sum = sum(v for _, v in items[2:])
            display_items = top_items + [("Other", other_sum)]
        else:
            display_items = items[:3]

        offset = 0.0
        for idx, (label, val) in enumerate(display_items):
            frac = val / total
            seg = frac * circ
            col = colors[idx % 3]
            slices_svg.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="18" '
                f'stroke-dasharray="{seg:.2f} {circ - seg:.2f}" stroke-dashoffset="{-offset:.2f}" '
                f'transform="rotate(-90 {cx} {cy})"/>'
            )
            offset += seg
            ly = y + 84 + idx * 36
            pct = round(frac * 100, 1)
            lbl = truncate_to_width(label, 140, 12.5, 0.56)
            legend_svg.append(
                f'<circle cx="{x + 198}" cy="{ly - 4}" r="5" fill="{col}"/>'
                f'<text x="{x + 212}" y="{ly}" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{PALETTE["text_main"]}">{esc(lbl)}</text>'
                f'<text x="{x + w - 20}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" font-size="12" fill="{PALETTE["text_sub"]}">{pct}%</text>'
            )
        center_val = str(len(items))
        center_sub = "total"
    else:
        slices_svg.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{PALETTE["card_border"]}" stroke-width="18" stroke-opacity="0.55"/>'
        )
        center_val = "0"
        center_sub = "none"
        legend_svg.append(
            f'<text x="{x + 198}" y="{y + 128}" font-family="{FONT_SANS}" font-size="13" fill="{PALETTE["text_sub"]}">{esc(empty_label)}</text>'
        )

    return f"""
    <g>
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PALETTE['card_bg']}" fill-opacity="0.80" stroke="{PALETTE['card_border']}" stroke-width="1.2"/>
      <text x="{x + 18}" y="{y + 28}" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{PALETTE['text_main']}">{esc(title)}</text>
      {''.join(slices_svg)}
      <text x="{cx}" y="{cy + 4}" text-anchor="middle" font-family="{FONT_SANS}" font-size="20" font-weight="800" fill="{PALETTE['text_main']}">{center_val}</text>
      <text x="{cx}" y="{cy + 20}" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE['lav_muted']}">{center_sub}</text>
      {''.join(legend_svg)}
    </g>"""


def build_stats_svg(profile: dict[str, Any], gh: dict[str, Any]) -> str:
    """Build 1000x680 GitHub Stats SVG with 5 tiles, 2 line charts, and 2 donuts."""
    w, h = 1000, 680
    uid = "stats"

    tiles = [
        ("Total Stars", gh["total_stars"], PALETTE["chart_1"]),
        ("Total Forks", gh["total_forks"], PALETTE["chart_2"]),
        ("Followers", gh["followers"], PALETTE["chart_3"]),
        ("Contributions (1Y)", gh["contributions_1y"], PALETTE["chart_1"]),
        ("Public Repos", gh["public_repos"], PALETTE["chart_2"]),
    ]

    tiles_svg: list[str] = []
    tile_w = 170
    gap = 16
    start_x = 42
    for idx, (label, val, accent) in enumerate(tiles):
        tx = start_x + idx * (tile_w + gap)
        tiles_svg.append(
            f"""
      <g>
        <rect x="{tx}" y="28" width="{tile_w}" height="94" rx="14" fill="{PALETTE['card_bg']}" fill-opacity="0.84" stroke="{PALETTE['card_border']}" stroke-width="1.2"/>
        <rect x="{tx + 16}" y="42" width="28" height="4" rx="2" fill="{accent}"/>
        <text x="{tx + 16}" y="80" font-family="{FONT_SANS}" font-size="26" font-weight="800" fill="{PALETTE['text_main']}">{val}</text>
        <text x="{tx + 16}" y="104" font-family="{FONT_SANS}" font-size="11.5" font-weight="600" fill="{PALETTE['lav_muted']}">{esc(label)}</text>
      </g>"""
        )

    line_left = _build_line_chart(
        42, 144, 448, 240, "Daily Contributions (Last 30d)", gh["daily_contribs_30"], gh["days_30"], PALETTE["chart_1"], "draw-line"
    )
    line_right = _build_line_chart(
        510, 144, 448, 240, "Cumulative Forks (Last 30d)", gh["cum_forks_30"], gh["days_30"], PALETTE["chart_2"], "draw-line-2"
    )

    lang_items = list((gh.get("languages_bytes") or {}).items())
    star_items = [(r["name"], int(r["stars"])) for r in (gh.get("stars_by_repo") or [])]

    donut_left = _build_donut_chart(42, 408, 448, 236, "Languages (by bytes)", lang_items, "No language data yet")
    donut_right = _build_donut_chart(510, 408, 448, 236, "Stars by Repo", star_items, "0 starred repos yet")

    css = (
        backdrop_css()
        + """
    .draw-line { animation: drawPath 2.0s ease-out 0.3s forwards; }
    .draw-line-2 { animation: drawPath 2.0s ease-out 0.6s forwards; }
    @keyframes drawPath {
      to { stroke-dashoffset: 0; }
    }
    """
    )

    defs = backdrop_defs(uid, w, h)
    body = f"""
  <g clip-path="url(#{uid}-clip)">
    {backdrop_layers(uid, w, h, seed=37, star_count=36, bokeh_count=10)}
    {''.join(tiles_svg)}
    {line_left}
    {line_right}
    {donut_left}
    {donut_right}
  </g>"""

    return wrap_svg(w, h, f"GitHub Stats for {profile['name']} (@{gh['login']})", css, defs, body)


def build_header_svg(uid: str, title_text: str, subtitle_text: str) -> str:
    w, h = 1000, 76
    css = backdrop_css()
    defs = backdrop_defs(uid, w, h)
    body = f"""
  <g clip-path="url(#{uid}-clip)">
    {backdrop_layers(uid, w, h, seed=hash(uid) & 0xFFFF, star_count=14, bokeh_count=4)}
    <circle cx="48" cy="38" r="6" fill="{PALETTE['lav_primary']}" filter="url(#{uid}-glow)"/>
    <text x="68" y="45" font-family="{FONT_SANS}" font-size="22" font-weight="800" letter-spacing="1.2" fill="{PALETTE['text_main']}">{esc(title_text)}</text>
    <text x="956" y="43" text-anchor="end" font-family="{FONT_MONO}" font-size="12" fill="{PALETTE['lav_muted']}">{esc(subtitle_text)}</text>
  </g>"""
    return wrap_svg(w, h, title_text, css, defs, body)


def build_divider_svg() -> str:
    w, h = 1000, 36
    uid = "div"
    dots = []
    for i in range(25):
        cx = 40 + i * 38.3
        r = 2.6 if i == 12 else (1.8 if i % 2 == 0 else 1.1)
        op = 0.9 if i == 12 else 0.35
        dots.append(f'<circle class="twinkle" cx="{cx:.1f}" cy="18" r="{r}" fill="{PALETTE["lav_primary"]}" fill-opacity="{op}" style="animation-delay:{(i * 0.15) % 3:.2f}s"/>')
    css = backdrop_css()
    defs = backdrop_defs(uid, w, h)
    body = f"""
  <g>
    <line x1="40" y1="18" x2="960" y2="18" stroke="{PALETTE['lav_soft']}" stroke-opacity="0.25" stroke-width="1"/>
    {''.join(dots)}
  </g>"""
    return wrap_svg(w, h, "Section Divider", css, defs, body)


def build_footer_svg(profile: dict[str, Any], gh: dict[str, Any]) -> str:
    w, h = 1000, 112
    uid = "foot"
    css = backdrop_css()
    defs = backdrop_defs(uid, w, h)
    body = f"""
  <g clip-path="url(#{uid}-clip)">
    {backdrop_layers(uid, w, h, seed=99, star_count=18, bokeh_count=5)}
    <text x="500" y="48" text-anchor="middle" font-family="{FONT_SANS}" font-size="16" font-weight="700" fill="{PALETTE['text_main']}">Thanks for visiting · {esc(profile['name'])}</text>
    <text x="500" y="76" text-anchor="middle" font-family="{FONT_MONO}" font-size="12" fill="{PALETTE['lav_muted']}">@{esc(gh['login'])} · Auto-refreshed daily via GitHub Actions</text>
  </g>"""
    return wrap_svg(w, h, f"Footer - {profile['name']}", css, defs, body)


def build_readme(profile: dict[str, Any], gh: dict[str, Any]) -> str:
    login = gh["login"]
    return f"""<p align="center">
  <img src="assets/hero.svg" width="100%" alt="{profile['name']} animated hero banner" />
</p>

<p align="center">
  <a href="https://github.com/{login}">
    <img src="https://img.shields.io/badge/GitHub-%40{login}-b8a9f5?style=for-the-badge&amp;logo=github&amp;logoColor=0d0a18&amp;labelColor=18112e" alt="GitHub profile badge" />
  </a>
  <img src="https://img.shields.io/github/followers/{login}?style=for-the-badge&amp;color=b8a9f5&amp;labelColor=18112e" alt="GitHub followers badge" />
</p>

<p align="center">
  <img src="assets/divider.svg" width="100%" alt="Section divider" />
</p>

<p align="center">
  <img src="assets/header_about.svg" width="100%" alt="About section header" />
</p>
<p align="center">
  <img src="assets/about.svg" width="100%" alt="About {profile['name']} and public repositories" />
</p>

<p align="center">
  <img src="assets/divider.svg" width="100%" alt="Section divider" />
</p>

<p align="center">
  <img src="assets/header_stats.svg" width="100%" alt="GitHub Stats section header" />
</p>
<p align="center">
  <img src="assets/stats.svg" width="100%" alt="GitHub statistics and charts for @{login}" />
</p>

<p align="center">
  <img src="assets/footer.svg" width="100%" alt="Profile footer" />
</p>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build animated lavender GitHub profile README.")
    parser.add_argument("--name", default=DEFAULT_PROFILE["name"])
    parser.add_argument("--username", default=DEFAULT_PROFILE["username"])
    parser.add_argument("--role", default=DEFAULT_PROFILE["role"])
    parser.add_argument("--extra", default=DEFAULT_PROFILE["extra"])
    parser.add_argument("--tagline", default=DEFAULT_PROFILE["tagline"])
    parser.add_argument("--out-dir", default=".", help="Output root directory")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    out_root = Path(args.out_dir).resolve()
    assets_dir = out_root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    profile = {
        **DEFAULT_PROFILE,
        "name": args.name,
        "username": args.username,
        "role": args.role,
        "extra": args.extra,
        "tagline": args.tagline,
    }

    portrait = process_portrait(root, assets_dir)
    gh = fetch_github_data(profile["username"])

    (assets_dir / "data.json").write_text(json.dumps(gh, indent=2), encoding="utf-8")
    (assets_dir / "hero.svg").write_text(build_hero_svg(profile, portrait), encoding="utf-8")
    (assets_dir / "about.svg").write_text(build_about_svg(profile, portrait, gh), encoding="utf-8")
    (assets_dir / "stats.svg").write_text(build_stats_svg(profile, gh), encoding="utf-8")
    (assets_dir / "header_about.svg").write_text(
        build_header_svg("hdr_about", "ABOUT & REPOSITORIES", f"@{gh['login']}"), encoding="utf-8"
    )
    (assets_dir / "header_stats.svg").write_text(
        build_header_svg("hdr_stats", "GITHUB ANALYTICS", f"Source: {gh['source'].upper()}"), encoding="utf-8"
    )
    (assets_dir / "divider.svg").write_text(build_divider_svg(), encoding="utf-8")
    (assets_dir / "footer.svg").write_text(build_footer_svg(profile, gh), encoding="utf-8")
    (out_root / "README.md").write_text(build_readme(profile, gh), encoding="utf-8")

    print(f"Built all SVGs and README.md in {out_root} (intro dots: {len(portrait['intro_dots'])})")


if __name__ == "__main__":
    main()
