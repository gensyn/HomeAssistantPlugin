import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.absolute()))

from HomeAssistantPlugin.actions.show_image.image_settings import ShowImageSettings


class TestShowImageSettings(unittest.TestCase):
    def setUp(self):
        self.action = Mock()
        self.action.get_settings.return_value = {"image": {"attribute": "state", "interval": 0,
                                                            "customizations": []}}
        self.settings = ShowImageSettings(self.action)

    def test_interval_parses_text_and_number_settings(self):
        for value in (15, "15"):
            with self.subTest(value=value):
                self.action.get_settings.return_value["image"]["interval"] = value
                self.assertEqual(15, self.settings.get_interval())

    def test_invalid_interval_defaults_to_disabled(self):
        for value in ("", "invalid", -1, 3601, None):
            with self.subTest(value=value):
                self.action.get_settings.return_value["image"]["interval"] = value
                self.assertEqual(0, self.settings.get_interval())

    def test_new_action_defaults_to_text(self):
        action = Mock()
        action.get_settings.return_value = {}
        settings = ShowImageSettings(action)
        self.assertEqual("0", action.get_settings.return_value["image"]["interval"])
        self.assertEqual(0, settings.get_interval())

    def test_existing_interval_is_normalized_and_other_settings_preserved(self):
        for value, expected in ((0, "0"), (30, "30"), (30.0, "30")):
            with self.subTest(value=value):
                image = {"attribute": "entity_picture", "interval": value, "customizations": [{"show": False}]}
                action = Mock()
                action.get_settings.return_value = {"image": image}
                ShowImageSettings.normalize_interval(action)
                self.assertEqual(expected, image["interval"])
                self.assertEqual("entity_picture", image["attribute"])
                self.assertEqual([{"show": False}], image["customizations"])
                action.set_settings.assert_called_once_with(action.get_settings.return_value)

    def test_existing_text_is_not_rewritten(self):
        action = Mock()
        action.get_settings.return_value = {"image": {"interval": "15"}}
        ShowImageSettings.normalize_interval(action)
        action.set_settings.assert_not_called()
