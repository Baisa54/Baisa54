"""Generate dark/light Bento Grid SVG cards for the Baisa54 GitHub Profile README."""

from __future__ import annotations

import base64
import io
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
CARDS_DIR = ROOT / "cards"

FONT_SANS = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif"
)
FONT_MONO = (
    "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
)

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "card_bg": "#11151c",
        "card_bg2": "#0e1218",
        "card_border": "#262c36",
        "btn_bg": "#161b24",
        "btn_border": "#262c36",
        "btn_text": "#c9d1d9",
        "logo_box_bg": "#171c26",
        "logo_box_border": "#2d3543",
        "text": "#f0f6fc",
        "subtext": "#8b949e",
        "muted": "#6e7681",
        "accent": "#e5c158",
        "accent_soft": "rgba(229,193,88,0.10)",
        "accent_border": "rgba(229,193,88,0.30)",
        "glow": "#e5c158",
        "glow_opacity": "0.11",
        "live": "#3fb950",
        "live_soft": "rgba(63,185,80,0.12)",
        "live_border": "rgba(63,185,80,0.32)",
        "pill_bg": "#161b24",
        "pill_border": "#2a313d",
        "pill_text": "#c9d1d9",
    },
    "light": {
        "card_bg": "#f6f8fa",
        "card_bg2": "#eef2f6",
        "card_border": "#d8dee4",
        "btn_bg": "#eff3f7",
        "btn_border": "#d0d7de",
        "btn_text": "#1f2328",
        "logo_box_bg": "#ffffff",
        "logo_box_border": "#d8dee4",
        "text": "#1f2328",
        "subtext": "#59636e",
        "muted": "#6e7781",
        "accent": "#9a6700",
        "accent_soft": "rgba(198,144,38,0.10)",
        "accent_border": "rgba(154,103,0,0.28)",
        "glow": "#d4a843",
        "glow_opacity": "0.09",
        "live": "#1a7f37",
        "live_soft": "rgba(26,127,55,0.10)",
        "live_border": "rgba(26,127,55,0.28)",
        "pill_bg": "#ffffff",
        "pill_border": "#d0d7de",
        "pill_text": "#24292f",
    },
}

COPY: dict[str, dict[str, object]] = {
    "es": {
        "hero_eyebrow": "BAISA54  ·  UNLU",
        "hero_subtitle": "Lic. en Sistemas de Información  ·  Backend, IA & Web",
        "hero_loc": "MERCEDES, AR",
        "section_title": "PROYECTOS PROPIOS",
        "section_hint": "clic en el logo → demo en vivo",
        "projects": {
            "dmai": {
                "title": "DM-AI",
                "subtitle": "Dungeon Master IA · d20",
                "cta": "Demo en vivo ↗",
                "badge": "CACIC 2026",
            },
            "molino": {
                "title": "El Molino",
                "subtitle": "Nine Men's Morris · IA & PvP",
                "cta": "Jugar online ↗",
                "badge": "",
            },
            "champagne": {
                "title": "Copas de Champagne",
                "subtitle": "Tablero de Galton · Monte Carlo",
                "cta": "Abrir simulador ↗",
                "badge": "",
            },
        },
    },
    "en": {
        "hero_eyebrow": "BAISA54  ·  UNLU",
        "hero_subtitle": "Information Systems Student  ·  Backend, AI & Web",
        "hero_loc": "ARGENTINA",
        "section_title": "FEATURED PROJECTS",
        "section_hint": "click logo → live demo",
        "projects": {
            "dmai": {
                "title": "DM-AI",
                "subtitle": "AI Dungeon Master · d20",
                "cta": "Live Demo ↗",
                "badge": "CACIC 2026",
            },
            "molino": {
                "title": "El Molino",
                "subtitle": "Nine Men's Morris · AI & PvP",
                "cta": "Play Online ↗",
                "badge": "",
            },
            "champagne": {
                "title": "Champagne Glasses",
                "subtitle": "Galton Board · Monte Carlo",
                "cta": "Open Simulator ↗",
                "badge": "",
            },
        },
    },
}

