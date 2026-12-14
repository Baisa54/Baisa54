#!/usr/bin/env python3
"""
Render the profile README's cards as adaptive Dark/Light animated SVGs into cards/.

Design: "Editorial Celeste" — matte celeste-slate on GitHub Dark, soft sky-tinted
paper on GitHub Light, embedded SIL OFL fonts (Instrument Serif, Geist, Geist Mono),
and choreographed time-based CSS + SMIL animations inside standalone SVGs.
"""

from __future__ import annotations

import base64
import io
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
FONTS_DIR = ROOT / "fonts"
CARDS_DIR = ROOT / "cards"

# ---- Adaptive Editorial Celeste palette -------------------------------------
THEMES: dict[str, dict[str, object]] = {
    "dark": {
        "surface": "#15202e",
        "ink": "#edf6ff",
        "ink_soft": "#a6bed4",
        "muted": "#6e8aa6",
        "rule": "#243548",
        "sep": "#3a5169",
        "celeste": "#38bdf8",
        "celeste_soft": "#7dd3fc",
        "sheen_color": "#7dd3fc",
        "sheen_opacity": "0.11",
        "title_fg": "#edf6ff",
        "title_italic": "#38bdf8",
        "dmai_tile": "#0d141d",
        "page_bg": "#0d1117",
        "badge_bg": "#38bdf8",
        "badge_fg": "#0b1622",
        "btn_bg": "#38bdf8",
        "btn_fg": "#0b1622",
        "btn_arrow": "#0b1622",
        "btn_sheen": "#ffffff",
        "btn_sheen_opacity": "0.26",
        "proj_colors": {
            "dmai": "#f06553",
            "molino": "#34d399",
            "champagne": "#f5c84c",
        },
    },
    "light": {
        "surface": "#eaf4fc",
        "ink": "#0d1b2a",
        "ink_soft": "#334e68",
        "muted": "#627d98",
        "rule": "#cbe0f2",
        "sep": "#9bb8d3",
        "celeste": "#0284c7",
        "celeste_soft": "#38bdf8",
        "sheen_color": "#ffffff",
        "sheen_opacity": "0.45",
        "title_fg": "#0d1b2a",
        "title_italic": "#0284c7",
        "dmai_tile": "#0f172a",
        "page_bg": "#ffffff",
        "badge_bg": "#0c3554",
        "badge_fg": "#eaf4fc",
        "btn_bg": "#0c3554",
        "btn_fg": "#eaf4fc",
        "btn_arrow": "#7dd3fc",
        "btn_sheen": "#7dd3fc",
        "btn_sheen_opacity": "0.16",
        "proj_colors": {
            "dmai": "#d9483b",
            "molino": "#15803d",
            "champagne": "#ca8a04",
        },
    },
}

