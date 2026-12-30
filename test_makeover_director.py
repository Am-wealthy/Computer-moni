"""Pure stdlib unit tests verifying the 3-step home makeover director schema and rules."""

from __future__ import annotations

import unittest

from makeover_director import (
    ALLOWED_ACTION_TYPES,
    BASE_IMAGE_SUFFIX,
    MAX_HOOK_WORDS,
    MAX_OUTRO_WORDS,
    MAX_STEP_VO_WORDS,
    ROOM_TYPES,
    build_director_prompt,
    get_fallback_makeover_plan,
    normalize_makeover_plan,
)


class TestMakeoverDirector(unittest.TestCase):
    def test_all_room_fallbacks_satisfy_strict_schema_and_limits(self) -> None:
        for room_type in ROOM_TYPES:
            plan = get_fallback_makeover_plan(room_type)
            self.assertEqual(plan["room_type"], room_type)
            self.assertTrue(2 <= len(plan["video_hook_badge"].split()) <= 3)
            self.assertTrue(plan["base_image_prompt"].endswith(BASE_IMAGE_SUFFIX))
            self.assertLessEqual(len(plan["hook_voiceover"].split()), MAX_HOOK_WORDS)
            self.assertLessEqual(len(plan["outro_voiceover"].split()), MAX_OUTRO_WORDS)
            self.assertEqual(len(plan["steps"]), 3)
            for idx, step in enumerate(plan["steps"]):
                self.assertEqual(step["action_type"], ALLOWED_ACTION_TYPES[idx])
                self.assertTrue(2 <= len(step["card_title"].split()) <= 3)
                self.assertTrue(step["image_edit_prompt"].startswith("Based on the previous image"))
                self.assertLessEqual(len(step["voiceover_script"].split()), MAX_STEP_VO_WORDS)

    def test_normalizer_enforces_prefixes_suffixes_and_word_caps(self) -> None:
        messy = {
            "room_type": "Messy Home Office",
            "video_hook_badge": "super long opening badge title here",
            "base_image_prompt": "A messy office with tangled cords and boxes",
            "hook_voiceover": "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen",
            "steps": [
                {
                    "card_title": "Declutter Paint Now Extra",
                    "action_type": "Remove clutter & paint walls",
                    "image_edit_prompt": "Remove boxes and paint walls sage.",
                    "voiceover_script": " ".join(f"word{i}" for i in range(35)),
                },
                {
                    "card_title": "Swap Desk",
                    "action_type": "swap furniture",
                    "image_edit_prompt": "Replace desk with walnut desk.",
                    "voiceover_script": "Short clear voiceover.",
                },
                {
                    "card_title": "Add Lighting",
                    "action_type": "add decor and lamp",
                    "image_edit_prompt": "Based on the previous image, add a brass lamp.",
                    "voiceover_script": "Finish with a warm brass lamp.",
                },
            ],
            "outro_voiceover": "one two three four five six seven eight nine ten eleven twelve thirteen",
        }
        plan = normalize_makeover_plan(messy)
        self.assertEqual(len(plan["video_hook_badge"].split()), 3)
        self.assertTrue(plan["base_image_prompt"].endswith(BASE_IMAGE_SUFFIX))
        self.assertLessEqual(len(plan["hook_voiceover"].split()), MAX_HOOK_WORDS)
        self.assertLessEqual(len(plan["outro_voiceover"].split()), MAX_OUTRO_WORDS)
        self.assertEqual(plan["steps"][0]["action_type"], "Remove & Refresh Walls")
        self.assertEqual(plan["steps"][1]["action_type"], "Swap & Rearrange Furniture")
        self.assertEqual(plan["steps"][2]["action_type"], "Add Decor & Lighting")
        for step in plan["steps"]:
            self.assertTrue(step["image_edit_prompt"].startswith("Based on the previous image"))
            self.assertLessEqual(len(step["voiceover_script"].split()), MAX_STEP_VO_WORDS)
            self.assertIn("camera", step["image_edit_prompt"].lower())

    def test_director_prompt_contains_all_required_rules(self) -> None:
        prompt = build_director_prompt("Teenage Boy's Bedroom")
        self.assertIn("Teenage Boy's Bedroom", prompt)
        self.assertIn("Lock the Architecture", prompt)
        self.assertIn("Sequential Editing", prompt)
        self.assertIn("Exact Audio-Visual Match", prompt)
        self.assertIn(BASE_IMAGE_SUFFIX, prompt)
        self.assertIn("Based on the previous image", prompt)


if __name__ == "__main__":
    unittest.main()
