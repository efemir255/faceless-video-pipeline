"""
test_fixes.py — Unit tests for Reddit story fetching and RGB color settings.
"""

import os
import unittest
from pathlib import Path

from config import parse_rgb_color, DEFAULT_BACKGROUND_RGB
from reddit_fetcher import get_reddit_story, _is_story_valid, _clean_html_content
from video_engine import create_fallback_color_clip, render_final_video
from tts_engine import generate_audio


class TestRGBColorSettings(unittest.TestCase):
    def test_parse_rgb_color_tuples_and_lists(self):
        self.assertEqual(parse_rgb_color((255, 0, 0)), (255, 0, 0))
        self.assertEqual(parse_rgb_color([0, 128, 255]), (0, 128, 255))
        # RGBA trimmed
        self.assertEqual(parse_rgb_color((100, 150, 200, 255)), (100, 150, 200))

    def test_parse_rgb_color_hex(self):
        self.assertEqual(parse_rgb_color("#FF5733"), (255, 87, 51))
        self.assertEqual(parse_rgb_color("00FF00"), (0, 255, 0))
        self.assertEqual(parse_rgb_color("#F00"), (255, 0, 0))

    def test_parse_rgb_color_named(self):
        self.assertEqual(parse_rgb_color("black"), (0, 0, 0))
        self.assertEqual(parse_rgb_color("white"), (255, 255, 255))
        self.assertEqual(parse_rgb_color("navy"), (0, 0, 128))

    def test_parse_rgb_color_invalid_and_default(self):
        self.assertEqual(parse_rgb_color("not_a_color"), DEFAULT_BACKGROUND_RGB)
        self.assertEqual(parse_rgb_color(None), DEFAULT_BACKGROUND_RGB)
        custom_default = (10, 20, 30)
        self.assertEqual(parse_rgb_color(None, default=custom_default), custom_default)


class TestRedditFetcher(unittest.TestCase):
    def test_get_reddit_story_interesting(self):
        story = get_reddit_story("interesting")
        self.assertIsNotNone(story)
        self.assertIn("id", story)
        self.assertIn("title", story)
        self.assertIn("text", story)
        self.assertGreater(len(story["text"].split()), 10)

    def test_get_reddit_story_scary(self):
        story = get_reddit_story("scary")
        self.assertIsNotNone(story)
        self.assertIn("title", story)
        self.assertIn("text", story)

    def test_get_reddit_story_funny(self):
        story = get_reddit_story("funny")
        self.assertIsNotNone(story)
        self.assertIn("title", story)

    def test_clean_html_content(self):
        raw_html = "<!-- SC_OFF --><div class=\"md\"><p>Hello world &amp; welcome.</p></div><!-- SC_ON -->"
        cleaned = _clean_html_content(raw_html)
        self.assertEqual(cleaned, "Hello world & welcome.")

    def test_is_story_valid_forbidden_keyword(self):
        self.assertFalse(_is_story_valid("Title", "This story mentions cocaine and drugs.", "123", set()))


class TestVideoEngineRGB(unittest.TestCase):
    def test_create_fallback_color_clip(self):
        clip = create_fallback_color_clip(2.0, "#00ff00")
        self.assertIsNotNone(clip)
        self.assertEqual(clip.duration, 2.0)
        self.assertEqual(clip.size, (1080, 1920))
        clip.close()

    def test_render_final_video_with_rgb(self):
        audio_path, duration = generate_audio("Short test script for RGB video rendering.")
        output_file = render_final_video(audio_path, video_source=[], background_rgb="#223344")
        self.assertTrue(Path(output_file).exists())


if __name__ == "__main__":
    unittest.main()
