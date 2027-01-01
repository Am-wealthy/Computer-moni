"""Manual Gemini-web / drop-folder helper for the 4-stage room makeover pipeline.

Usage:
  1. Generate a fresh unique recipe + copy-paste prompts:
       python prepare_manual_recipe.py
     (Optionally pass --image-id 2 to pick a specific standby room 1..10.)
  2. Open manual_stages/PROMPTS.txt and create each image sequentially in Gemini web
     (or any image editor), saving them inside manual_stages/ as:
       stage_0.png   (cleaned base room)
       stage_1.png   (Pool A palette/walls/curtains)
       stage_2.png   (Pool B furniture upgrade)
       stage_3.png   (Pool C rug + Pool D frames + Pool E glowing lights)
     Supported extensions: .png, .jpg, .jpeg, .webp (also accepts stage0..stage3 or 0..3).
  3. Run `python main.py` (locally or in GitHub Actions after pushing manual_stages/).
     Any stage found in manual_stages/ is used FIRST with zero API calls; missing stages
     automatically fall back to the configured API routes.

You can also export a recipe directly from FrameStage's Script tab ("Download .json"),
save it as manual_stages/recipe.json, and drop your 4 stage images into manual_stages/.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import sys
from pathlib import Path
from typing import Any

from design_engine import (
    FINAL_STAGE_INDEX,
    POOL_A_PALETTES,
    POOL_B_FURNITURE,
    POOL_C_RUGS,
    POOL_D_WALL_STYLING,
    POOL_E_LIGHTING_DECOR,
    STAGE_COUNT,
    STAGE_KEYS,
    build_stage_prompts,
    draw_unique_recipe,
    get_fallback_recipe_script,
    get_indexed_rooms,
)
from room_library import ASSETS_DIR

DEFAULT_MANUAL_DIR = Path("manual_stages")
MANUAL_RECIPE_FILENAME = "recipe.json"
MANUAL_PROMPTS_FILENAME = "PROMPTS.txt"
MANUAL_HTML_FILENAME = "OPEN_ME.html"
MANUAL_GEMINI_INSTRUCTIONS_FILENAME = "00_READ_ME_FIRST_FOR_GEMINI.txt"
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")


def find_manual_stage_image(stage_num: int, manual_dir: str | Path = DEFAULT_MANUAL_DIR) -> Path | None:
    """Return the path to a manually supplied image for stage 0..3, or None if missing."""
    base = Path(manual_dir)
    if not base.is_dir():
        return None
    stems = (f"stage_{stage_num}", f"stage{stage_num}", str(stage_num))
    for stem in stems:
        for ext in IMAGE_EXTENSIONS:
            cand = base / f"{stem}{ext}"
            if cand.is_file() and cand.stat().st_size > 0:
                return cand
    return None


def find_all_manual_stage_images(manual_dir: str | Path = DEFAULT_MANUAL_DIR) -> dict[int, Path]:
    """Return mapping {stage_num: Path} for every manual stage image currently present."""
    found: dict[int, Path] = {}
    for stage_num in range(STAGE_COUNT):
        match = find_manual_stage_image(stage_num, manual_dir)
        if match is not None:
            found[stage_num] = match
    return found


def export_recipe_bundle(
    recipe: dict[str, Any],
    stages: list[dict[str, Any]],
    narration: dict[str, str],
) -> dict[str, Any]:
    """Serialize a recipe in the exact schema shared with FrameStage's Script JSON export."""
    return {
        "recipe_code": recipe["recipe_code"],
        "image_id": int(recipe["image_id"]),
        "room_type": recipe["room"]["room_type"],
        "base_room_path": recipe["room"]["path"],
        "seed": int(recipe["seed"]),
        "denoising_strength": float(recipe["denoising_strength"]),
        "pools": {
            "A_palette_walls": recipe["pool_a"],
            "B_furniture": recipe["pool_b"],
            "C_rug": recipe["pool_c"],
            "D_wall_styling": recipe["pool_d"],
            "E_lighting_decor": recipe["pool_e"],
        },
        "stages": stages,
        "narration": narration,
    }


