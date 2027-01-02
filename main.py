import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import math
import os
import random
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import edge_tts
from gtts import gTTS
import numpy as np
import requests
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont, ImageOps

from image_pipeline import (
    DEFAULT_SEED,
    ensure_lock_command,
    generate_image as run_redundant_img2img,
    generate_text_to_image as run_redundant_txt2img,
)
from makeover_director import (
    ROOM_TYPES,
    build_director_prompt,
    get_fallback_makeover_plan,
    normalize_makeover_plan,
)
from design_engine import (
    FINAL_STAGE_INDEX,
    STAGE_COUNT,
    STAGE_KEYS,
    build_recipe_director_prompt,
    build_stage3_retry_prompt,
    build_stage_prompts,
    compute_tight_end_trim,
    draw_unique_recipe,
    get_fallback_recipe_script,
    parse_stage3_quality_check,
)
from prepare_manual_recipe import (
    DEFAULT_MANUAL_DIR,
    find_all_manual_stage_images,
    find_manual_stage_image,
    load_manual_recipe_bundle,
)
from room_library import (
    build_real_room_director_prompt,
    get_fallback_plan_for_room,
    pick_next_base_room,
)
from quality_rules import (
    SAFE_X_MAX,
    SAFE_X_MIN,
    SAFE_Y_MAX,
    SAFE_Y_MIN,
    SHORTS_HEIGHT,
    SHORTS_WIDTH,
    TimelineSegmentSpec,
    VoiceLock,
    apply_clean_crop_pil,
    apply_ffmpeg_clean_crop,
    build_and_validate_timeline,
    clamp_box_to_safe_zone,
    clamp_to_safe_zone,
    compute_frame_diff_score,
    compute_region_diff_score,
    compute_safe_card_placement,
    fit_wrapped_text,
    frame_room_for_shorts,
    is_valid_image,
    locate_change_centroid,
    render_ffmpeg_zoompan_clip,
    validate_video_file_with_ffmpeg,
)
from video_animator import generate_video_with_xt

# Compatibility shim: moviepy==1.0.3 references deprecated PIL.Image.ANTIALIAS
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
    vfx,
)

FRAME_WIDTH = SHORTS_WIDTH
FRAME_HEIGHT = SHORTS_HEIGHT
# Cloudflare Workers AI FLUX.2 works cleanly with multiples of 16/64
GEN_WIDTH = 576
GEN_HEIGHT = 1024
FPS = 24
OUTPUT_VIDEO = "final_video.mp4"
TTS_VOICES: tuple[str, ...] = (
    "en-US-AndrewMultilingualNeural",  # Primary default (Andrew, US Baritone)
    "en-US-AndrewNeural",              # 1st fallback
    "en-US-BrianNeural",               # 2nd fallback (Brian, US Clear)
)
TTS_VOICE = TTS_VOICES[0]
LOCKED_VOICE = VoiceLock(engine="edge-tts", voice_id=TTS_VOICE)
GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
]
GEMINI_MODEL = GEMINI_MODELS[0]
CLOUDFLARE_IMAGE_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"

BASE_ENVIRONMENT_PROMPTS = [
    (
        "Architectural interior photography, vertical 9:16 eye-level wide shot of an open, "
        "undecorated modern living room with plain matte plaster walls, bare concrete-look "
        "or oak floor, large daylight window, and a neutral sofa. Unfinished blank canvas "
        "ready for bold color, lighting, material, and architectural transformations. Straight "
        "vertical lines, photorealistic editorial photo, no text or watermark."
    ),
    (
        "Editorial interior photography, vertical 9:16 eye-level shot of a plain minimalist "
        "bedroom before renovation: smooth pale walls, simple platform bed, unadorned ceiling, "
        "bare side window letting in cool daylight. Ready for paint shifts, ambient lighting, "
        "headboard panelling, texture swaps, and dramatic atmosphere changes. Photorealistic."
    ),
    (
        "Architectural photography, vertical 9:16 eye-level shot of a plain compact home studio "
        "and creator desk nook before upgrading: bare drywall, simple flat desk, basic office "
        "chair, harsh flat overhead light. Clean blank canvas ready for acoustic panels, smart "
        "lighting, custom shelving, monitor setup, and surface swaps. Photorealistic."
    ),
    (
        "Editorial interior photography, vertical 9:16 shot of an empty dated apartment kitchen "
        "galley before redesign: flat laminate cabinets, stark white backsplash, plain ceiling "
        "fixture, cool neutral floor. Clean framing ready for cabinet color overhaul, stone "
        "countertops, brass hardware, under-cabinet LEDs, and backsplash texture changes."
    ),
    (
        "Architectural photography, vertical 9:16 shot of a plain covered patio balcony overlooking "
        "city rooftops at overcast dusk: bare concrete slab, plain metal railing, empty stucco "
        "wall. Unfinished outdoor space ready for cedar decking, warm string/cove lighting, "
        "weather mood transformation, seating zone, and sculptural accents. Photorealistic."
    ),
    (
        "Editorial interior photography, vertical 9:16 shot of a quiet apartment entryway hallway "
        "with flat beige walls, basic flush-mount light, bare tile floor, and plain timber door. "
        "Clean straight lines ready for bold architectural millwork, dramatic sconce lighting, "
        "refinished flooring, and mirror/console redesign. Photorealistic."
    ),
]

CREATIVE_FALLBACK_THEMES = [
    {
        "hook_title": "FLAT ROOM TO MOODY LOUNGE",
        "intro": "This flat space lacks warmth and depth. Watch three bold structural upgrades flip the entire mood.",
        "steps": [
            {
                "item_name": "Deep Sage Limewash Paint",
                "item_preview_prompt": "Editorial architectural material swatch photo of rich deep sage green limewash plaster wall finish with subtle brush texture, centered on a dark charcoal surface, studio light, no text.",
                "regenerate_prompt": "Repaint the entire main back wall in a rich deep sage green limewash plaster finish with subtle organic brushstroke texture.",
                "voiceover": "First, repainting the back wall in deep sage limewash immediately gives this room warmth and architectural texture.",
                "center_x_percent": 48.0,
                "center_y_percent": 36.0,
            },
            {
                "item_name": "Recessed Warm LED Cove Lighting",
                "item_preview_prompt": "Clean studio product photo of sleek recessed warm 2700K architectural LED cove lighting strip glowing softly against matte plaster, centered on a dark neutral background, no text.",
                "regenerate_prompt": "Install warm 2700K recessed LED cove lighting along the ceiling edge and add a warm glowing wall sconce casting golden pools of light across the room.",
                "voiceover": "Next, warm recessed cove lighting and a sculptural sconce completely shift the atmosphere from flat daylight to cozy evening glow.",
                "center_x_percent": 50.0,
                "center_y_percent": 27.0,
            },
            {
                "item_name": "Walnut Slat Feature Paneling",
                "item_preview_prompt": "Clean studio product photo of vertical smoked walnut acoustic wood slat wall paneling with rich wood grain, centered on a dark neutral surface, diffused lighting, no text.",
                "regenerate_prompt": "Install floor-to-ceiling vertical smoked walnut wood slat acoustic paneling along the side wall section next to the main wall.",
                "voiceover": "Finally, smoked walnut slat paneling introduces crisp vertical rhythm and ties the warm lighting directly into the space.",
                "center_x_percent": 72.0,
                "center_y_percent": 44.0,
            },
        ],
        "outro": "Paint, lighting, and natural wood completely transformed this space. Follow for the next bold redesign.",
        "cta_text": "Follow for Daily Transformations",
    },
    {
        "hook_title": "STERILE SPACE TO WARM STUDIO",
        "intro": "Notice how cold and washed out this room feels. Let's swap the surfaces, lighting, and atmosphere.",
        "steps": [
            {
                "item_name": "Golden Hour Sunlight Shift",
                "item_preview_prompt": "Atmospheric architectural photography swatch showing warm golden hour diagonal sunlight beams streaming across smooth warm plaster, no text.",
                "regenerate_prompt": "Shift the entire lighting and weather mood to dramatic late-afternoon golden hour sunlight casting warm diagonal amber sunbeams across the walls and floor.",
                "voiceover": "First, shifting the light to golden hour pours rich diagonal sunbeams across every surface and brings instant cinema depth.",
                "center_x_percent": 34.0,
                "center_y_percent": 42.0,
            },
            {
                "item_name": "Honed Travertine Surface Swap",
                "item_preview_prompt": "Clean studio material sample of honed warm beige travertine stone slab with natural porous veining on dark neutral studio background, no text.",
                "regenerate_prompt": "Swap the primary tabletop and focal surface material to thick honed warm travertine stone with subtle natural veining and softly rounded edges.",
                "voiceover": "Next, swapping the main flat surface for honed travertine stone adds sculptural weight and tactile natural variation.",
                "center_x_percent": 50.0,
                "center_y_percent": 56.0,
            },
            {
                "item_name": "Custom Floating Oak Shelving",
                "item_preview_prompt": "Clean studio product photo of minimalist floating white-oak architectural wall shelves with integrated slim warm under-shelf LED bar on dark surface, no text.",
                "regenerate_prompt": "Build minimalist floating white-oak architectural shelves with warm integrated under-shelf LED glow across the open wall area.",
                "voiceover": "Finally, floating oak shelves with warm integrated LEDs turn the dead wall into a balanced functional focal point.",
                "center_x_percent": 56.0,
                "center_y_percent": 35.0,
            },
        ],
        "outro": "Light, stone, and architectural millwork elevated every square inch. Save this for your next upgrade.",
        "cta_text": "Save & Subscribe for More",
    },
    {
        "hook_title": "BASIC ROOM TO TECH SANCTUARY",
        "intro": "This space works fine, yet it feels generic. Watch lighting, materials, and modern tech transform it completely.",
        "steps": [
            {
                "item_name": "Matte Charcoal Feature Wall",
                "item_preview_prompt": "Editorial architectural paint swatch showing deep matte charcoal mineral paint finish with soft velvet sheen on dark surface, no text.",
                "regenerate_prompt": "Repaint the focal wall in deep matte charcoal mineral paint to create dramatic gallery-like contrast.",
                "voiceover": "First, a deep matte charcoal wall anchors the entire room and makes every surface in front of it pop.",
                "center_x_percent": 50.0,
                "center_y_percent": 34.0,
            },
            {
                "item_name": "Brushed Brass Pendant Fixture",
                "item_preview_prompt": "Clean studio product photo of a sleek linear brushed brass architectural pendant light glowing warmly on a dark neutral surface, no text.",
                "regenerate_prompt": "Install a sleek linear brushed brass pendant light suspended cleanly overhead casting warm ambient glow downward.",
                "voiceover": "Next, suspending a linear brushed brass pendant draws the eye upward and layers in rich metallic warmth.",
                "center_x_percent": 52.0,
                "center_y_percent": 29.0,
            },
            {
                "item_name": "Built-In Ambient Backlight Setup",
                "item_preview_prompt": "Clean studio product photo of ultra-thin smart ambient warm-amber LED bias lighting integrated behind architectural wall panel, dark background, no text.",
                "regenerate_prompt": "Add sleek subtle warm-amber smart LED bias backlighting along the lower wall trim and focal furniture silhouette for futuristic cozy depth.",
                "voiceover": "Finally, subtle warm-amber bias lighting outlines the architecture and delivers a crisp modern sanctuary finish.",
                "center_x_percent": 44.0,
                "center_y_percent": 54.0,
            },
        ],
        "outro": "Three deliberate atmospheric shifts turned basic into unforgettable. Subscribe for daily creative builds.",
        "cta_text": "Subscribe for Next Episode",
    },
]

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def load_font(size: int) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def clamp_float(value: Any, low: float, high: float, default: float) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return max(low, min(high, num))


