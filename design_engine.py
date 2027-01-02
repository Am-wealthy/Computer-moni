"""Combinatorial luxury interior design engine (10 rooms x 6 x 5 x 4 x 5 x 6 = 36,000 recipes).

Draws a never-before-used recipe code (e.g. IMG02-P1-F3-R2-W4-L5) combining:
  - Standby room photo IMG01..IMG10 (public/assets/aistudio/)
  - Pool A: Color Palette & Walls (P1..P6)
  - Pool B: Furniture Upgrade (F1..F5)
  - Pool C: Floor Rug Texture (R1..R4)
  - Pool D: Wall Frames & Wall Styling (W1..W5)
  - Pool E: Fancy Lights, Fairy Wire Lights & Cozy Decor (L1..L6)

Persists used recipe codes to recipe_history.json so no exact combination repeats.
"""

from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any

from room_library import ASSETS_DIR, BASE_ROOM_LIBRARY

DEFAULT_HISTORY_PATH = Path("recipe_history.json")
MAX_END_TAIL_SEC = 0.45  # Strictly under 0.5s after final spoken word

POOL_A_PALETTES: list[dict[str, str]] = [
    {
        "code": "P1",
        "name": "Champagne & Charcoal",
        "wall_finish": "smooth matte off-white walls",
        "fabric_detail": "crisp white and charcoal sofa/bed cushions, throw blanket, and floor-length soft champagne window drapes",
        "detail": "Smooth matte off-white walls, crisp white and charcoal fabrics, floor-length soft champagne drapes",
    },
    {
        "code": "P2",
        "name": "Warm Japandi",
        "wall_finish": "warm beige limewash matte walls",
        "fabric_detail": "oatmeal linen sofa/bed cushions, textured throw blanket, and sheer ivory window curtains",
        "detail": "Warm beige limewash walls, oatmeal linen fabrics, sheer ivory curtains",
    },
    {
        "code": "P3",
        "name": "Emerald & Slate",
        "wall_finish": "soft warm grey matte walls",
        "fabric_detail": "cream fabrics with deep emerald green throw pillows and blanket, and light grey window drapes",
        "detail": "Soft warm grey walls, cream fabrics with deep emerald green throw pillows and blanket, light grey drapes",
    },
    {
        "code": "P4",
        "name": "Terracotta & Sand",
        "wall_finish": "warm sand-cream matte plaster walls",
        "fabric_detail": "sand-colored sofa/bed upholstery, burnt terracotta throw pillows and draped throw blanket, and beige window curtains",
        "detail": "Warm sand-cream walls, sand-colored upholstery, burnt terracotta accent pillows and throw, beige curtains",
    },
    {
        "code": "P5",
        "name": "Sage & Alabaster",
        "wall_finish": "crisp warm white matte walls",
        "fabric_detail": "muted sage green throw pillows, cozy throw blanket, and warm alabaster linen window drapes",
        "detail": "Crisp white walls, muted sage green textiles, warm alabaster linen drapes",
    },
    {
        "code": "P6",
        "name": "Navy & Warm Taupe",
        "wall_finish": "warm taupe matte walls",
        "fabric_detail": "crisp white and deep navy blue throw pillows, cozy blanket, and soft cream window curtains",
        "detail": "Warm taupe walls, crisp white and deep navy blue fabrics, soft cream curtains",
    },
]

POOL_B_FURNITURE: list[dict[str, str]] = [
    {
        "code": "F1",
        "name": "Sleek White Minimalist",
        "detail": "matte white handleless modern furniture with clean lines",
    },
    {
        "code": "F2",
        "name": "Light Natural Oak",
        "detail": "Scandinavian-style light oak wood furniture with tapered legs",
    },
    {
        "code": "F3",
        "name": "Rich Walnut & Brass",
        "detail": "mid-century dark walnut wood furniture with brushed brass hardware",
    },
    {
        "code": "F4",
        "name": "Matte Black & Industrial Wood",
        "detail": "matte black metal frames paired with warm rustic wood tops",
    },
    {
        "code": "F5",
        "name": "Woven Rattan & Cream",
        "detail": "modern cream wood furniture with woven rattan cane drawer fronts",
    },
]

