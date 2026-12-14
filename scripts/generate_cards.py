#!/usr/bin/env python3
"""
Render the profile README's cards as animated editorial SVGs into cards/.

Design: "Paper & Ink", inspired by Swiss editorial Bento layouts:
matte warm paper (#f3f3f1), pure ink (#111111), flat signature accents,
embedded SIL OFL fonts (Instrument Serif, Geist, Geist Mono), and clean
CSS/SMIL motion inside standalone SVGs.
"""

from __future__ import annotations

import base64
import io
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
FONTS_DIR = ROOT / "fonts"
CARDS_DIR = ROOT / "cards"

# ---- Editorial Paper & Ink palette ------------------------------------------
PAPER = "#f3f3f1"
INK = "#111111"
INK_SOFT = "#3a3a3c"
MUTED = "#6e6e73"
RULE = "#dcdcd7"
SEP = "#b0b0aa"

ACCENT_HERO = "#c98a14"
COLOR_DMAI = "#d9483b"
COLOR_MOLINO = "#1f7a4c"
COLOR_CHAMPAGNE = "#d99b16"

W = 880.0
GAP = 12.0
TILE_W = W / 3.0 - 8.0  # 285.333... (two 12px gutters flush with 880px)

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "'Geist', -apple-system, BlinkMacSystemFont, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES: dict[str, tuple[str, str, int, str]] = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(3px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(2.5px,-2.5px)}}
.r{opacity:0;animation:rise .75s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .8s ease-out both}
.n{transform-box:fill-box;animation:nudge 2s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 2s ease-in-out infinite}
@media (prefers-reduced-motion:reduce){
  .r,.f,.n,.nu{animation:none!important;opacity:1!important;transform:none!important}
}
"""

COPY: dict[str, dict[str, object]] = {
    "es": {
        "eyebrow": "SISTEMAS · UNLU",
        "subtitle": "Backend, sistemas multi-agente y aplicaciones web.",
        "meta": [
            "MERCEDES, BUENOS AIRES",
            "34°39′S  59°25′W",
            "UNLU · CACIC 2026",
        ],
        "section_lead": "Proyectos",
        "section_italic": "propios",
        "projects": [
            {
                "slug": "dmai",
                "title": "DM-AI",
                "desc": "Dungeon Master multi-agente con dado d20.",
                "meta": "CACIC 2026  ·  github pages",
                "color": COLOR_DMAI,
            },
            {
                "slug": "molino",
                "title": "El Molino",
                "desc": "Juego Nine Men's Morris con IA y PvP.",
                "meta": "Java + React  ·  github pages",
                "color": COLOR_MOLINO,
            },
            {
                "slug": "champagne",
                "title": "Copas de Champagne",
                "desc": "Tablero de Galton y simulación Monte Carlo.",
                "meta": "Python + Canvas  ·  github pages",
                "color": COLOR_CHAMPAGNE,
            },
        ],
    },
    "en": {
        "eyebrow": "INFO SYSTEMS · UNLU",
        "subtitle": "Backend, multi-agent AI, and web applications.",
        "meta": [
            "BUENOS AIRES, ARGENTINA",
            "34°39′S  59°25′W",
            "UNLU · CACIC 2026",
        ],
        "section_lead": "Selected",
        "section_italic": "projects",
        "projects": [
            {
                "slug": "dmai",
                "title": "DM-AI",
                "desc": "Multi-agent AI Dungeon Master with d20 rolls.",
                "meta": "CACIC 2026  ·  github pages",
                "color": COLOR_DMAI,
            },
            {
                "slug": "molino",
                "title": "El Molino",
                "desc": "Nine Men's Morris with AI & live PvP.",
                "meta": "Java + React  ·  github pages",
                "color": COLOR_MOLINO,
            },
            {
                "slug": "champagne",
                "title": "Champagne Glasses",
                "desc": "Galton Board & Monte Carlo simulation.",
                "meta": "Python + Canvas  ·  github pages",
                "color": COLOR_CHAMPAGNE,
            },
        ],
    },
}

STACK_ITEMS = [
    "Python",
    "Java",
    "TypeScript",
    "React",
    "FastAPI",
    "Spring Boot",
    "Docker",
    "Kubernetes",
]


def font_face(keys: list[str]) -> str:
    out: list[str] = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode((FONTS_DIR / fn).read_bytes()).decode("ascii")
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


def delay(seconds: float) -> str:
    return f'style="animation-delay:{seconds:.2f}s"'


def wrap(text: str, width: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def svg(
    w: float,
    h: float,
    body: str,
    fonts: list[str],
    label: str,
    left: float = 0.0,
    right: float = 0.0,
    bottom: float = 12.0,
) -> str:
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    total_w = w + left + right
    total_h = h + bottom
    css = font_face(fonts) + BASE_CSS
    safe_label = escape(label)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w:.3f}" height="{total_h:.0f}" '
        f'viewBox="0 0 {total_w:.3f} {total_h:.0f}" role="img" aria-label="{safe_label}">'
        f"<title>{safe_label}</title><style>{css}</style>{body}</svg>\n"
    )


def write_svg(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    ET.parse(path)


def encode_logo_png_b64(path: Path, size: int = 144) -> str:
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        contained = ImageOps.contain(rgba, (size, size), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        offset = ((size - contained.width) // 2, (size - contained.height) // 2)
        canvas.paste(contained, offset, contained)
        buf = io.BytesIO()
        canvas.save(buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def champagne_icon(x: int, y: int, size: int = 66) -> str:
    scale = size / 64.0
    return (
        f'<g transform="translate({x} {y}) scale({scale:.6f})">'
        '<rect width="64" height="64" rx="14" fill="#14161d"/>'
        '<polygon points="32,12 37,21 27,21" fill="#e5c158"/>'
        '<polygon points="22,27 27,36 17,36" fill="#e5c158"/>'
        '<polygon points="42,27 47,36 37,36" fill="#e5c158"/>'
        '<polygon points="14,42 19,51 9,51" fill="#f7de8a"/>'
        '<polygon points="32,42 37,51 27,51" fill="#e08a44"/>'
        '<polygon points="50,42 55,51 45,51" fill="#f7de8a"/>'
        "</g>"
    )


def render_hero(lang: str) -> str:
    c = COPY[lang]
    eyebrow = escape(str(c["eyebrow"]))
    subtitle = escape(str(c["subtitle"]))
    meta = [escape(m) for m in c["meta"]]  # type: ignore[attr-defined]
    h = 286.0

    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{ACCENT_HERO}"/><stop offset=".58" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.4s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W:.0f}" height="{h:.0f}" rx="14" fill="{PAPER}"/>
<g class="f" {delay(0.0)}>
  <rect x="44" y="33" width="8" height="8" rx="2" fill="{ACCENT_HERO}"/>
  <text x="60" y="41" font-family="{MONO}" font-size="11.5" letter-spacing="1.2" fill="{MUTED}">{eyebrow}</text>
  <text x="836" y="41" text-anchor="end" font-family="{MONO}" font-size="11.5" letter-spacing="1.2" fill="{MUTED}">BAISA54</text>
</g>
<text class="r" {delay(0.12)} x="40" y="144" font-family="{SERIF}" font-size="96" letter-spacing="-2.2" fill="{INK}">Salvador</text>
<text class="r" {delay(0.24)} x="40" y="224" font-family="{SERIF}" font-style="italic" font-size="96" letter-spacing="-2.2" fill="url(#shine)">Baez</text>
<text class="r" {delay(0.38)} x="44" y="260" font-family="{SANS}" font-size="15.5" fill="{INK_SOFT}">{subtitle}</text>
<g class="f" {delay(0.45)}>
  <line x1="684" y1="194" x2="836" y2="194" stroke="{RULE}" stroke-width="1"/>
  <text x="836" y="216" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.8" fill="{MUTED}">{meta[0]}</text>
  <text x="836" y="238" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.8" fill="{MUTED}">{meta[1]}</text>
  <text x="836" y="260" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.8" fill="{MUTED}">{meta[2]}</text>
</g>
"""
    return svg(
        W,
        h,
        body,
        ["serif", "serif-i", "sans", "mono"],
        f"Salvador Baez — {c['subtitle']}",
        bottom=14.0,
    )


