"""3-step home makeover director prompt builder, strict JSON schema normalizer, and fallbacks.

Enforces:
1. Random room variety (teen bedroom, cluttered living room, messy office, cramped kitchen, master suite).
2. Locked architecture across all 4 images (camera, windows, doors, flooring, ceiling).
3. Sequential edits where every `image_edit_prompt` starts with "Based on the previous image..."
4. Exact audio-visual match with strict word-count caps.
5. `base_image_prompt` ends with the exact locked photography directive.
"""

from __future__ import annotations

import random
from typing import Any

ROOM_TYPES: tuple[str, ...] = (
    "Teenage Boy's Bedroom",
    "Teenage Girl's Bedroom",
    "Cluttered Living Room",
    "Messy Home Office",
    "Cramped Kitchen",
    "Master Suite",
)

ALLOWED_ACTION_TYPES: tuple[str, ...] = (
    "Remove & Refresh Walls",
    "Swap & Rearrange Furniture",
    "Add Decor & Lighting",
)

BASE_IMAGE_SUFFIX = (
    "wide-angle interior photography, natural daylight, locked tripod camera, realistic textures."
)

EDIT_PROMPT_PREFIX = "Based on the previous image"

MAX_HOOK_WORDS = 15
MAX_STEP_VO_WORDS = 25
MAX_OUTRO_WORDS = 10


def trim_to_word_limit(text: str, max_words: int) -> str:
    """Keep narration concise within a strict word cap without dangling fragments."""
    cleaned = " ".join(str(text or "").split()).strip()
    if not cleaned:
        return ""
    words = cleaned.split()
    if len(words) <= max_words:
        return cleaned
    trimmed = " ".join(words[:max_words]).rstrip(",;:-—")
    if trimmed and trimmed[-1] not in ".!?":
        trimmed += "."
    return trimmed


def trim_badge(text: str, fallback: str, max_words: int = 3, uppercase: bool = False) -> str:
    """Clamp UI overlay badge labels to 2–3 punchy words."""
    cleaned = " ".join(str(text or "").split()).strip() or fallback
    words = cleaned.split()[:max_words]
    out = " ".join(words)
    return out.upper() if uppercase else out


def ensure_base_prompt_suffix(prompt: str) -> str:
    cleaned = " ".join(str(prompt or "").split()).strip()
    lower_suffix = BASE_IMAGE_SUFFIX.lower()
    if cleaned.lower().endswith(lower_suffix):
        return cleaned
    cleaned = cleaned.rstrip(" .,;")
    if not cleaned:
        return BASE_IMAGE_SUFFIX
    return f"{cleaned}, {BASE_IMAGE_SUFFIX}"


def ensure_sequential_edit_prefix(prompt: str, room_type: str) -> str:
    cleaned = " ".join(str(prompt or "").split()).strip()
    if not cleaned:
        cleaned = (
            f"refine the {room_type.lower()} while keeping the exact camera angle, window placement, "
            "doors, flooring, and ceiling completely unchanged."
        )
    elif not cleaned.lower().startswith(EDIT_PROMPT_PREFIX.lower()):
        first = cleaned[0].lower() + cleaned[1:] if len(cleaned) > 1 else cleaned.lower()
        cleaned = f"{EDIT_PROMPT_PREFIX}, {first}"

    if "camera" not in cleaned.lower() or "window" not in cleaned.lower():
        cleaned = cleaned.rstrip(".") + (
            ". Keep the exact camera angle, window placement, doors, flooring, and ceiling identical."
        )
    return cleaned


def _normalize_action_type(value: Any, index: int) -> str:
    raw = str(value or "").strip().lower()
    for allowed in ALLOWED_ACTION_TYPES:
        if raw == allowed.lower():
            return allowed
    if any(k in raw for k in ("remove", "declutter", "paint", "wall")):
        return ALLOWED_ACTION_TYPES[0]
    if any(k in raw for k in ("swap", "rearrange", "furniture", "bed", "desk", "sofa", "cabinet")):
        return ALLOWED_ACTION_TYPES[1]
    if any(k in raw for k in ("decor", "light", "lamp", "rug", "art")):
        return ALLOWED_ACTION_TYPES[2]
    return ALLOWED_ACTION_TYPES[min(index, len(ALLOWED_ACTION_TYPES) - 1)]


