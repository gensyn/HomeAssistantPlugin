import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "stream_controller_mock"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.absolute()))

from HomeAssistantPlugin.actions.show_image import image_helper
from HomeAssistantPlugin.actions.show_image.image_customization import ImageCustomization


class TestImageCustomization(unittest.TestCase):
    def test_export_and_from_dict(self):
        c = ImageCustomization("state", "==", "playing", show=False, entity="media_player.x")
        exported = c.export()
        self.assertFalse(exported["show"])
        restored = ImageCustomization.from_dict(exported)
        self.assertFalse(restored.get_show())
        self.assertEqual("media_player.x", restored.get_entity())
        self.assertEqual("playing", restored.get_value())


class TestImageHelper(unittest.TestCase):
    def settings(self, *customizations):
        settings = Mock()
        settings.get_customizations.return_value = list(customizations)
        return settings

    def test_default_visible(self):
        self.assertTrue(image_helper.is_visible({"state": "on"}, self.settings()))

    def test_last_matching_wins(self):
        state = {"state": "playing", "attributes": {}}
        hide = ImageCustomization("state", "==", "playing", show=False)
        show = ImageCustomization("state", "==", "playing", show=True)
        other = ImageCustomization("state", "==", "off", show=False)
        self.assertTrue(image_helper.is_visible(state, self.settings(hide, show, other)))
        self.assertFalse(image_helper.is_visible(state, self.settings(show, hide, other)))
