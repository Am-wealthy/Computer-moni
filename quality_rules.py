"""Strict technical quality rules shared by the autonomous video pipeline.

Enforces:
1. Unlimited creative transformations & visual/state verification (no blank/dark/unchanged frames).
2. Dynamic coordinate alignment strictly inside the 1080x1920 Shorts Safe Zone (x: 100..900, y: 450..1250).
3. Auto-fitting wrapped text (zero clipping/overflow) & clean watermark-free framing (scale=1120:-1,crop=1080:1920).
4. Single locked TTS voice ID across the entire project (never switch speakers mid-script).
5. Logical timeline ordering (hook title at 0:00, clip durations synced to audio, clean CTA ending).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# YouTube Shorts canvas & safe zone constants (Rule 3)
SHORTS_WIDTH = 1080
SHORTS_HEIGHT = 1920
SAFE_X_MIN = 100
SAFE_X_MAX = 900
SAFE_Y_MIN = 450
SAFE_Y_MAX = 1250

# Clean watermark-removal framing constants (Rule 4)
WATERMARK_SCALE_WIDTH = 1120


class VoiceConsistencyError(RuntimeError):
    """Raised when code attempts to switch TTS voice or engine mid-project."""


class TimelineValidationError(ValueError):
    """Raised when a video timeline violates ordering or audio-sync rules."""


# ---------------------------------------------------------------------------
# Rule 1 & 4: Visual Validation (No Blank, Dark, or Unchanged Frames)
# ---------------------------------------------------------------------------
def is_valid_image(
    img: Image.Image,
    min_size: tuple[int, int] = (64, 64),
    min_mean_luma: float = 8.0,
    min_std_luma: float = 4.0,
) -> tuple[bool, str]:
    """Return (True, 'ok') if an image is usable; reject blank, dark, or tiny images."""
    if img is None:
        return False, "image is None"
    w, h = img.size
    if w < min_size[0] or h < min_size[1]:
        return False, f"image too small ({w}x{h} < {min_size[0]}x{min_size[1]})"

    gray = np.asarray(img.convert("L"), dtype=np.float32)
    mean_luma = float(gray.mean())
    std_luma = float(gray.std())
    if math.isnan(mean_luma) or math.isnan(std_luma):
        return False, "image contains NaN pixel statistics"
    if mean_luma < min_mean_luma:
        return False, f"image too dark (mean_luma={mean_luma:.2f} < {min_mean_luma})"
    if std_luma < min_std_luma:
        return False, f"image appears flat/blank (std_luma={std_luma:.2f} < {min_std_luma})"
    return True, "ok"


def is_valid_image_file(path: str) -> tuple[bool, str]:
    """Open an image file and validate dimensions, brightness, and variance."""
    if not path or not os.path.exists(path) or os.path.getsize(path) == 0:
        return False, f"missing or empty image file: {path}"
    try:
        with Image.open(path) as img:
            return is_valid_image(img.convert("RGB"))
    except Exception as exc:
        return False, f"unreadable image file: {exc}"


def compute_frame_diff_score(before_img: Image.Image, after_img: Image.Image) -> float:
    """Compute normalized mean absolute RGB difference (0.0..1.0) between two frames."""
    size = (270, 480)
    a = np.asarray(before_img.convert("RGB").resize(size, Image.Resampling.BILINEAR), dtype=np.float32)
    b = np.asarray(after_img.convert("RGB").resize(size, Image.Resampling.BILINEAR), dtype=np.float32)
    return float(np.mean(np.abs(a - b)) / 255.0)


def compute_region_diff_score(
    before_img: Image.Image,
    after_img: Image.Image,
    center_x_px: int,
    center_y_px: int,
    radius_px: int = 160,
) -> float:
    """Measure local change around the target coordinate to confirm an edit landed there."""
    bw, bh = before_img.size
    a = before_img.convert("RGB")
    b = after_img.convert("RGB").resize((bw, bh), Image.Resampling.BILINEAR)
    left = max(0, int(center_x_px - radius_px))
    top = max(0, int(center_y_px - radius_px))
    right = min(bw, int(center_x_px + radius_px))
    bottom = min(bh, int(center_y_px + radius_px))
    if right <= left or bottom <= top:
        return compute_frame_diff_score(a, b)
    arr_a = np.asarray(a.crop((left, top, right, bottom)), dtype=np.float32)
    arr_b = np.asarray(b.crop((left, top, right, bottom)), dtype=np.float32)
    return float(np.mean(np.abs(arr_a - arr_b)) / 255.0)


def _find_binary(name: str) -> str | None:
    return shutil.which(name)


def validate_video_file_with_ffmpeg(
    video_path: str,
    min_duration_sec: float = 0.25,
) -> tuple[bool, str]:
    """Validate an MP4/video file has readable duration and a non-blank mid-frame."""
    if not video_path or not os.path.exists(video_path) or os.path.getsize(video_path) < 1024:
        return False, f"missing or tiny video file: {video_path}"

    ffprobe = _find_binary("ffprobe")
    ffmpeg = _find_binary("ffmpeg")
    if ffprobe:
        probe = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                video_path,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if probe.returncode != 0:
            return False, f"ffprobe failed: {probe.stderr.strip()[:200]}"
        try:
            dur = float(probe.stdout.strip())
        except ValueError:
            return False, f"invalid video duration output: {probe.stdout.strip()}"
        if dur < min_duration_sec:
            return False, f"video too short ({dur:.2f}s < {min_duration_sec:.2f}s)"

    if ffmpeg:
        with tempfile.TemporaryDirectory() as tmp_dir:
            sample_png = str(Path(tmp_dir) / "sample.png")
            extract = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    video_path,
                    "-frames:v",
                    "1",
                    sample_png,
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if extract.returncode != 0 or not os.path.exists(sample_png):
                return False, f"could not decode video frame: {extract.stderr.strip()[:200]}"
            ok, reason = is_valid_image_file(sample_png)
            if not ok:
                return False, f"video first frame invalid: {reason}"

    return True, "ok"


# ---------------------------------------------------------------------------
# Rule 4: Clean Framing (scale=1120:-1,crop=1080:1920) & FFmpeg zoompan Fallback
# ---------------------------------------------------------------------------
def build_clean_crop_filter(
    src_w: int,
    src_h: int,
    target_w: int = SHORTS_WIDTH,
    target_h: int = SHORTS_HEIGHT,
    scale_w: int = WATERMARK_SCALE_WIDTH,
) -> str:
    """Return exact FFmpeg crop filter removing corner watermarks with zero black bars.

    For portrait/9:16 images, this emits `scale=1120:-1,crop=1080:1920`.
    If scaling to 1120px wide would produce a height shorter than 1920px (e.g. a square or
    landscape source), it scales up slightly wider so the centered 1080x1920 crop still fills
    the frame completely and crops away all outer corners.
    """
    safe_w = max(1, int(src_w))
    safe_h = max(1, int(src_h))
    scaled_h = (scale_w * safe_h) / safe_w
    if scaled_h >= target_h:
        return f"scale={scale_w}:-1,crop={target_w}:{target_h}"
    # Ensure height meets or exceeds target_h and still overscans horizontally for watermark removal
    min_cover_w = int(math.ceil((target_h * safe_w) / safe_h)) + 40
    chosen_w = max(scale_w, min_cover_w)
    return f"scale={chosen_w}:-1,crop={target_w}:{target_h}"


def apply_clean_crop_pil(
    img: Image.Image,
    target_w: int = SHORTS_WIDTH,
    target_h: int = SHORTS_HEIGHT,
    scale_w: int = WATERMARK_SCALE_WIDTH,
) -> Image.Image:
    """Apply clean overscan zoom+crop matching FFmpeg `scale=1120:-1,crop=1080:1920`."""
    rgb = img.convert("RGB")
    src_w, src_h = rgb.size
    scaled_h = int(round((scale_w * src_h) / max(1, src_w)))
    if scaled_h < target_h:
        scale_w = max(scale_w, int(math.ceil((target_h * src_w) / max(1, src_h))) + 40)
        scaled_h = int(round((scale_w * src_h) / max(1, src_w)))
    resized = rgb.resize((scale_w, max(target_h, scaled_h)), Image.Resampling.LANCZOS)
    left = max(0, (resized.width - target_w) // 2)
    top = max(0, (resized.height - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def apply_ffmpeg_clean_crop(
    input_path: str,
    output_path: str,
    target_w: int = SHORTS_WIDTH,
    target_h: int = SHORTS_HEIGHT,
    scale_w: int = WATERMARK_SCALE_WIDTH,
) -> str:
    """Run FFmpeg `scale=1120:-1,crop=1080:1920` on an image file (PIL fallback if missing)."""
    with Image.open(input_path) as src:
        src_w, src_h = src.size
    vf = build_clean_crop_filter(src_w, src_h, target_w=target_w, target_h=target_h, scale_w=scale_w)
    ffmpeg = _find_binary("ffmpeg")
    if ffmpeg:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-v",
                "error",
                "-i",
                input_path,
                "-vf",
                vf,
                "-frames:v",
                "1",
                output_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return output_path

    with Image.open(input_path) as src:
        cropped = apply_clean_crop_pil(src, target_w=target_w, target_h=target_h, scale_w=scale_w)
        cropped.save(output_path)
    return output_path


def render_ffmpeg_zoompan_clip(
    image_path: str,
    output_mp4: str,
    duration_sec: float,
    width: int = SHORTS_WIDTH,
    height: int = SHORTS_HEIGHT,
    fps: int = 24,
    max_zoom: float = 1.08,
) -> str | None:
    """Render a smooth high-resolution FFmpeg `zoompan` MP4 fallback clip from a still image."""
    ffmpeg = _find_binary("ffmpeg")
    if not ffmpeg or not os.path.exists(image_path):
        return None

    with Image.open(image_path) as src:
        src_w, src_h = src.size
    clean_vf = build_clean_crop_filter(src_w, src_h, target_w=width, target_h=height, scale_w=WATERMARK_SCALE_WIDTH)
    total_frames = max(2, int(round(max(0.5, duration_sec) * fps)))
    zoom_step = max(0.0005, (max_zoom - 1.0) / total_frames)
    zoompan_vf = (
        f"{clean_vf},"
        f"zoompan=z='min(zoom+{zoom_step:.6f},{max_zoom:.3f})'"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={total_frames}:s={width}x{height}:fps={fps},"
        f"format=yuv420p"
    )
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-i",
            image_path,
            "-vf",
            zoompan_vf,
            "-t",
            f"{max(0.5, duration_sec):.3f}",
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            output_mp4,
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )
    if proc.returncode != 0:
        return None
    ok, _ = validate_video_file_with_ffmpeg(output_mp4, min_duration_sec=0.25)
    return output_mp4 if ok else None


# ---------------------------------------------------------------------------
# Rule 3: Shorts Safe Zone Coordinates (x: 100..900, y: 450..1250 on 1080x1920)
# ---------------------------------------------------------------------------
def clamp_to_safe_zone(
    x: float,
    y: float,
    pad_x: float = 0.0,
    pad_y: float = 0.0,
) -> tuple[int, int]:
    """Clamp a pixel coordinate strictly inside the 1080x1920 Shorts Safe Zone."""
    low_x = SAFE_X_MIN + pad_x
    high_x = SAFE_X_MAX - pad_x
    low_y = SAFE_Y_MIN + pad_y
    high_y = SAFE_Y_MAX - pad_y
    if low_x > high_x:
        cx = int(round((SAFE_X_MIN + SAFE_X_MAX) / 2))
    else:
        cx = int(round(max(low_x, min(high_x, float(x)))))
    if low_y > high_y:
        cy = int(round((SAFE_Y_MIN + SAFE_Y_MAX) / 2))
    else:
        cy = int(round(max(low_y, min(high_y, float(y)))))
    return cx, cy


def clamp_box_to_safe_zone(
    x: float,
    y: float,
    width: float,
    height: float,
) -> tuple[int, int, int, int]:
    """Ensure an entire overlay box fits strictly inside x∈[100,900], y∈[450,1250]."""
    max_w = SAFE_X_MAX - SAFE_X_MIN
    max_h = SAFE_Y_MAX - SAFE_Y_MIN
    w = int(round(max(1.0, min(float(width), max_w))))
    h = int(round(max(1.0, min(float(height), max_h))))
    clamped_x = int(round(max(SAFE_X_MIN, min(SAFE_X_MAX - w, float(x)))))
    clamped_y = int(round(max(SAFE_Y_MIN, min(SAFE_Y_MAX - h, float(y)))))
    return clamped_x, clamped_y, w, h


def is_box_inside_safe_zone(x: float, y: float, width: float, height: float) -> bool:
    return (
        x >= SAFE_X_MIN
        and y >= SAFE_Y_MIN
        and (x + width) <= SAFE_X_MAX
        and (y + height) <= SAFE_Y_MAX
    )


def compute_safe_card_placement(
    target_x: int,
    target_y: int,
    card_w: int,
    card_h: int,
    gap: int = 34,
) -> tuple[int, int, int, int]:
    """Place a preview/callout card opposite the target pixel zone inside the Safe Zone."""
    safe_w = min(card_w, SAFE_X_MAX - SAFE_X_MIN)
    safe_h = min(card_h, SAFE_Y_MAX - SAFE_Y_MIN)

    # Prefer opposite horizontal quadrant of the safe zone so the card doesn't cover the target
    mid_x = (SAFE_X_MIN + SAFE_X_MAX) / 2.0
    mid_y = (SAFE_Y_MIN + SAFE_Y_MAX) / 2.0

    desired_x = SAFE_X_MAX - safe_w if target_x < mid_x else SAFE_X_MIN
    desired_y = SAFE_Y_MAX - safe_h if target_y < mid_y else SAFE_Y_MIN

    # Try keeping vertical separation if possible
    if target_y < mid_y and (target_y + gap + safe_h <= SAFE_Y_MAX):
        desired_y = target_y + gap
    elif target_y >= mid_y and (target_y - gap - safe_h >= SAFE_Y_MIN):
        desired_y = target_y - gap - safe_h

    return clamp_box_to_safe_zone(desired_x, desired_y, safe_w, safe_h)


# ---------------------------------------------------------------------------
# Rule 3: Auto-Fitting Text Wrapping & Dynamic Font Scaling
# ---------------------------------------------------------------------------
def _wrap_text_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """Word-wrap text to max_width; break overly long single words so zero characters overflow."""
    words = text.split()
    if not words:
        return [""]

    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
            continue

        if current:
            lines.append(current)
            current = ""

        # Check if single word alone overflows and split by character if needed
        wb = draw.textbbox((0, 0), word, font=font)
        if wb[2] - wb[0] <= max_width:
            current = word
        else:
            chunk = ""
            for ch in word:
                test = chunk + ch
                cb = draw.textbbox((0, 0), test, font=font)
                if cb[2] - cb[0] <= max_width or not chunk:
                    chunk = test
                else:
                    lines.append(chunk)
                    chunk = ch
            current = chunk

    if current:
        lines.append(current)
    return lines


def fit_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    max_height: int,
    load_font_fn: Callable[[int], ImageFont.ImageFont],
    max_font_size: int = 44,
    min_font_size: int = 14,
    line_spacing: int = 6,
) -> tuple[ImageFont.ImageFont, list[str], int, int]:
    """Dynamically scale font size and wrap lines so text fits strictly inside (max_width, max_height)."""
    cleaned = " ".join(str(text or "").split()).strip()
    if not cleaned:
        font = load_font_fn(min_font_size)
        return font, [""], min_font_size, min_font_size

    safe_w = max(24, int(max_width))
    safe_h = max(18, int(max_height))

    for size in range(int(max_font_size), int(min_font_size) - 1, -2):
        font = load_font_fn(size)
        lines = _wrap_text_lines(draw, cleaned, font, safe_w)
        line_heights = []
        max_line_w = 0
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            lw = bbox[2] - bbox[0]
            lh = max(size, bbox[3] - bbox[1])
            max_line_w = max(max_line_w, lw)
            line_heights.append(lh)
        total_h = sum(line_heights) + max(0, len(lines) - 1) * line_spacing
        if max_line_w <= safe_w and total_h <= safe_h:
            line_step = max(line_heights) + line_spacing if line_heights else size + line_spacing
            return font, lines, total_h, line_step

    # Fallback at min font size with strict line height guarantee
    font = load_font_fn(min_font_size)
    lines = _wrap_text_lines(draw, cleaned, font, safe_w)
    line_step = min_font_size + max(2, line_spacing // 2)
    max_lines = max(1, safe_h // max(1, line_step))
    if len(lines) > max_lines:
        kept = lines[:max_lines]
        last = kept[-1].rstrip(" .")
        while last and draw.textbbox((0, 0), f"{last}…", font=font)[2] > safe_w:
            last = last[:-1]
        kept[-1] = f"{last}…" if last else "…"
        lines = kept
    total_h = len(lines) * line_step
    return font, lines, total_h, line_step


# ---------------------------------------------------------------------------
# Rule 5: Single Consistent TTS Voice Lock
# ---------------------------------------------------------------------------
@dataclass
class VoiceLock:
    """Locks one single TTS engine and voice ID for an entire video project."""

    engine: str
    voice_id: str

    def assert_matches(self, engine: str, voice_id: str) -> None:
        if engine != self.engine or voice_id != self.voice_id:
            raise VoiceConsistencyError(
                f"Voice switch blocked! Project is locked to {self.engine}:{self.voice_id}, "
                f"attempted {engine}:{voice_id}."
            )


# ---------------------------------------------------------------------------
# Rule 5: Logical Timeline Ordering & Audio-Duration Sync
# ---------------------------------------------------------------------------
@dataclass
class TimelineSegmentSpec:
    role: str  # 'hook' | 'step' | 'cta'
    label: str
    audio_duration: float
    clip_duration: float
    start_sec: float = 0.0
    end_sec: float = 0.0


def build_and_validate_timeline(
    segments: list[TimelineSegmentSpec],
    tolerance_sec: float = 0.01,
) -> list[TimelineSegmentSpec]:
    """Compute contiguous timestamps and enforce hook-at-0:00, audio sync, and CTA ending."""
    if not segments:
        raise TimelineValidationError("Timeline must contain at least a hook and CTA segment.")

    if segments[0].role != "hook":
        raise TimelineValidationError(
            f"Hook title segment must be at 0:00 (got '{segments[0].role}' first)."
        )

    if any(seg.role == "hook" for seg in segments[1:]):
        raise TimelineValidationError("Hook segment must only appear at 0:00, never later or at the end.")

    if segments[-1].role != "cta":
        raise TimelineValidationError(
            f"Timeline must end cleanly with a call-to-action ('cta') segment (got '{segments[-1].role}')."
        )

    cursor = 0.0
    validated: list[TimelineSegmentSpec] = []
    for seg in segments:
        audio_d = max(0.0, float(seg.audio_duration))
        clip_d = max(0.0, float(seg.clip_duration))
        if clip_d + tolerance_sec < audio_d:
            raise TimelineValidationError(
                f"Segment '{seg.label}' clip duration ({clip_d:.2f}s) is shorter than "
                f"voiceover duration ({audio_d:.2f}s) and would cut off speech."
            )
        if clip_d <= 0.0:
            raise TimelineValidationError(f"Segment '{seg.label}' must have positive duration.")
        validated.append(
            TimelineSegmentSpec(
                role=seg.role,
                label=seg.label,
                audio_duration=round(audio_d, 3),
                clip_duration=round(clip_d, 3),
                start_sec=round(cursor, 3),
                end_sec=round(cursor + clip_d, 3),
            )
        )
        cursor += clip_d

    return validated
