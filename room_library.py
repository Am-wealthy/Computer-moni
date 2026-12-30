"""Real-room photo library with non-repeating rotation and distinct color-matching palettes.

Every video picks an unused room photograph from public/assets/aistudio/ via a persistent
shuffle-bag so all 10 rooms are used before any room is reused, never repeats the same room
back-to-back, and rotates through distinct color-harmony / styling directions whenever a
room is revisited so no two videos look identical.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from makeover_director import (
    ALLOWED_ACTION_TYPES,
    BASE_IMAGE_SUFFIX,
    ensure_base_prompt_suffix,
    ensure_sequential_edit_prefix,
    normalize_makeover_plan,
    trim_badge,
    trim_to_word_limit,
)

ASSETS_DIR = Path("public/assets/aistudio")
DEFAULT_STATE_PATH = Path("used_rooms.json")

BASE_ROOM_LIBRARY: list[dict[str, Any]] = [
    {
        "id": "yellow-sectional-lounge",
        "filename": "images__3__b2e392c2.jpeg",
        "room_type": "Yellow Sectional Living Room",
        "video_hook_badge": "LOUNGE COLOR FIX",
        "description": (
            "Living room with a bright mustard-yellow sectional sofa and white pillows, "
            "heavy dark patterned curtain, dark patterned rug, black panelled door, "
            "low TV stand, standing fan, fluted white column, and blue LED tray ceiling."
        ),
        "issues_to_fix": (
            "remove the standing fan and cluttered dark patterned rug, soften the harsh "
            "blue ceiling LEDs to warm white, replace heavy dark curtains with breathable "
            "coordinated drapes, and harmonize the loud yellow sofa with grounded tones"
        ),
        "color_palettes": [
            {
                "name": "Warm Terracotta & Linen",
                "colors": "warm sand walls, cream linen curtains, charcoal-trimmed oak TV unit, terracotta and cream cushions",
                "lighting": "warm white recessed and floor lamp lighting replacing the blue LEDs",
            },
            {
                "name": "Sage Green & Walnut",
                "colors": "soft off-white walls, sage-green drapes, walnut media console, woven cream rug, sage and mustard-tied pillows",
                "lighting": "soft warm cove lighting with a brass arched floor lamp",
            },
            {
                "name": "Modern Charcoal & Cream",
                "colors": "matte alabaster walls, warm taupe curtains, matte-black framed art, textured ivory rug, muted rust and charcoal cushions",
                "lighting": "balanced warm 3000K tray ceiling lighting and a sleek corner lamp",
            },
        ],
    },
    {
        "id": "grey-beige-tray-lounge",
        "filename": "images__4__02c6f0e0.jpeg",
        "room_type": "Modern Grey & Beige Living Room",
        "video_hook_badge": "LIVING ROOM GLOW",
        "description": (
            "Spacious tiled living room with a dark grey tufted sofa, beige sofa, grey "
            "accent armchair, small round white coffee table on a grey rug, beige curtains, "
            "narrow wood-slat window, large blank back wall, and blue LED tray ceiling."
        ),
        "issues_to_fix": (
            "fix the harsh blue LED tray ceiling to warm ambient light, fill the stark empty "
            "back wall, balance the mismatched grey and beige seating with cohesive pillows "
            "and a larger grounded rug, and add layered height near the blank corner"
        ),
        "color_palettes": [
            {
                "name": "Champagne Gold & Charcoal",
                "colors": "warm ivory plaster walls, champagne-gold art frames, textured oatmeal rug, cognac and charcoal cushions",
                "lighting": "warm 2700K ceiling cove strip replacing the blue LEDs plus a sculptural floor lamp",
            },
            {
                "name": "Eucalyptus & Warm Oak",
                "colors": "soft greige walls, natural oak wall slats, muted eucalyptus cushions, lush tall indoor tree, woven neutral rug",
                "lighting": "warm diffused pendant glow and matching soft cove lighting",
            },
            {
                "name": "Coastal Slate & Sand",
                "colors": "crisp warm white walls, dusty slate-blue and sand throw pillows, large abstract coastal canvas, cream bouclé ottoman",
                "lighting": "soft warm daylight balance with warm tray lighting",
            },
        ],
    },
    {
        "id": "dark-sofa-tv-lounge",
        "filename": "images__2__7864e4a9.jpeg",
        "room_type": "Dark Sofa TV Lounge",
        "video_hook_badge": "TV WALL UPGRADE",
        "description": (
            "Compact living room with a dark navy-black sofa, clashing lime-green and red "
            "pillows, cluttered wooden coffee table, wall-mounted TV with dangling cord, "
            "round wall clock, tripod floor lamp, two dark doors, and light tiled floor."
        ),
        "issues_to_fix": (
            "clear the remotes and clutter off the coffee table, remove clashing red and "
            "lime pillows, hide the dangling TV cord, replace the small wall clock with "
            "balanced TV wall styling, and tie the dark sofa to the warm wood table"
        ),
        "color_palettes": [
            {
                "name": "Walnut Slat & Cream",
                "colors": "vertical walnut slats framing the TV, warm cream and caramel cushions, matte ceramic coffee tray, soft ivory rug",
                "lighting": "warm hidden LED strip behind the TV panel and warm tripod lamp glow",
            },
            {
                "name": "Olive & Brushed Brass",
                "colors": "olive-green accent pillows, cream knit throw, brass-accented coffee table styling, large framed art above sofa",
                "lighting": "soft warm amber reading glow from the tripod floor lamp",
            },
            {
                "name": "Minimalist Stone & Taupe",
                "colors": "textured warm grey TV backdrop, taupe linen cushions, sculptural white vase, neat low-profile woven rug",
                "lighting": "clean neutral-warm indirect lighting eliminating harsh wall shadows",
            },
        ],
    },
    {
        "id": "ombre-curtain-bedroom",
        "filename": "0699eefe888a0f-modern-3-bedroom-with-facilities-on-550sqm-land-detached-bungalows-for-sale-ologuneru-ibadan-oyo_e88d063b.jpg",
        "room_type": "Master Bedroom Makeover",
        "video_hook_badge": "BEDROOM CALM FIX",
        "description": (
            "White-tiled bedroom with a black upholstered bed, rumpled white sheet, small "
            "bright pink bathmat rug, pink-and-grey ombre curtains, standing pedestal fan, "
            "wall AC unit, small nightstand, and dark wardrobe."
        ),
        "issues_to_fix": (
            "remove the standing fan and tiny mismatched pink mat, tidy and layer the bed "
            "linens, replace the loud pink ombre curtains with cohesive full-length drapes, "
            "and ground the glossy white tile floor with a properly sized area rug"
        ),
        "color_palettes": [
            {
                "name": "Dusty Rose & Charcoal",
                "colors": "crisp white hotel duvet, charcoal runner and layered pillows, muted dusty-rose linen curtains, large cream area rug",
                "lighting": "warm bedside table lamp glow paired with soft ceiling downlights",
            },
            {
                "name": "Warm Taupe & Ivory",
                "colors": "ivory waffle duvet, layered warm taupe cushions, full-length beige linen drapes, textured cream rug, walnut framed art",
                "lighting": "soft golden bedside sconces and warm recessed ceiling light",
            },
            {
                "name": "Sage Retreat & Oak",
                "colors": "crisp white bedding, muted sage throw blanket and pillows, soft cream sheer and sage blackout drapes, natural woven rug",
                "lighting": "airy balanced daylight with warm bedside accent lamp",
            },
        ],
    },
    {
        "id": "caramel-charcoal-lounge",
        "filename": "0650e8326a6cbd-fully-furnished-luxury-one-1-bedroom-apartment-ensuite-mini-flats-short-let-kubwa-abuja_508f509c.jpg",
        "room_type": "Caramel & Charcoal Living Room",
        "video_hook_badge": "COZY LOUNGE EDIT",
        "description": (
            "Living room with tufted caramel armchair and sofa, dark grey tufted sofa, "
            "black-and-white zebra roller blind, walnut-and-white TV wall unit, black "
            "coffee table, dark floral rug, bare white side walls, and wall AC."
        ),
        "issues_to_fix": (
            "remove the busy black floral rug and harsh zebra blind glare, replace the boxy "
            "black coffee table with a lighter harmonized piece, add art and greenery to "
            "bare white walls, and bridge the caramel and grey sofas cleanly"
        ),
        "color_palettes": [
            {
                "name": "Espresso, Cream & Caramel",
                "colors": "large cream geometric rug, walnut coffee table with ceramic tray, cream and caramel cushions unifying both sofas, soft beige drapes",
                "lighting": "warm floor lamp beside the caramel chair and balanced soft ceiling light",
            },
            {
                "name": "Warm Terracotta & Walnut",
                "colors": "linen curtains replacing zebra blinds, terracotta and ivory throw pillows, framed abstract earth-tone art, tall olive tree",
                "lighting": "soft golden afternoon light filtering through sheer linen curtains",
            },
            {
                "name": "Modern Greige & Brass",
                "colors": "muted greige plush rug, round travertine-and-brass coffee table, crisp ivory and charcoal pillows, minimalist brass wall sconce",
                "lighting": "warm boutique-hotel ambient lighting across the seating zone",
            },
        ],
    },
    {
        "id": "luxury-grey-gold-lounge",
        "filename": "838440688_e6243027.jpg",
        "room_type": "Modern Luxury Living Room",
        "video_hook_badge": "LUXURY ROOM POLISH",
        "description": (
            "Bright tiled living room with a light grey sectional, dark charcoal armchairs "
            "with rust cushions, modern circular chandelier, warm gold cove plus blue ceiling "
            "spotlights, bold zebra rug, taupe-and-white curtains, and sleek TV console."
        ),
        "issues_to_fix": (
            "replace the clashing cool blue spotlights so lighting matches the warm gold cove, "
            "swap the distracting zebra rug for a calmer refined pattern, style the empty wall "
            "between the TV and curtains, and add cohesive height and coffee table decor"
        ),
        "color_palettes": [
            {
                "name": "Warm Taupe & Brushed Gold",
                "colors": "soft cream abstract rug, warm taupe and rust velvet pillows, large framed gold-accented wall art, travertine coffee tray with vase",
                "lighting": "uniform warm white spotlights harmonized with the golden cove and chandelier",
            },
            {
                "name": "Deep Emerald & Cream",
                "colors": "plush ivory wool rug, deep emerald and soft cream accent pillows, tall fiddle-leaf fig by the curtains, sculptural brass bowl",
                "lighting": "cohesive warm 3000K recessed lighting replacing blue tint",
            },
            {
                "name": "Architectural Walnut & Ivory",
                "colors": "minimalist ribbed walnut wall accent, warm ivory textured rug, muted cognac leather pouf and pillows, sleek ceramic styling",
                "lighting": "layered warm ambient lighting matching the circular pendant chandelier",
            },
        ],
    },
    {
        "id": "compact-beige-bedroom",
        "filename": "images__1__f13d5d95.jpeg",
        "room_type": "Compact Beige Bedroom",
        "video_hook_badge": "SMALL ROOM MAGIC",
        "description": (
            "Small tiled bedroom with a diamond-tufted beige bed, bold dark patterned sheet, "
            "bulky beige armchair squeezed right against the bed, dark standing fan, pink bag "
            "on top of a floral-decal wardrobe, tiny doormat rug, and mismatched curtains."
        ),
        "issues_to_fix": (
            "remove the clutter bag on the wardrobe, standing fan, and oversized chair blocking "
            "the bed; replace the busy patterned bedding and mismatched curtains; ground the "
            "floor with a proper rug; and add soft warm styling"
        ),
        "color_palettes": [
            {
                "name": "Cream Linen & Honey Oak",
                "colors": "crisp ivory linen bedding, warm oatmeal throw, matching full-length cream curtains, small oak nightstand with lamp, cream braided rug",
                "lighting": "warm bedside table lamp adding cozy depth to both windows",
            },
            {
                "name": "Muted Sage & Warm Sand",
                "colors": "clean sand duvet with muted sage pillows, plain sage-beige curtains, sleek wall art beside window, soft neutral area rug",
                "lighting": "soft warm natural light balanced with a compact sconce",
            },
            {
                "name": "Blush Taupe & Ivory",
                "colors": "white textured quilt, dusty-taupe and blush accent pillows, cohesive sheer ivory drapes, small woven pouf and ceramic vase",
                "lighting": "gentle warm golden bedside glow",
            },
        ],
    },
    {
        "id": "navy-neon-lounge",
        "filename": "068d3de4da9d9d-luxury-1-bedroom-apartment-in-a-serene-environment-mini-flats-short-let-mowe-ofada-ogun_32152261.jpeg",
        "room_type": "Navy Velvet Apartment Lounge",
        "video_hook_badge": "COLOR HARMONY FIX",
        "description": (
            "Lounge with a navy velvet sofa, clashing hot-pink and orange velvet pillows, "
            "striped wood coffee table with remotes and figurine, dangling TV cords, dartboard, "
            "tall dried-grass vase, Afrocentric wall art, and loud red/blue neon ceiling strips."
        ),
        "issues_to_fix": (
            "calm the clashing red and blue neon ceiling strips to warm ambient white, remove "
            "the hot-pink pillows, dog figurine, remotes, and dangling TV cords, replace the "
            "dartboard with refined decor matching the art, and harmonize the navy sofa palette"
        ),
        "color_palettes": [
            {
                "name": "Navy, Ochre & Warm Wood",
                "colors": "muted ochre and cream cushions replacing hot pink, clean walnut-styled coffee table tray, hidden TV cables, framed warm gold accent replacing dartboard",
                "lighting": "soft warm-white recessed cove glow replacing harsh red and blue neon",
            },
            {
                "name": "Midnight Blue & Cream Bouclé",
                "colors": "textured ivory and slate-blue pillows, clean white ceramic vase with pampas grass, crisp cable-free TV wall, plush cream area rug",
                "lighting": "cohesive soft warm gallery lighting across the artwork and sofa",
            },
            {
                "name": "Emerald, Navy & Brass",
                "colors": "deep forest-green and camel cushions, brass coffee table accents, tidy woven basket storage, minimalist vertical wall sconce",
                "lighting": "calm warm amber indirect ceiling strip",
            },
        ],
    },
    {
        "id": "brown-curtain-bedroom",
        "filename": "images_a685c083.jpeg",
        "room_type": "Cozy Bedroom Refresh",
        "video_hook_badge": "MESSY ROOM RESET",
        "description": (
            "Bedroom with a grey upholstered headboard bed covered in rumpled sheets and loose "
            "clothes, clothes piled at the foot of the bed, dark brown curtains, small busy "
            "framed print, dark shaggy doormat rug, and a glowing bedside lamp."
        ),
        "issues_to_fix": (
            "remove all loose clothes and messy bedding from the bed and floor, straighten "
            "and layer fresh hotel-style linens, replace the tiny mismatched wall print and "
            "small rug, and soften the heavy brown curtains to match the headboard"
        ),
        "color_palettes": [
            {
                "name": "Crisp White & Warm Caramel",
                "colors": "fluffy white duvet with folded caramel throw, layered crisp white and taupe pillows, warm oatmeal drapes, large soft beige rug",
                "lighting": "warm inviting bedside lamp balanced with soft daylight",
            },
            {
                "name": "Slate Grey & Soft Linen",
                "colors": "white and light grey layered bedding, woven slate throw, full-length stone-linen curtains, minimalist wide canvas art, plush ivory rug",
                "lighting": "soft warm evening bedside glow",
            },
            {
                "name": "Olive & Natural Wood",
                "colors": "clean ivory quilt, olive-green linen cushions and runner, warm beige sheer-layered curtains, wood-framed botanical print",
                "lighting": "warm diffused nightstand lighting",
            },
        ],
    },
    {
        "id": "gold-wallpaper-bedroom",
        "filename": "single-room-with-kitchen-lekki-ikate-comex27s-with-24-hours-electricity-and-security-8Rp9KJDS7nb8tdbNE7hB_b23fb787.jpg",
        "room_type": "Statement Wallpaper Bedroom",
        "video_hook_badge": "BOLD ROOM REDESIGN",
        "description": (
            "Compact bedroom with bold gold-and-brown Greek-key wallpaper, loud yellow heart-"
            "patterned bedding, shiny silver-and-black patterned curtains, dark wood wardrobe, "
            "tiny nightstand, and grey wood-look tile floor."
        ),
        "issues_to_fix": (
            "tone down the competing patterns by replacing the heart-patterned yellow bedding "
            "and shiny metallic curtains with calm solid textures, harmonize the bold wall "
            "with solid rich neutrals, and add a grounded bedside rug and warm lamp"
        ),
        "color_palettes": [
            {
                "name": "Espresso & Warm Ivory",
                "colors": "calm solid ivory hotel bedding, rich espresso throw runner, matte cream linen curtains replacing shiny metallic drapes, warm woven bedside rug",
                "lighting": "soft warm brass wall sconce replacing harsh glare",
            },
            {
                "name": "Champagne & Charcoal",
                "colors": "charcoal and crisp white layered duvet, soft matte champagne drapes, minimalist black-and-white framed art, plush neutral rug",
                "lighting": "diffused warm bedside lamp balancing the bold wallpaper",
            },
            {
                "name": "Cream & Forest Accent",
                "colors": "clean white duvet, muted deep-green pillows and throw, matte taupe blackout curtains, small ceramic bedside lamp and plant",
                "lighting": "warm inviting 2700K glow harmonizing the gold tones",
            },
        ],
    },
]


def _load_rotation_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {"remaining_ids": [], "last_room_id": None, "used_palettes": {}, "run_count": 0}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {
                "remaining_ids": list(data.get("remaining_ids") or []),
                "last_room_id": data.get("last_room_id"),
                "used_palettes": dict(data.get("used_palettes") or {}),
                "run_count": int(data.get("run_count") or 0),
            }
    except (OSError, ValueError, TypeError):
        pass
    return {"remaining_ids": [], "last_room_id": None, "used_palettes": {}, "run_count": 0}


def _save_rotation_state(state_path: Path, state: dict[str, Any]) -> None:
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError:
        pass


def get_available_rooms(assets_dir: Path = ASSETS_DIR) -> list[dict[str, Any]]:
    """Return catalog entries whose image file exists on disk with a resolved `path`."""
    available: list[dict[str, Any]] = []
    for entry in BASE_ROOM_LIBRARY:
        img_path = assets_dir / entry["filename"]
        if img_path.is_file():
            available.append({**entry, "path": str(img_path)})
    return available


def pick_next_base_room(
    state_path: str | Path = DEFAULT_STATE_PATH,
    assets_dir: str | Path = ASSETS_DIR,
    preferred_id: str | None = None,
    rng: random.Random | None = None,
) -> tuple[dict[str, Any], dict[str, str]]:
    """Pick the next unused real room photo and a non-repeating color palette.

    Uses a shuffle-bag persisted to `state_path`:
      - Every room is used once before any room is reused.
      - Across cycles, the last room of the previous cycle is never picked first.
      - Each time a room is reused, a fresh color-harmony palette is selected.
    """
    available = get_available_rooms(Path(assets_dir))
    if not available:
        raise FileNotFoundError(f"No room library images found in {assets_dir}")

    chooser = rng or random.Random()
    by_id = {r["id"]: r for r in available}
    state_file = Path(state_path)
    state = _load_rotation_state(state_file)

    remaining = [rid for rid in state["remaining_ids"] if rid in by_id]
    if preferred_id and preferred_id in by_id:
        chosen_id = preferred_id
        if chosen_id in remaining:
            remaining.remove(chosen_id)
    else:
        if not remaining:
            remaining = [r["id"] for r in available]
            chooser.shuffle(remaining)
            last_id = state.get("last_room_id")
            if len(remaining) > 1 and remaining[0] == last_id:
                swap_idx = chooser.randrange(1, len(remaining))
                remaining[0], remaining[swap_idx] = remaining[swap_idx], remaining[0]
        chosen_id = remaining.pop(0)

    room_entry = by_id[chosen_id]
    palettes = room_entry["color_palettes"]
    used_for_room: list[str] = list(state["used_palettes"].get(chosen_id) or [])
    unused_palettes = [p for p in palettes if p["name"] not in used_for_room]
    if not unused_palettes:
        # Cycle through palettes again without repeating the most recent palette
        last_palette_name = used_for_room[-1] if used_for_room else None
        candidates = [p for p in palettes if p["name"] != last_palette_name] or palettes
        chosen_palette = chooser.choice(candidates)
        used_for_room = [chosen_palette["name"]]
    else:
        chosen_palette = chooser.choice(unused_palettes)
        used_for_room.append(chosen_palette["name"])

    state["remaining_ids"] = remaining
    state["last_room_id"] = chosen_id
    state["used_palettes"][chosen_id] = used_for_room
    state["run_count"] = int(state.get("run_count") or 0) + 1
    _save_rotation_state(state_file, state)

    return room_entry, dict(chosen_palette)


def build_real_room_director_prompt(
    room_entry: dict[str, Any],
    palette_choice: dict[str, str],
) -> str:
    """Build a Gemini 3-step makeover prompt tailored to a specific real room photo and palette."""
    return (
        "You are an expert interior design director and AI image-prompt engineer creating a "
        "3-step home makeover video starting from an EXISTING real room photograph.\n\n"
        f"Selected Room: {room_entry['room_type']}\n"
        f"What is currently in the photo: {room_entry['description']}\n"
        f"Key eyesores to remove/fix: {room_entry['issues_to_fix']}\n"
        f"Target Color-Harmony Palette for THIS video (keep unique): {palette_choice['name']} — "
        f"{palette_choice['colors']}\n"
        f"Target Lighting Mood: {palette_choice['lighting']}\n\n"
        "Strict Rules:\n"
        "1. Lock the Architecture: Keep the exact camera angle, window placement, doors, ceiling "
        "layout, and floor tiles 100% identical across all 3 edit steps.\n"
        "2. Add or Remove Purposefully: Focus on great color matching, clean lighting balance, "
        "removing clutter/mismatched items, and cohesive styling.\n"
        "3. Sequential Editing: Every step's `image_edit_prompt` must start with "
        "'Based on the previous image...' and explicitly state what stays identical.\n"
        "4. Exact Audio-Visual Match: Each `voiceover_script` must describe only the exact "
        "visual change made in that step.\n"
        "5. Output strictly valid JSON with keys: room_type, video_hook_badge (2-3 words ALL CAPS), "
        f"base_image_prompt (describing this real photo ending with '{BASE_IMAGE_SUFFIX}'), "
        "hook_voiceover (max 15 words), steps (exactly 3 objects with card_title 2-3 words, "
        "action_type strictly one of "
        "'Remove & Refresh Walls' | 'Swap & Rearrange Furniture' | 'Add Decor & Lighting', "
        "image_edit_prompt, voiceover_script max 25 words), and outro_voiceover (max 10 words)."
    )


def get_fallback_plan_for_room(
    room_entry: dict[str, Any],
    palette_choice: dict[str, str],
) -> dict[str, Any]:
    """Return a clean, room- and palette-specific 3-step plan when Gemini text planning is offline."""
    room_type = room_entry["room_type"]
    palette_name = palette_choice["name"]
    colors = palette_choice["colors"]
    lighting = palette_choice["lighting"]

    raw_plan = {
        "room_type": room_type,
        "video_hook_badge": trim_badge(
            room_entry.get("video_hook_badge") or "",
            "ROOM COLOR FIX",
            uppercase=True,
        ),
        "base_image_prompt": ensure_base_prompt_suffix(room_entry["description"]),
        "hook_voiceover": trim_to_word_limit(
            f"Let's elevate this {room_type.lower()} with a cohesive {palette_name.lower()} makeover.",
            15,
        ),
        "steps": [
            {
                "card_title": "Clear & Harmonize",
                "action_type": ALLOWED_ACTION_TYPES[0],
                "image_edit_prompt": ensure_sequential_edit_prefix(
                    f"keep the exact camera angle, windows, doors, ceiling shape, and flooring identical; "
                    f"cleanly fix these eyesores: {room_entry['issues_to_fix']}; "
                    f"shift wall and base tones gently toward {colors}.",
                    room_type,
                ),
                "voiceover_script": trim_to_word_limit(
                    f"First, we clear visual clutter and refresh the base colors toward {palette_name.lower()}.",
                    25,
                ),
            },
            {
                "card_title": "Color-Match Layers",
                "action_type": ALLOWED_ACTION_TYPES[1],
                "image_edit_prompt": ensure_sequential_edit_prefix(
                    f"keep all room architecture and step 1 cleanup identical; "
                    f"upgrade textiles, drapes, rug, and seating accents to match {colors}, "
                    "creating balanced proportion and calm visual cohesion.",
                    room_type,
                ),
                "voiceover_script": trim_to_word_limit(
                    f"Next, we coordinate textiles, rugs, and key accents in {palette_name.lower()} tones.",
                    25,
                ),
            },
            {
                "card_title": "Lighting & Finish",
                "action_type": ALLOWED_ACTION_TYPES[2],
                "image_edit_prompt": ensure_sequential_edit_prefix(
                    f"keep the exact architecture, refreshed surfaces, and coordinated furniture identical; "
                    f"apply {lighting} and add subtle framed art, greenery, and clean tabletop styling.",
                    room_type,
                ),
                "voiceover_script": trim_to_word_limit(
                    "Finally, we balance the lighting and add subtle art and greenery for polish.",
                    25,
                ),
            },
        ],
        "outro_voiceover": trim_to_word_limit("Subscribe for the next room color transformation.", 10),
    }
    return normalize_makeover_plan(raw_plan, fallback_room_type=room_type)