def build_director_prompt(chosen_room_type: str) -> str:
    """Build the exact interior design director prompt enforcing all visual & audio rules."""
    return (
        "You are an expert interior design director and AI image-prompt engineer creating a "
        "3-step home makeover video.\n\n"
        f"Chosen room type for this run: {chosen_room_type}\n"
        "Goal: Start with this room fully furnished with beds, chairs, tables, and everyday items, "
        "but poorly arranged, mismatched, and cluttered. Transform it step-by-step into a cohesive, "
        "professionally designed space by removing clutter, swapping/rearranging furniture, and "
        "adding decor and lighting.\n\n"
        "Strict Rules for Visual Consistency:\n"
        "1. Lock the Architecture: The camera angle, window placement, doors, flooring, and ceiling "
        "must remain 100% identical across all 4 images (Base + 3 Steps).\n"
        "2. Sequential Editing: Each step must build directly on the previous image. Explicitly "
        "state what stays the same in every prompt.\n"
        "3. Exact Audio-Visual Match: The voiceover script for each step must describe only the "
        "exact visual change happening in that step (e.g., do not say 'evening glow' if daylight "
        "is still coming through the window, and do not say 'main wall' if the ceiling is also painted).\n\n"
        "Output Format (Return strictly valid JSON):\n"
        "{\n"
        f'  "room_type": "{chosen_room_type}",\n'
        '  "video_hook_badge": "Short 2-3 word ALL CAPS title for the opening overlay",\n'
        f'  "base_image_prompt": "Fully furnished, poorly arranged, mismatched, cluttered {chosen_room_type} listing specific eyesores to fix later. End with: {BASE_IMAGE_SUFFIX}",\n'
        '  "hook_voiceover": "1-sentence hook introducing this specific room transformation (max 15 words).",\n'
        '  "steps": [\n'
        "    {\n"
        '      "card_title": "Short 2-3 word UI badge text (e.g. Declutter & Paint)",\n'
        '      "action_type": "Remove & Refresh Walls",\n'
        '      "image_edit_prompt": "Based on the previous image, ... execute ONLY this step change while keeping camera angle, windows, doors, flooring, and ceiling identical.",\n'
        '      "voiceover_script": "Crisp 1-2 sentence explanation matching the exact visual change (max 25 words)."\n'
        "    },\n"
        "    {\n"
        '      "card_title": "Furniture Swap",\n'
        '      "action_type": "Swap & Rearrange Furniture",\n'
        '      "image_edit_prompt": "Based on the previous image, ...",\n'
        '      "voiceover_script": "Max 25 words."\n'
        "    },\n"
        "    {\n"
        '      "card_title": "Decor & Lighting",\n'
        '      "action_type": "Add Decor & Lighting",\n'
        '      "image_edit_prompt": "Based on the previous image, ...",\n'
        '      "voiceover_script": "Max 25 words."\n'
        "    }\n"
        "  ],\n"
        '  "outro_voiceover": "Short call-to-action to subscribe (max 10 words)."\n'
        "}"
    )


