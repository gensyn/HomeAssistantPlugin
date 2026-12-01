import sys
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "stream_controller_mock"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.absolute()))

from PIL import Image
from HomeAssistantPlugin.actions.show_image.image_action import ShowImage, load_image, MAX_IMAGE_BYTES
from HomeAssistantPlugin.actions.show_image.image_customization import ImageCustomization


class TestImageLoading(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.connection.get_host.return_value = "home.local"
        self.connection.get_port.return_value = "8123"
        self.connection.get_ssl.return_value = True
        self.connection.get_verify_certificate.return_value = True
        self.connection.get_token.return_value = "test-token"
        data = BytesIO()
        Image.new("RGB", (2, 2), "red").save(data, format="PNG")
        self.data = data.getvalue()

    def response(self, data=None):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = self.data if data is None else data
        return response

    @patch("HomeAssistantPlugin.actions.show_image.image_action.build_opener")
    def test_relative_url_uses_auth_and_decodes_image(self, build_opener):
        opener = build_opener.return_value
        opener.open.return_value = self.response()
        image = load_image("/api/media_player_proxy/test?token=abc", self.connection)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://home.local:8123/api/media_player_proxy/test?token=abc")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + self.connection.get_token())
        self.assertEqual(image.getpixel((0, 0)), (255, 0, 0, 255))

    @patch("HomeAssistantPlugin.actions.show_image.image_action.build_opener")
    def test_redirect_to_external_does_not_send_token(self, build_opener):
        opener = build_opener.return_value
        redirect = HTTPError("https://home.local:8123/image", 302, "redirect",
                             {"Location": "https://example.org/image"}, None)
        opener.open.side_effect = [redirect, self.response()]
        load_image("/image", self.connection)
        requests = [call.args[0] for call in opener.open.call_args_list]
        self.assertEqual(requests[0].get_header("Authorization"), "Bearer " + self.connection.get_token())
        self.assertIsNone(requests[1].get_header("Authorization"))

    @patch("HomeAssistantPlugin.actions.show_image.image_action.build_opener")
    def test_invalid_images_and_urls_are_rejected(self, build_opener):
        build_opener.return_value.open.return_value = self.response(b"x" * (MAX_IMAGE_BYTES + 1))
        with self.assertRaises(ValueError):
            load_image("/image", self.connection)
        with self.assertRaises(ValueError):
            load_image("file:///etc/passwd", self.connection)
        with self.assertRaises(ValueError):
            load_image("https://" + "user" + "@" + "example.org/image", self.connection)


class TestShowImage(unittest.TestCase):
    def setUp(self):
        self.action = ShowImage.__new__(ShowImage)
        self.action.initialized = True
        self.action._refresh_cancelled = False
        self.action._image_generation = 0
        self.action._update_timer = None
        self.action.settings = Mock()
        self.action.settings.get_entity.return_value = "media_player.test"
        self.action.plugin_base = Mock()
        self.action.plugin_base.backend.is_connected.return_value = True
        self.action.attribute = Mock()
        self.action.attribute.get_item_amount.return_value = 0
        self.action.get_settings = Mock(return_value={"image": {"attribute": "entity_picture"}})
        self.action.set_media = Mock()
        self.action.set_enabled_disabled = Mock()
        self.action._load_customizations = Mock()
        self.action.settings.get_attribute.return_value = "entity_picture"
        self.action.settings.get_customizations.return_value = []
        self.action.settings.get_interval.return_value = 0

    @patch("HomeAssistantPlugin.actions.show_image.image_action.CustomizationCore.create_ui_elements")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.ComboRow")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.EntryRow")
    def test_numeric_interval_normalized_before_entry_row(self, entry_row, _combo_row, _super):
        settings = {"image": {"interval": 25, "attribute": "entity_picture"}}
        self.action.get_settings = Mock(return_value=settings)
        self.action.set_settings = Mock()

        def verify_entry(*_args, **_kwargs):
            self.assertEqual("25", settings["image"]["interval"])
            return Mock()

        entry_row.side_effect = verify_entry
        self.action.create_ui_elements()
        entry_row.assert_called_once()
        self.action.set_settings.assert_called_once_with(settings)

    @patch("HomeAssistantPlugin.actions.show_image.image_action.GLib.idle_add")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.load_image")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_updates_attributes_and_discards_stale_download(self, thread, load, idle_add):
        load.return_value = "image"
        self.action.refresh({"attributes": {"entity_picture": "/first"}})
        first_download = thread.call_args.kwargs["target"]
        self.action.refresh({"attributes": {"entity_picture": "/second", "other": "x"}})
        second_download = thread.call_args.kwargs["target"]
        self.assertEqual(self.action.attribute.populate.call_args.args[0], ["state", "entity_picture", "other"])
        first_download()
        idle_add.call_args.args[0]()
        self.action.set_media.assert_called_with()
        second_download()
        idle_add.call_args.args[0]()
        self.action.set_media.assert_called_with(image="image")

    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_missing_image_clears_and_does_not_download(self, thread):
        self.action.refresh({"attributes": {}})
        self.action.set_media.assert_called_once_with()
        thread.assert_not_called()

    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_removed_action_clears_and_does_not_download(self, thread):
        self.action._refresh_cancelled = True
        self.action.refresh({"attributes": {"entity_picture": "/image"}})
        self.action.set_media.assert_called_once_with()
        thread.assert_not_called()