def _extract_image_ref(obj: Any) -> str | None:
    if isinstance(obj, str) and obj.strip():
        return obj.strip()
    if isinstance(obj, dict):
        # Check direct keys first
        for key in ("b64_json", "image", "url"):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        # Check list containers
        for key in ("images", "data"):
            val = obj.get(key)
            if isinstance(val, list) and val:
                found = _extract_image_ref(val[0])
                if found:
                    return found
        # Check nested result envelope
        if "result" in obj:
            return _extract_image_ref(obj["result"])
    return None


def _decode_cloudflare_image(response: requests.Response) -> Image.Image:
    content_type = response.headers.get("Content-Type", "").lower()

    if "application/json" not in content_type:
        return Image.open(io.BytesIO(response.content)).convert("RGB")

    payload = response.json()
    if isinstance(payload, dict) and payload.get("success") is False:
        raise RuntimeError(f"Cloudflare Workers AI error: {payload}")

    ref = _extract_image_ref(payload)
    if not ref:
        raise RuntimeError(
            f"Cloudflare JSON response did not include an image: {str(payload)[:400]}"
        )

    if ref.startswith("http://") or ref.startswith("https://"):
        img_resp = requests.get(ref, timeout=60)
        img_resp.raise_for_status()
        return Image.open(io.BytesIO(img_resp.content)).convert("RGB")

    if ref.startswith("data:") and "," in ref:
        ref = ref.split(",", 1)[1]

    img_bytes = base64.b64decode(ref)
    return Image.open(io.BytesIO(img_bytes)).convert("RGB")


def _encode_reference_jpeg(img: Image.Image, max_side: int) -> bytes:
    ref = img.convert("RGB").copy()
    ref.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    ref.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def cloudflare_generate_or_edit_image(
    prompt: str,
    account_id: str,
    api_token: str,
    width: int = GEN_WIDTH,
    height: int = GEN_HEIGHT,
    reference_image: Image.Image | None = None,
    seed: int | None = None,
) -> Image.Image:
    clean_account = account_id.strip()
    if "/" in clean_account or "http" in clean_account.lower():
        raise RuntimeError(
            "CLOUDFLARE_ACCOUNT_ID must be only your raw Account ID string (no URL or slashes)."
        )

    # Native Workers AI route using the free daily Neurons allocation
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{clean_account}"
        f"/ai/run/{CLOUDFLARE_IMAGE_MODEL}"
    )
    headers = {"Authorization": f"Bearer {api_token}"}

    final_prompt = (
        ensure_lock_command(prompt) if reference_image is not None else prompt[:2000]
    )

    # flux-2-klein-9b recommends <= 512px reference images; retry smaller if needed
    ref_sizes = [512, 384] if reference_image is not None else [0]
    last_err: Exception | None = None

    for ref_max in ref_sizes:
        data: dict[str, str] = {
            "prompt": final_prompt,
            "width": str(width),
            "height": str(height),
        }
        if seed is not None:
            data["seed"] = str(seed)

        try:
            # Always send multipart/form-data (do NOT set Content-Type manually so requests sets the boundary)
            if reference_image is not None:
                ref_bytes = _encode_reference_jpeg(reference_image, ref_max)
                response = requests.post(
                    url,
                    headers=headers,
                    data=data,
                    files={"input_image_0": ("room.jpg", ref_bytes, "image/jpeg")},
                    timeout=120,
                )
            else:
                multipart_fields = [(k, (None, v)) for k, v in data.items()]
                response = requests.post(
                    url,
                    headers=headers,
                    files=multipart_fields,
                    timeout=120,
                )
            if not response.ok:
                raise RuntimeError(
                    f"HTTP {response.status_code}: {response.text[:400]}"
                )
            return _decode_cloudflare_image(response)
        except Exception as exc:
            last_err = exc
            if reference_image is not None and ref_max != ref_sizes[-1]:
                print(f"    Retrying Cloudflare edit with smaller reference image after: {exc}")
                continue

    raise RuntimeError(f"Cloudflare Workers AI image request failed: {last_err}")


def _cap_raw_room_size(img: Image.Image, max_side: int = 1280) -> Image.Image:
    """Keep full uncropped aspect ratio while capping resolution cleanly for AI img2img APIs."""
    rgb = img.convert("RGB").copy()
    w, h = rgb.size
    if max(w, h) > max_side:
        rgb.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return rgb


def _clean_crop_image(img: Image.Image) -> Image.Image:
    """Apply clean watermark-removing framing matching `scale=1120:-1,crop=1080:1920`."""
    with tempfile.TemporaryDirectory() as crop_tmp:
        src_path = str(Path(crop_tmp) / "src.png")
        out_path = str(Path(crop_tmp) / "clean.png")
        img.convert("RGB").save(src_path, format="PNG")
        apply_ffmpeg_clean_crop(src_path, out_path, target_w=FRAME_WIDTH, target_h=FRAME_HEIGHT)
        with Image.open(out_path) as out_img:
            return out_img.convert("RGB").copy()


def _clean_crop_square_preview(img: Image.Image, size: int = 512) -> Image.Image:
    """Slightly zoom/crop square AI-generated previews to remove outer corner watermarks."""
    rgb = img.convert("RGB")
    overscan = int(round(size * 1.08))
    resized = rgb.resize((overscan, overscan), Image.Resampling.LANCZOS)
    margin = (overscan - size) // 2
    return resized.crop((margin, margin, margin + size, margin + size))


def generate_base_room(seed: int, prompt: str | None = None) -> Image.Image:
    chosen_prompt = prompt.strip() if prompt and prompt.strip() else random.choice(BASE_ENVIRONMENT_PROMPTS)
    print(f"    Base environment prompt seed={seed}")
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = str(Path(tmp_dir) / "base_room.png")
        report = run_redundant_txt2img(
            prompt=chosen_prompt,
            output_path=out_path,
            width=GEN_WIDTH,
            height=GEN_HEIGHT,
            seed=seed,
        )
        if report["status"] != "success":
            raise RuntimeError(
                f"All base-environment text-to-image routes failed: {'; '.join(report['errors'])}"
            )
        print(f"    Base environment generated via route: {report['route_used']}")
        with Image.open(report["image_saved_to"]) as img:
            raw = img.convert("RGB").copy()
    cropped = _clean_crop_image(raw)
    ok, reason = is_valid_image(cropped)
    if not ok:
        raise RuntimeError(f"Base environment frame failed validation: {reason}")
    return cropped


def strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _safe_zone_pct_bounds() -> tuple[float, float, float, float]:
    """Convert Shorts Safe Zone pixels (100..900, 450..1250 on 1080x1920) to percentages."""
    return (
        round((SAFE_X_MIN / FRAME_WIDTH) * 100.0, 1),
        round((SAFE_X_MAX / FRAME_WIDTH) * 100.0, 1),
        round((SAFE_Y_MIN / FRAME_HEIGHT) * 100.0, 1),
        round((SAFE_Y_MAX / FRAME_HEIGHT) * 100.0, 1),
    )