STACK_ITEMS = [
    "Python",
    "Java",
    "TypeScript",
    "React",
    "FastAPI",
    "Spring Boot",
    "Tailwind",
    "Docker",
    "Kubernetes",
]


def encode_logo_png_b64(path: Path, size: int = 160) -> str:
    """Resize logo onto a transparent square canvas and return base64 PNG data URI."""
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        contained = ImageOps.contain(rgba, (size, size), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        offset = ((size - contained.width) // 2, (size - contained.height) // 2)
        canvas.paste(contained, offset, contained)
        buf = io.BytesIO()
        canvas.save(buf, format="PNG", optimize=True)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{encoded}"


def champagne_vector_icon(x: int, y: int, size: int = 76) -> str:
    """Render the Galton-board pyramid icon from Simulacion_Champagne at (x, y)."""
    scale = size / 64.0
    return (
        f'<g transform="translate({x},{y}) scale({scale:.6f})">'
        '<rect width="64" height="64" rx="14" fill="#14161d"/>'
        '<polygon points="32,12 37,21 27,21" fill="#e5c158"/>'
        '<polygon points="22,27 27,36 17,36" fill="#e5c158"/>'
        '<polygon points="42,27 47,36 37,36" fill="#e5c158"/>'
        '<polygon points="14,42 19,51 9,51" fill="#f7de8a"/>'
        '<polygon points="32,42 37,51 27,51" fill="#e08a44"/>'
        '<polygon points="50,42 55,51 45,51" fill="#f7de8a"/>'
        "</g>"
    )


def render_hero(lang: str, theme: str, t: dict[str, str]) -> str:
    c = COPY[lang]
    eyebrow = escape(str(c["hero_eyebrow"]))
    subtitle = escape(str(c["hero_subtitle"]))
    loc = escape(str(c["hero_loc"]))
    loc_w = 132 if len(str(c["hero_loc"])) > 10 else 112
    loc_x = 872 - loc_w
    loc_cx = loc_x + loc_w / 2

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="148" viewBox="0 0 900 148" role="img" aria-label="Salvador Baez — {subtitle}">
  <defs>
    <linearGradient id="heroBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg']}"/>
      <stop offset="100%" stop-color="{t['card_bg2']}"/>
    </linearGradient>
    <radialGradient id="heroGlow" cx="88%" cy="18%" r="52%">
      <stop offset="0%" stop-color="{t['glow']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['glow']}" stop-opacity="0"/>
    </radialGradient>
    <style>
      @keyframes fadeUp {{
        from {{ opacity: 0.92; transform: translateY(3px); }}
        to {{ opacity: 1; transform: translateY(0); }}
      }}
      .hero-content {{ animation: fadeUp 0.55s ease-out both; }}
    </style>
  </defs>
  <rect x="6" y="4" width="888" height="138" rx="16" fill="url(#heroBg)" stroke="{t['card_border']}" stroke-width="1"/>
  <rect x="6" y="4" width="888" height="138" rx="16" fill="url(#heroGlow)"/>
  <line x1="28" y1="4.5" x2="112" y2="4.5" stroke="{t['accent']}" stroke-width="2" stroke-linecap="round"/>
  <g class="hero-content">
    <text x="32" y="38" fill="{t['accent']}" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1.8">{eyebrow}</text>
    <text x="32" y="80" fill="{t['text']}" font-family="{FONT_SANS}" font-size="34" font-weight="700" letter-spacing="-0.8">Salvador Baez</text>
    <text x="32" y="109" fill="{t['subtext']}" font-family="{FONT_SANS}" font-size="14.5" font-weight="400">{subtitle}</text>
    <rect x="{loc_x}" y="24" width="{loc_w}" height="26" rx="13" fill="{t['accent_soft']}" stroke="{t['accent_border']}" stroke-width="1"/>
    <text x="{loc_cx:.1f}" y="41" text-anchor="middle" fill="{t['accent']}" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="0.9">{loc}</text>
  </g>
</svg>
"""


def render_section_header(lang: str, theme: str, t: dict[str, str]) -> str:
    c = COPY[lang]
    title = escape(str(c["section_title"]))
    hint = escape(str(c["section_hint"]))
    title_x = 10
    hint_x = 890
    rule_x1 = 152 if lang == "es" else 156
    rule_x2 = 668 if lang == "es" else 712

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="34" viewBox="0 0 900 34" role="img" aria-label="{title}">
  <text x="{title_x}" y="22" fill="{t['accent']}" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="1.6">{title}</text>
  <line x1="{rule_x1}" y1="18" x2="{rule_x2}" y2="18" stroke="{t['card_border']}" stroke-width="1"/>
  <text x="{hint_x}" y="22" text-anchor="end" fill="{t['muted']}" font-family="{FONT_MONO}" font-size="10.5">{hint}</text>
</svg>
"""


def render_project_card(
    slug: str,
    lang: str,
    theme: str,
    t: dict[str, str],
    logo_data_uri: str | None,
) -> str:
    proj = COPY[lang]["projects"][slug]  # type: ignore[index]
    title = escape(str(proj["title"]))
    subtitle = escape(str(proj["subtitle"]))
    cta = escape(str(proj["cta"]))
    badge = escape(str(proj["badge"]))

    badge_svg = ""
    if badge:
        badge_svg = (
            f'<rect x="200" y="16" width="80" height="20" rx="10" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="1"/>'
            f'<text x="240" y="29.5" text-anchor="middle" fill="{t["accent"]}" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" letter-spacing="0.6">{badge}</text>'
        )

    if logo_data_uri is not None:
        logo_inner = (
            f'<image x="112" y="32" width="76" height="76" href="{logo_data_uri}" preserveAspectRatio="xMidYMid meet"/>'
        )
    else:
        logo_inner = champagne_vector_icon(112, 32, 76)

    cta_w = max(122, round(len(str(proj["cta"])) * 6.8 + 38))
    cta_x = 150 - cta_w / 2
    dot_x = cta_x + 15
    text_x = cta_x + (cta_w + 14) / 2

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="300" height="218" viewBox="0 0 300 218" role="img" aria-label="{title} — {subtitle}">
  <defs>
    <linearGradient id="cardBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg']}"/>
      <stop offset="100%" stop-color="{t['card_bg2']}"/>
    </linearGradient>
    <radialGradient id="topGlow" cx="50%" cy="18%" r="55%">
      <stop offset="0%" stop-color="{t['glow']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['glow']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="logoClip">
      <rect x="112" y="32" width="76" height="76" rx="12"/>
    </clipPath>
    <style>
      @keyframes pulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.42; }}
      }}
      .live-dot {{ animation: pulse 2.2s ease-in-out infinite; }}
    </style>
  </defs>
  <rect x="6" y="4" width="288" height="208" rx="14" fill="url(#cardBg)" stroke="{t['card_border']}" stroke-width="1"/>
  <rect x="6" y="4" width="288" height="208" rx="14" fill="url(#topGlow)"/>
  {badge_svg}
  <rect x="104" y="24" width="92" height="92" rx="18" fill="{t['logo_box_bg']}" stroke="{t['logo_box_border']}" stroke-width="1"/>
  <g clip-path="url(#logoClip)">
    {logo_inner}
  </g>
  <text x="150" y="142" text-anchor="middle" fill="{t['text']}" font-family="{FONT_SANS}" font-size="17" font-weight="700" letter-spacing="-0.2">{title}</text>
  <text x="150" y="162" text-anchor="middle" fill="{t['subtext']}" font-family="{FONT_SANS}" font-size="11.5" font-weight="400">{subtitle}</text>
  <rect x="{cta_x:.1f}" y="176" width="{cta_w}" height="24" rx="12" fill="{t['live_soft']}" stroke="{t['live_border']}" stroke-width="1"/>
  <circle class="live-dot" cx="{dot_x:.1f}" cy="188" r="3.2" fill="{t['live']}"/>
  <text x="{text_x:.1f}" y="191.5" text-anchor="middle" fill="{t['live']}" font-family="{FONT_MONO}" font-size="10.5" font-weight="600">{cta}</text>