def _resolve_pool_item(
    candidate: Any,
    pool_list: list[dict[str, str]],
) -> dict[str, str]:
    if isinstance(candidate, dict) and candidate.get("code") and candidate.get("name") and candidate.get("detail"):
        return {
            "code": str(candidate["code"]),
            "name": str(candidate["name"]),
            "detail": str(candidate["detail"]),
        }
    if isinstance(candidate, dict) and candidate.get("code"):
        for item in pool_list:
            if item["code"] == candidate["code"]:
                return item
    return pool_list[0]


def load_manual_recipe_bundle(
    manual_dir: str | Path = DEFAULT_MANUAL_DIR,
    assets_dir: str | Path = ASSETS_DIR,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, str] | None] | None:
    """Load manual_stages/recipe.json (supports both CLI output and FrameStage JSON export)."""
    recipe_path = Path(manual_dir) / MANUAL_RECIPE_FILENAME
    if not recipe_path.is_file():
        return None
    try:
        raw = json.loads(recipe_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None

    rooms = get_indexed_rooms(Path(assets_dir))
    if not rooms:
        return None
    by_id = {int(r["image_id"]): r for r in rooms}
    image_id = int(raw.get("image_id", 1))
    room_entry = by_id.get(image_id, rooms[0])

    pools = raw.get("pools") if isinstance(raw.get("pools"), dict) else {}
    recipe: dict[str, Any] = {
        "recipe_code": str(raw.get("recipe_code") or f"IMG{room_entry['image_id']:02d}-MANUAL"),
        "image_id": int(room_entry["image_id"]),
        "room": room_entry,
        "pool_a": _resolve_pool_item(pools.get("A_palette_walls"), POOL_A_PALETTES),
        "pool_b": _resolve_pool_item(pools.get("B_furniture"), POOL_B_FURNITURE),
        "pool_c": _resolve_pool_item(pools.get("C_rug"), POOL_C_RUGS),
        "pool_d": _resolve_pool_item(pools.get("D_wall_styling"), POOL_D_WALL_STYLING),
        "pool_e": _resolve_pool_item(pools.get("E_lighting_decor"), POOL_E_LIGHTING_DECOR),
        "seed": int(raw.get("seed", 42)),
        "denoising_strength": float(raw.get("denoising_strength", 0.52)),
    }

    stages = build_stage_prompts(recipe)

    raw_narration = raw.get("narration")
    narration: dict[str, str] | None = None
    if isinstance(raw_narration, dict) and all(
        isinstance(raw_narration.get(k), str) and raw_narration[k].strip()
        for k in STAGE_KEYS
    ):
        narration = {k: raw_narration[k].strip() for k in STAGE_KEYS}

    return recipe, stages, narration


def format_prompts_cheatsheet(
    recipe: dict[str, Any],
    stages: list[dict[str, Any]],
    narration: dict[str, str],
    manual_dir: str | Path = DEFAULT_MANUAL_DIR,
) -> str:
    """Create a human-friendly copy-paste prompt sheet for generating images in Gemini web."""
    out_dir = Path(manual_dir)
    lines: list[str] = [
        f"RECIPE: {recipe['recipe_code']}",
        f"ROOM:   {recipe['room']['room_type']} (image_id={recipe['image_id']})",
        f"UPLOAD: {recipe['room']['path']}",
        f"POOLS:  A={recipe['pool_a']['name']} | B={recipe['pool_b']['name']} | "
        f"C={recipe['pool_c']['name']} | D={recipe['pool_d']['name']} | E={recipe['pool_e']['name']}",
        "",
        f"HOW TO USE ({STAGE_COUNT} SEQUENTIAL STAGES: 0 -> {FINAL_STAGE_INDEX}):",
        "1. Open Gemini web (or your preferred image editor).",
        f"2. For Stage 0, upload: {recipe['room']['path']} (or base_room from the artifact).",
        f"3. For each next stage (1 -> {FINAL_STAGE_INDEX}), upload the previous stage's saved image.",
        f"4. Save every output inside '{out_dir}/' as stage_0.png through stage_{FINAL_STAGE_INDEX}.png.",
        "5. Run: python main.py  (or push manual_stages/ to GitHub and run Daily Room Makeover Short).",
        "",
        "=" * 72,
    ]
    for st in stages:
        s_num = st["stage"]
        prev_file = recipe["room"]["path"] if s_num == 0 else str(out_dir / f"stage_{s_num - 1}.png")
        save_file = str(out_dir / f"stage_{s_num}.png")
        lines.extend(
            [
                "",
                f"STAGE {s_num}/{FINAL_STAGE_INDEX} — {st['title']} ({st['action_type']})",
                f"  Upload image: {prev_file}",
                f"  Save result:  {save_file}",
                f"  Voiceover:    {narration[st['key']]}",
                "  Prompt (copy everything between the lines):",
                "  ---",
                f"  {st['positive']}",
                f"  Avoid: {st['negative']}",
                "  ---",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def _encode_image_data_uri(image_path: Path | None) -> str | None:
    if image_path is None or not image_path.is_file():
        return None
    try:
        mime, _ = mimetypes.guess_type(str(image_path))
        if not mime or not mime.startswith("image/"):
            mime = "image/jpeg"
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except OSError:
        return None


def format_html_guide(
    recipe: dict[str, Any],
    stages: list[dict[str, Any]],
    narration: dict[str, str],
    base_room_path: Path | None = None,
    manual_dir: str | Path = DEFAULT_MANUAL_DIR,
) -> str:
    """Create a self-contained, phone-friendly visual checklist HTML guide (OPEN_ME.html)."""
    out_dir = Path(manual_dir)
    esc = html.escape
    recipe_code = str(recipe["recipe_code"])
    room_type = str(recipe["room"]["room_type"])
    image_id = int(recipe["image_id"])

    resolved_base = base_room_path
    if resolved_base is None or not resolved_base.is_file():
        fallback_path = Path(str(recipe["room"]["path"]))
        resolved_base = fallback_path if fallback_path.is_file() else None

    base_filename = resolved_base.name if resolved_base is not None else "base_room.jpg"
    data_uri = _encode_image_data_uri(resolved_base)

    if data_uri:
        base_preview_html = (
            f'<div class="base-photo-wrap">'
            f'<img src="{data_uri}" alt="{esc(room_type)}" class="base-photo" />'
            f'<div class="base-photo-actions">'
            f'<span class="base-caption">Start with this room photo (<strong>{esc(base_filename)}</strong>)</span>'
            f'<a class="btn-secondary" href="{data_uri}" download="{esc(base_filename)}">Save Base Photo</a>'
            f"</div></div>"
        )
    else:
        base_preview_html = (
            f'<div class="base-photo-missing">'
            f"Start with your base photo: <strong>{esc(base_filename)}</strong> "
            f"(located in <code>{esc(str(recipe['room']['path']))}</code>)."
            f"</div>"
        )

    cards_html: list[str] = []
    for st in stages:
        s_num = int(st["stage"])
        step_idx = s_num + 1
        upload_name = base_filename if s_num == 0 else f"stage_{s_num - 1}.png"
        save_name = f"stage_{s_num}.png"
        full_prompt = f"{st['positive']}\nAvoid: {st['negative']}"
        vo_text = narration.get(st["key"], "")
        cards_html.append(
            f'<article class="card" data-stage="{s_num}">'
            f'<div class="card-top">'
            f'<div>'
            f'<div class="step-kicker">STEP {step_idx} OF {STAGE_COUNT} · STAGE {s_num}/{FINAL_STAGE_INDEX}</div>'
            f'<h2 class="card-title">{esc(str(st["title"]))}</h2>'
            f'<div class="card-sub">{esc(str(st["action_type"]))}</div>'
            f"</div>"
            f'<label class="done-toggle">'
            f'<input type="checkbox" class="stage-check" data-stage="{s_num}" />'
            f'<span>Done</span>'
            f"</label>"
            f"</div>"
            f'<div class="io-row">'
            f'<div class="io-chip io-upload"><span class="io-label">Upload into Gemini</span><strong>{esc(upload_name)}</strong></div>'
            f'<span class="io-arrow" aria-hidden="true">→</span>'
            f'<div class="io-chip io-save"><span class="io-label">Save result as</span><strong>{esc(save_name)}</strong></div>'
            f"</div>"
            f'<div class="voiceover"><span class="vo-label">Voiceover:</span> {esc(vo_text)}</div>'
            f'<pre class="prompt-text">{esc(full_prompt)}</pre>'
            f'<button type="button" class="btn-copy" data-stage="{s_num}">Copy Prompt</button>'
            f"</article>"
        )

    pool_summary = (
        f"A: {recipe['pool_a']['name']} · B: {recipe['pool_b']['name']} · "
        f"C: {recipe['pool_c']['name']} · D: {recipe['pool_d']['name']} · "
        f"E: {recipe['pool_e']['name']}"
    )
    storage_key_json = json.dumps(f"framestage_manual_done_{recipe_code}")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Makeover Guide — {esc(recipe_code)}</title>
  <style>
    :root {{
      --bg: #0f1014;
      --surface: #171921;
      --surface-2: #1f222c;
      --border: #2c3140;
      --text: #f3f4f6;
      --muted: #a1a7b5;
      --accent: #f5b942;
      --accent-ink: #111318;
      --ok: #34d399;
      --ok-bg: rgba(52, 211, 153, 0.12);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 20px 14px 56px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.5;
    }}
    .wrap {{ max-width: 720px; margin: 0 auto; }}
    .header {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px;
      margin-bottom: 14px;
    }}
    .code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      color: var(--accent);
      letter-spacing: 0.06em;
      margin-bottom: 4px;
    }}
    h1 {{ margin: 0 0 6px; font-size: 24px; line-height: 1.2; }}
    .meta {{ color: var(--muted); font-size: 13px; margin: 0; }}
    .pools {{
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
      font-size: 12px;
      color: var(--muted);
    }}
    .howto {{
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 14px;
      font-size: 14px;
    }}
    .howto strong {{ color: var(--accent); }}
    .howto ol {{ margin: 6px 0 0; padding-left: 20px; }}
    .howto li {{ margin-bottom: 4px; }}
    .base-photo-wrap {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow: hidden;
      margin-bottom: 14px;
    }}
    .base-photo {{ display: block; width: 100%; max-height: 360px; object-fit: cover; background: #000; }}
    .base-photo-actions {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 12px 14px;
    }}
    .base-caption {{ font-size: 13px; color: var(--muted); }}
    .base-caption strong {{ color: var(--text); }}
    .base-photo-missing {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 14px;
      font-size: 13px;
      color: var(--muted);
    }}
    .progress-bar-wrap {{
      position: sticky;
      top: 8px;
      z-index: 10;
      background: rgba(23, 25, 33, 0.96);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 14px;
      margin-bottom: 16px;
    }}
    .progress-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 6px;
    }}
    .progress-track {{
      height: 8px;
      border-radius: 999px;
      background: #252936;
      overflow: hidden;
    }}
    .progress-fill {{
      height: 100%;
      width: 0%;
      background: var(--ok);
      transition: width 0.2s ease;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px;
      margin-bottom: 14px;
      transition: opacity 0.2s ease, border-color 0.2s ease;
    }}
    .card.is-done {{
      opacity: 0.68;
      border-color: rgba(52, 211, 153, 0.45);
    }}
    .card-top {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 12px;
    }}
    .step-kicker {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      color: var(--accent);
      letter-spacing: 0.04em;
    }}
    .card-title {{ margin: 2px 0 0; font-size: 19px; line-height: 1.25; }}
    .card-sub {{ font-size: 12px; color: var(--muted); }}
    .done-toggle {{
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      user-select: none;
      flex-shrink: 0;
    }}
    .done-toggle input {{ width: 16px; height: 16px; accent-color: var(--ok); cursor: pointer; }}
    .io-row {{
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 12px;
      flex-wrap: wrap;
    }}
    .io-chip {{
      flex: 1 1 170px;
      border-radius: 9px;
      padding: 8px 11px;
      font-size: 13px;
      border: 1px solid var(--border);
      background: var(--surface-2);
    }}
    .io-save {{ border-color: rgba(245, 185, 66, 0.45); }}
    .io-label {{
      display: block;
      font-size: 11px;
      color: var(--muted);
      margin-bottom: 1px;
    }}
    .io-arrow {{ color: var(--muted); font-weight: 700; }}
    .voiceover {{
      font-size: 13px;
      color: #d8dce6;
      margin-bottom: 10px;
      padding: 8px 10px;
      border-left: 3px solid var(--accent);
      background: rgba(245, 185, 66, 0.06);
      border-radius: 0 8px 8px 0;
    }}
    .vo-label {{ font-weight: 700; color: var(--accent); }}
    .prompt-text {{
      margin: 0 0 12px;
      padding: 12px;
      border-radius: 10px;
      background: #0b0c10;
      border: 1px solid #262a36;
      color: #e5e7eb;
      font-family: inherit;
      font-size: 13px;
      white-space: pre-wrap;
      word-break: break-word;
    }}
    .btn-copy {{
      width: 100%;
      border: 0;
      border-radius: 10px;
      padding: 12px 16px;
      background: var(--accent);
      color: var(--accent-ink);
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
    }}
    .btn-copy:hover {{ filter: brightness(1.06); }}
    .btn-copy.copied {{ background: var(--ok); color: #052e16; }}
    .btn-secondary {{
      display: inline-block;
      text-decoration: none;
      padding: 8px 12px;
      border-radius: 8px;
      border: 1px solid var(--accent);
      color: var(--accent);
      font-size: 13px;
      font-weight: 600;
    }}
    .final-box {{
      background: var(--ok-bg);
      border: 1px solid rgba(52, 211, 153, 0.45);
      border-radius: 14px;
      padding: 18px;
      margin-top: 20px;
      font-size: 14px;
    }}
    .final-box h2 {{ margin: 0 0 8px; font-size: 18px; color: var(--ok); }}
    .final-box ul {{ margin: 8px 0 12px; padding-left: 20px; }}
    .final-box code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      background: rgba(0, 0, 0, 0.35);
      padding: 2px 5px;
      border-radius: 5px;
      font-size: 12.5px;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="header">
      <div class="code">{esc(recipe_code)}</div>
      <h1>{esc(room_type)}</h1>
      <p class="meta">Easy Makeover Checklist · Room ID #{image_id} · {STAGE_COUNT} Sequential Images (0–{FINAL_STAGE_INDEX})</p>
      <div class="pools">{esc(pool_summary)}</div>
    </header>

    <section class="howto">
      <strong>Super Simple — Just Ignore <code>PROMPTS.txt</code> &amp; <code>recipe.json</code>!</strong>
      <ol>
        <li>Open Gemini (or your image editor) in another tab.</li>
        <li>Go card by card below: upload the image shown, tap <strong>Copy Prompt</strong>, paste it in, and save the result with the exact name shown.</li>
        <li>Tick <strong>Done</strong> on each card so you never lose your spot.</li>
      </ol>
    </section>

    {base_preview_html}

    <div class="progress-bar-wrap">
      <div class="progress-top">
        <span>Your Progress</span>
        <span id="progress-label">0 / {STAGE_COUNT} done</span>
      </div>
      <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
    </div>

    {''.join(cards_html)}

    <section class="final-box">
      <h2>Final Step: When All {STAGE_COUNT} Images Are Done</h2>
      <p>Upload these exact files into the <code>{esc(str(out_dir))}/</code> folder in your GitHub repo:</p>
      <ul>
        <li><code>stage_0.png</code> through <code>stage_{FINAL_STAGE_INDEX}.png</code> (your {STAGE_COUNT} finished images)</li>
        <li><code>recipe.json</code> — <em>don't open or edit this file, just upload it as-is alongside your {STAGE_COUNT} images!</em></li>
      </ul>
      <p>Then open GitHub → <strong>Actions → Daily Room Makeover Short → Run workflow</strong> to stitch your final 9:16 video with Kokoro voiceover.</p>
    </section>
  </div>

  <script>
    (function () {{
      var STORAGE_KEY = {storage_key_json};
      var TOTAL = {STAGE_COUNT};
      var saved = {{}};
      try {{
        saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}") || {{}};
      }} catch (e) {{
        saved = {{}};
      }}

      function updateProgress() {{
        var doneCount = 0;
        var checks = document.querySelectorAll(".stage-check");
        for (var i = 0; i < checks.length; i++) {{
          var cb = checks[i];
          var card = cb.closest(".card");
          if (cb.checked) {{
            doneCount++;
            if (card) card.classList.add("is-done");
          }} else if (card) {{
            card.classList.remove("is-done");
          }}
        }}
        var label = document.getElementById("progress-label");
        var fill = document.getElementById("progress-fill");
        if (label) label.textContent = doneCount + " / " + TOTAL + " done";
        if (fill) fill.style.width = Math.round((doneCount / TOTAL) * 100) + "%";
      }}

      var checks = document.querySelectorAll(".stage-check");
      for (var i = 0; i < checks.length; i++) {{
        var cb = checks[i];
        var key = String(cb.getAttribute("data-stage"));
        cb.checked = Boolean(saved[key]);
        cb.addEventListener("change", function (ev) {{
          var target = ev.currentTarget;
          var k = String(target.getAttribute("data-stage"));
          saved[k] = target.checked;
          try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(saved)); }} catch (e) {{}}
          updateProgress();
        }});
      }}
      updateProgress();

      function fallbackCopy(text) {{
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try {{ document.execCommand("copy"); }} catch (e) {{}}
        document.body.removeChild(ta);
      }}

      var buttons = document.querySelectorAll(".btn-copy");
      for (var j = 0; j < buttons.length; j++) {{
        buttons[j].addEventListener("click", function (ev) {{
          var btn = ev.currentTarget;
          var card = btn.closest(".card");
          var pre = card ? card.querySelector(".prompt-text") : null;
          var text = pre ? pre.textContent || "" : "";
          var finish = function () {{
            btn.classList.add("copied");
            btn.textContent = "Copied!";
            setTimeout(function () {{
              btn.classList.remove("copied");
              btn.textContent = "Copy Prompt";
            }}, 1800);
          }};
          if (navigator.clipboard && navigator.clipboard.writeText) {{
            navigator.clipboard.writeText(text).then(finish).catch(function () {{
              fallbackCopy(text);
              finish();
            }});
          }} else {{
            fallbackCopy(text);
            finish();
          }}
        }});
      }}
    }})();
  </script>
