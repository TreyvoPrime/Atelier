"""Publish a portable, offline review of current measured evidence."""
from html import escape
import json
from pathlib import Path

from studio.references import PROJECT, checkout, ATTRIBUTES


def publish():
    library = PROJECT / "library"
    project = json.loads((PROJECT / "project.json").read_text())
    sections = []
    for name, profile in project["characters"].items():
        revision, spec = checkout(library, name)
        cards = []
        for view, record in spec["evidence"].items():
            digest = record["sha256"]
            src = digest + ("-aligned.png" if "measured" in record else ".png")
            colors = "".join(f'<i style="background:{color}"></i>'
                             for color in record.get("measured", {}).get("palette", []))
            cards.append(f'<figure><a href="{digest}.png"><img src="{src}" alt="{escape(view)}"></a>'
                         f'<figcaption>{escape(view.replace("_", " "))}</figcaption>{colors}</figure>')
        observations = "".join(f'<dt>{escape(key)}</dt><dd>{escape(str(value))}</dd>'
                               for key, value in spec["design"].items())
        notes = "".join(f'<li>{escape(text)}</li>' for text in spec["uncertain"] + spec["flags"])
        pending = ", ".join(sorted(ATTRIBUTES - set(spec["locks"])))
        sections.append(f'<section><h2>{escape(profile["name"])} · {profile["age"]}</h2>'
                        f'<p>{escape(profile["role"])} · Revision {revision}</p>'
                        f'<div>{"".join(cards)}</div><dl>{observations}</dl>'
                        f'<h3>Review notes</h3><ul>{notes}</ul><p>Unlocked: {escape(pending)}</p></section>')
    path = library / "review.html"
    page = """<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width, initial-scale=1">
    <title>Even Roses Die | Reference review</title>
    <style>body{font:16px/1.5 system-ui;color:#f5ece5;background:#231e22;margin:4vw auto;width:92%}
    section{border-top:1px solid #796265;padding:1em 0;margin:2em 0}h1,h2{font:normal 2.3em Georgia}
    div{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px}
    figure{margin:0}img{display:block;width:100%;aspect-ratio:2/3;object-fit:contain;background:#e9dfda}
    figcaption,dt{font-weight:600;text-transform:capitalize}i{display:inline-block;width:16%;height:12px}
    dl{display:grid;grid-template-columns:8em auto}dd{margin:0}p,li{color:#d6bdb6}</style>
    <h1>Even Roses Die</h1><p>Reference review · Open a view for the source. Swatches are measured from estimated foreground pixels.</p>"""
    path.write_text(page + "".join(sections) + "</html>", encoding="utf-8")
    return path


if __name__ == "__main__":
    print(publish())