def analyze_room_with_gemini(room_img: Image.Image, gemini_api_key: str) -> dict[str, Any]:
    client = genai.Client(api_key=gemini_api_key)

    buf = io.BytesIO()
    room_img.save(buf, format="JPEG", quality=92)
    room_bytes = buf.getvalue()

    min_x_pct, max_x_pct, min_y_pct, max_y_pct = _safe_zone_pct_bounds()
    prompt = (
        f"You are an inventive creative director creating a vertical 9:16 YouTube Shorts "
        f"transformation video ({FRAME_WIDTH}x{FRAME_HEIGHT}) for this exact frame.\n\n"
        "RULE 1 — UNLIMITED CREATIVE TRANSFORMATIONS (NO HARDCODED FORMULAS):\n"
        "Pick EXACTLY 3 genuinely surprising, diverse, high-impact modifications tailored to "
        "this exact scene. DO NOT default to repetitive rug + plant + wall-art checklists! "
        "Choose freely across categories such as:\n"
        "- dramatic paint/limewash/plaster color shifts\n"
        "- architectural lighting (recessed cove LEDs, sconces, linear pendants, skylight glow)\n"
        "- weather, sunlight, or time-of-day atmosphere shifts\n"
        "- swapping flooring, countertops, cabinetry, stone, tile, or wood-slat textures\n"
        "- tech, studio, acoustic, or built-in shelving upgrades\n"
        "- sculptural architectural millwork, mirrors, textiles, or environment shifts.\n"
        "Whatever specific change you narrate in `voiceover`, `regenerate_prompt` MUST visibly "
        "execute that exact change.\n\n"
        "Return ONLY valid JSON matching this exact structure:\n"
        "{\n"
        '  "hook_title": "Short bold 3-5 word hook headline for 0:00 (max 34 chars, ALL CAPS)",\n'
        '  "intro": "Punchy 1-sentence hook (max 18 words) pointing out what can transform.",\n'
        '  "steps": [\n'
        "    {\n"
        '      "item_name": "Short human-friendly transformation name (2-5 words)",\n'
        '      "item_preview_prompt": "Clean studio swatch/product visual of [exact change/material/fixture] centered on a plain dark charcoal studio surface, soft diffused lighting, no text, no watermark.",\n'
        '      "regenerate_prompt": "DELTA-ONLY edit instruction describing ONLY the single transformation, exact material/color/lighting/object, and exact zone in the scene (do NOT re-describe unchanged areas). End with: Keep the subject\'s face, pose, clothing, lighting, and background completely identical to the reference image.",\n'
        '      "voiceover": "Natural 1-2 sentence narration (max 22 words) naming this exact transformation and why it shifts the frame.",\n'
        f'      "center_x_percent": 50,\n'
        f'      "center_y_percent": 45\n'
        "    }\n"
        "  ],\n"
        '  "outro": "Satisfying 1-sentence wrap-up (max 16 words) inviting viewers to subscribe.",\n'
        '  "cta_text": "Short call-to-action button/banner phrase (3-5 words)"\n'
        "}\n\n"
        "COORDINATE RULES (1080x1920 SHORTS SAFE ZONE):\n"
        f"- Identify where the change ACTUALLY occurs in this photo.\n"
        f"- center_x_percent MUST be between {min_x_pct} and {max_x_pct} (x between {SAFE_X_MIN}px and {SAFE_X_MAX}px).\n"
        f"- center_y_percent MUST be between {min_y_pct} and {max_y_pct} (y between {SAFE_Y_MIN}px and {SAFE_Y_MAX}px)."
    )

    response = None
    last_err: Exception | None = None
    used_model = GEMINI_MODEL
    for model_name in GEMINI_MODELS:
        for attempt in range(1, 4):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=room_bytes, mime_type="image/jpeg"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.85,
                    ),
                )
                used_model = model_name
                break
            except Exception as exc:
                last_err = exc
                msg = str(exc).lower()
                if "404" in msg or "not_found" in msg or "no longer available" in msg:
                    print(f"    Gemini model '{model_name}' unavailable ({exc}); trying next...")
                    break
                is_transient = any(
                    k in msg
                    for k in (
                        "503",
                        "unavailable",
                        "high demand",
                        "429",
                        "resource_exhausted",
                        "deadline_exceeded",
                        "timeout",
                        "500",
                        "502",
                        "504",
                    )
                )
                if is_transient and attempt < 3:
                    wait_s = 3.0 * (2 ** (attempt - 1))
                    print(
                        f"    Gemini '{model_name}' temporary error (attempt {attempt}/3); "
                        f"retrying in {wait_s:.0f}s..."
                    )
                    time.sleep(wait_s)
                    continue
                print(f"    Gemini model '{model_name}' failed: {exc}; trying next...")
                break
        if response is not None:
            break

    if response is None:
        chosen = random.choice(CREATIVE_FALLBACK_THEMES)
        print(
            f"    All Gemini models hit errors ({last_err}); using varied fallback theme '{chosen['hook_title']}'."
        )
        return {
            "hook_title": chosen["hook_title"],
            "intro": chosen["intro"],
            "steps": [
                {
                    **s,
                    "regenerate_prompt": ensure_lock_command(s["regenerate_prompt"]),
                    "center_x_percent": clamp_float(s["center_x_percent"], min_x_pct + 2, max_x_pct - 2, 50.0),
                    "center_y_percent": clamp_float(s["center_y_percent"], min_y_pct + 2, max_y_pct - 2, 44.0),
                }
                for s in chosen["steps"]
            ],
            "outro": chosen["outro"],
            "cta_text": chosen["cta_text"],
        }

    print(f"    Scene analysis completed via Gemini model: {used_model}")
    raw_text = (response.text or "").strip()
    if not raw_text:
        raise RuntimeError("Gemini returned an empty response.")

    parsed = json.loads(strip_json_fences(raw_text))
    steps = parsed.get("steps")
    if not isinstance(steps, list) or len(steps) < 3:
        raise RuntimeError(f"Gemini returned invalid steps payload: {parsed}")

    normalized_steps: list[dict[str, Any]] = []
    for raw_step in steps[:3]:
        item_name = str(raw_step.get("item_name", "Design Shift")).strip() or "Design Shift"
        preview_prompt = (
            str(raw_step.get("item_preview_prompt", "")).strip()
            or f"Editorial studio sample showcasing {item_name} on a plain dark neutral background, soft lighting, no text, no watermark."
        )
        regen_prompt = ensure_lock_command(
            str(raw_step.get("regenerate_prompt", "")).strip()
            or f"Visibly execute {item_name} directly on the relevant surface or zone of the scene."
        )
        voiceover = (
            str(raw_step.get("voiceover", f"Introducing {item_name} completely shifts the balance and mood of this frame.")).strip()
        )
        normalized_steps.append(
            {
                "item_name": item_name,
                "item_preview_prompt": preview_prompt,
                "regenerate_prompt": regen_prompt,
                "voiceover": voiceover,
                "center_x_percent": clamp_float(raw_step.get("center_x_percent"), min_x_pct + 2, max_x_pct - 2, 50.0),
                "center_y_percent": clamp_float(raw_step.get("center_y_percent"), min_y_pct + 2, max_y_pct - 2, 44.0),
            }
        )

    return {
        "hook_title": str(parsed.get("hook_title", "BEFORE & AFTER TRANSFORMATION")).strip() or "TRANSFORMATION",
        "intro": str(parsed.get("intro", "Watch three bold shifts completely transform this frame.")).strip(),
        "steps": normalized_steps,
        "outro": str(parsed.get("outro", "Three deliberate transformations completely changed the atmosphere. Subscribe for more.")).strip(),
        "cta_text": str(parsed.get("cta_text", "Subscribe for Daily Edits")).strip() or "Subscribe for More",
    }