</body>
</html>
"""


def format_gemini_zip_instructions(
    recipe: dict[str, Any],
    stages: list[dict[str, Any]],
    narration: dict[str, str],
    base_room_filename: str,
) -> str:
    """Create the top-level instruction file Gemini reads first when given the whole ZIP."""
    lines: list[str] = [
        "=== INSTRUCTIONS FOR GEMINI (READ FIRST) ===",
        "The user uploaded this entire ZIP archive directly to you so they do NOT have to copy-paste prompts.",
        "Do NOT summarize these files and do NOT ask the user to read or paste anything.",
        "Start generating Stage 0 immediately!",
        "",
        "YOUR TASK:",
        f"Generate {STAGE_COUNT} sequential photorealistic interior makeover images for recipe {recipe['recipe_code']}",
        f"({recipe['room']['room_type']}, Room ID #{recipe['image_id']}).",
        "Keep 100% of the exact room architecture, camera angle, windows, doors, ceiling, and flooring consistent across every stage.",
        "",
        "DESIGN RECIPE SUMMARY:",
        f"- Pool A (Walls & Fabrics): {recipe['pool_a']['name']}",
        f"- Pool B (Furniture):       {recipe['pool_b']['name']}",
        f"- Pool C (Floor Rug):       {recipe['pool_c']['name']}",
        f"- Pool D (Wall Styling):    {recipe['pool_d']['name']}",
        f"- Pool E (Lighting/Decor):  {recipe['pool_e']['name']}",
        "",
        "FILES INSIDE THIS ZIP:",
        f"- {base_room_filename}  --> USE THIS exact image as the input photo for Stage 0.",
        f"- {MANUAL_RECIPE_FILENAME}       --> IGNORE (the user's video stitcher needs this untouched).",
        f"- {MANUAL_HTML_FILENAME}      --> IGNORE (duplicate human checklist).",
        f"- {MANUAL_PROMPTS_FILENAME}       --> IGNORE (duplicate plain-text backup).",
        "",
        "HOW TO RESPOND:",
        f"1. Start RIGHT NOW by editing `{base_room_filename}` using the STAGE 0/7 prompt below.",
        f"2. Label EVERY generated image clearly with its exact target filename (stage_0.png through stage_{FINAL_STAGE_INDEX}.png).",
        f"3. If you can only output ONE image per turn, output the current stage image now and end with: \"Ready — reply 'next' for Stage X/{FINAL_STAGE_INDEX} (stage_X.png).\"",
        f"4. For Stage 1 through Stage {FINAL_STAGE_INDEX}, ALWAYS edit directly on top of the previous stage's generated image so every earlier upgrade stays intact.",
        f"5. When Stage {FINAL_STAGE_INDEX} (stage_{FINAL_STAGE_INDEX}.png) is finished, tell the user: \"All {STAGE_COUNT} images are done! Save them as stage_0.png through stage_{FINAL_STAGE_INDEX}.png, upload them with {MANUAL_RECIPE_FILENAME} into manual_stages/ in GitHub, and run Actions -> Daily Room Makeover Short.\"",
        "",
        "=" * 72,
    ]
    for st in stages:
        s_num = int(st["stage"])
        input_name = base_room_filename if s_num == 0 else f"stage_{s_num - 1}.png (your previous generated image)"
        output_name = f"stage_{s_num}.png"
        vo = narration.get(st["key"], "")
        lines.extend(
            [
                "",
                f"STAGE {s_num}/{FINAL_STAGE_INDEX} — {st['title']} ({st['action_type']})",
                f"INPUT IMAGE:  {input_name}",
                f"OUTPUT LABEL: {output_name}",
                f"EDIT PROMPT:  {st['positive']}",
                f"AVOID:        {st['negative']}",
                f"VOICEOVER CONTEXT (for tone only, do NOT render as text): {vo}",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def _generate_script_with_gemini_if_available(recipe: dict[str, Any]) -> tuple[dict[str, str], str]:
    """Use active GEMINI_API_KEY to write the 4-part script when available."""
    import os
    from design_engine import build_recipe_director_prompt

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return get_fallback_recipe_script(recipe), "fallback (no GEMINI_API_KEY)"
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = build_recipe_director_prompt(recipe)
        for model_name in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=[prompt],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.9,
                    ),
                )
                text = (resp.text or "").strip()
                if text.startswith("```"):
                    text = text.strip("`").lstrip("json").strip()
                parsed = json.loads(text)
                if isinstance(parsed, dict) and all(
                    isinstance(parsed.get(k), str) and parsed[k].strip()
                    for k in STAGE_KEYS
                ):
                    return (
                        {k: parsed[k].strip() for k in STAGE_KEYS},
                        f"gemini:{model_name}",
                    )
            except Exception:
                continue
    except Exception:
        pass
    return get_fallback_recipe_script(recipe), "fallback (Gemini unavailable)"


def write_manual_recipe_pack(
    manual_dir: str | Path = DEFAULT_MANUAL_DIR,
    preferred_image_id: int | None = None,
    use_gemini: bool = True,
) -> tuple[Path, Path]:
    import os
    import shutil

    out_dir = Path(manual_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    recipe = draw_unique_recipe(preferred_image_id=preferred_image_id)
    stages = build_stage_prompts(recipe)
    if use_gemini:
        narration, script_source = _generate_script_with_gemini_if_available(recipe)
    else:
        narration, script_source = get_fallback_recipe_script(recipe), "fallback"

    src_room_path = Path(recipe["room"]["path"])
    base_copy_name = f"base_room{src_room_path.suffix.lower() or '.jpg'}"
    base_copy_path = out_dir / base_copy_name
    if src_room_path.is_file():
        for old in out_dir.glob("base_room.*"):
            try:
                old.unlink()
            except OSError:
                pass
        shutil.copyfile(src_room_path, base_copy_path)

    bundle = export_recipe_bundle(recipe, stages, narration)
    bundle["script_source"] = script_source
    bundle["base_room_file"] = base_copy_name
    recipe_file = out_dir / MANUAL_RECIPE_FILENAME
    recipe_file.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

    cheatsheet = format_prompts_cheatsheet(recipe, stages, narration, manual_dir=out_dir)
    prompts_file = out_dir / MANUAL_PROMPTS_FILENAME
    prompts_file.write_text(cheatsheet, encoding="utf-8")

    html_guide = format_html_guide(
        recipe,
        stages,
        narration,
        base_room_path=base_copy_path if base_copy_path.is_file() else src_room_path,
        manual_dir=out_dir,
    )
    html_file = out_dir / MANUAL_HTML_FILENAME
    html_file.write_text(html_guide, encoding="utf-8")

    gemini_instructions = format_gemini_zip_instructions(
        recipe,
        stages,
        narration,
        base_room_filename=base_copy_name,
    )
    gemini_file = out_dir / MANUAL_GEMINI_INSTRUCTIONS_FILENAME
    gemini_file.write_text(gemini_instructions, encoding="utf-8")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if step_summary:
        try:
            server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
            repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
            ref_name = os.environ.get("GITHUB_REF_NAME", "main").strip() or "main"
            rel_room = str(recipe["room"]["path"]).replace("\\", "/").lstrip("/")
            with open(step_summary, "a", encoding="utf-8") as sf:
                sf.write(f"## Manual Makeover Prompts — `{recipe['recipe_code']}`\n\n")
                sf.write(f"- **Room:** {recipe['room']['room_type']} (`image_id={recipe['image_id']}`)\n")
                sf.write(f"- **ZIP auto-instructions:** **`{MANUAL_GEMINI_INSTRUCTIONS_FILENAME}`** (sorts first inside the zip so Gemini knows what to do right away)\n")
                sf.write(f"- **Image to upload for Stage 0:** `{rel_room}` (included as `{base_copy_name}` inside the zip and embedded in `{MANUAL_HTML_FILENAME}`)\n")
                if repo:
                    blob_url = f"{server}/{repo}/blob/{ref_name}/{rel_room}"
                    raw_url = f"{blob_url}?raw=true"
                    sf.write(f"- **Direct link to open/save image:** [{src_room_path.name}]({blob_url})\n")
                    sf.write(f"- **Script source:** `{script_source}`\n\n")
                    sf.write(f"![Base room {recipe['image_id']}: {recipe['room']['room_type']}]({raw_url})\n\n")
                else:
                    sf.write(f"- **Script source:** `{script_source}`\n\n")
                sf.write("### Easiest Next Steps (Send Whole ZIP to Gemini)\n")
                sf.write("1. Download **`manual-prompts-pack`** below and upload the **entire `.zip` file straight into Gemini** (no unzipping or copying needed!).\n")
                sf.write(f"2. If Gemini asks what to do, reply with one line: **`Follow {MANUAL_GEMINI_INSTRUCTIONS_FILENAME}`** — then reply **`next`** after each image until all {STAGE_COUNT} stages are generated.\n")
                sf.write(f"3. Save the images as `stage_0.png` through `stage_{FINAL_STAGE_INDEX}.png`, upload them plus **`recipe.json`** (as-is, do not edit) into **`manual_stages/`** in this repo.\n")
                sf.write("4. Open **Actions → Daily Room Makeover Short → Run workflow** to stitch the final 9:16 video with Kokoro voiceover.\n\n")
                sf.write(f"> Prefer doing it step by step yourself? Unzip and open **`{MANUAL_HTML_FILENAME}`** for one-tap Copy buttons and checkboxes.\n\n")
                sf.write("<details><summary>Raw text backup (optional)</summary>\n\n```text\n" + cheatsheet + "\n```\n\n</details>\n")
        except OSError:
            pass

    return recipe_file, prompts_file


def _cli() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a unique makeover recipe + copy-paste prompts for manual_stages/."
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_MANUAL_DIR),
        help="Folder to write recipe.json and PROMPTS.txt (default: manual_stages).",
    )
    parser.add_argument(
        "--image-id",
        type=int,
        default=None,
        help="Optional standby room ID (1..10). Omit to auto-rotate unused rooms.",
    )
    parser.add_argument(
        "--no-gemini",
        action="store_true",
        help="Skip Gemini API script drafting and use the instant deterministic script.",
    )
    args = parser.parse_args()

    recipe_file, prompts_file = write_manual_recipe_pack(
        manual_dir=args.output_dir,
        preferred_image_id=args.image_id,
        use_gemini=not args.no_gemini,
    )
    print(f"Created Gemini brief:  {Path(args.output_dir) / MANUAL_GEMINI_INSTRUCTIONS_FILENAME}")
    print(f"Created easy guide:    {Path(args.output_dir) / MANUAL_HTML_FILENAME}")
    print(f"Created manual recipe: {recipe_file}")
    print(f"Created prompt sheet:  {prompts_file}")
    print("\n" + prompts_file.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
