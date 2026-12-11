"""Build the site's data file and its no-JavaScript fallback.

Run from anywhere:  python3 tools/build.py
Add --drafts to include write-ups and reflections marked `draft: true` (for a local preview only).

Reads:   content/profile.json, content/projects.json, writeups/*.md, reflections/*.md
Writes:  assets/data.js and the static section of index.html (between the static markers)

Files whose names start with "_" are templates and are never published.
Standard library only.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- static:start -->", "<!-- static:end -->"


# ---------------------------------------------------------------- markdown --

def esc(text: str) -> str:
    return html.escape(text, quote=True)


def safe_url(url: str) -> str | None:
    url = url.strip()
    if re.match(r"^(https?://|/|\./|#|[A-Za-z0-9_-]+(/|\.|$))", url) and not re.match(r"^\s*javascript:", url, re.I):
        return url
    return None


def inline(text: str) -> str:
    """Inline markdown: `code`, **bold**, *italic*, [text](url). Everything else is escaped."""
    out, pos = [], 0
    pattern = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\(([^)\s]+)\)")
    for m in pattern.finditer(text):
        out.append(esc(text[pos:m.start()]))
        code, bold, ital, label, url = m.groups()
        if code is not None:
            out.append(f'<code class="t-str">{esc(code)}</code>')
        elif bold is not None:
            out.append(f"<strong>{inline(bold)}</strong>")
        elif ital is not None:
            out.append(f"<em>{inline(ital)}</em>")
        else:
            href = safe_url(url)
            if href:
                ext = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
                out.append(f'<a href="{esc(href)}"{ext}>{inline(label)}</a>')
            else:
                out.append(esc(m.group(0)))
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def markdown(src: str) -> str:
    """A small, safe markdown subset: headings, paragraphs, lists, fenced code, quotes, rules."""
    lines = src.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    para: list[str] = []
    i = 0

    def flush() -> None:
        if para:
            out.append(f"<p>{inline(' '.join(s.strip() for s in para))}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        fence = re.match(r"^```\s*([\w+-]*)\s*$", line)
        if fence:
            flush()
            lang = fence.group(1)
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            cls = f' data-lang="{esc(lang)}"' if lang else ""
            out.append(f'<pre class="md-code"{cls}><code>{esc(chr(10).join(body))}</code></pre>')
            i += 1
            continue
        head = re.match(r"^(#{1,4})\s+(.*)$", line)
        if head:
            flush()
            level = len(head.group(1))
            out.append(f'<h{level + 2} class="md-h"><span class="t-com">{"#" * level}</span> {inline(head.group(2))}</h{level + 2}>')
            i += 1
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", line):
            flush()
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(it)}</li>" for it in items) + f"</{tag}>")
            continue
        if line.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(quote))}</blockquote>")
            continue
        if re.match(r"^\s*(---|\*\*\*)\s*$", line):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if not line.strip():
            flush()
        else:
            para.append(line)
        i += 1
    flush()
    return "\n".join(out)


def front_matter(text: str) -> tuple[dict, str]:
    meta: dict = {}
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            for raw in parts[0].splitlines()[1:]:
                if ":" in raw:
                    key, value = raw.split(":", 1)
                    meta[key.strip().lower()] = value.strip()
            text = parts[1].lstrip("-").lstrip("\n")
    return meta, text


def load_posts(folder: str, include_drafts: bool) -> list[dict]:
    posts = []
    for path in sorted((ROOT / folder).glob("*.md")):
        if path.name.startswith("_"):
            continue
        meta, body = front_matter(path.read_text(encoding="utf-8"))
        draft = meta.get("draft", "").lower() in {"true", "yes", "1"}
        if draft and not include_drafts:
            continue
        slug = re.sub(r"[^a-z0-9-]+", "-", path.stem.lower()).strip("-")
        meta.pop("draft", None)
        posts.append({"slug": slug, "draft": draft, **meta, "html": markdown(body)})
    posts.sort(key=lambda p: p.get("date", ""), reverse=True)
    return posts


# ------------------------------------------------------------------ static --

def static_html(site: dict) -> str:
    """The no-JavaScript version of the site, kept in a <noscript> block."""
    p = site["profile"]
    h = [f'<h1>{esc(p["name"])}</h1>', f'<p>{esc(p["role"])}. {esc(p["summary"])}</p>', "<h2>Projects</h2><ul>"]
    for pr in site["projects"]:
        link = pr.get("page") or pr.get("code")
        name = f'<a href="{esc(link)}">{esc(pr["name"])}</a>' if link else esc(pr["name"])
        h.append(f"<li>{name}: {esc(pr['tagline'])}.</li>")
    h.append("</ul><h2>Achievements</h2><ul>")
    for a in p["achievements"]:
        h.append(f"<li>{esc(a['title'])} ({esc(a['when'])})</li>")
    h.append("</ul>")
    for title, key in (("CTF write-ups", "writeups"), ("Reflections", "reflections")):
        h.append(f"<h2>{title}</h2>")
        if site[key]:
            h.append("<ul>" + "".join(f"<li>{esc(x.get('title', x['slug']))}</li>" for x in site[key]) + "</ul>")
        else:
            h.append("<p>None published yet.</p>")
    h.append("<p>" + " · ".join(f'<a href="{esc(l["url"])}">{esc(l["label"])}</a>' for l in p["links"]) + "</p>")
    return "\n".join(h)


def main() -> None:
    include_drafts = "--drafts" in sys.argv
    site = {
        "profile": json.loads((ROOT / "content/profile.json").read_text(encoding="utf-8")),
        "projects": json.loads((ROOT / "content/projects.json").read_text(encoding="utf-8")),
        "writeups": load_posts("writeups", include_drafts),
        "reflections": load_posts("reflections", include_drafts),
    }
    site["profile"]["achievements"].sort(key=lambda a: a["date"], reverse=True)

    data = json.dumps(site, ensure_ascii=False, indent=1).replace("</", "<\\/")
    (ROOT / "assets/data.js").write_text(
        "// Generated by tools/build.py. Edit content/, writeups/ or reflections/ and rebuild.\n"
        f"window.SITE = {data};\n",
        encoding="utf-8",
    )

    index = ROOT / "index.html"
    page = index.read_text(encoding="utf-8")
    if START in page and END in page:
        before, rest = page.split(START, 1)
        _, after = rest.split(END, 1)
        page = f"{before}{START}\n{static_html(site)}\n{END}{after}"
        index.write_text(page, encoding="utf-8")

    print(f"built: {len(site['projects'])} projects, {len(site['writeups'])} write-ups, "
          f"{len(site['reflections'])} reflections" + (" (drafts included)" if include_drafts else ""))


if __name__ == "__main__":
    main()
