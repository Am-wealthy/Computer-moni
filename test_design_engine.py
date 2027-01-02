"""Pure stdlib unit tests for design_engine.py."""

import random
import re
import tempfile
import unittest
from pathlib import Path

from design_engine import (
    POOL_A_PALETTES,
    POOL_B_FURNITURE,
    POOL_C_RUGS,
    POOL_D_WALL_STYLING,
    POOL_E_LIGHTING_DECOR,
    TOTAL_UNIQUE_RECIPES,
    build_recipe_director_prompt,
    build_stage3_retry_prompt,
    build_stage_prompts,
    compute_tight_end_trim,
    draw_unique_recipe,
    get_fallback_recipe_script,
    get_indexed_rooms,
    parse_stage3_quality_check,
)

RECIPE_RE = re.compile(r"^IMG(0[1-9]|10)-P[1-6]-F[1-5]-R[1-4]-W[1-5]-L[1-6]$")


class TestDesignEngine(unittest.TestCase):
    def test_pool_sizes_and_total_combinations(self):
        self.assertEqual(len(get_indexed_rooms()), 10)
        self.assertEqual(len(POOL_A_PALETTES), 6)
        self.assertEqual(len(POOL_B_FURNITURE), 5)
        self.assertEqual(len(POOL_C_RUGS), 4)
        self.assertEqual(len(POOL_D_WALL_STYLING), 5)
        self.assertEqual(len(POOL_E_LIGHTING_DECOR), 6)
        self.assertEqual(TOTAL_UNIQUE_RECIPES, 36000)

    def test_draws_50_unique_recipes_and_rotates_all_rooms(self):
        rng = random.Random(2026)
        with tempfile.TemporaryDirectory() as tmp:
            hist = Path(tmp) / "recipe_history.json"
            recipes = [draw_unique_recipe(history_path=hist, rng=rng) for _ in range(50)]
            codes = [r["recipe_code"] for r in recipes]
            self.assertEqual(len(set(codes)), 50)
            for code in codes:
                self.assertRegex(code, RECIPE_RE)
            first_ten_rooms = [r["image_id"] for r in recipes[:10]]
            self.assertEqual(len(set(first_ten_rooms)), 10)
            self.assertTrue(hist.exists())

    def test_stage_prompts_denoising_and_stage3_layers(self):
        rng = random.Random(99)
        with tempfile.TemporaryDirectory() as tmp:
            recipe = draw_unique_recipe(history_path=Path(tmp) / "h.json", rng=rng)
            stages = build_stage_prompts(recipe)
            self.assertEqual(len(stages), 8)
            for s in stages:
                self.assertGreaterEqual(s["denoising_strength"], 0.45)
                self.assertLessEqual(s["denoising_strength"], 0.60)
                self.assertIn("unchanged", s["positive"].lower())
                self.assertIn("watermark", s["negative"].lower())

            final_pos = stages[7]["positive"]
            self.assertIn(recipe["pool_c"]["detail"], final_pos)
            self.assertIn(recipe["pool_d"]["detail"], final_pos)
            self.assertIn(recipe["pool_e"]["detail"], final_pos)

            retry = build_stage3_retry_prompt(final_pos, ["wall_frames", "glowing_lights"], recipe)
            self.assertIn("CRITICAL VISUAL PRIORITY", retry)
            self.assertIn("MOUNTED WALL FRAMES", retry)
            self.assertIn("FAIR", retry.upper())

    def test_quality_gate_parser_and_tight_end_trim(self):
        passed, missing = parse_stage3_quality_check(
            {"floor_rug_visible": True, "wall_frames_visible": True, "glowing_lights_visible": True}
        )
        self.assertTrue(passed)
        self.assertEqual(missing, [])

        passed2, missing2 = parse_stage3_quality_check(
            {"floor_rug_visible": True, "wall_frames_visible": False, "glowing_lights_visible": False}
        )
        self.assertFalse(passed2)
        self.assertEqual(missing2, ["wall_frames", "glowing_lights"])

        for dur in (2.1, 4.35, 6.82):
            trimmed = compute_tight_end_trim(dur)
            self.assertGreater(trimmed, dur)
            self.assertLessEqual(trimmed - dur, 0.5)

    def test_script_prompt_and_fallback_name_exact_recipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            recipe = draw_unique_recipe(history_path=Path(tmp) / "h.json", rng=random.Random(5))
            prompt = build_recipe_director_prompt(recipe)
            self.assertIn(recipe["recipe_code"], prompt)
            self.assertIn("stage_7", prompt)
            script = get_fallback_recipe_script(recipe, rng=random.Random(5))
            self.assertEqual(len(script), 8)
            self.assertIn(recipe["pool_a"]["name"], script["stage_1"])
            self.assertIn(recipe["pool_a"]["name"], script["stage_2"])
            self.assertIn(recipe["pool_b"]["name"], script["stage_3"])
            self.assertIn(recipe["pool_c"]["name"], script["stage_4"])
            self.assertIn(recipe["pool_d"]["name"], script["stage_5"])
            self.assertIn(recipe["pool_e"]["name"], script["stage_6"])
            self.assertIn("subscribe", script["stage_7"].lower())

    def test_hooks_and_placement_guardrails(self):
        from design_engine import OPENING_HOOKS

        for hook in OPENING_HOOKS:
            self.assertNotIn("four", hook.lower())

        with tempfile.TemporaryDirectory() as tmp:
            recipe = draw_unique_recipe(history_path=Path(tmp) / "h.json", rng=random.Random(7))
            stages = build_stage_prompts(recipe)
            self.assertIn("do not repaint the walls", stages[2]["positive"].lower())
            self.assertIn("never over solid doors", stages[2]["positive"].lower())
            self.assertIn("never on tv consoles", stages[2]["positive"].lower())
            self.assertIn("never place a tiny rug directly in front of a doorway", stages[4]["positive"].lower())
            self.assertIn("never cover, block, or replace the wall-mounted tv", stages[5]["positive"].lower())
            self.assertIn("never wrap wires around floor speakers", stages[6]["positive"].lower())


if __name__ == "__main__":
    unittest.main()
