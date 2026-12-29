#!/usr/bin/env python3
"""Generate Essam Gouda's GitHub profile README and day/night visual assets from egouda.xyz.

Sources (read from --source, a checkout of essamgouda97/egoudaxyz):
  src/site.json          intro, groups, projects, ASCII icons
  tools/scenes.py        day(), night(), meadow() ASCII art
  posts/<slug>/en.md     blog posts (and ar.md if present)
  site/fonts/*.woff2     Doto, Departure Mono, Reem Kufi

Usage:
  python3 tools/generate.py --source ~/deploy/egouda-site
  python3 tools/generate.py --source ~/deploy/egouda-site --social-cards
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ICONS_DIR = ASSETS / "icons"
SOCIAL_DIR = ROOT / "social-cards"

ORIGIN = "https://egouda.xyz"
EMAIL = "egouda@bokralabs.com"
BOKRALABS_URL = "https://github.com/bokralabs"
SITE_REPO_URL = "https://github.com/essamgouda97/egoudaxyz"

# Optional public GitHub source links matched by project English name.
# Keep strictly public repositories only (see egouda-site AGENTS.md).
PUBLIC_SOURCES: dict[str, list[tuple[str, str]]] = {
    "Estimation Arena": [("[source]", "https://github.com/bokralabs/estimation-arena")],
    "Mizan": [
        ("[source]", "https://github.com/bokralabs/mizan"),
        ("[lean law]", "https://github.com/essamgouda97/lean-egyptian-law"),
    ],
}

# Exact palettes from egouda.xyz src/page.css
DAY_PALETTE = {
    "bg": (236, 239, 227),       # #ecefe3
    "border": (188, 199, 174),   # #bcc7ae
    "title": (31, 53, 41),       # #1f3529
    "soft": (75, 103, 70),       # #4b6746
    "mark": (47, 90, 58),        # #2f5a3a
    "s": (196, 122, 12),         # #c47a0c  sun
    "f": (163, 179, 148),        # #a3b394  far ridge
    "m": (108, 140, 102),        # #6c8c66  mid ridge & pines
    "n": (47, 90, 58),           # #2f5a3a  near ridge
    "p": (47, 90, 58),           # #2f5a3a  near pines
    "h": (31, 53, 41),           # #1f3529  hut
    "q": (47, 90, 58),           # #2f5a3a  meadow grass
    "k": (196, 122, 12),         # #c47a0c  meadow flowers
    "u": (138, 90, 60),          # #8a5a3c  meadow mushrooms
    "": (108, 140, 102),
}

NIGHT_PALETTE = {
    "bg": (18, 26, 51),          # #121a33
    "border": (44, 55, 98),      # #2c3762
    "title": (236, 231, 207),    # #ece7cf
    "soft": (154, 161, 194),     # #9aa1c2
    "mark": (134, 179, 148),     # #86b394
    "o": (236, 231, 207),        # #ece7cf  moon
    "t": (170, 177, 214),        # #aab1d6  stars
    "w": (38, 50, 90),           # #26325a  trees
    "g": (52, 68, 110),          # #34446e  meadow ground
    "r": (79, 122, 104),         # #4f7a68  reeds
    "c": (217, 220, 232),        # #d9dce8  cabin
    "l": (242, 193, 78),         # #f2c14e  cabin lamp
    "y": (242, 193, 78),         # #f2c14e  fireflies
    "q": (134, 179, 148),        # #86b394  meadow grass
    "k": (242, 193, 78),         # #f2c14e  meadow flowers
    "u": (184, 166, 220),        # #b8a6dc  meadow mushrooms
    "": (140, 147, 180),
}

MONTHS = (
    "January February March April May June July August September October November December"
).split()


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def parse_spans(markup: str) -> list[tuple[int, int, str, str]]:
    """Return list of (col, row, char, cls) for every non-space cell in scenes.py HTML."""
    cells: list[tuple[int, int, str, str]] = []
    col, row = 0, 0
    for cls, inner, plain in re.findall(r"<i class=(\w+)>(.*?)</i>|([^<]+)", markup, re.S):
        text = html.unescape(inner if cls else plain)
        key = cls[:1] if cls else ""
        for ch in text:
            if ch == "\n":
                row += 1
                col = 0
                continue
            if ch != " ":
                cells.append((col, row, ch, key))
            col += 1
    return cells


def rounded_border(img: Image.Image, border_color: tuple[int, int, int], radius: int = 16) -> Image.Image:
    """Apply clean rounded corners and a subtle 2px border so the banner sits cleanly on GitHub."""
    w, h = img.size
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    out.paste(img.convert("RGBA"), (0, 0), mask)
    bd = ImageDraw.Draw(out)
    bd.rounded_rectangle([1, 1, w - 2, h - 2], radius=radius, outline=border_color + (255,), width=2)
    return out


def render_hero(
    mode: str,
    scene_markup: str,
    fonts_dir: Path,
    out_path: Path,
) -> None:
    """Render 1600x540 (2x retina) day or night hero banner matching egouda.xyz."""
    w, h = 1600, 540
    pal = DAY_PALETTE if mode == "day" else NIGHT_PALETTE
    img = Image.new("RGBA", (w, h), pal["bg"] + (255,))
    draw = ImageDraw.Draw(img)

    # 100 columns x 26 rows across the banner width
    cell_w, cell_h = 15.6, 20.0
    x0 = (w - cell_w * 100) / 2
    y0 = h - cell_h * 26 - 6

    mono = ImageFont.truetype(str(fonts_dir / "departure-mono.woff2"), 24)
    doto = ImageFont.truetype(str(fonts_dir / "doto.woff2"), 88)
    doto.set_variation_by_axes([900])
    reem = ImageFont.truetype(
        str(fonts_dir / "reem-kufi-arabic.woff2"), 42, layout_engine=ImageFont.Layout.RAQM
    )
    reem.set_variation_by_axes([700])
    small = ImageFont.truetype(str(fonts_dir / "departure-mono.woff2"), 24)

    # Place typography in the open sky opposite the sun (day) or moon (night)
    if mode == "day":
        tx = 64
        ty_tag = 34
        ty_name = 68
        ty_ar = 166
        align_right = False
    else:
        tx = w - 68
        ty_tag = 34
        ty_name = 68
        ty_ar = 166
        align_right = True

    tag_text = "egouda.xyz / canada"
    name_text = "Essam Gouda"
    ar_text = "عصام جودة"

    if align_right:
        b_tag = draw.textbbox((tx, ty_tag), tag_text, font=small, anchor="ra")
        b_name = draw.textbbox((tx, ty_name), name_text, font=doto, anchor="ra")
        b_ar = draw.textbbox((tx, ty_ar), ar_text, font=reem, anchor="ra", direction="rtl", language="ar")
    else:
        b_tag = draw.textbbox((tx, ty_tag), tag_text, font=small)
        b_name = draw.textbbox((tx, ty_name), name_text, font=doto)
        b_ar = draw.textbbox((tx, ty_ar), ar_text, font=reem, direction="rtl", language="ar")

    clear_x0 = min(b_tag[0], b_name[0], b_ar[0]) - 28
    clear_y0 = min(b_tag[1], b_name[1], b_ar[1]) - 18
    clear_x1 = max(b_tag[2], b_name[2], b_ar[2]) + 28
    clear_y1 = max(b_tag[3], b_name[3], b_ar[3]) + 22

    # Subtle glow layer for night cabin lamp & fireflies
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)

    for col, row, ch, cls in parse_spans(scene_markup):
        px = x0 + col * cell_w
        py = y0 + row * cell_h
        # Keep the typography block airy and readable (leave ridges/pines below untouched)
        if clear_x0 <= px <= clear_x1 and clear_y0 <= py <= clear_y1:
            continue
        color = pal.get(cls, pal[""])
        if mode == "night" and cls in ("l", "y"):
            glow_draw.text((px, py), ch, font=mono, fill=color + (210,))
        draw.text((px, py), ch, font=mono, fill=color + (255,))

    if mode == "night":
        glow = glow.filter(ImageFilter.GaussianBlur(radius=6))
        img = Image.alpha_composite(img, glow)
        draw = ImageDraw.Draw(img)
        # Re-stamp sharp lamp & firefly glyphs over glow
        for col, row, ch, cls in parse_spans(scene_markup):
            if cls in ("l", "y"):
                px = x0 + col * cell_w
                py = y0 + row * cell_h
                if clear_x0 <= px <= clear_x1 and clear_y0 <= py <= clear_y1:
                    continue
                draw.text((px, py), ch, font=mono, fill=pal[cls] + (255,))

    if align_right:
        draw.text((tx, ty_tag), tag_text, font=small, fill=pal["soft"] + (255,), anchor="ra")
        draw.text((tx, ty_name), name_text, font=doto, fill=pal["title"] + (255,), anchor="ra")
        draw.text(
            (tx, ty_ar),
            ar_text,
            font=reem,
            fill=pal["mark"] + (255,),
            anchor="ra",
            direction="rtl",
            language="ar",
        )
    else:
        draw.text((tx, ty_tag), tag_text, font=small, fill=pal["soft"] + (255,))
        draw.text((tx, ty_name), name_text, font=doto, fill=pal["title"] + (255,))
        draw.text(
            (tx, ty_ar),
            ar_text,
            font=reem,
            fill=pal["mark"] + (255,),
            direction="rtl",
            language="ar",
        )

    final = rounded_border(img, pal["border"], radius=16)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final.save(out_path, optimize=True)


def render_meadow(mode: str, meadow_markup: str, fonts_dir: Path, out_path: Path) -> None:
    """Render transparent 1600x132 meadow footer strip matching egouda.xyz."""
    w, h = 1600, 132
    pal = DAY_PALETTE if mode == "day" else NIGHT_PALETTE
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    mono = ImageFont.truetype(str(fonts_dir / "departure-mono.woff2"), 24)
    cell_w, cell_h = 15.6, 24.0
    x0 = (w - cell_w * 100) / 2
    y0 = 6

    for col, row, ch, cls in parse_spans(meadow_markup):
        color = pal.get(cls, pal[""])
        draw.text((x0 + col * cell_w, y0 + row * cell_h), ch, font=mono, fill=color + (255,))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, optimize=True)


def render_icon(ascii_art: str, mode: str, fonts_dir: Path, out_path: Path) -> None:
    """Render crisp 2x transparent PNG of a 10x5 ASCII project icon in Departure Mono."""
    w, h = 160, 108
    pal = DAY_PALETTE if mode == "day" else NIGHT_PALETTE
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    mono = ImageFont.truetype(str(fonts_dir / "departure-mono.woff2"), 22)
    lines = ascii_art.split("\n")
    max_cols = max((len(line) for line in lines), default=1)
    cell_w = mono.getlength("M")
    line_h = 20
    total_w = max_cols * cell_w
    total_h = len(lines) * line_h
    x0 = (w - total_w) / 2
    y0 = (h - total_h) / 2

    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            if ch != " ":
                draw.text((x0 + c * cell_w, y0 + r * line_h), ch, font=mono, fill=pal["mark"] + (255,))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, optimize=True)


def render_social_card(
    tag: str,
    title: str,
    subtitle: str,
    meadow_markup: str,
    fonts_dir: Path,
    out_path: Path,
    icon: str | None = None,
    ar_title: str | None = None,
) -> None:
    """Render a 1280x640 GitHub repository social preview PNG in egouda.xyz's night style."""
    w, h = 1280, 640
    pal = NIGHT_PALETTE
    img = Image.new("RGB", (w, h), pal["bg"])
    draw = ImageDraw.Draw(img)

    mono = ImageFont.truetype(str(fonts_dir / "departure-mono.woff2"), 22)
    small = ImageFont.truetype(str(fonts_dir / "departure-mono.woff2"), 28)
    sub_font = ImageFont.truetype(str(fonts_dir / "plex-mono-400.woff2"), 26)
    doto = ImageFont.truetype(str(fonts_dir / "doto.woff2"), 84)
    doto.set_variation_by_axes([900])
    reem = ImageFont.truetype(
        str(fonts_dir / "reem-kufi-arabic.woff2"), 52, layout_engine=ImageFont.Layout.RAQM
    )
    reem.set_variation_by_axes([700])

    # Meadow strip along the bottom
    cell_w, cell_h = mono.getlength("M"), 26
    x0 = (w - cell_w * 100) / 2
    y0 = h - cell_h * 5 - 18
    for col, row, ch, cls in parse_spans(meadow_markup):
        draw.text((x0 + col * cell_w, y0 + row * cell_h), ch, font=mono, fill=pal.get(cls, pal[""]))

    # Top-left tag
    draw.text((80, 64), tag, font=small, fill=pal["soft"])

    # Top-right ASCII ornament (project icon or crescent moon)
    ornament = (icon or " .-.\n(  (\n '-'").split("\n")
    orn_x = w - 230 if icon else w - 165
    orn_color = pal["mark"] if icon else pal["title"]
    for i, row_text in enumerate(ornament):
        draw.text((orn_x, 62 + i * 24), row_text, font=mono, fill=orn_color)

    # Wrapped Doto title (ASCII subset)
    max_title_w = w - (330 if icon else 240)
    lines, cur = [], ""
    for word in title.split():
        trial = f"{cur} {word}".strip()
        if doto.getlength(trial) > max_title_w and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    lines = lines[:2]

    y = 132
    for line in lines:
        draw.text((80, y), line, font=doto, fill=pal["title"])
        y += 96

    if ar_title:
        draw.text(
            (80, y - 6),
            ar_title,
            font=reem,
            fill=pal["mark"],
            direction="rtl",
            language="ar",
        )
        y += 66

    # Wrapped Plex Mono subtitle (ASCII subset)
    clean_sub = subtitle.replace("—", "-").replace("–", "-").replace("’", "'")
    sub_lines, cur = [], ""
    for word in clean_sub.split():
        trial = f"{cur} {word}".strip()
        if sub_font.getlength(trial) > w - 160 and cur:
            sub_lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        sub_lines.append(cur)
    y += 14
    for line in sub_lines[:2]:
        draw.text((80, y), line, font=sub_font, fill=pal["soft"])
        y += 38

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, optimize=True)