POOL_C_RUGS: list[dict[str, str]] = [
    {
        "code": "R1",
        "name": "Plush Cream Shaggy Rug",
        "detail": "plush high-pile cream shaggy area rug anchoring the room",
    },
    {
        "code": "R2",
        "name": "Geometric Jute/Sisal Rug",
        "detail": "flatwoven geometric neutral jute and sisal area rug",
    },
    {
        "code": "R3",
        "name": "Vintage Persian Neutral Rug",
        "detail": "vintage faded Persian-style muted neutral area rug",
    },
    {
        "code": "R4",
        "name": "Moroccan Berber Wool Rug",
        "detail": "textured Moroccan Berber wool rug with subtle diamond lines",
    },
]

POOL_D_WALL_STYLING: list[dict[str, str]] = [
    {
        "code": "W1",
        "name": "Gallery Frame Trio",
        "detail": "a symmetrical set of 3 matching thin black-framed minimalist abstract art prints mounted neatly on the main wall above the bed or sofa",
    },
    {
        "code": "W2",
        "name": "Statement Frame & Floating Shelf",
        "detail": "one large warm-oak framed botanical artwork paired with a sleek floating wooden wall shelf holding small ceramic vases and trailing ivy",
    },
    {
        "code": "W3",
        "name": "Gold-Framed Duo & Round Mirror",
        "detail": "two brushed-gold framed modern neutral art pieces flanking a stylish round decorative wall mirror",
    },
    {
        "code": "W4",
        "name": "Oversized Canvas & Photo Grid",
        "detail": "a large textured neutral canvas centerpiece accented by a neat grid of small polaroid-style aesthetic photo frames",
    },
    {
        "code": "W5",
        "name": "Woven Wall Basket & Frame Combo",
        "detail": "a curated cluster of textured boho-modern woven wall decor pieces alongside two warm wooden picture frames",
    },
]

POOL_E_LIGHTING_DECOR: list[dict[str, str]] = [
    {
        "code": "L1",
        "name": "Fairy String Lights & Ceramic Lamp",
        "detail": "warm golden fairy wire string lights draped delicately along the headboard or sofa wall and curtain rod, turned ON and glowing brightly, paired with a glowing ceramic globe lamp and stacked aesthetic books on the side table",
    },
    {
        "code": "L2",
        "name": "Warm LED Backlight & Gold Dome Lamp",
        "detail": "soft warm-amber hidden LED strip glow turned ON behind the headboard or main furniture, a brushed brass mushroom dome lamp glowing warmly, and a tall potted indoor fiddle-leaf fig plant",
    },
    {
        "code": "L3",
        "name": "Curtain Fairy Lights & Hanging Pendant",
        "detail": "cascading warm white fairy wire lights woven through the sheer window drapes and turned ON, a modern hanging pendant light glowing warmly, and a textured throw blanket draped across the corner",
    },
    {
        "code": "L4",
        "name": "Wrapped Fairy Lights & Pleated Lamp",
        "detail": "delicate warm copper-wire fairy lights wrapped around a tall indoor plant and headboard or seating frame and turned ON, paired with a glowing pleated-shade table lamp and scented candle tray",
    },
    {
        "code": "L5",
        "name": "Gold Wall Sconces & Mirrored Tray",
        "detail": "modern warm-glowing gold wall sconces mounted beside the wall frames and turned ON, a decorative mirrored tray with lit candles and a small vase on the table, and plush accent cushions",
    },
    {
        "code": "L6",
        "name": "Statement Pendant & Layered Lamps",
        "detail": "a statement woven or modern ceiling pendant light casting warm ambient glow, a sleek side-table lamp turned ON, and lush trailing pothos greenery on a corner stand",
    },
]