FALLBACK_MAKEOVER_PLANS: dict[str, dict[str, Any]] = {
    "Teenage Boy's Bedroom": {
        "room_type": "Teenage Boy's Bedroom",
        "video_hook_badge": "BOY'S ROOM MAKEOVER",
        "base_image_prompt": (
            "Fully furnished teenage boy's bedroom with a rumpled twin bed pushed crookedly against the "
            "window wall, a scratched black desk with tangled charging cables and snack wrappers, a wooden "
            "chair buried under hoodies and jeans, mismatched bright blue and orange bedsheets, scuffed "
            "beige walls with peeling posters, cardboard boxes stacked beside the closet door, oak floor, "
            "and a harsh flat ceiling fixture, " + BASE_IMAGE_SUFFIX
        ),
        "hook_voiceover": "Watch this cluttered teenage boy's bedroom transform in three clean steps.",
        "steps": [
            {
                "card_title": "Declutter & Paint",
                "action_type": "Remove & Refresh Walls",
                "image_edit_prompt": (
                    "Based on the previous image, remove all clothes off the chair, clear snack wrappers, "
                    "tangled cables, cardboard boxes, and peeling posters, and repaint only the walls in calm "
                    "matte slate blue while keeping the bed, desk, chair, window placement, door, oak floor, "
                    "ceiling, and locked tripod camera angle completely identical."
                ),
                "voiceover_script": "First, we clear the floor clutter, clothes, and cables, then repaint the walls matte slate blue.",
            },
            {
                "card_title": "Furniture Swap",
                "action_type": "Swap & Rearrange Furniture",
                "image_edit_prompt": (
                    "Based on the previous image, swap the crooked twin bed for a neat centered walnut platform "
                    "bed with crisp charcoal-and-ivory bedding, replace the scratched desk with a sleek oak desk "
                    "and ergonomic black mesh chair aligned flush on the right wall, keeping the slate blue walls, "
                    "window placement, door, oak floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "Next, we center a walnut platform bed and upgrade to a sleek oak desk and mesh chair.",
            },
            {
                "card_title": "Decor & Lighting",
                "action_type": "Add Decor & Lighting",
                "image_edit_prompt": (
                    "Based on the previous image, add a textured woven grey area rug beneath the bed, mount two "
                    "minimalist floating walnut shelves with neat books, hang two framed geometric prints above "
                    "the headboard, and place a matte black desk lamp and bedside lamp while keeping the bed, desk, "
                    "slate blue walls, natural daylight, window, door, floor, ceiling, and camera angle identical."
                ),
                "voiceover_script": "Finally, a woven rug, floating walnut shelves, framed prints, and matte black lamps finish the room.",
            },
        ],
        "outro_voiceover": "Subscribe for more step-by-step home transformations every day.",
    },
    "Teenage Girl's Bedroom": {
        "room_type": "Teenage Girl's Bedroom",
        "video_hook_badge": "GIRL'S ROOM MAKEOVER",
        "base_image_prompt": (
            "Fully furnished teenage girl's bedroom with a crooked white iron bed covered in mismatched neon "
            "pillows and tangled fairy lights, an overcrowded vanity table overflowing with makeup bottles "
            "and tangled cords, a swivel chair heaped with jackets and tote bags, faded pink-beige walls "
            "with taped collage photos, scattered shoes by the bedroom door, pale wood flooring, and a plain "
            "ceiling flush mount, " + BASE_IMAGE_SUFFIX
        ),
        "hook_voiceover": "Let's turn this messy teenage girl's bedroom into a calm retreat.",
        "steps": [
            {
                "card_title": "Declutter & Paint",
                "action_type": "Remove & Refresh Walls",
                "image_edit_prompt": (
                    "Based on the previous image, clear all scattered shoes, jackets, tote bags, loose makeup "
                    "bottles, tangled cords, and taped wall photos, and repaint the walls a soft warm ivory "
                    "plaster shade while keeping the bed, vanity, chair, window, door, pale wood floor, ceiling, "
                    "natural daylight, and locked camera angle completely identical."
                ),
                "voiceover_script": "First, we remove the scattered shoes, clothes, and wall clutter, then repaint the walls warm ivory.",
            },
            {
                "card_title": "Furniture Swap",
                "action_type": "Swap & Rearrange Furniture",
                "image_edit_prompt": (
                    "Based on the previous image, replace the crooked iron bed with an upholstered oatmeal linen "
                    "platform bed centered on the main wall, swap the cluttered vanity for a slim natural oak desk "
                    "with an arched mirror and boucle stool, keeping the warm ivory walls, window, door, pale wood "
                    "floor, ceiling, natural daylight, and camera angle identical."
                ),
                "voiceover_script": "Next, an upholstered oatmeal bed, slim oak vanity desk, and boucle stool straighten the layout.",
            },
            {
                "card_title": "Decor & Lighting",
                "action_type": "Add Decor & Lighting",
                "image_edit_prompt": (
                    "Based on the previous image, lay a soft cream tufted area rug under the bed, hang sheer linen "
                    "curtains flanking the window, add two neutral framed botanical prints over the headboard, and "
                    "place ceramic table lamps with warm linen shades while keeping the bed, desk, ivory walls, "
                    "daylight window, door, floor, ceiling, and camera angle identical."
                ),
                "voiceover_script": "Finally, sheer window curtains, a cream rug, botanical prints, and ceramic lamps complete the look.",
            },
        ],
        "outro_voiceover": "Subscribe now for daily step-by-step room makeovers.",
    },
    "Cluttered Living Room": {
        "room_type": "Cluttered Living Room",
        "video_hook_badge": "LIVING ROOM MAKEOVER",
        "base_image_prompt": (
            "Fully furnished cluttered living room with a sagging brown sofa pushed askew blocking half "
            "the window, a scarred glass coffee table piled with magazines, mugs, and remotes, mismatched "
            "folding chairs, knotted power cords running across the oak floor, laundry baskets beside the "
            "entry door, scuffed yellow-beige walls, and a bare overhead bulb fixture, " + BASE_IMAGE_SUFFIX
        ),
        "hook_voiceover": "Watch this cramped cluttered living room transform in three steps.",
        "steps": [
            {
                "card_title": "Declutter & Paint",
                "action_type": "Remove & Refresh Walls",
                "image_edit_prompt": (
                    "Based on the previous image, remove magazines, mugs, remotes, laundry baskets, loose shoes, "
                    "and tangled power cords, and repaint only the walls crisp warm greige while keeping the sofa, "
                    "coffee table, window placement, door, oak flooring, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "First, we clear all tabletop mess, baskets, and loose cords, then paint the walls warm greige.",
            },
            {
                "card_title": "Furniture Swap",
                "action_type": "Swap & Rearrange Furniture",
                "image_edit_prompt": (
                    "Based on the previous image, swap the sagging brown sofa for a tailored charcoal fabric sofa "
                    "aligned neatly away from the window, replace the scarred glass table with a solid walnut coffee "
                    "table, and replace the folding chairs with one cognac leather accent chair while keeping the "
                    "greige walls, window, door, oak floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "Next, we swap in a tailored charcoal sofa, walnut coffee table, and cognac accent chair.",
            },
            {
                "card_title": "Decor & Lighting",
                "action_type": "Add Decor & Lighting",
                "image_edit_prompt": (
                    "Based on the previous image, place a wide ivory woven wool rug beneath the seating group, add "
                    "a matte black arched floor lamp beside the sofa, hang linen drapery panels framing the window, "
                    "and style framed minimalist prints above the sofa while keeping the sofa, coffee table, accent "
                    "chair, greige walls, daylight, door, floor, ceiling, and camera angle identical."
                ),
                "voiceover_script": "Finally, a woven rug, arched floor lamp, linen curtains, and framed art pull everything together.",
            },
        ],
        "outro_voiceover": "Subscribe for more realistic room transformations every week.",
    },
    "Messy Home Office": {
        "room_type": "Messy Home Office",
        "video_hook_badge": "OFFICE MAKEOVER",
        "base_image_prompt": (
            "Fully furnished messy home office with a wobbling laminate desk overflowing with paper stacks, "
            "coffee cups, and tangled monitor cables, a worn peeling office chair angled awkwardly, leaning "
            "plastic storage bins blocking the closet door, scuffed cool-grey walls, uneven wood flooring, "
            "and harsh glare from a plain ceiling panel, " + BASE_IMAGE_SUFFIX
        ),
        "hook_voiceover": "Let's upgrade this messy home office into a sharp workspace.",
        "steps": [
            {
                "card_title": "Declutter & Paint",
                "action_type": "Remove & Refresh Walls",
                "image_edit_prompt": (
                    "Based on the previous image, clear every paper stack, coffee cup, loose cable, and leaning "
                    "plastic bin, and repaint only the walls deep muted sage green while keeping the desk, chair, "
                    "window placement, closet door, wood floor, ceiling, natural daylight, and camera angle identical."
                ),
                "voiceover_script": "First, we clear all paper piles, bins, and cables, then paint the walls muted sage green.",
            },
            {
                "card_title": "Furniture Swap",
                "action_type": "Swap & Rearrange Furniture",
                "image_edit_prompt": (
                    "Based on the previous image, replace the wobbling laminate desk with a wide solid walnut "
                    "executive desk centered facing the wall, swap the peeling chair for a sleek dark leather "
                    "ergonomic chair, and add a slim low oak credenza against the side wall while keeping the sage "
                    "walls, window, door, wood floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "Next, a solid walnut desk, ergonomic leather chair, and oak credenza replace the worn pieces.",
            },
            {
                "card_title": "Decor & Lighting",
                "action_type": "Add Decor & Lighting",
                "image_edit_prompt": (
                    "Based on the previous image, install vertical walnut acoustic wall slats behind the desk, "
                    "mount a brass adjustable desk lamp and sleek overhead pendant, add a low-pile neutral rug, and "
                    "place a small framed print on the credenza while keeping the desk, chair, credenza, sage walls, "
                    "daylight window, door, floor, ceiling, and camera angle identical."
                ),
                "voiceover_script": "Finally, walnut slat panels, a brass desk lamp, a pendant, and a neutral rug finish the studio.",
            },
        ],
        "outro_voiceover": "Subscribe for fresh workspace makeovers every week.",
    },
    "Cramped Kitchen": {
        "room_type": "Cramped Kitchen",
        "video_hook_badge": "KITCHEN MAKEOVER",
        "base_image_prompt": (
            "Fully furnished cramped apartment kitchen with outdated warped wood cabinets, overcrowded speckled "
            "counters piled with cereal boxes, dish racks, tangled appliance cords, and paper towels, a crooked "
            "metal barstool near the doorway, dingy off-white walls, tiled floor, and harsh bare fluorescent "
            "ceiling light, " + BASE_IMAGE_SUFFIX
        ),
        "hook_voiceover": "Watch this cramped cluttered kitchen become bright and cohesive.",
        "steps": [
            {
                "card_title": "Declutter & Paint",
                "action_type": "Remove & Refresh Walls",
                "image_edit_prompt": (
                    "Based on the previous image, clear all cereal boxes, dish racks, paper towels, and tangled "
                    "cords off the countertops, repaint the dingy walls crisp soft white, and refresh the cabinet "
                    "doors in smooth matte olive green while keeping the exact cabinet layout, counters, window, "
                    "doorway, tiled floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "First, we clear the crowded counters, paint the walls soft white, and refinish cabinets olive green.",
            },
            {
                "card_title": "Furniture Swap",
                "action_type": "Swap & Rearrange Furniture",
                "image_edit_prompt": (
                    "Based on the previous image, swap the speckled countertops for sleek honed white quartz, "
                    "add brushed brass cabinet pulls, and replace the crooked metal stool with two matching oak "
                    "counter stools tucked neatly under the overhang while keeping the olive cabinets, white walls, "
                    "window, door, tiled floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "Next, we swap in honed quartz counters, brass hardware, and matching oak counter stools.",
            },
            {
                "card_title": "Decor & Lighting",
                "action_type": "Add Decor & Lighting",
                "image_edit_prompt": (
                    "Based on the previous image, install warm under-cabinet LED strips illuminating the quartz, "
                    "replace the bare fluorescent fixture with two glass globe brass pendants, add a woven runner "
                    "rug on the tile floor, and place a ceramic utensil crock while keeping the olive cabinets, "
                    "quartz counters, stools, window, door, floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "Finally, under-cabinet lighting, brass globe pendants, and a woven runner complete the kitchen.",
            },
        ],
        "outro_voiceover": "Subscribe now for more smart home makeover plans.",
    },
    "Master Suite": {
        "room_type": "Master Suite",
        "video_hook_badge": "MASTER SUITE MAKEOVER",
        "base_image_prompt": (
            "Fully furnished messy master suite with a large unmade bed squeezed off-center with mismatched "
            "floral and striped bedding, two mismatched scratched nightstands buried in water glasses, chargers, "
            "and paperbacks, a bench draped with wrinkled clothes, scuffed beige walls, bare oak flooring, "
            "and a dated ceiling fan light, " + BASE_IMAGE_SUFFIX
        ),
        "hook_voiceover": "Watch this mismatched master suite become a calm hotel-style bedroom.",
        "steps": [
            {
                "card_title": "Declutter & Paint",
                "action_type": "Remove & Refresh Walls",
                "image_edit_prompt": (
                    "Based on the previous image, remove wrinkled clothes off the bench, clear water glasses, "
                    "chargers, and books from both nightstands, and repaint only the walls warm taupe plaster "
                    "while keeping the bed frame, nightstands, window, door, oak floor, ceiling, daylight, and "
                    "locked tripod camera angle completely identical."
                ),
                "voiceover_script": "First, we clear the clothes and nightstand clutter, then repaint the walls warm taupe plaster.",
            },
            {
                "card_title": "Furniture Swap",
                "action_type": "Swap & Rearrange Furniture",
                "image_edit_prompt": (
                    "Based on the previous image, center a wide upholstered sand-linen king bed with crisp white "
                    "and charcoal layered bedding, swap the mismatched nightstands for two matching fluted walnut "
                    "nightstands, and place a clean upholstered bench at the foot while keeping the taupe walls, "
                    "window, door, oak floor, ceiling, daylight, and camera angle identical."
                ),
                "voiceover_script": "Next, a centered linen king bed, matching fluted walnut nightstands, and foot bench balance the space.",
            },
            {
                "card_title": "Decor & Lighting",
                "action_type": "Add Decor & Lighting",
                "image_edit_prompt": (
                    "Based on the previous image, slide a plush cream wool rug underneath the bed, mount brushed "
                    "brass wall sconces flanking the headboard, hang floor-to-ceiling oatmeal linen drapes over the "
                    "window, and add subtle framed neutral art while keeping the bed, nightstands, taupe walls, "
                    "daylight window, door, floor, ceiling, and camera angle identical."
                ),
                "voiceover_script": "Finally, a plush cream rug, brass wall sconces, linen drapes, and framed art complete the suite.",
            },
        ],
        "outro_voiceover": "Subscribe for more three-step home makeovers daily.",
    },
}


def get_fallback_makeover_plan(room_type: str | None = None) -> dict[str, Any]:
    chosen = room_type if room_type in FALLBACK_MAKEOVER_PLANS else random.choice(ROOM_TYPES)
    plan = FALLBACK_MAKEOVER_PLANS[chosen]
    return normalize_makeover_plan(plan, fallback_room_type=chosen)


def normalize_makeover_plan(
    raw: dict[str, Any],
    fallback_room_type: str | None = None,
) -> dict[str, Any]:
    """Validate and enforce every field and strict rule of the 3-step makeover JSON schema."""
    fallback_room = (
        fallback_room_type if fallback_room_type in ROOM_TYPES else random.choice(ROOM_TYPES)
    )
    base_fallback = FALLBACK_MAKEOVER_PLANS[fallback_room]

    room_type = str(raw.get("room_type") or fallback_room).strip() or fallback_room
    video_hook_badge = trim_badge(
        raw.get("video_hook_badge"),
        fallback=base_fallback["video_hook_badge"],
        max_words=3,
        uppercase=True,
    )
    base_image_prompt = ensure_base_prompt_suffix(
        str(raw.get("base_image_prompt") or base_fallback["base_image_prompt"])
    )
    hook_voiceover = trim_to_word_limit(
        str(raw.get("hook_voiceover") or base_fallback["hook_voiceover"]),
        MAX_HOOK_WORDS,
    )

    raw_steps = raw.get("steps")
    steps_in = raw_steps if isinstance(raw_steps, list) else []
    normalized_steps: list[dict[str, str]] = []
    for idx in range(3):
        src = steps_in[idx] if idx < len(steps_in) and isinstance(steps_in[idx], dict) else {}
        fb = base_fallback["steps"][idx]
        card_title = trim_badge(
            src.get("card_title"),
            fallback=fb["card_title"],
            max_words=3,
            uppercase=False,
        )
        action_type = _normalize_action_type(src.get("action_type") or fb["action_type"], idx)
        image_edit_prompt = ensure_sequential_edit_prefix(
            str(src.get("image_edit_prompt") or fb["image_edit_prompt"]),
            room_type=room_type,
        )
        voiceover_script = trim_to_word_limit(
            str(src.get("voiceover_script") or fb["voiceover_script"]),
            MAX_STEP_VO_WORDS,
        )
        normalized_steps.append(
            {
                "card_title": card_title,
                "action_type": action_type,
                "image_edit_prompt": image_edit_prompt,
                "voiceover_script": voiceover_script,
            }
        )

    outro_voiceover = trim_to_word_limit(
        str(raw.get("outro_voiceover") or base_fallback["outro_voiceover"]),
        MAX_OUTRO_WORDS,
    )

    return {
        "room_type": room_type,
        "video_hook_badge": video_hook_badge,
        "base_image_prompt": base_image_prompt,
        "hook_voiceover": hook_voiceover,
        "steps": normalized_steps,
        "outro_voiceover": outro_voiceover,
    }