def parse_front_matter(text: str) -> dict[str, str | bool]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return {}
    meta: dict[str, str | bool] = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v in ("true", "false"):
            meta[k] = v == "true"
        elif (v.startswith("'") and v.endswith("'")) or (v.startswith('"') and v.endswith('"')):
            meta[k] = v[1:-1]
        else:
            meta[k] = v
    return meta


def read_posts(posts_dir: Path) -> list[dict]:
    posts = []
    if not posts_dir.exists():
        return posts
    for folder in sorted(p for p in posts_dir.iterdir() if p.is_dir()):
        versions = {}
        for lang in ("en", "ar"):
            src = folder / f"{lang}.md"
            if not src.exists():
                continue
            meta = parse_front_matter(src.read_text(encoding="utf-8"))
            if meta.get("draft") is True:
                continue
            if meta.get("title") and meta.get("date"):
                versions[lang] = meta
        if not versions:
            continue
        if any(v.get("unlisted") is True for v in versions.values()):
            continue
        primary = versions.get("en") or versions["ar"]
        posts.append(
            {
                "slug": folder.name,
                "date": str(primary["date"]),
                "versions": versions,
            }
        )
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    return posts


def nice_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def picture_tag(light: str, dark: str, alt: str, width: int | None = None) -> str:
    w_attr = f' width="{width}"' if width else ""
    alt_esc = html.escape(alt, quote=True)
    return (
        "<picture>"
        f'<source media="(prefers-color-scheme: dark)" srcset="{dark}">'
        f'<source media="(prefers-color-scheme: light)" srcset="{light}">'
        f'<img alt="{alt_esc}" src="{light}"{w_attr}>'
        "</picture>"
    )