</svg>
"""


def render_repo_button(t: dict[str, str]) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="300" height="42" viewBox="0 0 300 42" role="img" aria-label="Repo">
  <rect x="6" y="2" width="288" height="36" rx="10" fill="{t['btn_bg']}" stroke="{t['btn_border']}" stroke-width="1"/>
  <text x="122" y="24" text-anchor="middle" fill="{t['accent']}" font-family="{FONT_MONO}" font-size="11.5" font-weight="700">&lt;/&gt;</text>
  <text x="155" y="24" text-anchor="middle" fill="{t['btn_text']}" font-family="{FONT_SANS}" font-size="12" font-weight="600">Repo</text>
  <text x="182" y="24" text-anchor="middle" fill="{t['muted']}" font-family="{FONT_MONO}" font-size="11.5">→</text>
</svg>
"""


def render_stack_bar(t: dict[str, str]) -> str:
    widths = [round(len(label) * 7.2 + 32) for label in STACK_ITEMS]
    total_w = sum(widths)
    gap = (852 - total_w) / (len(STACK_ITEMS) - 1)

    pills: list[str] = []
    cur_x = 24.0
    for label, w in zip(STACK_ITEMS, widths):
        cx = cur_x + w / 2
        pills.append(
            f'<rect x="{cur_x:.1f}" y="43" width="{w}" height="28" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx:.1f}" y="61" text-anchor="middle" fill="{t["pill_text"]}" font-family="{FONT_SANS}" font-size="12" font-weight="500">{escape(label)}</text>'
        )
        cur_x += w + gap

    pills_joined = "\n  ".join(pills)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="94" viewBox="0 0 900 94" role="img" aria-label="Tech Stack: {', '.join(STACK_ITEMS)}">
  <defs>
    <linearGradient id="stackBg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['card_bg']}"/>
      <stop offset="100%" stop-color="{t['card_bg2']}"/>
    </linearGradient>
  </defs>
  <rect x="6" y="8" width="888" height="80" rx="14" fill="url(#stackBg)" stroke="{t['card_border']}" stroke-width="1"/>
  <text x="24" y="29" fill="{t['accent']}" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" letter-spacing="1.6">STACK</text>
  {pills_joined}
