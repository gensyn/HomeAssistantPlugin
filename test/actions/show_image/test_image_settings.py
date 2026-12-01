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