def render_section_title(lang: str, theme: str) -> str:
    c = COPY[lang]
    lead = escape(str(c["section_lead"]))
    ital = escape(str(c["section_italic"]))
    fg = "#e6edf3" if theme == "dark" else INK
    body = (
        f'<text class="r" {delay(0.55)} x="2" y="40" font-family="{SERIF}" font-size="34" fill="{fg}">'
        f'{lead} <tspan font-style="italic">{ital}</tspan></text>'
    )
    return svg(W, 54.0, body, ["serif", "serif-i"], f"{lead} {ital}", bottom=2.0)


def render_project_card(
    pos: int,
    proj: dict[str, str],
    logo_uri: str | None,
) -> str:
    slug = proj["slug"]
    title = escape(proj["title"])
    desc_lines = wrap(proj["desc"], 33)
    meta = escape(proj["meta"])
    color = proj["color"]
    h = 224.0
    d_base = 0.65 + pos * 0.12

    if slug == "dmai":
        logo_svg = (
            '<rect x="22" y="22" width="66" height="66" rx="14" fill="#15171c"/>'
            f'<image x="27" y="27" width="56" height="56" href="{logo_uri}" preserveAspectRatio="xMidYMid meet"/>'
        )
    elif slug == "molino":
        logo_svg = (
            f'<image x="22" y="22" width="66" height="66" href="{logo_uri}" preserveAspectRatio="xMidYMid meet"/>'
        )
    else:
        logo_svg = champagne_icon(22, 22, 66)

    desc_svg = "".join(
        f'<text x="22" y="{150 + i * 20}" font-family="{SANS}" font-size="13.5" fill="{INK_SOFT}">{escape(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    body = f"""
<rect width="{TILE_W:.3f}" height="{h:.0f}" rx="14" fill="{PAPER}"/>
<g class="r" {delay(d_base)}>
  {logo_svg}
  <text class="nu" {delay(d_base + 0.6)} x="263" y="38" text-anchor="end" font-family="{MONO}" font-size="15" fill="{MUTED}">&#8599;</text>
  <rect x="22" y="114" width="8" height="8" rx="2" fill="{color}"/>
  <text x="38" y="124" font-family="{SANS}" font-weight="600" font-size="18" letter-spacing="-0.2" fill="{INK}">{title}</text>
  {desc_svg}
  <text x="22" y="204" font-family="{MONO}" font-size="11" fill="{MUTED}">{meta}</text>
</g>
"""
    return svg(
        TILE_W,
        h,
        body,
        ["sans", "sans-b", "mono"],
        f"{proj['title']}: {proj['desc']}",
        left=4.0 * pos,
        right=8.0 - 4.0 * pos,
        bottom=8.0,
    )


def render_repo_button(pos: int) -> str:
    h = 42.0
    d_base = 0.75 + pos * 0.12
    body = f"""
<rect width="{TILE_W:.3f}" height="{h:.0f}" rx="10" fill="{INK}"/>
<g class="r" {delay(d_base)}>
  <text x="22" y="25.5" font-family="{SANS}" font-weight="600" font-size="13" fill="{PAPER}">Repo</text>
  <text class="n" {delay(d_base + 0.6)} x="263" y="25.5" text-anchor="end" font-family="{MONO}" font-size="14" fill="{PAPER}">&#8594;</text>
</g>
"""
    return svg(
        TILE_W,
        h,
        body,
        ["sans-b", "mono"],
        "Repo",
        left=4.0 * pos,
        right=8.0 - 4.0 * pos,
        bottom=14.0,
    )


def render_stack_bar() -> str:
    h = 84.0
    parts: list[str] = []
    for i, item in enumerate(STACK_ITEMS):
        if i > 0:
            parts.append(f'<tspan fill="{SEP}">  /  </tspan>')
        parts.append(escape(item))
    line_markup = "".join(parts)

    body = f"""
<rect width="{W:.0f}" height="{h:.0f}" rx="14" fill="{PAPER}"/>
<g class="r" {delay(1.05)}>
  <text x="36" y="30" font-family="{MONO}" font-size="10.5" letter-spacing="1.6" fill="{MUTED}">STACK</text>
  <text xml:space="preserve" x="36" y="58" font-family="{SANS}" font-size="14.5" fill="{INK}">{line_markup}</text>
</g>
"""
    return svg(
        W,
        h,
        body,
        ["sans", "mono"],
        "Stack: " + ", ".join(STACK_ITEMS),
        bottom=0.0,
    )


def main() -> None:
    if CARDS_DIR.exists():
        shutil.rmtree(CARDS_DIR)
    CARDS_DIR.mkdir(parents=True, exist_ok=True)

    dmai_uri = encode_logo_png_b64(ASSETS_DIR / "dmai_logo.png", size=144)
    molino_uri = encode_logo_png_b64(ASSETS_DIR / "molino_logo.png", size=144)
    logos: dict[str, str | None] = {
        "dmai": dmai_uri,
        "molino": molino_uri,
        "champagne": None,
    }

    generated: list[Path] = []

    for pos in range(3):
        p = CARDS_DIR / f"repo-btn-{pos}.svg"
        write_svg(p, render_repo_button(pos))
        generated.append(p)

    stack_path = CARDS_DIR / "stack.svg"
    write_svg(stack_path, render_stack_bar())
    generated.append(stack_path)

    for lang in ("es", "en"):
        hero_path = CARDS_DIR / lang / "hero.svg"
        write_svg(hero_path, render_hero(lang))
        generated.append(hero_path)

        for theme in ("dark", "light"):
            title_path = CARDS_DIR / lang / f"title-projects-{theme}.svg"
            write_svg(title_path, render_section_title(lang, theme))
            generated.append(title_path)

        projects = COPY[lang]["projects"]  # type: ignore[assignment]
        for pos, proj in enumerate(projects):  # type: ignore[arg-type]
            slug = proj["slug"]
            p = CARDS_DIR / lang / f"project-{slug}.svg"
            write_svg(p, render_project_card(pos, proj, logos[slug]))
            generated.append(p)

    for p in generated:
        print(f"{p.relative_to(ROOT)} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
