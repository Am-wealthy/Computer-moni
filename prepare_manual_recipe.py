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
import json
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
                sf.write(f"- **Image to upload into Gemini for Stage 0:** `{rel_room}` (also included in artifact as `{base_copy_name}`)\n")
                if repo:
                    blob_url = f"{server}/{repo}/blob/{ref_name}/{rel_room}"
                    raw_url = f"{blob_url}?raw=true"
                    sf.write(f"- **Direct link to open/save image:** [{src_room_path.name}]({blob_url})\n")
                    sf.write(f"- **Script source:** `{script_source}`\n\n")
                    sf.write(f"![Base room {recipe['image_id']}: {recipe['room']['room_type']}]({raw_url})\n\n")
                else:
                    sf.write(f"- **Script source:** `{script_source}`\n\n")
                sf.write("```text\n" + cheatsheet + "\n```\n\n")
                sf.write("### Next Steps\n")
                sf.write(f"1. Download `manual-prompts-pack` below (contains `{base_copy_name}`, `PROMPTS.txt`, and `recipe.json`) or save the image shown above.\n")
                sf.write(f"2. Open Gemini web, upload `{base_copy_name}` for **Stage 0**, then feed each previous result into **Stage 1 → Stage {FINAL_STAGE_INDEX}**.\n")
                sf.write(f"3. Upload `stage_0.png` through `stage_{FINAL_STAGE_INDEX}.png` and `recipe.json` into **`manual_stages/`** in this repo.\n")
                sf.write("4. Open **Actions → Daily Room Makeover Short → Run workflow** to stitch the final 9:16 video with Kokoro voiceover.\n")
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
    print(f"Created manual recipe: {recipe_file}")
    print(f"Created prompt sheet:  {prompts_file}")
    print("\n" + prompts_file.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