def build_readme(site: dict, posts: list[dict]) -> str:
    hero = picture_tag(
        "assets/hero-day.png",
        "assets/hero-night.png",
        "Essam Gouda (عصام جودة) — field almanac by day, moonlit meadow by night",
    )
    meadow = picture_tag(
        "assets/meadow-day.png",
        "assets/meadow-night.png",
        "ASCII meadow of grass, flowers, and two mushrooms",
    )

    lines = [
        f'<a href="{ORIGIN}/">{hero}</a>',
        "",
        '<p align="center">',
        f'  <a href="{ORIGIN}/">[egouda.xyz]</a> &nbsp;·&nbsp;',
        f'  <a href="{ORIGIN}/ar/">[عربي]</a> &nbsp;·&nbsp;',
        f'  <a href="{ORIGIN}/blog/">[blogs]</a> &nbsp;·&nbsp;',
        f'  <a href="{ORIGIN}/resume/">[resume]</a> &nbsp;·&nbsp;',
        f'  <a href="{BOKRALABS_URL}">[bokralabs]</a> &nbsp;·&nbsp;',
        f'  <a href="mailto:{EMAIL}">[{EMAIL}]</a>',
        "</p>",
        "",
        f"> {site['intro']['en']}",
        "",
    ]

    for group in site["groups"]:
        title = group["title"]["en"]
        note = group["note"]["en"]
        lines.append(f"## {title}")
        lines.append(f"<sub>{note}</sub>")
        lines.append("")
        lines.append("<table>")
        for proj in group["projects"]:
            name = proj["name"]["en"]
            slug = slugify(name)
            icon_pic = picture_tag(
                f"assets/icons/{slug}-day.png",
                f"assets/icons/{slug}-night.png",
                f"{name} ASCII icon",
                width=76,
            )
            links = []
            if proj.get("href"):
                label = (proj.get("link") or {}).get("en") or "[open]"
                links.append(f'<a href="{proj["href"]}">{html.escape(label)}</a>')
            for label, url in PUBLIC_SOURCES.get(name, []):
                links.append(f'<a href="{url}">{html.escape(label)}</a>')
            link_html = (" &nbsp; " + " · ".join(links)) if links else ""
            text = html.escape(proj["text"]["en"])
            made = (proj.get("made") or {}).get("en")
            made_html = f"<br><sub>{html.escape(made)}</sub>" if made else ""

            lines.append("  <tr>")
            lines.append(f'    <td width="96" align="center" valign="middle">{icon_pic}</td>')
            lines.append(
                f'    <td width="780"><strong>{html.escape(name)}</strong>{link_html}<br>{text}{made_html}</td>'
            )
            lines.append("  </tr>")
        lines.append("</table>")
        lines.append("")

    if posts:
        lines.append("## Blogs")
        lines.append("<sub>Notes on what I build and why, in English and Arabic.</sub>")
        lines.append("")
        for post in posts[:5]:
            slug = post["slug"]
            en = post["versions"].get("en")
            ar = post["versions"].get("ar")
            if en:
                url = f"{ORIGIN}/blog/{slug}/"
                ar_link = f' · <a href="{ORIGIN}/ar/blog/{slug}/">[عربي]</a>' if ar else ""
                lines.append(
                    f"- **{nice_date(str(en['date']))}** — [{en['title']}]({url}){ar_link}<br>"
                    f"<sub>{en.get('description', '')}</sub>"
                )
            elif ar:
                url = f"{ORIGIN}/ar/blog/{slug}/"
                lines.append(
                    f"- **{nice_date(str(ar['date']))}** — [{ar['title']}]({url}) *(in Arabic)*<br>"
                    f"<sub>{ar.get('description', '')}</sub>"
                )
        lines.append("")
        lines.append(
            f'<a href="{ORIGIN}/blog/">[all blogs]</a> · '
            f'<a href="{ORIGIN}/blog/feed.xml">[feed]</a> · '
            f'<a href="{ORIGIN}/ar/blog/">[تدوينات بالعربي]</a>'
        )
        lines.append("")

    lines += [
        '<p align="center"><code>. . ~ * ~ . .</code></p>',
        "",
        f'<p align="center">{meadow}</p>',
        "",
        '<p align="center">',
        f'  <sub>Synced from <a href="{ORIGIN}/">egouda.xyz</a> '
        f'(<a href="{SITE_REPO_URL}">source</a>) · '
        f'Founder at <a href="{BOKRALABS_URL}">@bokralabs</a></sub>',
        "</p>",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Path to egouda-site checkout")
    parser.add_argument(
        "--social-cards",
        action="store_true",
        help="Also generate 1280x640 social preview PNGs into social-cards/",
    )
    args = parser.parse_args()

    src_root = args.source.expanduser().resolve()
    site = json.loads((src_root / "src/site.json").read_text(encoding="utf-8"))
    fonts_dir = src_root / "site/fonts"
    scenes = load_module(src_root / "tools/scenes.py", "egouda_scenes")

    day_scene = scenes.day()
    night_scene = scenes.night()
    meadow_scene = scenes.meadow()

    render_hero("day", day_scene, fonts_dir, ASSETS / "hero-day.png")
    render_hero("night", night_scene, fonts_dir, ASSETS / "hero-night.png")
    render_meadow("day", meadow_scene, fonts_dir, ASSETS / "meadow-day.png")
    render_meadow("night", meadow_scene, fonts_dir, ASSETS / "meadow-night.png")

    icons_by_name: dict[str, str] = {}
    for group in site["groups"]:
        for proj in group["projects"]:
            name = proj["name"]["en"]
            slug = slugify(name)
            icons_by_name[name] = proj["icon"]
            render_icon(proj["icon"], "day", fonts_dir, ICONS_DIR / f"{slug}-day.png")
            render_icon(proj["icon"], "night", fonts_dir, ICONS_DIR / f"{slug}-night.png")

    posts = read_posts(src_root / "posts")
    readme_text = build_readme(site, posts)
    (ROOT / "README.md").write_text(readme_text, encoding="utf-8")

    if args.social_cards:
        cards = [
            (
                "egoudaxyz.png",
                "essamgouda97/egoudaxyz",
                "egouda.xyz",
                "Bilingual personal site & blog in plain HTML, CSS, and ASCII art.",
                None,
                None,
            ),
            (
                "lean-egyptian-law.png",
                "essamgouda97/lean-egyptian-law",
                "Egyptian Law in Lean 4",
                "Egyptian statutes formalized as Lean 4 code, checked against official text.",
                icons_by_name.get("Mizan"),
                None,
            ),
            (
                "bokralabs-mizan.png",
                "bokralabs/mizan",
                "Mizan",
                "Egypt's economy made visible - official data, verified by AI agents.",
                icons_by_name.get("Mizan"),
                "ميزان",
            ),
            (
                "bokralabs-estimation-arena.png",
                "bokralabs/estimation-arena",
                "Estimation Arena",
                "Nightly self-play competition harness and leaderboard for Estimation bots.",
                icons_by_name.get("Estimation Arena"),
                None,
            ),
            (
                "bokralabs-arch-actions.png",
                "bokralabs/arch-actions",
                "Arch Actions",
                "Deterministic C4 architecture & AST code projection extractor for Arch Atlas.",
                icons_by_name.get("The machine"),
                None,
            ),
        ]
        for filename, tag, title, subtitle, icon, ar_title in cards:
            render_social_card(
                tag, title, subtitle, meadow_scene, fonts_dir, SOCIAL_DIR / filename, icon, ar_title
            )

    print(
        f"Generated README.md, 2 hero banners, 2 meadow strips, "
        f"{len(icons_by_name) * 2} project icons, {len(posts)} blog post(s)"
        + (", and 5 social cards." if args.social_cards else ".")
    )


if __name__ == "__main__":
    main()