W = 880.0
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
@keyframes pop{0%{opacity:0;transform:scale(.6)}70%{opacity:1;transform:scale(1.08)}100%{opacity:1;transform:none}}
@keyframes drawx{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes arrowin{from{opacity:0;transform:translateX(-12px)}to{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(105px)}to{transform:none}}
@keyframes live{0%,100%{opacity:1}50%{opacity:.35}}
@keyframes ring{0%{opacity:.55;transform:scale(.4)}75%,100%{opacity:0;transform:scale(2.4)}}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-2.5px)}}
@keyframes sheen0{0%{transform:translateX(-220px) skewX(-22deg)}24%,100%{transform:translateX(1100px) skewX(-22deg)}}
@keyframes sheen1{0%{transform:translateX(-517.3px) skewX(-22deg)}24%,100%{transform:translateX(802.7px) skewX(-22deg)}}
@keyframes sheen2{0%{transform:translateX(-814.7px) skewX(-22deg)}24%,100%{transform:translateX(505.3px) skewX(-22deg)}}
@keyframes heroSheen{0%{transform:translateX(-340px) skewX(-22deg)}20%,100%{transform:translateX(1120px) skewX(-22deg)}}
@keyframes spinCW{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
@keyframes spinCCW{from{transform:rotate(0deg)}to{transform:rotate(-360deg)}}
@keyframes dashflow{from{stroke-dashoffset:24}to{stroke-dashoffset:0}}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
@keyframes breath{0%,100%{opacity:.55}50%{opacity:1}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(3.5px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(2.5px,-2.5px)}}
@keyframes drop1{
  0%{opacity:0;transform:translate(0,-6px)}
  15%{opacity:1;transform:translate(0,0)}
  40%{transform:translate(-10px,15px)}
  68%{opacity:1;transform:translate(-18px,30px)}
  85%,100%{opacity:0;transform:translate(-18px,36px)}
}
@keyframes drop2{
  0%{opacity:0;transform:translate(0,-6px)}
  15%{opacity:1;transform:translate(0,0)}
  40%{transform:translate(10px,15px)}
  68%{opacity:1;transform:translate(0,30px)}
  85%,100%{opacity:0;transform:translate(0,36px)}
}
@keyframes drop3{
  0%{opacity:0;transform:translate(0,-6px)}
  15%{opacity:1;transform:translate(0,0)}
  40%{transform:translate(10px,15px)}
  68%{opacity:1;transform:translate(18px,30px)}
  85%,100%{opacity:0;transform:translate(18px,36px)}
}
.r{opacity:0;animation:rise .75s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .8s ease-out both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .5s ease-out both}
.dx{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:drawx .8s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .6s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .85s cubic-bezier(.15,.8,.2,1) both}
.live{animation:live 2.4s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 4.8s ease-out infinite}
.fl{transform-box:fill-box;animation:float 4.2s ease-in-out infinite}
.sh0{transform-box:fill-box;animation:sheen0 6.5s linear infinite}
.sh1{transform-box:fill-box;animation:sheen1 6.5s linear infinite}
.sh2{transform-box:fill-box;animation:sheen2 6.5s linear infinite}
.hsh{transform-box:fill-box;animation:heroSheen 8s ease-in-out infinite}
.scw{transform-origin:0 0;animation:spinCW 28s linear infinite}
.sccw{transform-origin:0 0;animation:spinCCW 20s linear infinite}
.df{animation:dashflow 2.2s linear infinite}
.bl{animation:blink 1.15s steps(1) infinite}
.br{animation:breath 3.8s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 2s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 2s ease-in-out infinite}
.d1{opacity:0;animation:drop1 3.6s ease-in infinite}
.d2{opacity:0;animation:drop2 3.6s ease-in infinite}
.d3{opacity:0;animation:drop3 3.6s ease-in infinite}
@media (prefers-reduced-motion:reduce){
  .r,.f,.p,.dx,.ai,.ro,.live,.fl,.scw,.sccw,.df,.bl,.br,.n,.nu{animation:none!important;opacity:1!important;transform:none!important}
  .rg,.sh0,.sh1,.sh2,.hsh,.d1,.d2,.d3{display:none}
}
"""

COPY: dict[str, dict[str, object]] = {
    "es": {
        "eyebrow": "SISTEMAS · UNLU",
        "subtitle": "Backend, sistemas distribuidos, IA y aplicaciones web.",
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
            },
            {
                "slug": "molino",
                "title": "El Molino",
                "desc": "Juego Nine Men's Morris con IA y PvP.",
                "meta": "Java + React  ·  github pages",
            },
            {
                "slug": "champagne",
                "title": "Copas de Champagne",
                "desc": "Tablero de Galton y simulación Monte Carlo.",
                "meta": "Python + Canvas  ·  github pages",
            },
        ],
    },
    "en": {
        "eyebrow": "INFO SYSTEMS · UNLU",
        "subtitle": "Backend, distributed systems, AI, and web applications.",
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
            },
            {
                "slug": "molino",
                "title": "El Molino",
                "desc": "Nine Men's Morris with AI & live PvP.",
                "meta": "Java + React  ·  github pages",
            },
            {
                "slug": "champagne",
                "title": "Champagne Glasses",
                "desc": "Galton Board & Monte Carlo simulation.",
                "meta": "Python + Canvas  ·  github pages",
            },
        ],
    },
}

STACK_ROWS: dict[str, list[tuple[str, list[tuple[str, str, str | None]]]]] = {
    "es": [
        (
            "LENGUAJES",
            [
                ("python", "Python", None),
                ("java", "Java", None),
                ("typescript", "TypeScript", None),
                ("javascript", "JavaScript", None),
                ("php", "PHP", None),
                ("c", "C", None),
                ("cplusplus", "C++", None),
                ("solidity", "Solidity", "ink"),
                ("nvidia", "CUDA", "#76B900"),
            ],
        ),
        (
            "WEB & APIS",
            [
                ("fastapi", "FastAPI", None),
                ("spring", "Spring Boot", None),
                ("react", "React", None),
                ("tailwindcss", "Tailwind CSS", None),
                ("vitejs", "Vite", None),
                ("html5", "HTML5", None),
                ("grpc", "gRPC", None),
                ("ethereum", "Foundry / Web3", "#627EEA"),
            ],
        ),
        (
            "INFRA & DATOS",
            [
                ("postgresql", "PostgreSQL", None),
                ("mysql", "MySQL", None),
                ("rabbitmq", "RabbitMQ", None),
                ("docker", "Docker", None),
                ("kubernetes", "Kubernetes", None),
                ("googlecloud", "Google Cloud / GKE", None),
                ("terraform", "Terraform", None),
                ("nginx", "Nginx", None),
                ("bash", "Bash", None),
                ("git", "Git", None),
            ],
        ),
    ],
    "en": [
        (
            "LANGUAGES",
            [
                ("python", "Python", None),
                ("java", "Java", None),
                ("typescript", "TypeScript", None),
                ("javascript", "JavaScript", None),
                ("php", "PHP", None),
                ("c", "C", None),
                ("cplusplus", "C++", None),
                ("solidity", "Solidity", "ink"),
                ("nvidia", "CUDA", "#76B900"),
            ],
        ),
        (
            "WEB & APIS",
            [
                ("fastapi", "FastAPI", None),
                ("spring", "Spring Boot", None),
                ("react", "React", None),
                ("tailwindcss", "Tailwind CSS", None),
                ("vitejs", "Vite", None),
                ("html5", "HTML5", None),
                ("grpc", "gRPC", None),
                ("ethereum", "Foundry / Web3", "#627EEA"),
            ],
        ),
        (
            "INFRA & DATA",
            [
                ("postgresql", "PostgreSQL", None),
                ("mysql", "MySQL", None),
                ("rabbitmq", "RabbitMQ", None),
                ("docker", "Docker", None),
                ("kubernetes", "Kubernetes", None),
                ("googlecloud", "Google Cloud / GKE", None),
                ("terraform", "Terraform", None),
                ("nginx", "Nginx", None),
                ("bash", "Bash", None),
                ("git", "Git", None),
            ],
        ),
    ],
}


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
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{total_w:.3f}" height="{total_h:.0f}" '
        f'viewBox="0 0 {total_w:.3f} {total_h:.0f}" role="img" aria-label="{safe_label}">'
        f"<title>{safe_label}</title><style>{css}</style>{body}</svg>\n"
    )


def write_svg(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    ET.parse(path)


def encode_logo_png_b64(path: Path, size: int = 192) -> str:
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        contained = ImageOps.contain(rgba, (size, size), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        offset = ((size - contained.width) // 2, (size - contained.height) // 2)
        canvas.paste(contained, offset, contained)
        quantized = canvas.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
        buf = io.BytesIO()
        quantized.save(buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def champagne_icon(x: float, y: float, size: float = 66) -> str:
    scale = size / 64.0
    return (
        f'<g transform="translate({x:.2f} {y:.2f}) scale({scale:.6f})">'
        '<rect width="64" height="64" rx="14" fill="#14161d"/>'
        '<polygon points="32,12 37,21 27,21" fill="#e5c158"/>'
        '<polygon points="22,27 27,36 17,36" fill="#e5c158"/>'
        '<polygon points="42,27 47,36 37,36" fill="#e5c158"/>'
        '<polygon points="14,42 19,51 9,51" fill="#f7de8a"/>'
        '<polygon points="32,42 37,51 27,51" fill="#e08a44"/>'
        '<polygon points="50,42 55,51 45,51" fill="#f7de8a"/>'
        '<circle class="d1" style="animation-delay:0.2s" cx="32" cy="10" r="2.4" fill="#f7de8a"/>'
        '<circle class="d2" style="animation-delay:1.4s" cx="32" cy="10" r="2.4" fill="#f5c84c"/>'
        '<circle class="d3" style="animation-delay:2.6s" cx="32" cy="10" r="2.4" fill="#f7de8a"/>'
        "</g>"
    )


def render_hero(lang: str, t: dict[str, object]) -> str:
    c = COPY[lang]
    eyebrow = escape(str(c["eyebrow"]))
    subtitle = escape(str(c["subtitle"]))
    meta = [escape(m) for m in c["meta"]]  # type: ignore[attr-defined]
    h = 286.0

    surface = str(t["surface"])
    ink = str(t["ink"])
    ink_soft = str(t["ink_soft"])
    muted = str(t["muted"])
    rule = str(t["rule"])
    celeste = str(t["celeste"])
    celeste_soft = str(t["celeste_soft"])
    sheen_color = str(t["sheen_color"])
    hero_sheen_opacity = f"{float(str(t['sheen_opacity'])) * 0.75:.3f}"

    body = f"""
<defs>
  <clipPath id="heroClip"><rect width="{W:.0f}" height="{h:.0f}" rx="14"/></clipPath>
  <clipPath id="slot1"><rect x="30" y="54" width="460" height="104"/></clipPath>
  <clipPath id="slot2"><rect x="30" y="138" width="460" height="100"/></clipPath>
  <linearGradient id="heroSheen" x1="0" x2="1">
    <stop offset="0" stop-color="{sheen_color}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{sheen_color}" stop-opacity="{hero_sheen_opacity}"/>
    <stop offset="1" stop-color="{sheen_color}" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="topBarGrad" gradientUnits="userSpaceOnUse" x1="44" y1="0" x2="132" y2="0">
    <stop offset="0" stop-color="{celeste}"/>
    <stop offset=".42" stop-color="{celeste}"/>
    <stop offset=".5" stop-color="{celeste_soft}"/>
    <stop offset=".58" stop-color="{celeste}"/>
    <stop offset="1" stop-color="{celeste}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-88 0;88 0;88 0"
      keyTimes="0;.45;1" dur="5s" begin="0.8s" repeatCount="indefinite"/>
  </linearGradient>
  <linearGradient id="shineTop" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{ink}"/><stop offset=".42" stop-color="{ink}"/>
    <stop offset=".5" stop-color="{celeste}"/><stop offset=".58" stop-color="{ink}"/>
    <stop offset="1" stop-color="{ink}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="6.5s" begin="1.0s" repeatCount="indefinite"/>
  </linearGradient>
  <linearGradient id="shineBot" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{ink}"/><stop offset=".42" stop-color="{ink}"/>
    <stop offset=".5" stop-color="{celeste}"/><stop offset=".58" stop-color="{ink}"/>
    <stop offset="1" stop-color="{ink}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="6.5s" begin="1.8s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<g clip-path="url(#heroClip)">
  <rect width="{W:.0f}" height="{h:.0f}" fill="{surface}"/>
  <rect class="hsh" {delay(2.4)} x="0" y="-20" width="180" height="{h + 40:.0f}" fill="url(#heroSheen)" transform="translate(-340 0)"/>
</g>
<rect class="dx" {delay(0.05)} x="44" y="16" width="88" height="2" rx="1" fill="url(#topBarGrad)"/>
<g class="f" {delay(0.0)}>
  <rect class="live" x="44" y="33" width="8" height="8" rx="2" fill="{celeste}"/>
  <text x="60" y="41" font-family="{MONO}" font-size="11.5" letter-spacing="1.2" fill="{muted}">{eyebrow}<tspan class="bl" fill="{celeste}">_</tspan></text>
  <text x="814" y="41" text-anchor="end" font-family="{MONO}" font-size="11.5" letter-spacing="1.2" fill="{muted}">BAISA54</text>
  <circle class="rg" cx="830" cy="37" r="4" fill="none" stroke="{celeste}" stroke-width="1.4"/>
  <circle class="live" cx="830" cy="37" r="3" fill="{celeste}"/>
</g>
<g clip-path="url(#slot1)">
  <text class="ro" {delay(0.08)} x="40" y="144" font-family="{SERIF}" font-size="96" letter-spacing="-2.2" fill="url(#shineTop)">Salvador</text>
</g>
<g clip-path="url(#slot2)">
  <text class="ro" {delay(0.22)} x="40" y="224" font-family="{SERIF}" font-style="italic" font-size="96" letter-spacing="-2.2" fill="url(#shineBot)">Baez</text>
</g>
<rect class="dx" {delay(0.55)} x="42" y="236" width="156" height="1.5" rx="0.75" fill="{celeste}" opacity="0.75"/>
<text class="r" {delay(0.42)} x="44" y="264" font-family="{SANS}" font-size="15.5" fill="{ink_soft}">{subtitle}</text>
<g class="f" {delay(0.35)}>
  <g transform="translate(724 118)">
    <line class="df" x1="-52.5" y1="-12.8" x2="-82" y2="-20" stroke="{celeste}" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="3 5"/>
    <circle class="live" style="animation-delay:0.2s" cx="-82" cy="-20" r="2.5" fill="{celeste}"/>
    <line class="df" style="animation-delay:-0.7s" x1="-49.8" y1="20.8" x2="-72" y2="30" stroke="{celeste}" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="3 5"/>
    <circle class="live" style="animation-delay:1.0s" cx="-72" cy="30" r="2.5" fill="{celeste}"/>
    <line class="df" style="animation-delay:-1.4s" x1="53.8" y1="-4.1" x2="78" y2="-6" stroke="{celeste}" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="3 5"/>
    <circle class="live" style="animation-delay:1.7s" cx="78" cy="-6" r="2.5" fill="{celeste}"/>
    <g class="scw">
      <circle cx="0" cy="0" r="54" fill="none" stroke="{rule}" stroke-width="1.1" stroke-dasharray="4 6"/>
      <circle cx="54" cy="0" r="3" fill="{celeste}"/>
    </g>
    <g class="sccw">
      <circle cx="0" cy="0" r="36" fill="none" stroke="{celeste}" stroke-opacity="0.38" stroke-width="1" stroke-dasharray="16 10 4 10"/>
      <circle cx="-36" cy="0" r="2.2" fill="{celeste_soft}"/>
    </g>
    <g class="br">
      <polygon points="0,-20 17.3,-10 17.3,10 0,20 -17.3,10 -17.3,-10" fill="none" stroke="{celeste}" stroke-width="1.1"/>
      <polygon points="0,-11 9.5,5.5 -9.5,5.5" fill="none" stroke="{celeste_soft}" stroke-width="0.9"/>
      <line x1="0" y1="-11" x2="0" y2="-20" stroke="{celeste}" stroke-opacity="0.55" stroke-width="0.8"/>
      <line x1="9.5" y1="5.5" x2="17.3" y2="10" stroke="{celeste}" stroke-opacity="0.55" stroke-width="0.8"/>
      <line x1="-9.5" y1="5.5" x2="-17.3" y2="10" stroke="{celeste}" stroke-opacity="0.55" stroke-width="0.8"/>
      <circle cx="0" cy="0" r="2.2" fill="{celeste}"/>
    </g>
  </g>
</g>
<g class="f" {delay(0.45)}>
  <line class="dx" {delay(0.45)} x1="684" y1="194" x2="836" y2="194" stroke="{rule}" stroke-width="1"/>
  <text x="836" y="216" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.8" fill="{muted}">{meta[0]}</text>
  <text x="836" y="238" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.8" fill="{muted}">{meta[1]}</text>
  <text x="836" y="260" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="0.8" fill="{muted}">{meta[2]}</text>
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


def render_section_title(lang: str, t: dict[str, object]) -> str:
    c = COPY[lang]
    lead = escape(str(c["section_lead"]))
    ital = escape(str(c["section_italic"]))
    fg = str(t["title_fg"])
    ital_fg = str(t["title_italic"])
    body = (
        f'<text class="r" {delay(0.55)} x="2" y="40" font-family="{SERIF}" font-size="34" fill="{fg}">'
        f'{lead} <tspan font-style="italic" fill="{ital_fg}">{ital}</tspan></text>'
    )
    return svg(W, 54.0, body, ["serif", "serif-i"], f"{lead} {ital}", bottom=2.0)


def render_project_card(
    pos: int,
    proj: dict[str, str],
    logo_uri: str | None,
    t: dict[str, object],
) -> str:
    slug = proj["slug"]
    title = escape(proj["title"])
    proj_colors = t["proj_colors"]  # type: ignore[assignment]
    color = str(proj_colors[slug])  # type: ignore[index]

    surface = str(t["surface"])
    ink = str(t["ink"])
    celeste = str(t["celeste"])
    sheen_color = str(t["sheen_color"])
    sheen_opacity = str(t["sheen_opacity"])
    dmai_tile = str(t["dmai_tile"])
    page_bg = str(t["page_bg"])
    badge_bg = str(t["badge_bg"])
    badge_fg = str(t["badge_fg"])

    top_pad = 14.0
    card_h = 204.0
    total_h = top_pad + card_h  # 218.0
    d_base = 0.65 + pos * 0.12
    sheen_x0 = -220.0 - pos * 297.333
    float_delay = pos * 0.6

    if slug == "dmai":
        logo_inner = (
            f'<rect x="90.67" y="42" width="104" height="104" rx="22" fill="{dmai_tile}"/>'
            f'<image x="96.67" y="48" width="92" height="92" href="{logo_uri}" preserveAspectRatio="xMidYMid meet"/>'
        )
    elif slug == "molino":
        logo_inner = (
            f'<image x="90.67" y="42" width="104" height="104" href="{logo_uri}" preserveAspectRatio="xMidYMid meet"/>'
        )
    else:
        logo_inner = champagne_icon(90.67, 42, 104)

    badge_svg = ""
    if slug == "dmai":
        badge_svg = (
            f'<g class="p" {delay(d_base + 0.12)}>'
            f'<rect x="90.67" y="2" width="104" height="24" rx="12" fill="{badge_bg}" stroke="{page_bg}" stroke-width="2.5"/>'
            f'<text x="142.67" y="17.5" text-anchor="middle" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.1" fill="{badge_fg}">CACIC 2026</text>'
            "</g>"
        )

    body = f"""
<defs>
  <clipPath id="cardClip"><rect x="0" y="14" width="{TILE_W:.3f}" height="{card_h:.0f}" rx="14"/></clipPath>
  <linearGradient id="sheenGrad" x1="0" x2="1">
    <stop offset="0" stop-color="{sheen_color}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{sheen_color}" stop-opacity="{sheen_opacity}"/>
    <stop offset="1" stop-color="{sheen_color}" stop-opacity="0"/>
  </linearGradient>
</defs>
<g clip-path="url(#cardClip)">
  <rect x="0" y="14" width="{TILE_W:.3f}" height="{card_h:.0f}" fill="{surface}"/>
  <rect class="sh{pos}" style="animation-delay:1.80s" x="0" y="0" width="110" height="232" fill="url(#sheenGrad)" transform="translate({sheen_x0:.1f} 0)"/>
</g>
{badge_svg}
<g class="r" {delay(d_base)}>
  <g class="fl" style="animation-delay:{float_delay:.2f}s">
    {logo_inner}
  </g>
  <text class="nu" {delay(d_base + 0.6)} x="263" y="42" text-anchor="end" font-family="{MONO}" font-size="15" fill="{celeste}">&#8599;</text>
  <text x="142.67" y="180" text-anchor="middle" font-family="{SANS}" font-weight="600" font-size="21" letter-spacing="-0.3" fill="{ink}">{title}</text>
  <rect class="dx" {delay(d_base + 0.18)} x="128.67" y="193" width="28" height="3" rx="1.5" fill="{color}"/>
</g>
"""
    return svg(
        TILE_W,
        total_h,
        body,
        ["sans-b", "mono"],
        f"{proj['title']}",
        left=4.0 * pos,
        right=8.0 - 4.0 * pos,
        bottom=8.0,
    )


def render_repo_button(pos: int, t: dict[str, object]) -> str:
    h = 42.0
    d_base = 0.75 + pos * 0.12
    sheen_x0 = -220.0 - pos * 297.333

    btn_bg = str(t["btn_bg"])
    btn_fg = str(t["btn_fg"])
    btn_arrow = str(t["btn_arrow"])
    btn_sheen = str(t["btn_sheen"])
    btn_sheen_opacity = str(t["btn_sheen_opacity"])

    body = f"""
<defs>
  <clipPath id="btnClip"><rect width="{TILE_W:.3f}" height="{h:.0f}" rx="10"/></clipPath>
  <linearGradient id="btnSheen" x1="0" x2="1">
    <stop offset="0" stop-color="{btn_sheen}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{btn_sheen}" stop-opacity="{btn_sheen_opacity}"/>
    <stop offset="1" stop-color="{btn_sheen}" stop-opacity="0"/>
  </linearGradient>
</defs>
<g clip-path="url(#btnClip)">
  <rect width="{TILE_W:.3f}" height="{h:.0f}" fill="{btn_bg}"/>
  <rect class="sh{pos}" style="animation-delay:1.91s" x="0" y="-10" width="90" height="{h + 20:.0f}" fill="url(#btnSheen)" transform="translate({sheen_x0:.1f} 0)"/>
</g>
<g class="r" {delay(d_base)}>
  <text x="22" y="25.5" font-family="{SANS}" font-weight="600" font-size="13" fill="{btn_fg}">Repo</text>
  <g class="ai" {delay(d_base + 0.25)}>
    <text class="n" {delay(d_base + 0.6)} x="263" y="25.5" text-anchor="end" font-family="{MONO}" font-size="14" fill="{btn_arrow}">&#8594;</text>
  </g>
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


def inline_svg_icon(
    slug: str,
    x: int,
    y: int,
    size: int,
    prefix: str,
    tint: str | None = None,
    title: str = "",
) -> str:
    """Embed a local SVG icon cleanly at (x, y) with prefixed IDs to prevent collisions."""
    raw = (ICONS_DIR / f"{slug}.svg").read_text(encoding="utf-8")
    raw = re.sub(r"<\?xml[^>]*\?>", "", raw)
    raw = re.sub(r"<!DOCTYPE[^>]*>", "", raw)
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)

    m = re.search(r"<svg\b([^>]*)>(.*)</svg>", raw, flags=re.S)
    if not m:
        raise ValueError(f"Invalid SVG icon: {slug}")
    attrs, inner = m.group(1), m.group(2)

    vb_match = re.search(r'viewBox="([^"]+)"', attrs)
    vb = vb_match.group(1) if vb_match else "0 0 128 128"

    inner = re.sub(r"<title>.*?</title>", "", inner, flags=re.S).strip()
    inner = inner.replace("xlink:href=", "href=")

    ids = re.findall(r'\bid="([^"]+)"', inner)
    for old_id in sorted(set(ids), key=len, reverse=True):
        new_id = f"{prefix}_{old_id}"
        inner = inner.replace(f'id="{old_id}"', f'id="{new_id}"')
        inner = inner.replace(f"url(#{old_id})", f"url(#{new_id})")
        inner = inner.replace(f'href="#{old_id}"', f'href="#{new_id}"')

    fill_attr = f' fill="{tint}"' if tint else ""
    title_tag = f"<title>{escape(title)}</title>" if title else ""
    return (
        f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{vb}" '
        f'overflow="visible"{fill_attr}>{title_tag}{inner}</svg>'
    )


def render_stack_bar(lang: str, t: dict[str, object]) -> str:
    h = 220.0
    surface = str(t["surface"])
    ink = str(t["ink"])
    muted = str(t["muted"])
    rule = str(t["rule"])
    celeste = str(t["celeste"])
    celeste_soft = str(t["celeste_soft"])

    rows = STACK_ROWS[lang]
    y_icons = (57, 115, 173)
    y_labels = (77, 135, 193)
    divider_ys = (102, 160)

    rows_svg: list[str] = []
    icon_idx = 0
    for r_idx, ((label, items), y_icon, y_lbl) in enumerate(zip(rows, y_icons, y_labels)):
        rows_svg.append(
            f'<text class="f" {delay(0.94 + r_idx * 0.08)} x="36" y="{y_lbl}" font-family="{MONO}" '
            f'font-size="10.5" letter-spacing="1.2" fill="{celeste}">{escape(label)}</text>'
        )
        for j, (slug, display_name, tint_spec) in enumerate(items):
            tint = ink if tint_spec == "ink" else tint_spec
            ix = 172 + j * 60
            icon_markup = inline_svg_icon(
                slug=slug,
                x=ix,
                y=y_icon,
                size=32,
                prefix=f"ic{icon_idx}",
                tint=tint,
                title=display_name,
            )
            rows_svg.append(
                f'<g class="p" style="animation-delay:{0.96 + icon_idx * 0.035:.2f}s">{icon_markup}</g>'
            )
            icon_idx += 1

    dividers_svg = "".join(
        f'<line class="dx" {delay(0.98 + idx * 0.06)} x1="36" y1="{dy}" x2="844" y2="{dy}" stroke="{rule}" stroke-width="1"/>'
        for idx, dy in enumerate(divider_ys)
    )

    all_items = [display_name for _, items in rows for _, display_name, _ in items]
    body = f"""
<defs>
  <clipPath id="stackClip"><rect width="{W:.0f}" height="{h:.0f}" rx="14"/></clipPath>
  <linearGradient id="stackShimmer" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="880" y2="0">
    <stop offset="0" stop-color="{celeste}" stop-opacity="0"/>
    <stop offset=".42" stop-color="{celeste}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{celeste_soft}" stop-opacity="0.85"/>
    <stop offset=".58" stop-color="{celeste}" stop-opacity="0"/>
    <stop offset="1" stop-color="{celeste}" stop-opacity="0"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-880 0;880 0;880 0"
      keyTimes="0;.42;1" dur="8s" begin="1.8s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<g clip-path="url(#stackClip)">
  <rect width="{W:.0f}" height="{h:.0f}" fill="{surface}"/>
  <rect x="0" y="0" width="{W:.0f}" height="2" fill="url(#stackShimmer)"/>
</g>
<g class="r" {delay(0.92)}>
  <rect class="live" x="36" y="23" width="6" height="6" rx="1.5" fill="{celeste}"/>
  <text x="50" y="30" font-family="{MONO}" font-size="10.5" letter-spacing="1.6" fill="{muted}">STACK</text>
  <text x="844" y="30" text-anchor="end" font-family="{MONO}" font-size="10" letter-spacing="0.6" fill="{muted}">cerberus-paw · hydra-sip · chimera-sdypp</text>
  <line class="dx" {delay(0.96)} x1="36" y1="44" x2="844" y2="44" stroke="{rule}" stroke-width="1"/>
  {dividers_svg}
  {''.join(rows_svg)}
</g>
"""
    return svg(
        W,
        h,
        body,
        ["mono"],
        "Stack: " + ", ".join(all_items),
        bottom=0.0,
    )


def main() -> None:
    if CARDS_DIR.exists():
        shutil.rmtree(CARDS_DIR)
    CARDS_DIR.mkdir(parents=True, exist_ok=True)

    dmai_uri = encode_logo_png_b64(ASSETS_DIR / "dmai_logo.png", size=192)
    molino_uri = encode_logo_png_b64(ASSETS_DIR / "molino_logo.png", size=192)
    logos: dict[str, str | None] = {
        "dmai": dmai_uri,
        "molino": molino_uri,
        "champagne": None,
    }

    generated: list[Path] = []

    for theme, t in THEMES.items():
        for pos in range(3):
            p = CARDS_DIR / f"repo-btn-{pos}-{theme}.svg"
            write_svg(p, render_repo_button(pos, t))
            generated.append(p)

        for lang in ("es", "en"):
            hero_path = CARDS_DIR / lang / f"hero-{theme}.svg"
            write_svg(hero_path, render_hero(lang, t))
            generated.append(hero_path)

            title_path = CARDS_DIR / lang / f"title-projects-{theme}.svg"
            write_svg(title_path, render_section_title(lang, t))
            generated.append(title_path)

            projects = COPY[lang]["projects"]  # type: ignore[assignment]
            for pos, proj in enumerate(projects):  # type: ignore[arg-type]
                slug = proj["slug"]
                p = CARDS_DIR / lang / f"project-{slug}-{theme}.svg"
                write_svg(p, render_project_card(pos, proj, logos[slug], t))
                generated.append(p)

            stack_path = CARDS_DIR / lang / f"stack-{theme}.svg"
            write_svg(stack_path, render_stack_bar(lang, t))
            generated.append(stack_path)

    for p in generated:
        print(f"{p.relative_to(ROOT)} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