OPENING_HOOKS: list[str] = [
    "Wait until you see this {room} go from outdated to {palette} luxury.",
    "One {room}, seven fast upgrades, and a completely new {palette} glow.",
    "Watch us rebuild this {room} into a cozy {palette} retreat step by step.",
    "Can we turn this {room} into {palette} magazine perfection step by step?",
    "Stop scrolling—this {room} is about to get the ultimate {palette} makeover.",
    "You won't believe it's the same {room} once the {lights} turn on.",
]

BASE_NEGATIVE_TAIL = (
    "watermark, text overlay, logo, unlit dark lamps, floating crooked frames, "
    "distorted furniture, warped walls, blurry, low quality"
)

TOTAL_UNIQUE_RECIPES = (
    len(BASE_ROOM_LIBRARY)
    * len(POOL_A_PALETTES)
    * len(POOL_B_FURNITURE)
    * len(POOL_C_RUGS)
    * len(POOL_D_WALL_STYLING)
    * len(POOL_E_LIGHTING_DECOR)
)


def format_recipe_code(image_id: int, p: str, f: str, r: str, w: str, l: str) -> str:
    return f"IMG{image_id:02d}-{p}-{f}-{r}-{w}-{l}"


def _load_history(history_path: Path) -> dict[str, Any]:
    if not history_path.exists():
        return {"used_codes": [], "remaining_image_ids": [], "last_image_id": None, "runs": []}
    try:
        raw = json.loads(history_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return {
                "used_codes": list(raw.get("used_codes") or []),
                "remaining_image_ids": [int(x) for x in (raw.get("remaining_image_ids") or [])],
                "last_image_id": raw.get("last_image_id"),
                "runs": list(raw.get("runs") or [])[-200:],
            }
    except (OSError, ValueError, TypeError):
        pass
    return {"used_codes": [], "remaining_image_ids": [], "last_image_id": None, "runs": []}


def _save_history(history_path: Path, data: dict[str, Any]) -> None:
    try:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


def get_indexed_rooms(assets_dir: Path = ASSETS_DIR) -> list[dict[str, Any]]:
    """Return all standby rooms with 1-based image_id (1..10) and resolved file path."""
    rooms: list[dict[str, Any]] = []
    for idx, entry in enumerate(BASE_ROOM_LIBRARY, start=1):
        img_path = assets_dir / entry["filename"]
        if img_path.is_file():
            rooms.append({**entry, "image_id": idx, "path": str(img_path)})
    return rooms


def draw_unique_recipe(
    history_path: str | Path = DEFAULT_HISTORY_PATH,
    assets_dir: str | Path = ASSETS_DIR,
    preferred_image_id: int | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Draw a never-before-used combinatorial recipe across all 5 pools and log it."""
    rooms = get_indexed_rooms(Path(assets_dir))
    if not rooms:
        raise FileNotFoundError(f"No standby room images found in {assets_dir}")

    chooser = rng or random.Random()
    by_id = {r["image_id"]: r for r in rooms}
    hist_file = Path(history_path)
    history = _load_history(hist_file)
    used_codes = set(history["used_codes"])

    remaining = [iid for iid in history["remaining_image_ids"] if iid in by_id]
    if preferred_image_id is not None and preferred_image_id in by_id:
        image_id = preferred_image_id
        if image_id in remaining:
            remaining.remove(image_id)
    else:
        if not remaining:
            remaining = [r["image_id"] for r in rooms]
            chooser.shuffle(remaining)
            if len(remaining) > 1 and remaining[0] == history.get("last_image_id"):
                swap = chooser.randrange(1, len(remaining))
                remaining[0], remaining[swap] = remaining[swap], remaining[0]
        image_id = remaining.pop(0)

    room_entry = by_id[image_id]
    chosen_combo = None
    for _ in range(500):
        pa = chooser.choice(POOL_A_PALETTES)
        pb = chooser.choice(POOL_B_FURNITURE)
        pc = chooser.choice(POOL_C_RUGS)
        pd = chooser.choice(POOL_D_WALL_STYLING)
        pe = chooser.choice(POOL_E_LIGHTING_DECOR)
        code = format_recipe_code(image_id, pa["code"], pb["code"], pc["code"], pd["code"], pe["code"])
        if code not in used_codes:
            chosen_combo = (code, pa, pb, pc, pd, pe)
            break

    if chosen_combo is None:
        # Exhaustive deterministic scan fallback
        for pa in POOL_A_PALETTES:
            for pb in POOL_B_FURNITURE:
                for pc in POOL_C_RUGS:
                    for pd in POOL_D_WALL_STYLING:
                        for pe in POOL_E_LIGHTING_DECOR:
                            code = format_recipe_code(
                                image_id, pa["code"], pb["code"], pc["code"], pd["code"], pe["code"]
                            )
                            if code not in used_codes:
                                chosen_combo = (code, pa, pb, pc, pd, pe)
                                break
                        if chosen_combo:
                            break
                    if chosen_combo:
                        break
                if chosen_combo:
                    break
            if chosen_combo:
                break

    if chosen_combo is None:
        raise RuntimeError(f"All combinations exhausted for image_id={image_id}.")

    code, pa, pb, pc, pd, pe = chosen_combo
    seed = chooser.randint(1, 2_147_483_000)
    denoising = round(chooser.uniform(0.45, 0.60), 2)

    history["used_codes"].append(code)
    history["remaining_image_ids"] = remaining
    history["last_image_id"] = image_id
    history["runs"].append(
        {
            "recipe_code": code,
            "image_id": image_id,
            "seed": seed,
            "denoising_strength": denoising,
            "timestamp": int(time.time()),
        }
    )
    _save_history(hist_file, history)

    return {
        "recipe_code": code,
        "image_id": image_id,
        "room": room_entry,
        "pool_a": pa,
        "pool_b": pb,
        "pool_c": pc,
        "pool_d": pd,
        "pool_e": pe,
        "seed": seed,
        "denoising_strength": denoising,
    }


def _negative_for_room(room_entry: dict[str, Any]) -> str:
    return f"{room_entry.get('issues_to_fix', 'loud mismatched colors')}, {BASE_NEGATIVE_TAIL}"


STAGE_COUNT = 8
FINAL_STAGE_INDEX = STAGE_COUNT - 1
STAGE_KEYS: tuple[str, ...] = tuple(f"stage_{i}" for i in range(STAGE_COUNT))


def build_stage_prompts(recipe: dict[str, Any]) -> list[dict[str, Any]]:
    """Build exact Positive + Negative prompts for the 8-stage sequential img2img chain (0..7)."""
    room = recipe["room"]
    pa, pb, pc, pd, pe = (
        recipe["pool_a"],
        recipe["pool_b"],
        recipe["pool_c"],
        recipe["pool_d"],
        recipe["pool_e"],
    )
    strength = float(recipe.get("denoising_strength", 0.52))
    neg = _negative_for_room(room)

    wall_finish = pa.get("wall_finish", pa["detail"])
    fabric_detail = pa.get("fabric_detail", pa["detail"])

    return [
        {
            "stage": 0,
            "key": "stage_0",
            "title": "Clean Slate",
            "action_type": "Cleanup & Prep",
            "positive": (
                "Keep 100% of the room's exact structure, camera angle, windows, doors, TV, ceiling, "
                "and flooring completely unchanged. Seamlessly remove all watermarks, logos, loose "
                "clutter, cords, remotes, and mess while preserving natural realistic lighting and textures."
            ),
            "negative": neg,
            "denoising_strength": round(max(0.45, min(0.50, strength)), 2),
            "target_x_pct": 50.0,
            "target_y_pct": 50.0,
            "verify_hint": "watermarks and loose clutter removed cleanly",
        },
        {
            "stage": 1,
            "key": "stage_1",
            "title": "Paint & Walls",
            "action_type": "Wall Refresh",
            "positive": (
                "Keep all previous stage cleanup plus the exact room architecture, window placement, "
                "doors, TV, ceiling layout, flooring, furniture layout, and camera angle completely unchanged. "
                f"Repaint ONLY the wall surfaces to {wall_finish} ({pa['name']} palette) — "
                "do NOT paint doors, furniture, TV, or ceiling. Replace any loud wallpaper or mismatched wall colors with a refined matte finish."
            ),
            "negative": neg,
            "denoising_strength": strength,
            "target_x_pct": 50.0,
            "target_y_pct": 38.0,
            "verify_hint": f"walls refreshed into {pa['name']} matte finish",
        },
        {
            "stage": 2,
            "key": "stage_2",
            "title": pa["name"],
            "action_type": "Curtains & Fabrics",
            "positive": (
                f"Keep the EXACT wall paint color ({wall_finish}) from Stage 1 completely unchanged — DO NOT repaint the walls. "
                "Keep the exact room architecture, doors, TV, ceiling, flooring, and camera angle completely unchanged. "
                f"Upgrade fabrics with: {fabric_detail}. "
                "STRICT PLACEMENT RULES: place throw pillows and blankets ONLY on the sofa, armchair, or bed — NEVER on TV consoles or tables. "
                "Hang curtains ONLY on existing windows — NEVER over solid doors or blank walls."
            ),
            "negative": neg,
            "denoising_strength": strength,
            "target_x_pct": 25.0,
            "target_y_pct": 55.0,
            "verify_hint": f"curtains and main fabrics coordinated to {pa['name']}",
        },
        {
            "stage": 3,
            "key": "stage_3",
            "title": pb["name"],
            "action_type": "Furniture Upgrade",
            "positive": (
                f"Keep ALL previous transformations ({wall_finish} walls and {pa['name']} fabrics/pillows) "
                "plus the exact room architecture, doors, TV screen, and camera angle completely unchanged. "
                f"Upgrade the coffee table, nightstands, side tables, or TV media console to: {pb['detail']}. "
                "Keep the sofa/bed, doors, and wall-mounted TV intact and unwarped with realistic shadows."
            ),
            "negative": neg,
            "denoising_strength": strength,
            "target_x_pct": 58.0,
            "target_y_pct": 58.0,
            "verify_hint": f"upgraded {pb['name']} furniture piece cleanly rendered",
        },
        {
            "stage": 4,
            "key": "stage_4",
            "title": pc["name"],
            "action_type": "Floor Rug Layer",
            "positive": (
                f"Keep ALL previous transformations ({wall_finish} walls, {pa['name']} fabrics, and "
                f"{pb['name']} furniture) plus the exact room architecture, doors, TV, and camera angle completely "
                f"unchanged. Lay a large properly sized {pc['detail']} neatly centered beneath the coffee table and "
                "front legs of the sofa (or under the bed). NEVER place a tiny rug directly in front of a doorway."
            ),
            "negative": neg,
            "denoising_strength": round(min(0.58, max(0.46, strength)), 2),
            "target_x_pct": 48.0,
            "target_y_pct": 66.0,
            "verify_hint": f"floor rug ({pc['name']}) clearly centered on the seating floor",
        },
        {
            "stage": 5,
            "key": "stage_5",
            "title": pd["name"],
            "action_type": "Wall Frames & Art",
            "positive": (
                f"Keep ALL previous transformations ({wall_finish} walls, {pa['name']} fabrics, "
                f"{pb['name']} furniture, and {pc['name']}) plus the exact room architecture, doors, TV screen, "
                f"and camera angle completely unchanged. Mount {pd['detail']} cleanly level on EMPTY wall space "
                "(above the sofa or bare wall panel). NEVER cover, block, or replace the wall-mounted TV or doors."
            ),
            "negative": neg,
            "denoising_strength": round(min(0.58, max(0.47, strength + 0.02)), 2),
            "target_x_pct": 30.0,
            "target_y_pct": 40.0,
            "verify_hint": f"wall styling ({pd['name']}) mounted on bare wall without covering TV",
        },
        {
            "stage": 6,
            "key": "stage_6",
            "title": "Glowing Lights",
            "action_type": "Fairy Lights & Lamps",
            "positive": (
                f"Keep ALL previous transformations ({wall_finish} walls, {pa['name']} fabrics, "
                f"{pb['name']} furniture, {pc['name']}, and {pd['name']}) plus the exact room "
                "architecture, doors, TV, and camera angle completely unchanged. Install and TURN ON warm golden lighting from: "
                f"{pe['detail']}. STRICT PLACEMENT: hang fairy lights neatly along curtains, window frames, headboard, or wall art — "
                "NEVER wrap wires around floor speakers, TV screens, or entry doors. Every lamp and light must glow warmly."
            ),
            "negative": neg,
            "denoising_strength": round(min(0.60, max(0.50, strength + 0.04)), 2),
            "target_x_pct": 25.0,
            "target_y_pct": 44.0,
            "verify_hint": f"glowing lights ({pe['name']}) visibly turned on",
        },
        {
            "stage": 7,
            "key": "stage_7",
            "title": "Final Cozy Reveal",
            "action_type": "Styling & Reveal",
            "positive": (
                f"Keep ALL previous transformations ({wall_finish} walls, {pa['name']} fabrics, "
                f"{pb['name']} furniture, {pc['name']}, {pd['name']}, and glowing {pe['name']}) plus "
                "the exact room architecture, doors, TV, and camera angle completely unchanged. Finish the room with "
                "clearly visible editorial styling: lush potted indoor greenery in the corner, styled ceramic tray with "
                "stacked books and lit candles on the coffee table (or console), neatly arranged throw pillows on the seating, "
                "and rich golden ambient evening glow showcasing all three layers clearly — "
                f"(1) FLOOR RUG: {pc['detail']}; (2) WALL FRAMES: {pd['detail']}; "
                f"(3) GLOWING LIGHTS: {pe['detail']}."
            ),
            "negative": neg,
            "denoising_strength": round(min(0.56, max(0.45, strength)), 2),
            "target_x_pct": 50.0,
            "target_y_pct": 50.0,
            "verify_hint": f"final reveal with floor rug ({pc['name']}), wall frames ({pd['name']}), and glowing lights ({pe['name']})",
        },
    ]


def build_stage3_retry_prompt(base_positive: str, missing_layers: list[str], recipe: dict[str, Any]) -> str:
    """Boost prompt emphasis on any missing/dark layer detected during the final stage quality gate."""
    boost_parts: list[str] = []
    if "floor_rug" in missing_layers:
        boost_parts.append(f"MUST CLEARLY SHOW THE FLOOR RUG: {recipe['pool_c']['detail']}")
    if "wall_frames" in missing_layers:
        boost_parts.append(f"MUST CLEARLY SHOW MOUNTED WALL FRAMES: {recipe['pool_d']['detail']}")
    if "glowing_lights" in missing_layers:
        boost_parts.append(
            f"MUST TURN ON AND BRIGHTLY GLOW ALL LAMPS & FAIRY WIRE LIGHTS: {recipe['pool_e']['detail']}"
        )
    prefix = "CRITICAL VISUAL PRIORITY — " + "; ".join(boost_parts) + ". " if boost_parts else ""
    return prefix + base_positive


def parse_stage3_quality_check(data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Return (passed, missing_layers) requiring rug + wall frames + glowing lights all visible."""
    missing: list[str] = []
    if not bool(data.get("floor_rug_visible")):
        missing.append("floor_rug")
    if not bool(data.get("wall_frames_visible")):
        missing.append("wall_frames")
    if not bool(data.get("glowing_lights_visible")):
        missing.append("glowing_lights")
    return (len(missing) == 0), missing


def compute_tight_end_trim(last_audio_duration: float, max_tail_sec: float = MAX_END_TAIL_SEC) -> float:
    """Ensure the final clip trims cleanly within <= 0.5s after the last spoken word."""
    tail = min(0.45, max(0.15, float(max_tail_sec)))
    return max(0.5, float(last_audio_duration) + tail)


def build_recipe_director_prompt(recipe: dict[str, Any]) -> str:
    room = recipe["room"]
    return (
        "You are an energetic luxury-aesthetic interior design video narrator. "
        f"Write a fresh, punchy 8-part voiceover script for recipe {recipe['recipe_code']} "
        f"transforming a real {room['room_type']}.\n"
        f"- Stage 0 (Clean Slate): remove clutter, cords, and distractions.\n"
        f"- Stage 1 (Paint & Walls): refresh walls into {recipe['pool_a']['name']}.\n"
        f"- Stage 2 (Curtains & Fabrics): {recipe['pool_a']['name']} — {recipe['pool_a']['detail']}.\n"
        f"- Stage 3 (Furniture Upgrade): {recipe['pool_b']['name']} — {recipe['pool_b']['detail']}.\n"
        f"- Stage 4 (Floor Rug): {recipe['pool_c']['name']} — {recipe['pool_c']['detail']}.\n"
        f"- Stage 5 (Wall Frames & Art): {recipe['pool_d']['name']} — {recipe['pool_d']['detail']}.\n"
        f"- Stage 6 (Glowing Lights): turn ON {recipe['pool_e']['name']} — {recipe['pool_e']['detail']}.\n"
        "- Stage 7 (Final Cozy Reveal): finishing throws, pillows, plants, candle tray, and short CTA.\n\n"
        "Return strictly valid JSON with keys stage_0 through stage_7:\n"
        "stage_0 (max 15 words, energetic varied opening hook), "
        "stage_1 (max 16 words naming the refreshed wall finish), "
        "stage_2 (max 18 words naming the exact curtains/fabrics palette), "
        "stage_3 (max 18 words naming the exact furniture upgrade), "
        "stage_4 (max 16 words naming the exact floor rug), "
        "stage_5 (max 18 words naming the exact wall frames/styling), "
        "stage_6 (max 18 words naming the exact glowing lamps/fairy lights), "
        "stage_7 (max 20 words final cozy reveal + quick subscribe call-to-action)."
    )


def get_fallback_recipe_script(recipe: dict[str, Any], rng: random.Random | None = None) -> dict[str, str]:
    chooser = rng or random.Random()
    room_name = recipe["room"]["room_type"].lower()
    pa = recipe["pool_a"]["name"]
    pb = recipe["pool_b"]["name"]
    pc = recipe["pool_c"]["name"]
    pd = recipe["pool_d"]["name"]
    pe = recipe["pool_e"]["name"]
    hook = chooser.choice(OPENING_HOOKS).format(
        room=room_name,
        palette=pa.lower(),
        lights=pe.lower(),
    )
    return {
        "stage_0": hook,
        "stage_1": f"First, we refresh the walls in smooth {pa} tones.",
        "stage_2": f"Next, we coordinate the fabrics and pillows in {pa}.",
        "stage_3": f"Then we swap the dated tables for sleek {pb} furniture.",
        "stage_4": f"Now we center a {pc} beneath the main seating area.",
        "stage_5": f"On the open wall, we mount the {pd} for instant balance.",
        "stage_6": f"Here comes the magic—we turn on the {pe}.",
        "stage_7": (
            f"Final greenery, styled tray, and cozy glow complete this {pa} reveal. "
            "Subscribe for the next makeover!"
        ),
    }
