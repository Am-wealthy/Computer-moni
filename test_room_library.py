"""Pure stdlib unit tests for room_library.py rotation, palettes, and strict schema rules."""

import random
import tempfile
import unittest
from pathlib import Path

from makeover_director import ALLOWED_ACTION_TYPES, BASE_IMAGE_SUFFIX
from room_library import (
    BASE_ROOM_LIBRARY,
    build_real_room_director_prompt,
    get_available_rooms,
    get_fallback_plan_for_room,
    pick_next_base_room,
)


class TestRoomLibrary(unittest.TestCase):
    def test_all_ten_room_photos_exist_on_disk(self):
        self.assertEqual(len(BASE_ROOM_LIBRARY), 10)
        available = get_available_rooms()
        self.assertEqual(len(available), 10)
        for room in available:
            self.assertTrue(Path(room["path"]).is_file(), f"Missing {room['path']}")
            self.assertGreaterEqual(len(room["color_palettes"]), 3)

    def test_shuffle_bag_uses_all_rooms_before_repeating_and_avoids_back_to_back(self):
        rng = random.Random(123)
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "used_rooms.json"
            cycle1 = [pick_next_base_room(state_path=state, rng=rng)[0]["id"] for _ in range(10)]
            self.assertEqual(len(set(cycle1)), 10)
            cycle2 = [pick_next_base_room(state_path=state, rng=rng)[0]["id"] for _ in range(10)]
            self.assertEqual(len(set(cycle2)), 10)
            self.assertNotEqual(cycle1[-1], cycle2[0])

    def test_reusing_same_room_rotates_to_different_color_palettes(self):
        rng = random.Random(7)
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "used_rooms.json"
            target_id = BASE_ROOM_LIBRARY[0]["id"]
            seen_palettes = [
                pick_next_base_room(state_path=state, preferred_id=target_id, rng=rng)[1]["name"]
                for _ in range(3)
            ]
            self.assertEqual(len(set(seen_palettes)), 3)

    def test_prompt_and_fallback_plan_satisfy_strict_rules(self):
        for room in BASE_ROOM_LIBRARY:
            palette = room["color_palettes"][0]
            prompt = build_real_room_director_prompt(room, palette)
            self.assertIn(palette["name"], prompt)
            self.assertIn("Based on the previous image", prompt)
            self.assertIn(BASE_IMAGE_SUFFIX, prompt)

            plan = get_fallback_plan_for_room(room, palette)
            self.assertTrue(plan["base_image_prompt"].endswith(BASE_IMAGE_SUFFIX))
            self.assertLessEqual(len(plan["hook_voiceover"].split()), 15)
            self.assertLessEqual(len(plan["outro_voiceover"].split()), 10)
            self.assertEqual(len(plan["steps"]), 3)
            for step in plan["steps"]:
                self.assertIn(step["action_type"], ALLOWED_ACTION_TYPES)
                self.assertTrue(step["image_edit_prompt"].startswith("Based on the previous image"))
                self.assertLessEqual(len(step["voiceover_script"].split()), 25)


if __name__ == "__main__":
    unittest.main()
