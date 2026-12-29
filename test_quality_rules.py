"""Unit tests verifying all 5 strict video quality rules in quality_rules.py."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from quality_rules import (
    SAFE_X_MAX,
    SAFE_X_MIN,
    SAFE_Y_MAX,
    SAFE_Y_MIN,
    SHORTS_HEIGHT,
    SHORTS_WIDTH,
    TimelineSegmentSpec,
    TimelineValidationError,
    VoiceConsistencyError,
    VoiceLock,
    apply_clean_crop_pil,
    apply_ffmpeg_clean_crop,
    build_and_validate_timeline,
    build_clean_crop_filter,
    clamp_box_to_safe_zone,
    clamp_to_safe_zone,
    compute_frame_diff_score,
    compute_safe_card_placement,
    fit_wrapped_text,
    is_box_inside_safe_zone,
    is_valid_image,
    render_ffmpeg_zoompan_clip,
    validate_video_file_with_ffmpeg,
)


def _sample_image(w: int = 1080, h: int = 1920) -> Image.Image:
    y, x = np.mgrid[0:h, 0:w]
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[:, :, 0] = (x * 200 // max(1, w)).astype(np.uint8)
    arr[:, :, 1] = (y * 180 // max(1, h)).astype(np.uint8)
    arr[:, :, 2] = 120
    return Image.fromarray(arr, mode="RGB")


def _load_font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


class TestQualityRules(unittest.TestCase):
    def test_is_valid_image_rejects_blank_and_dark_frames(self) -> None:
        black = Image.new("RGB", (512, 512), (0, 0, 0))
        ok, reason = is_valid_image(black)
        self.assertFalse(ok)
        self.assertIn("dark", reason)

        flat_white = Image.new("RGB", (512, 512), (240, 240, 240))
        ok, reason = is_valid_image(flat_white)
        self.assertFalse(ok)
        self.assertIn("flat", reason)

        tiny = _sample_image(32, 32)
        ok, reason = is_valid_image(tiny)
        self.assertFalse(ok)
        self.assertIn("small", reason)

        good = _sample_image(540, 960)
        ok, reason = is_valid_image(good)
        self.assertTrue(ok, reason)

    def test_frame_diff_detects_unchanged_vs_edited_images(self) -> None:
        base = _sample_image(540, 960)
        self.assertAlmostEqual(compute_frame_diff_score(base, base.copy()), 0.0, places=5)

        edited = base.copy()
        draw = ImageDraw.Draw(edited)
        draw.rectangle([120, 400, 420, 760], fill=(235, 195, 70))
        self.assertGreater(compute_frame_diff_score(base, edited), 0.05)

    def test_shorts_safe_zone_clamping_and_dynamic_card_placement(self) -> None:
        cx, cy = clamp_to_safe_zone(10, 100)
        self.assertEqual((cx, cy), (SAFE_X_MIN, SAFE_Y_MIN))

        cx2, cy2 = clamp_to_safe_zone(1070, 1800)
        self.assertEqual((cx2, cy2), (SAFE_X_MAX, SAFE_Y_MAX))

        bx, by, bw, bh = clamp_box_to_safe_zone(20, 50, 320, 360)
        self.assertTrue(is_box_inside_safe_zone(bx, by, bw, bh))

        # Card placed opposite target pixel inside safe zone
        card_left = compute_safe_card_placement(780, 520, 300, 320)
        self.assertTrue(is_box_inside_safe_zone(*card_left))
        self.assertLess(card_left[0], 450)

        card_right = compute_safe_card_placement(180, 1120, 300, 320)
        self.assertTrue(is_box_inside_safe_zone(*card_right))
        self.assertGreater(card_right[0], 400)

    def test_auto_fitting_text_wraps_and_scales_inside_box(self) -> None:
        img = Image.new("RGB", (800, 400), (20, 20, 24))
        draw = ImageDraw.Draw(img)
        long_text = (
            "Architectural Acoustic Walnut Slat Feature Wall With Warm Recessed LED "
            "Cove Lighting & Integrated Matte Black Shelving"
        )
        font, lines, total_h, _step = fit_wrapped_text(
            draw,
            long_text,
            max_width=320,
            max_height=110,
            load_font_fn=_load_font,
            max_font_size=36,
            min_font_size=12,
        )
        self.assertGreaterEqual(len(lines), 2)
        self.assertLessEqual(total_h, 110)
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            self.assertLessEqual(bbox[2] - bbox[0], 320)

    def test_clean_crop_filter_and_pil_watermark_crop(self) -> None:
        self.assertEqual(
            build_clean_crop_filter(576, 1024),
            "scale=1120:-1,crop=1080:1920",
        )
        img = _sample_image(576, 1024)
        # Put bright red "watermark" pixels in bottom-right corner
        draw = ImageDraw.Draw(img)
        draw.rectangle([560, 1005, 575, 1023], fill=(255, 0, 0))
        cropped = apply_clean_crop_pil(img)
        self.assertEqual(cropped.size, (SHORTS_WIDTH, SHORTS_HEIGHT))
        corner_px = cropped.getpixel((SHORTS_WIDTH - 2, SHORTS_HEIGHT - 2))
        self.assertLess(corner_px[0] - corner_px[2], 120)

    def test_ffmpeg_clean_crop_and_zoompan_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_png = str(Path(tmp_dir) / "src.png")
            cropped_png = str(Path(tmp_dir) / "cropped.png")
            out_mp4 = str(Path(tmp_dir) / "fallback.mp4")
            _sample_image(576, 1024).save(src_png)

            apply_ffmpeg_clean_crop(src_png, cropped_png)
            with Image.open(cropped_png) as out_img:
                self.assertEqual(out_img.size, (SHORTS_WIDTH, SHORTS_HEIGHT))

            rendered = render_ffmpeg_zoompan_clip(src_png, out_mp4, duration_sec=1.0, fps=12)
            self.assertIsNotNone(rendered)
            ok, reason = validate_video_file_with_ffmpeg(out_mp4, min_duration_sec=0.5)
            self.assertTrue(ok, reason)

    def test_voice_lock_prevents_mid_video_speaker_switch(self) -> None:
        lock = VoiceLock(engine="edge-tts", voice_id="en-US-AndrewMultilingualNeural")
        lock.assert_matches("edge-tts", "en-US-AndrewMultilingualNeural")
        with self.assertRaises(VoiceConsistencyError):
            lock.assert_matches("edge-tts", "en-US-AndrewNeural")
        with self.assertRaises(VoiceConsistencyError):
            lock.assert_matches("edge-tts", "en-US-BrianNeural")
        with self.assertRaises(VoiceConsistencyError):
            lock.assert_matches("gtts", "en-com")

    def test_timeline_enforces_hook_first_audio_sync_and_cta_last(self) -> None:
        valid = build_and_validate_timeline(
            [
                TimelineSegmentSpec(role="hook", label="Intro Hook", audio_duration=2.1, clip_duration=2.6),
                TimelineSegmentSpec(role="step", label="Step 1", audio_duration=3.5, clip_duration=4.0),
                TimelineSegmentSpec(role="cta", label="Outro CTA", audio_duration=2.2, clip_duration=3.1),
            ]
        )
        self.assertEqual(valid[0].start_sec, 0.0)
        self.assertAlmostEqual(valid[1].start_sec, 2.6, places=2)
        self.assertAlmostEqual(valid[2].end_sec, 9.7, places=2)

        with self.assertRaises(TimelineValidationError):
            build_and_validate_timeline(
                [
                    TimelineSegmentSpec(role="step", label="Wrong Start", audio_duration=2.0, clip_duration=2.5),
                    TimelineSegmentSpec(role="hook", label="Late Hook", audio_duration=2.0, clip_duration=2.5),
                ]
            )

        with self.assertRaises(TimelineValidationError):
            build_and_validate_timeline(
                [
                    TimelineSegmentSpec(role="hook", label="Intro", audio_duration=3.5, clip_duration=2.0),
                    TimelineSegmentSpec(role="cta", label="CTA", audio_duration=2.0, clip_duration=2.5),
                ]
            )

        with self.assertRaises(TimelineValidationError):
            build_and_validate_timeline(
                [
                    TimelineSegmentSpec(role="hook", label="Intro", audio_duration=2.0, clip_duration=2.5),
                    TimelineSegmentSpec(role="step", label="No CTA", audio_duration=2.0, clip_duration=2.5),
                ]
            )


if __name__ == "__main__":
    unittest.main()