</svg>
"""


def write_svg(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    ET.parse(path)


def main() -> None:
    dmai_b64 = encode_logo_png_b64(ASSETS_DIR / "dmai_logo.png", size=160)
    molino_b64 = encode_logo_png_b64(ASSETS_DIR / "molino_logo.png", size=160)

    logos: dict[str, str | None] = {
        "dmai": dmai_b64,
        "molino": molino_b64,
        "champagne": None,
    }

    generated: list[Path] = []
    for theme, t in THEMES.items():
        btn_path = CARDS_DIR / f"repo-btn-{theme}.svg"
        write_svg(btn_path, render_repo_button(t))
        generated.append(btn_path)

        stack_path = CARDS_DIR / f"stack-{theme}.svg"
        write_svg(stack_path, render_stack_bar(t))
        generated.append(stack_path)

        for lang in ("es", "en"):
            hero_path = CARDS_DIR / lang / f"hero-{theme}.svg"
            write_svg(hero_path, render_hero(lang, theme, t))
            generated.append(hero_path)

            sec_path = CARDS_DIR / lang / f"section-projects-{theme}.svg"
            write_svg(sec_path, render_section_header(lang, theme, t))
            generated.append(sec_path)

            for slug, logo_uri in logos.items():
                proj_path = CARDS_DIR / lang / f"project-{slug}-{theme}.svg"
                write_svg(proj_path, render_project_card(slug, lang, theme, t, logo_uri))
                generated.append(proj_path)

    for p in generated:
        print(f"{p.relative_to(ROOT)} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