def verify_and_locate_change(
    before_img: Image.Image,
    after_img: Image.Image,
    change_name: str,
    fallback_x_pct: float,
    fallback_y_pct: float,
    gemini_api_key: str,
) -> tuple[bool, float, float, str]:
    """Compare BEFORE vs AFTER frames to verify the requested change visibly rendered
    and return dynamic (center_x_percent, center_y_percent) aligned to the actual change pixel zone.
    """
    global_diff = compute_frame_diff_score(before_img, after_img)
    cx_pct_auto, cy_pct_auto, peak_ratio = locate_change_centroid(
        before_img,
        after_img,
        fallback_x_pct=fallback_x_pct,
        fallback_y_pct=fallback_y_pct,
    )
    img_w, img_h = after_img.size
    est_cx = int(img_w * (cx_pct_auto / 100.0))
    est_cy = int(img_h * (cy_pct_auto / 100.0))
    local_diff = compute_region_diff_score(before_img, after_img, est_cx, est_cy, radius_px=max(80, min(img_w, img_h) // 5))

    # Hard pixel gate: reject near-identical output frames immediately
    if global_diff < 0.012 and local_diff < 0.02 and peak_ratio < 0.08:
        return (
            False,
            cx_pct_auto,
            cy_pct_auto,
            f"before/after frame diff too low (global={global_diff:.4f}, local={local_diff:.4f})",
        )

    if not gemini_api_key:
        return True, cx_pct_auto, cy_pct_auto, f"pixel diff centroid verified ({global_diff:.3f})"

    try:
        client = genai.Client(api_key=gemini_api_key)
        b_buf = io.BytesIO()
        a_buf = io.BytesIO()
        preview_w = 640
        preview_h = max(360, int(round(preview_w * (img_h / max(1, img_w)))))
        before_img.convert("RGB").resize((preview_w, preview_h), Image.Resampling.LANCZOS).save(b_buf, format="JPEG", quality=85)
        after_img.convert("RGB").resize((preview_w, preview_h), Image.Resampling.LANCZOS).save(a_buf, format="JPEG", quality=85)

        check_prompt = (
            f"Compare IMAGE 1 (BEFORE) and IMAGE 2 (AFTER).\n"
            f"Requested change: '{change_name}'.\n"
            f"Return ONLY JSON:\n"
            "{\n"
            '  "visible": true or false,\n'
            '  "reason": "short 1-sentence reason",\n'
            '  "center_x_percent": number (5-95),\n'
            '  "center_y_percent": number (5-95)\n'
            "}\n"
            "Set `center_x_percent` and `center_y_percent` to the exact center where the new/modified change "
            "visibly appears in IMAGE 2."
        )
        for model_name in GEMINI_MODELS:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=b_buf.getvalue(), mime_type="image/jpeg"),
                        types.Part.from_bytes(data=a_buf.getvalue(), mime_type="image/jpeg"),
                        check_prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )
                data = json.loads(strip_json_fences((resp.text or "").strip()))
                visible = bool(data.get("visible", True))
                nx = clamp_float(data.get("center_x_percent"), 5.0, 95.0, cx_pct_auto)
                ny = clamp_float(data.get("center_y_percent"), 5.0, 95.0, cy_pct_auto)
                # Snap to pixel-diff centroid if vision coordinate points at an unchanged spot
                v_diff = compute_region_diff_score(
                    before_img,
                    after_img,
                    int(img_w * (nx / 100.0)),
                    int(img_h * (ny / 100.0)),
                    radius_px=max(60, min(img_w, img_h) // 6),
                )
                if v_diff < 0.015 and local_diff >= 0.025:
                    nx, ny = cx_pct_auto, cy_pct_auto
                reason = str(data.get("reason", "")).strip() or "visual comparison completed"
                return visible, nx, ny, reason
            except Exception:
                continue
    except Exception as exc:
        print(f"    Vision check fallback to pixel diff ({exc}).")

    return True, cx_pct_auto, cy_pct_auto, f"pixel diff centroid verified ({global_diff:.3f})"


def generate_item_preview(preview_prompt: str, seed: int) -> Image.Image:
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = str(Path(tmp_dir) / "item_preview.png")
        report = run_redundant_txt2img(
            prompt=preview_prompt,
            output_path=out_path,
            width=512,
            height=512,
            seed=seed,
        )
        if report["status"] != "success":
            raise RuntimeError(
                f"All item-preview text-to-image routes failed: {'; '.join(report['errors'])}"
            )
        print(f"    Preview swatch generated via route: {report['route_used']}")
        with Image.open(report["image_saved_to"]) as img:
            raw = img.convert("RGB").copy()
    return _clean_crop_square_preview(raw, size=512)


def regenerate_room_with_item(
    current_room: Image.Image,
    regenerate_prompt: str,
    account_id: str,
    api_token: str,
    seed: int,
    item_name: str = "",
    gemini_api_key: str = "",
    target_x_pct: float = 50.0,
    target_y_pct: float = 45.0,
    max_attempts: int = 2,
    denoising_strength: float | None = None,
    negative_prompt: str | None = None,
    enforce_lock_phrase: bool = True,
    preserve_aspect: bool = False,
) -> tuple[Image.Image, float, float]:
    """Generate sequential edited frame from exact previous output and verify change rendered."""
    best_img: Image.Image | None = None
    best_score = -1.0
    final_x = target_x_pct
    final_y = target_y_pct

    for attempt in range(1, max_attempts + 1):
        prompt_text = regenerate_prompt
        if attempt > 1:
            stronger = (
                f"IMPORTANT — Make the transformation unmistakable and clearly visible in the scene: "
                f"{item_name}. {regenerate_prompt}"
            )
            prompt_text = ensure_lock_command(stronger) if enforce_lock_phrase else stronger

        with tempfile.TemporaryDirectory() as edit_tmp:
            in_path = str(Path(edit_tmp) / "reference.png")
            out_path = str(Path(edit_tmp) / "edited.png")
            current_room.convert("RGB").save(in_path, format="PNG")

            report = run_redundant_img2img(
                input_img_path=in_path,
                prompt=prompt_text,
                output_path=out_path,
                enforce_lock_phrase=enforce_lock_phrase,
                seed=seed + (attempt - 1) * 37,
                denoising_strength=denoising_strength,
                negative_prompt=negative_prompt,
            )
            if report["status"] != "success":
                short_lines: list[str] = []
                for err_line in report["errors"]:
                    clean = " ".join(str(err_line).split())
                    if len(clean) > 180:
                        clean = clean[:177] + "..."
                    short_lines.append(f"  * {clean}")
                key_flags = (
                    f"Keys set: "
                    f"POLLINATIONS={'yes' if bool(os.environ.get('POLLINATIONS_API_KEY', '').strip()) else 'no'}, "
                    f"GEMINI={'yes' if bool(os.environ.get('GEMINI_API_KEY', '').strip()) else 'no'}, "
                    f"CLOUDFLARE={'yes' if bool(account_id and api_token) else 'no'}, "
                    f"HF_TOKEN={'yes' if bool(os.environ.get('HF_TOKEN', '').strip()) else 'no'}"
                )
                summary_text = (
                    f"IMAGE ROUTE REPORT ({len(short_lines)} routes tried | {key_flags}):\n"
                    + "\n".join(short_lines)
                )
                print(summary_text)
                step_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
                if step_summary:
                    try:
                        with open(step_summary, "a", encoding="utf-8") as sf:
                            sf.write("### Image Generation Route Report\n\n")
                            sf.write(f"{key_flags}\n\n")
                            for err_line in report["errors"]:
                                sf.write(f"- `{str(err_line).replace(chr(10), ' ')[:260]}`\n")
                            sf.write("\n")
                    except OSError:
                        pass
                raise RuntimeError(summary_text)
            print(f"    Edited frame (attempt {attempt}/{max_attempts}) via route: {report['route_used']}")
            with Image.open(report["image_saved_to"]) as edited:
                raw = edited.convert("RGB").copy()

        if preserve_aspect:
            candidate = _cap_raw_room_size(raw)
            if candidate.size != current_room.size:
                candidate = ImageOps.fit(candidate, current_room.size, method=Image.Resampling.LANCZOS)
        else:
            candidate = _clean_crop_image(raw)
        ok, reason = is_valid_image(candidate)
        if not ok:
            print(f"    Rejecting invalid edited frame ({reason}); retrying...")
            continue

        diff_score = compute_frame_diff_score(current_room, candidate)
        if diff_score > best_score:
            best_score = diff_score
            best_img = candidate

        visible, vx, vy, verify_reason = verify_and_locate_change(
            before_img=current_room,
            after_img=candidate,
            change_name=item_name or "requested transformation",
            fallback_x_pct=target_x_pct,
            fallback_y_pct=target_y_pct,
            gemini_api_key=gemini_api_key,
        )
        print(f"    State verification [{item_name}]: visible={visible} ({verify_reason})")
        if visible:
            return candidate, vx, vy
        final_x, final_y = vx, vy
        if attempt < max_attempts:
            print(f"    Change '{item_name}' did not visibly render; regenerating with stronger phrasing...")

    if best_img is None:
        raise RuntimeError(f"Failed to produce any valid visual edit for '{item_name}'.")
    return best_img, final_x, final_y


def _rounded_image(img: Image.Image, size: tuple[int, int], radius: int) -> Image.Image:
    fitted = ImageOps.fit(img.convert("RGBA"), size, method=Image.Resampling.LANCZOS)
    mask = Image.new("L", size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([0, 0, size[0], size[1]], radius=radius, fill=255)
    fitted.putalpha(mask)
    return fitted


def _draw_safe_zone_banner(
    img: Image.Image,
    kicker: str,
    headline: str,
    position: str = "center",
) -> Image.Image:
    """Draw a high-contrast auto-fitting hook/CTA banner strictly inside the Shorts Safe Zone."""
    canvas = img.convert("RGBA").copy()
    draw = ImageDraw.Draw(canvas, "RGBA")
    gold = (224, 174, 62, 255)

    box_w = 760
    box_h = 220
    if position == "top":
        desired_y = SAFE_Y_MIN + 24
    elif position == "bottom":
        desired_y = SAFE_Y_MAX - box_h - 24
    else:
        desired_y = SAFE_Y_MIN + ((SAFE_Y_MAX - SAFE_Y_MIN - box_h) // 2)
    bx, by, bw, bh = clamp_box_to_safe_zone(
        SAFE_X_MIN + ((SAFE_X_MAX - SAFE_X_MIN - box_w) // 2),
        desired_y,
        box_w,
        box_h,
    )

    draw.rounded_rectangle(
        [bx, by, bx + bw, by + bh],
        radius=26,
        fill=(14, 14, 18, 224),
        outline=gold,
        width=4,
    )

    k_font, k_lines, _kh, k_step = fit_wrapped_text(
        draw,
        kicker.upper(),
        max_width=bw - 64,
        max_height=38,
        load_font_fn=load_font,
        max_font_size=24,
        min_font_size=14,
        line_spacing=4,
    )
    ky = by + 26
    for line in k_lines:
        lb = draw.textbbox((0, 0), line, font=k_font)
        draw.text((bx + (bw - (lb[2] - lb[0])) // 2, ky), line, fill=gold, font=k_font)
        ky += k_step

    h_font, h_lines, h_total, h_step = fit_wrapped_text(
        draw,
        headline,
        max_width=bw - 64,
        max_height=bh - 90,
        load_font_fn=load_font,
        max_font_size=50,
        min_font_size=20,
        line_spacing=8,
    )
    hy = ky + max(8, (by + bh - 24 - ky - h_total) // 2)
    for line in h_lines:
        lb = draw.textbbox((0, 0), line, font=h_font)
        draw.text((bx + (bw - (lb[2] - lb[0])) // 2, hy), line, fill=(248, 248, 245, 255), font=h_font)
        hy += h_step

    return canvas.convert("RGB")


def draw_pointer_and_preview(
    base_room: Image.Image,
    item_preview: Image.Image,
    item_name: str,
    center_x_pct: float,
    center_y_pct: float,
    step_number: int,
) -> Image.Image:
    canvas = base_room.convert("RGBA").copy()
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Clamp pointer target strictly inside 1080x1920 Shorts Safe Zone (x: 100..900, y: 450..1250)
    raw_cx = FRAME_WIDTH * (center_x_pct / 100.0)
    raw_cy = FRAME_HEIGHT * (center_y_pct / 100.0)
    outer_r = 50
    inner_r = 12
    cx, cy = clamp_to_safe_zone(raw_cx, raw_cy, pad_x=outer_r + 12, pad_y=outer_r + 12)

    gold = (224, 174, 62, 255)
    gold_soft = (224, 174, 62, 95)
    dark_outline = (16, 16, 20, 225)

    # Dynamically place item preview card opposite the target pixel zone strictly inside Safe Zone
    card_x, card_y, card_w, card_h = compute_safe_card_placement(
        target_x=cx,
        target_y=cy,
        card_w=330,
        card_h=410,
        gap=38,
    )
    draw.rounded_rectangle(
        [card_x, card_y, card_x + card_w, card_y + card_h],
        radius=22,
        fill=(14, 14, 18, 236),
        outline=gold,
        width=4,
    )

    k_font, k_lines, _kh, k_step = fit_wrapped_text(
        draw,
        f"STEP {step_number}  ·  NEXT SHIFT",
        max_width=card_w - 40,
        max_height=34,
        load_font_fn=load_font,
        max_font_size=20,
        min_font_size=13,
    )
    ky = card_y + 18
    for line in k_lines:
        draw.text((card_x + 20, ky), line, fill=gold, font=k_font)
        ky += k_step

    thumb_dim = card_w - 40
    thumb_max_h = max(120, card_h - 150)
    thumb_side = min(thumb_dim, thumb_max_h)
    thumb = _rounded_image(item_preview, (thumb_side, thumb_side), radius=14)
    thumb_x = card_x + (card_w - thumb_side) // 2
    thumb_y = ky + 8
    canvas.alpha_composite(thumb, (thumb_x, thumb_y))

    # Auto-fit wrapped title so zero characters overflow or truncate outside the card
    label_top = thumb_y + thumb_side + 12
    label_max_h = max(36, (card_y + card_h - 16) - label_top)
    t_font, t_lines, t_total_h, t_step = fit_wrapped_text(
        draw,
        item_name,
        max_width=card_w - 36,
        max_height=label_max_h,
        load_font_fn=load_font,
        max_font_size=26,
        min_font_size=14,
        line_spacing=4,
    )
    ty = label_top + max(0, (label_max_h - t_total_h) // 2)
    for line in t_lines:
        bbox = draw.textbbox((0, 0), line, font=t_font)
        text_w = bbox[2] - bbox[0]
        draw.text(
            (card_x + (card_w - text_w) // 2, ty),
            line,
            fill=(245, 245, 242, 255),
            font=t_font,
        )
        ty += t_step

    # Gold target circle at dynamic (cx, cy)
    draw.ellipse([cx - outer_r - 12, cy - outer_r - 12, cx + outer_r + 12, cy + outer_r + 12], fill=gold_soft)
    draw.ellipse([cx - outer_r - 3, cy - outer_r - 3, cx + outer_r + 3, cy + outer_r + 3], outline=dark_outline, width=10)
    draw.ellipse([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], outline=gold, width=6)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=gold, outline=dark_outline, width=3)

    # Dynamic arrow from closest edge center of card toward target circle
    start_x = card_x + card_w if cx > card_x + card_w else (card_x if cx < card_x else card_x + card_w // 2)
    start_y = card_y + card_h if cy > card_y + card_h else (card_y if cy < card_y else card_y + card_h // 2)
    dx = cx - start_x
    dy = cy - start_y
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist

    if dist > outer_r + 48:
        line_start_x = int(start_x + ux * 14)
        line_start_y = int(start_y + uy * 14)
        tip_x = int(cx - ux * (outer_r + 14))
        tip_y = int(cy - uy * (outer_r + 14))
        shaft_end_x = int(tip_x - ux * 24)
        shaft_end_y = int(tip_y - uy * 24)

        draw.line([(line_start_x, line_start_y), (shaft_end_x, shaft_end_y)], fill=dark_outline, width=14)
        draw.line([(line_start_x, line_start_y), (shaft_end_x, shaft_end_y)], fill=gold, width=7)

        perp_x, perp_y = -uy, ux
        head_half_w = 18
        p1 = (tip_x, tip_y)
        p2 = (int(shaft_end_x + perp_x * head_half_w), int(shaft_end_y + perp_y * head_half_w))
        p3 = (int(shaft_end_x - perp_x * head_half_w), int(shaft_end_y - perp_y * head_half_w))
        draw.polygon([p1, p2, p3], fill=gold, outline=dark_outline)

    return canvas.convert("RGB")


KOKORO_MODEL_DIR = Path("kokoro_models")
KOKORO_MODEL_URL = "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/kokoro-v1.0.onnx"
KOKORO_VOICES_URL = "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/voices-v1.0.bin"
_KOKORO_INSTANCE: Any = None


def _get_kokoro_engine() -> Any:
    """Lazily download (once) and load kokoro-onnx model weights for local free TTS."""
    global _KOKORO_INSTANCE
    if _KOKORO_INSTANCE is not None:
        return _KOKORO_INSTANCE

    from kokoro_onnx import Kokoro

    KOKORO_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_path = KOKORO_MODEL_DIR / "kokoro-v1.0.onnx"
    voices_path = KOKORO_MODEL_DIR / "voices-v1.0.bin"

    for url, dest in ((KOKORO_MODEL_URL, model_path), (KOKORO_VOICES_URL, voices_path)):
        if not dest.is_file() or dest.stat().st_size == 0:
            print(f"    Downloading Kokoro asset '{dest.name}'...")
            with requests.get(url, stream=True, timeout=180) as resp:
                resp.raise_for_status()
                with open(dest, "wb") as out:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            out.write(chunk)

    _KOKORO_INSTANCE = Kokoro(str(model_path), str(voices_path))
    return _KOKORO_INSTANCE


def _kokoro_voice_candidates() -> tuple[str, ...]:
    preferred = os.environ.get("KOKORO_VOICE", "").strip()
    ordered: list[str] = []
    for v in (preferred, "am_michael", "af_heart"):
        if v and v not in ordered:
            ordered.append(v)
    return tuple(ordered)


async def _synthesize_edge_tts(text: str, output_path: str, voice_id: str) -> None:
    communicate = edge_tts.Communicate(text, voice_id)
    await communicate.save(output_path)


def generate_voiceover(
    text: str,
    output_path: str,
    voice_lock: VoiceLock,
    retries: int = 3,
) -> None:
    """Synthesize narration strictly using the project's locked TTS voice ID.

    Never switches voices mid-script. Raises an error if the locked voice fails after retries
    so callers can keep all segments on one consistent voice.
    """
    if voice_lock.engine == "kokoro":
        import soundfile as sf

        kokoro = _get_kokoro_engine()
        samples, sample_rate = kokoro.create(text, voice=voice_lock.voice_id, speed=1.0)
        sf.write(output_path, samples, sample_rate)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return
        raise RuntimeError(f"Locked Kokoro voice '{voice_lock.voice_id}' produced empty audio.")

    if voice_lock.engine == "edge-tts":
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                asyncio.run(_synthesize_edge_tts(text, output_path, voice_lock.voice_id))
                if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                    return
            except Exception as exc:
                last_err = exc
                print(f"    Locked voice {voice_lock.engine}:{voice_lock.voice_id} attempt {attempt}/{retries} failed: {exc}")
                if attempt < retries:
                    time.sleep(1.5 * attempt)
        raise RuntimeError(
            f"Locked voice {voice_lock.engine}:{voice_lock.voice_id} failed after {retries} attempts: {last_err}"
        )

    if voice_lock.engine == "gtts":
        tts = gTTS(text=text, lang="en", tld=voice_lock.voice_id, slow=False)
        tts.save(output_path)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return
        raise RuntimeError(f"Locked gTTS voice failed for: {text[:60]}")

    raise RuntimeError(f"Unsupported locked TTS engine: {voice_lock.engine}")


def synthesize_all_voiceovers_locked(
    script_segments: list[tuple[str, str]],
    tmp_dir: Path,
) -> tuple[dict[str, str], VoiceLock]:
    """Synthesize EVERY narration line with ONE locked voice ID (zero mid-video switching).

    Priority order:
      1. kokoro:am_michael (or KOKORO_VOICE env override, local free neural TTS)
      2. kokoro:af_heart
      3. edge-tts:en-US-AndrewMultilingualNeural -> AndrewNeural -> BrianNeural
      4. gtts:com (emergency final fallback)
    """
    last_err: Exception | None = None

    for k_voice in _kokoro_voice_candidates():
        lock = VoiceLock(engine="kokoro", voice_id=k_voice)
        audio_paths: dict[str, str] = {}
        try:
            for key, line in script_segments:
                out_path = str(tmp_dir / f"{key}.wav")
                generate_voiceover(line, out_path, lock)
                audio_paths[key] = out_path
            print(
                f"    All {len(script_segments)} voiceover segments locked to "
                f"{lock.engine}:{lock.voice_id}."
            )
            return audio_paths, lock
        except Exception as exc:
            last_err = exc
            for stale_path in audio_paths.values():
                try:
                    os.remove(stale_path)
                except OSError:
                    pass
            print(
                f"    Kokoro voice {lock.voice_id} unavailable ({exc}); "
                f"trying next single-voice fallback..."
            )
            # Skip remaining Kokoro voices only if the engine/model itself failed to load
            if isinstance(exc, (ImportError, ModuleNotFoundError)):
                break

    for candidate_voice in TTS_VOICES:
        lock = VoiceLock(engine="edge-tts", voice_id=candidate_voice)
        audio_paths = {}
        try:
            for key, line in script_segments:
                out_path = str(tmp_dir / f"{key}.mp3")
                generate_voiceover(line, out_path, lock)
                audio_paths[key] = out_path
            print(
                f"    All {len(script_segments)} voiceover segments locked to "
                f"{lock.engine}:{lock.voice_id}."
            )
            return audio_paths, lock
        except Exception as exc:
            last_err = exc
            # Clean partial files so the next locked voice synthesizes EVERY segment cleanly
            for stale_path in audio_paths.values():
                try:
                    os.remove(stale_path)
                except OSError:
                    pass
            print(
                f"    Locked voice {lock.engine}:{lock.voice_id} failed ({exc}); "
                f"trying next single-voice fallback for ALL segments..."
            )

    print(
        f"    All neural TTS voices failed ({last_err}); re-synthesizing ALL segments "
        f"consistently with emergency fallback gtts:com (zero mixed voices)."
    )
    fallback_lock = VoiceLock(engine="gtts", voice_id="com")
    audio_paths = {}
    for key, line in script_segments:
        out_path = str(tmp_dir / f"{key}.mp3")
        generate_voiceover(line, out_path, fallback_lock)
        audio_paths[key] = out_path
    return audio_paths, fallback_lock


def pil_to_clip(img: Image.Image, duration: float) -> ImageClip:
    return ImageClip(np.array(img.convert("RGB"))).set_duration(duration)


def _cover_resize_video_clip(clip: Any, target_w: int, target_h: int) -> Any:
    """Scale and center-crop a VideoFileClip to fill target_w x target_h without distortion."""
    scale = max(target_w / max(1, clip.w), target_h / max(1, clip.h))
    resized = clip.resize(scale)
    x_center = resized.w / 2.0
    y_center = resized.h / 2.0
    return resized.crop(
        x_center=x_center,
        y_center=y_center,
        width=target_w,
        height=target_h,
    )


def _ken_burns_clip(img: Image.Image, duration: float, zoom_amount: float = 0.06) -> Any:
    """Smooth subtle push-in fallback when remote SVD video Spaces are unavailable."""
    base_rgb = img.convert("RGB")
    arr = np.array(base_rgb)

    def make_frame(t: float) -> np.ndarray:
        progress = min(1.0, max(0.0, t / max(0.01, duration)))
        scale = 1.0 + zoom_amount * progress
        crop_w = max(1, int(round(FRAME_WIDTH / scale)))
        crop_h = max(1, int(round(FRAME_HEIGHT / scale)))
        left = (FRAME_WIDTH - crop_w) // 2
        top = (FRAME_HEIGHT - crop_h) // 2
        cropped = Image.fromarray(arr[top : top + crop_h, left : left + crop_w])
        return np.array(cropped.resize((FRAME_WIDTH, FRAME_HEIGHT), Image.Resampling.LANCZOS))

    from moviepy.editor import VideoClip

    return VideoClip(make_frame, duration=duration)


def _build_animated_clip(
    img: Image.Image,
    duration: float,
    tmp_dir: Path,
    tag: str,
    prompt: str,
    opened_videos: list[Any],
) -> Any:
    src_path = str(tmp_dir / f"{tag}_src.png")
    out_mp4 = str(tmp_dir / f"{tag}_svd.mp4")
    zoompan_mp4 = str(tmp_dir / f"{tag}_zoompan.mp4")
    img.convert("RGB").save(src_path, format="PNG")

    video_path = generate_video_with_xt(
        input_image_path=src_path,
        prompt=prompt,
        output_path=out_mp4,
        motion_bucket_id=127,
        fps=6,
        num_frames=12,
        seed=-1,
        enable_preview=True,
        timeout_sec=50.0,
    )
    if video_path:
        ok, reason = validate_video_file_with_ffmpeg(video_path)
        if ok:
            try:
                raw_vid = VideoFileClip(video_path, audio=False)
                opened_videos.append(raw_vid)
                fitted = _cover_resize_video_clip(raw_vid, FRAME_WIDTH, FRAME_HEIGHT)
                if fitted.duration < duration:
                    fitted = fitted.fx(vfx.loop, duration=duration)
                else:
                    fitted = fitted.subclip(0, duration)
                print(f"    Animated '{tag}' clip using SVD XT 1.1 ({duration:.2f}s).")
                return fitted.set_duration(duration)
            except Exception as exc:
                print(f"    Could not load SVD clip for '{tag}' ({exc}); using FFmpeg zoompan fallback.")
        else:
            print(f"    Rejected SVD clip for '{tag}' ({reason}); using FFmpeg zoompan fallback.")

    # Rule 4: Fall back to high-res image with real FFmpeg zoompan filter
    rendered_zp = render_ffmpeg_zoompan_clip(
        image_path=src_path,
        output_mp4=zoompan_mp4,
        duration_sec=duration,
        width=FRAME_WIDTH,
        height=FRAME_HEIGHT,
        fps=FPS,
    )
    if rendered_zp:
        try:
            zp_vid = VideoFileClip(rendered_zp, audio=False)
            opened_videos.append(zp_vid)
            print(f"    Using FFmpeg zoompan fallback for '{tag}' ({duration:.2f}s).")
            return zp_vid.set_duration(duration)
        except Exception as exc:
            print(f"    FFmpeg zoompan clip load error ({exc}); using Python push-in fallback.")

    print(f"    Using smooth cinematic push-in fallback for '{tag}'.")
    return _ken_burns_clip(img, duration)


def plan_home_makeover_with_gemini(
    gemini_api_key: str,
    chosen_room_type: str | None = None,
    room_entry: dict[str, Any] | None = None,
    palette_choice: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Generate the strict 3-step home makeover JSON plan (Base + 3 sequential steps)."""
    if room_entry is not None and palette_choice is not None:
        room_type = room_entry["room_type"]
        prompt = build_real_room_director_prompt(room_entry, palette_choice)
        fallback_fn = lambda: get_fallback_plan_for_room(room_entry, palette_choice)
    else:
        room_type = chosen_room_type if chosen_room_type in ROOM_TYPES else random.choice(ROOM_TYPES)
        prompt = build_director_prompt(room_type)
        fallback_fn = lambda: get_fallback_makeover_plan(room_type)

    if not gemini_api_key:
        return fallback_fn()

    client = genai.Client(api_key=gemini_api_key)
    last_err: Exception | None = None
    for model_name in GEMINI_MODELS:
        for attempt in range(1, 4):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[prompt],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.85,
                    ),
                )
                raw_text = (response.text or "").strip()
                if not raw_text:
                    raise RuntimeError("Gemini returned empty makeover JSON.")
                parsed = json.loads(strip_json_fences(raw_text))
                plan = normalize_makeover_plan(parsed, fallback_room_type=room_type)
                print(f"    3-step makeover plan created via {model_name} for '{plan['room_type']}'.")
                return plan
            except Exception as exc:
                last_err = exc
                msg = str(exc).lower()
                if "404" in msg or "not_found" in msg or "no longer available" in msg:
                    break
                if attempt < 3 and any(k in msg for k in ("503", "429", "timeout", "unavailable", "500", "502", "504")):
                    time.sleep(2.5 * (2 ** (attempt - 1)))
                    continue
                break

    print(f"    All Gemini models hit errors ({last_err}); using structured fallback plan for '{room_type}'.")
    return fallback_fn()


def _render_step_card_rgba(
    card_title: str,
    action_type: str,
    center_x_pct: float,
    center_y_pct: float,
    step_number: int,
) -> Image.Image:
    """Render ONLY the transparent RGBA badge card + arrow + ring (clean fade-out, zero ghosting)."""
    overlay = Image.new("RGBA", (FRAME_WIDTH, FRAME_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")

    outer_r = 46
    inner_r = 11
    cx, cy = clamp_to_safe_zone(
        FRAME_WIDTH * (center_x_pct / 100.0),
        FRAME_HEIGHT * (center_y_pct / 100.0),
        pad_x=outer_r + 12,
        pad_y=outer_r + 12,
    )
    gold = (224, 174, 62, 255)
    gold_soft = (224, 174, 62, 85)
    dark_outline = (16, 16, 20, 225)

    card_x, card_y, card_w, card_h = compute_safe_card_placement(
        target_x=cx,
        target_y=cy,
        card_w=420,
        card_h=176,
        gap=36,
    )
    draw.rounded_rectangle(
        [card_x, card_y, card_x + card_w, card_y + card_h],
        radius=22,
        fill=(14, 14, 18, 240),
        outline=gold,
        width=4,
    )

    k_font, k_lines, _kh, k_step = fit_wrapped_text(
        draw,
        f"STEP {step_number}  ·  {action_type.upper()}",
        max_width=card_w - 44,
        max_height=34,
        load_font_fn=load_font,
        max_font_size=19,
        min_font_size=12,
    )
    ky = card_y + 22
    for line in k_lines:
        draw.text((card_x + 22, ky), line, fill=gold, font=k_font)
        ky += k_step

    t_font, t_lines, t_total_h, t_step = fit_wrapped_text(
        draw,
        card_title,
        max_width=card_w - 44,
        max_height=max(44, (card_y + card_h - 22) - ky - 6),
        load_font_fn=load_font,
        max_font_size=38,
        min_font_size=18,
        line_spacing=6,
    )
    ty = ky + max(6, ((card_y + card_h - 20) - ky - t_total_h) // 2)
    for line in t_lines:
        draw.text((card_x + 22, ty), line, fill=(248, 248, 245, 255), font=t_font)
        ty += t_step

    draw.ellipse([cx - outer_r - 12, cy - outer_r - 12, cx + outer_r + 12, cy + outer_r + 12], fill=gold_soft)
    draw.ellipse([cx - outer_r - 3, cy - outer_r - 3, cx + outer_r + 3, cy + outer_r + 3], outline=dark_outline, width=10)
    draw.ellipse([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], outline=gold, width=6)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=gold, outline=dark_outline, width=3)

    start_x = card_x + card_w if cx > card_x + card_w else (card_x if cx < card_x else card_x + card_w // 2)
    start_y = card_y + card_h if cy > card_y + card_h else (card_y if cy < card_y else card_y + card_h // 2)
    dx, dy = cx - start_x, cy - start_y
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    if dist > outer_r + 48:
        lsx, lsy = int(start_x + ux * 12), int(start_y + uy * 12)
        tx, ty_tip = int(cx - ux * (outer_r + 12)), int(cy - uy * (outer_r + 12))
        sx, sy = int(tx - ux * 22), int(ty_tip - uy * 22)
        draw.line([(lsx, lsy), (sx, sy)], fill=dark_outline, width=13)
        draw.line([(lsx, lsy), (sx, sy)], fill=gold, width=6)
        px, py = -uy, ux
        draw.polygon(
            [(tx, ty_tip), (int(sx + px * 17), int(sy + py * 17)), (int(sx - px * 17), int(sy - py * 17))],
            fill=gold,
            outline=dark_outline,
        )

    return overlay


def _draw_step_card_overlay(
    base_room: Image.Image,
    card_title: str,
    action_type: str,
    center_x_pct: float,
    center_y_pct: float,
    step_number: int,
) -> Image.Image:
    """Draw a clean safe-zone pop-up badge card for each sequential makeover step."""
    canvas = base_room.convert("RGBA").copy()
    overlay = _render_step_card_rgba(
        card_title=card_title,
        action_type=action_type,
        center_x_pct=center_x_pct,
        center_y_pct=center_y_pct,
        step_number=step_number,
    )
    return Image.alpha_composite(canvas, overlay).convert("RGB")


def _rgba_overlay_to_clip(overlay: Image.Image, duration: float) -> Any:
    """Convert a transparent RGBA PIL image to a MoviePy ImageClip preserving alpha."""
    return ImageClip(np.array(overlay.convert("RGBA")), transparent=True).set_duration(duration)


def _map_room_pct_to_canvas_pct(
    rx_pct: float,
    ry_pct: float,
    room_box: tuple[int, int, int, int],
) -> tuple[float, float]:
    """Map room-local percentage coordinates into the 1080x1920 Shorts canvas."""
    rx, ry, rw, rh = room_box
    cx_px = rx + (clamp_float(rx_pct, 2.0, 98.0, 50.0) / 100.0) * rw
    cy_px = ry + (clamp_float(ry_pct, 2.0, 98.0, 50.0) / 100.0) * rh
    return (cx_px / FRAME_WIDTH) * 100.0, (cy_px / FRAME_HEIGHT) * 100.0


def _generate_recipe_script_with_gemini(
    recipe: dict[str, Any],
    gemini_api_key: str,
) -> dict[str, str]:
    fallback = get_fallback_recipe_script(recipe)
    if not gemini_api_key:
        return fallback
    prompt = build_recipe_director_prompt(recipe)
    client = genai.Client(api_key=gemini_api_key)
    for model_name in GEMINI_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.9,
                ),
            )
            parsed = json.loads(strip_json_fences((response.text or "").strip()))
            if all(isinstance(parsed.get(k), str) and parsed[k].strip() for k in STAGE_KEYS):
                print(f"    Dynamic {STAGE_COUNT}-part script generated via {model_name} for {recipe['recipe_code']}.")
                return {k: parsed[k].strip() for k in STAGE_KEYS}
        except Exception:
            continue
    print(f"    Using dynamic fallback script for {recipe['recipe_code']}.")
    return fallback


def _verify_stage3_quality_gate(
    after_img: Image.Image,
    recipe: dict[str, Any],
    gemini_api_key: str,
) -> tuple[bool, list[str]]:
    """Verify Stage 3 shows (a) floor rug, (b) wall frames, and (c) glowing lights."""
    if not gemini_api_key:
        return True, []
    try:
        client = genai.Client(api_key=gemini_api_key)
        check_prompt = (
            "Inspect this interior room makeover photo and answer strictly as JSON: "
            '{"floor_rug_visible": true/false, "wall_frames_visible": true/false, '
            '"glowing_lights_visible": true/false}. '
            f"Expected rug: {recipe['pool_c']['name']}. "
            f"Expected wall frames/art: {recipe['pool_d']['name']}. "
            f"Expected glowing lamps/fairy wire lights: {recipe['pool_e']['name']}."
        )
        for model_name in GEMINI_MODELS:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=[check_prompt, after_img.convert("RGB")],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                parsed = json.loads(strip_json_fences((resp.text or "").strip()))
                return parse_stage3_quality_check(parsed)
            except Exception:
                continue
    except Exception:
        pass
    return True, []


def build_video(
    cloudflare_account_id: str,
    cloudflare_api_token: str,
    gemini_api_key: str,
    output_path: str,
) -> None:
    manual_images = find_all_manual_stage_images(DEFAULT_MANUAL_DIR)
    manual_bundle = load_manual_recipe_bundle(DEFAULT_MANUAL_DIR)
    if manual_bundle is not None:
        recipe, stages, manual_narration = manual_bundle
        print(
            f"0/6 Loaded manual recipe '{recipe['recipe_code']}' from {DEFAULT_MANUAL_DIR}/recipe.json "
            f"(manual images found: {sorted(manual_images.keys())})."
        )
    else:
        manual_narration = None
        print("0/6 Drawing unique combinatorial luxury makeover recipe (36,000+ combinations)...")
        recipe = draw_unique_recipe()
        stages = build_stage_prompts(recipe)
        if manual_images:
            print(f"    Manual images detected in {DEFAULT_MANUAL_DIR}/: {sorted(manual_images.keys())}")

    base_seed = int(recipe["seed"])
    room_entry = recipe["room"]
    print(
        f"    Recipe Code: {recipe['recipe_code']} | Room: {room_entry['room_type']} "
        f"| Seed: {base_seed} | Denoising: {recipe['denoising_strength']}"
    )
    print(
        f"    Pools -> A:{recipe['pool_a']['name']} | B:{recipe['pool_b']['name']} | "
        f"C:{recipe['pool_c']['name']} | D:{recipe['pool_d']['name']} | E:{recipe['pool_e']['name']}"
    )

    print(f"1/6 Writing unique {STAGE_COUNT}-part narration script synced to this exact recipe...")
    if manual_narration is not None:
        narration = manual_narration
        print(f"    Using narration saved in {DEFAULT_MANUAL_DIR}/recipe.json.")
    else:
        narration = _generate_recipe_script_with_gemini(recipe, gemini_api_key)
    print(json.dumps({"recipe_code": recipe["recipe_code"], "script": narration}, indent=2))

    print(f"2/6 Loading full standby room photo '{room_entry['path']}' (preserving full room framing)...")
    with Image.open(room_entry["path"]) as src_img:
        raw_base_room = _cap_raw_room_size(src_img.convert("RGB").copy())
    framed_base_room, base_room_box = frame_room_for_shorts(raw_base_room)
    print(f"    Raw room size: {raw_base_room.size[0]}x{raw_base_room.size[1]} -> framed box on 1080x1920: {base_room_box}")

    opened_audio: list[AudioFileClip] = []
    opened_videos: list[Any] = []
    clips: list[Any] = []
    timeline_specs: list[TimelineSegmentSpec] = []
    final_video = None

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        try:
            print(f"3/6 Synthesizing all {STAGE_COUNT} voiceover segments with a single locked voice ID...")
            script_segments = [(s["key"], narration[s["key"]]) for s in stages]
            audio_paths, active_voice_lock = synthesize_all_voiceovers_locked(script_segments, tmp)
            print(f"    Voice Lock Active: {active_voice_lock.engine}:{active_voice_lock.voice_id}")

            raw_current_room = raw_base_room.copy()
            framed_current_room = framed_base_room.copy()
            current_room_box = base_room_box

            for idx, stage in enumerate(stages):
                stage_num = stage["stage"]
                key = stage["key"]
                print(
                    f"4/6 Stage {stage_num}/{FINAL_STAGE_INDEX} [{stage['action_type']}] — '{stage['title']}' "
                    f"(denoising={stage['denoising_strength']}, seed={base_seed + stage_num})..."
                )

                manual_path = find_manual_stage_image(stage_num, DEFAULT_MANUAL_DIR)
                if manual_path is not None:
                    print(f"    Using manual image FIRST for Stage {stage_num}/{FINAL_STAGE_INDEX}: {manual_path}")
                    with Image.open(manual_path) as m_img:
                        cand_img = _cap_raw_room_size(m_img.convert("RGB").copy())
                    ok_m, reason_m = is_valid_image(cand_img)
                    if not ok_m:
                        print(f"    Warning: manual image '{manual_path}' failed validation ({reason_m}); falling back to API routes.")
                        manual_path = None
                    else:
                        raw_updated_room = cand_img
                        aligned_x, aligned_y, _peak = locate_change_centroid(
                            raw_current_room,
                            raw_updated_room,
                            fallback_x_pct=stage["target_x_pct"],
                            fallback_y_pct=stage["target_y_pct"],
                        )

                if manual_path is None and stage_num == FINAL_STAGE_INDEX:
                    # CRITICAL final-stage Visual Quality Gate: up to 2 retries (3 total attempts)
                    stage_img: Image.Image | None = None
                    aligned_x, aligned_y = stage["target_x_pct"], stage["target_y_pct"]
                    active_prompt = stage["positive"]
                    for retry_idx in range(3):
                        try:
                            cand_img, cx, cy = regenerate_room_with_item(
                                current_room=raw_current_room,
                                regenerate_prompt=active_prompt,
                                account_id=cloudflare_account_id,
                                api_token=cloudflare_api_token,
                                seed=base_seed + stage_num + retry_idx * 97,
                                item_name=stage["title"],
                                gemini_api_key=gemini_api_key,
                                target_x_pct=stage["target_x_pct"],
                                target_y_pct=stage["target_y_pct"],
                                max_attempts=1,
                                denoising_strength=stage["denoising_strength"],
                                negative_prompt=stage["negative"],
                                enforce_lock_phrase=False,
                                preserve_aspect=True,
                            )
                        except RuntimeError as retry_exc:
                            if stage_img is not None:
                                print(
                                    f"    Final stage retry {retry_idx + 1}/3 skipped due to provider limits "
                                    f"({str(retry_exc)[:120]}); keeping previous Stage {FINAL_STAGE_INDEX} render."
                                )
                                break
                            raise
                        stage_img, aligned_x, aligned_y = cand_img, cx, cy
                        passed, missing = _verify_stage3_quality_gate(cand_img, recipe, gemini_api_key)
                        if passed or retry_idx == 2:
                            print(
                                f"    Final Stage Quality Gate: passed={passed} "
                                f"(attempt {retry_idx + 1}/3, missing={missing})"
                            )
                            break
                        print(f"    Final stage missing {missing}; boosting emphasis and retrying...")
                        active_prompt = build_stage3_retry_prompt(stage["positive"], missing, recipe)
                    raw_updated_room = stage_img if stage_img is not None else raw_current_room
                elif manual_path is None:
                    raw_updated_room, aligned_x, aligned_y = regenerate_room_with_item(
                        current_room=raw_current_room,
                        regenerate_prompt=stage["positive"],
                        account_id=cloudflare_account_id,
                        api_token=cloudflare_api_token,
                        seed=base_seed + stage_num,
                        item_name=stage["title"],
                        gemini_api_key=gemini_api_key,
                        target_x_pct=stage["target_x_pct"],
                        target_y_pct=stage["target_y_pct"],
                        max_attempts=1,
                        denoising_strength=stage["denoising_strength"],
                        negative_prompt=stage["negative"],
                        enforce_lock_phrase=False,
                        preserve_aspect=True,
                    )

                framed_updated_room, updated_room_box = frame_room_for_shorts(raw_updated_room)
                canvas_x_pct, canvas_y_pct = _map_room_pct_to_canvas_pct(
                    aligned_x,
                    aligned_y,
                    updated_room_box,
                )

                stage_audio = AudioFileClip(audio_paths[key])
                opened_audio.append(stage_audio)

                if stage_num == 0:
                    # Opening hook strictly at 0:00 — show clean palette name (never internal recipe ID)
                    seg_dur = max(1.5, stage_audio.duration + 0.08)
                    hook_frame = _draw_safe_zone_banner(
                        framed_updated_room,
                        kicker=recipe["pool_a"]["name"].upper(),
                        headline=room_entry["video_hook_badge"],
                        position="top" if updated_room_box[1] >= 280 else "center",
                    )
                    seg_clip = (
                        _build_animated_clip(
                            hook_frame,
                            seg_dur,
                            tmp,
                            tag=key,
                            prompt="Gentle slow zoom-in on the room",
                            opened_videos=opened_videos,
                        )
                        .set_audio(stage_audio)
                    )
                    role = "hook"
                elif stage_num == FINAL_STAGE_INDEX:
                    # Hard ending trim strictly within <= 0.5s after the final spoken word!
                    seg_dur = compute_tight_end_trim(stage_audio.duration)
                    badge_rgba = _render_step_card_rgba(
                        card_title=stage["title"],
                        action_type=stage["action_type"],
                        center_x_pct=canvas_x_pct,
                        center_y_pct=canvas_y_pct,
                        step_number=stage_num,
                    )
                    badge_dur = max(0.8, seg_dur * 0.44)
                    seg_clip = (
                        CompositeVideoClip(
                            [
                                pil_to_clip(framed_updated_room, seg_dur),
                                _rgba_overlay_to_clip(badge_rgba, badge_dur)
                                .set_start(0.0)
                                .crossfadeout(min(0.24, badge_dur * 0.3)),
                            ],
                            size=(FRAME_WIDTH, FRAME_HEIGHT),
                        )
                        .set_duration(seg_dur)
                        .set_audio(stage_audio)
                        .fadeout(0.25)
                    )
                    role = "cta"
                else:
                    # Clean reveal: transparent badge fades OUT cleanly before the updated room fades IN (zero ghosting)
                    seg_dur = max(1.5, stage_audio.duration + 0.08)
                    badge_rgba = _render_step_card_rgba(
                        card_title=stage["title"],
                        action_type=stage["action_type"],
                        center_x_pct=canvas_x_pct,
                        center_y_pct=canvas_y_pct,
                        step_number=stage_num,
                    )
                    badge_dur = max(0.9, seg_dur * 0.48)
                    reveal_start = max(0.7, badge_dur - 0.14)
                    reveal_dur = max(0.5, seg_dur - reveal_start)
                    seg_clip = (
                        CompositeVideoClip(
                            [
                                pil_to_clip(framed_current_room, seg_dur),
                                _rgba_overlay_to_clip(badge_rgba, badge_dur)
                                .set_start(0.0)
                                .crossfadeout(min(0.22, badge_dur * 0.28)),
                                pil_to_clip(framed_updated_room, reveal_dur)
                                .set_start(reveal_start)
                                .crossfadein(min(0.36, reveal_dur * 0.4)),
                            ],
                            size=(FRAME_WIDTH, FRAME_HEIGHT),
                        )
                        .set_duration(seg_dur)
                        .set_audio(stage_audio)
                    )
                    role = "step"

                clips.append(seg_clip)
                timeline_specs.append(
                    TimelineSegmentSpec(
                        role=role,
                        label=stage["title"],
                        audio_duration=stage_audio.duration,
                        clip_duration=seg_dur,
                    )
                )
                raw_current_room = raw_updated_room
                framed_current_room = framed_updated_room
                current_room_box = updated_room_box

            print("5/6 Validating timeline order and hard ending trim...")
            print(f"    Tight ending tail: {timeline_specs[-1].clip_duration - timeline_specs[-1].audio_duration:.2f}s (<= 0.50s)")

            print("6/6 Exporting validated 1080x1920 final_video.mp4...")
            validated_timeline = build_and_validate_timeline(timeline_specs)
            for seg in validated_timeline:
                print(
                    f"    [Timeline OK] {seg.start_sec:05.2f}s-{seg.end_sec:05.2f}s "
                    f"[{seg.role.upper()}] {seg.label} (audio={seg.audio_duration:.2f}s)"
                )

            final_video = concatenate_videoclips(clips, method="compose")
            final_video.write_videofile(
                output_path,
                fps=FPS,
                codec="libx264",
                audio_codec="aac",
                preset="veryfast",
                threads=4,
                ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
                logger=None,
            )
            print(f"Success: saved {output_path} ({FRAME_WIDTH}x{FRAME_HEIGHT})")
        finally:
            if final_video is not None:
                final_video.close()
            for clip in clips:
                try:
                    clip.close()
                except Exception:
                    pass
            for vid in opened_videos:
                try:
                    vid.close()
                except Exception:
                    pass
            for audio in opened_audio:
                try:
                    audio.close()
                except Exception:
                    pass


def main() -> int:
    cloudflare_account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cloudflare_api_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    manual_found = find_all_manual_stage_images(DEFAULT_MANUAL_DIR)
    if len(manual_found) == STAGE_COUNT:
        gemini_api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    else:
        gemini_api_key = require_env("GEMINI_API_KEY")
    try:
        build_video(
            cloudflare_account_id=cloudflare_account_id,
            cloudflare_api_token=cloudflare_api_token,
            gemini_api_key=gemini_api_key,
            output_path=OUTPUT_VIDEO,
        )
    except RuntimeError as exc:
        print(f"\nFAILED:\n{exc}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
