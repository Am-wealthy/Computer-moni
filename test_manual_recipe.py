"""Unit tests for manual_stages recipe generation, loading, and image lookup."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from prepare_manual_recipe import (
    MANUAL_GEMINI_INSTRUCTIONS_FILENAME,
    MANUAL_HTML_FILENAME,
    MANUAL_PROMPTS_FILENAME,
    MANUAL_RECIPE_FILENAME,
    find_all_manual_stage_images,
    find_manual_stage_image,
    load_manual_recipe_bundle,
    write_manual_recipe_pack,
)


class TestManualRecipe(unittest.TestCase):
    def test_write_and_load_manual_recipe_pack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manual_dir = Path(tmp) / "manual_stages"
            recipe_file, prompts_file = write_manual_recipe_pack(
                manual_dir=manual_dir,
                preferred_image_id=2,
            )
            self.assertEqual(recipe_file.name, MANUAL_RECIPE_FILENAME)
            self.assertEqual(prompts_file.name, MANUAL_PROMPTS_FILENAME)
            self.assertTrue(recipe_file.is_file())
            self.assertTrue(prompts_file.is_file())
            self.assertTrue(any(p.stat().st_size > 0 for p in manual_dir.glob("base_room.*")))

            prompts_text = prompts_file.read_text(encoding="utf-8")
            self.assertIn("STAGE 0/7", prompts_text)
            self.assertIn("STAGE 7/7", prompts_text)
            self.assertIn("stage_0.png", prompts_text)
            self.assertIn("stage_7.png", prompts_text)

            html_file = manual_dir / MANUAL_HTML_FILENAME
            self.assertTrue(html_file.is_file())
            html_text = html_file.read_text(encoding="utf-8")
            self.assertIn("data:image/", html_text)
            self.assertIn("Copy Prompt", html_text)
            for idx in range(8):
                self.assertIn(f"stage_{idx}.png", html_text)
            self.assertIn("Daily Room Makeover Short", html_text)

            gemini_file = manual_dir / MANUAL_GEMINI_INSTRUCTIONS_FILENAME
            self.assertTrue(gemini_file.is_file())
            gemini_text = gemini_file.read_text(encoding="utf-8")
            self.assertIn("INSTRUCTIONS FOR GEMINI", gemini_text)
            self.assertIn("base_room.", gemini_text)
            self.assertIn("STAGE 0/7", gemini_text)
            self.assertIn("STAGE 7/7", gemini_text)
            self.assertIn("IGNORE", gemini_text)
            for idx in range(8):
                self.assertIn(f"stage_{idx}.png", gemini_text)

            loaded = load_manual_recipe_bundle(manual_dir=manual_dir)
            self.assertIsNotNone(loaded)
            recipe, stages, narration = loaded  # type: ignore[misc]
            self.assertEqual(recipe["image_id"], 2)
            self.assertRegex(recipe["recipe_code"], r"^IMG02-P\d-F\d-R\d-W\d-L\d$")
            self.assertEqual(len(stages), 8)
            self.assertIsNotNone(narration)
            self.assertEqual(set(narration.keys()), {f"stage_{i}" for i in range(8)})

    def test_loads_framestage_web_export_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manual_dir = Path(tmp) / "manual_stages"
            manual_dir.mkdir(parents=True, exist_ok=True)
            web_payload = {
                "recipe_code": "IMG04-P3-F2-R4-W1-L5",
                "image_id": 4,
                "room_type": "Master Bedroom Makeover",
                "seed": 123456,
                "denoising_strength": 0.54,
                "pools": {
                    "A_palette_walls": {"code": "P3", "name": "Emerald & Slate", "detail": "Soft warm grey walls"},
                    "B_furniture": {"code": "F2", "name": "Light Natural Oak", "detail": "Light oak wood furniture"},
                    "C_rug": {"code": "R4", "name": "Moroccan Berber Wool Rug", "detail": "Berber wool rug"},
                    "D_wall_styling": {"code": "W1", "name": "Gallery Frame Trio", "detail": "3 black-framed prints"},
                    "E_lighting_decor": {"code": "L5", "name": "Gold Wall Sconces & Mirrored Tray", "detail": "Warm gold sconces"},
                },
                "narration": {
                    "stage_0": "Hook line.",
                    "stage_1": "Wall paint line.",
                    "stage_2": "Curtains and fabrics line.",
                    "stage_3": "Furniture line.",
                    "stage_4": "Floor rug line.",
                    "stage_5": "Wall frames line.",
                    "stage_6": "Glowing lights line.",
                    "stage_7": "Final reveal line. Subscribe!",
                },
            }
            (manual_dir / MANUAL_RECIPE_FILENAME).write_text(json.dumps(web_payload), encoding="utf-8")

            loaded = load_manual_recipe_bundle(manual_dir=manual_dir)
            self.assertIsNotNone(loaded)
            recipe, stages, narration = loaded  # type: ignore[misc]
            self.assertEqual(recipe["recipe_code"], "IMG04-P3-F2-R4-W1-L5")
            self.assertEqual(recipe["pool_a"]["code"], "P3")
            self.assertEqual(recipe["pool_e"]["code"], "L5")
            self.assertEqual(len(stages), 8)
            self.assertEqual(narration["stage_7"], "Final reveal line. Subscribe!")

    def test_finds_manual_stage_images_with_flexible_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manual_dir = Path(tmp) / "manual_stages"
            manual_dir.mkdir(parents=True, exist_ok=True)
            (manual_dir / "stage_0.png").write_bytes(b"fake-png-0")
            (manual_dir / "stage1.jpg").write_bytes(b"fake-jpg-1")
            (manual_dir / "3.webp").write_bytes(b"fake-webp-3")
            # Empty file should be ignored
            (manual_dir / "stage_2.png").write_bytes(b"")

            found = find_all_manual_stage_images(manual_dir=manual_dir)
            self.assertEqual(set(found.keys()), {0, 1, 3})
            self.assertEqual(find_manual_stage_image(0, manual_dir).name, "stage_0.png")
            self.assertEqual(find_manual_stage_image(1, manual_dir).name, "stage1.jpg")
            self.assertIsNone(find_manual_stage_image(2, manual_dir))
            self.assertEqual(find_manual_stage_image(3, manual_dir).name, "3.webp")


if __name__ == "__main__":
    unittest.main()