class TestUpdateTimer(TestShowImage):
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Timer")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.GLib.idle_add")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.load_image")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_interval_schedules_after_image_load_and_refresh_reschedules(
            self, thread, load, idle_add, timer_cls):
        self.action.settings.get_interval.return_value = 30
        load.return_value = "image"
        state = {"attributes": {"entity_picture": "/first"}}
        self.action.refresh(state)
        timer_cls.assert_not_called()
        thread.call_args.kwargs["target"]()
        idle_add.call_args.args[0]()
        first = timer_cls.return_value
        first.start.assert_called_once()
        self.assertEqual(30, timer_cls.call_args.args[0])

        self.action.refresh(state)
        first.cancel.assert_called_once()
        thread.call_args.kwargs["target"]()
        idle_add.call_args.args[0]()
        self.assertEqual(2, timer_cls.call_count)
        self.assertEqual(2, timer_cls.return_value.start.call_count)

    @patch("HomeAssistantPlugin.actions.show_image.image_action.Timer")
    def test_no_interval_no_timer(self, timer_cls):
        with patch("HomeAssistantPlugin.actions.show_image.image_action.Thread"):
            self.action.refresh({"attributes": {"entity_picture": "/first"}})
        timer_cls.assert_not_called()

    @patch("HomeAssistantPlugin.actions.show_image.image_action.GLib.idle_add")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Timer")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.load_image")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_hidden_state_cancels_pending_and_queued_update(self, thread, load, timer_cls, idle_add):
        self.action.settings.get_interval.return_value = 30
        load.return_value = "image"
        self.action.settings.get_customizations.return_value = [
            ImageCustomization("state", "==", "off", show=False)
        ]
        visible = {"state": "on", "attributes": {"entity_picture": "/image"}}
        hidden = {"state": "off", "attributes": {"entity_picture": "/image"}}
        self.action.refresh(visible)
        thread.call_args.kwargs["target"]()
        idle_add.call_args.args[0]()
        timer = timer_cls.return_value
        queued_callback = timer_cls.call_args.args[1]
        queued_callback()
        idle_callback, *idle_args = idle_add.call_args.args
        self.action.refresh(hidden)
        timer.cancel.assert_called_once()
        self.assertIsNone(self.action._update_timer)
        self.assertEqual(1, thread.call_count)
        self.assertEqual(1, timer_cls.call_count)
        self.action.refresh = Mock()
        self.assertFalse(idle_callback(*idle_args))
        self.action.refresh.assert_not_called()

    @patch("HomeAssistantPlugin.actions.show_image.image_action.Timer")
    def test_stale_callback_does_not_clear_new_timer(self, timer_cls):
        first, second = Mock(), Mock()
        timer_cls.side_effect = [first, second]
        self.action._schedule_update(10)
        self.action._schedule_update(20)
        self.assertFalse(self.action._on_update_timer(first))
        self.assertIs(self.action._update_timer, second)
        self.action.refresh = Mock()
        self.assertFalse(self.action._on_update_timer(second))
        self.action.refresh.assert_called_once_with(keep_image=True)

    @patch("HomeAssistantPlugin.actions.show_image.image_action.GLib.idle_add")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Timer")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.load_image")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_visibility_changes_resume_and_last_matching_rule_wins(self, thread, load, timer_cls, idle_add):
        self.action.settings.get_interval.return_value = 20
        load.return_value = "image"
        self.action.settings.get_customizations.return_value = [
            ImageCustomization("state", "==", "playing", show=False),
            ImageCustomization("state", "==", "playing", show=True),
        ]
        state = {"state": "playing", "attributes": {"entity_picture": "/image"}}
        self.action.refresh(state)
        thread.call_args.kwargs["target"]()
        idle_add.call_args.args[0]()
        self.assertEqual(1, timer_cls.call_count)
        self.action.settings.get_customizations.return_value.reverse()
        self.action.refresh(state)
        self.assertEqual(1, timer_cls.call_count)
        self.assertEqual(1, thread.call_count)
        self.action.settings.get_customizations.return_value.reverse()
        self.action.refresh(state)
        thread.call_args.kwargs["target"]()
        idle_add.call_args.args[0]()
        self.assertEqual(2, timer_cls.call_count)
        self.assertEqual(2, thread.call_count)


    @patch("HomeAssistantPlugin.actions.show_image.image_action.GLib.idle_add")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.load_image")
    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_auto_update_keeps_old_image_until_new_one_loaded(self, thread, load, idle_add):
        load.return_value = "new"
        state = {"attributes": {"entity_picture": "/image"}}
        self.action.settings.get_interval.return_value = 30
        self.action.refresh(keep_image=False, state=state)
        self.action.set_media.reset_mock()
        self.action.refresh(keep_image=True, state=state)
        self.action.set_media.assert_not_called()
        self.assertIsNone(self.action._update_timer)
        thread.call_args.kwargs["target"]()
        idle_add.call_args.args[0]()
        self.action.set_media.assert_called_once_with(image="new")

    @patch("HomeAssistantPlugin.actions.show_image.image_action.Thread")
    def test_auto_update_clears_when_hidden_or_no_image(self, thread):
        self.action.refresh(keep_image=True, state={"attributes": {}})
        self.action.set_media.assert_called_once_with()
        thread.assert_not_called()
        self.action.set_media.reset_mock()
        self.action.settings.get_customizations.return_value = [
            ImageCustomization("state", "==", "off", show=False)]
        self.action.refresh(keep_image=True, state={"state": "off", "attributes": {"entity_picture": "/i"}})
        self.action.set_media.assert_called_once_with()
        thread.assert_not_called()
