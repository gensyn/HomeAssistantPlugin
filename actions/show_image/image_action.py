"""Display an image from a Home Assistant entity."""

from io import BytesIO
import ssl
from threading import Thread, Timer
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, HTTPSHandler

from gi.repository import GLib
from PIL import Image, UnidentifiedImageError
from GtkHelper.GenerativeUI.ComboRow import ComboRow
from GtkHelper.GenerativeUI.EntryRow import EntryRow

from HomeAssistantPlugin.actions.cores.base_core.base_core import requires_initialization
from HomeAssistantPlugin.actions.cores.customization_core.customization_core import CustomizationCore
from HomeAssistantPlugin.actions.show_image import image_const, image_helper
from HomeAssistantPlugin.actions.show_image.image_customization import ImageCustomization
from HomeAssistantPlugin.actions.show_image.image_row import ImageRow
from HomeAssistantPlugin.actions.show_image.image_settings import ShowImageSettings
from HomeAssistantPlugin.actions.show_image.image_window import ImageWindow


MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 16 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    """Handle redirects explicitly so credentials are only sent to Home Assistant."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid image URL")
    return parsed.scheme, parsed.hostname.lower(), parsed.port or (443 if parsed.scheme == "https" else 80)


def load_image(value, connection):
    """Download and decode an image, authenticating only requests to Home Assistant."""
    host = connection.get_host().split("//", 1)[-1].rstrip("/")
    scheme = "https" if connection.get_ssl() else "http"
    base = f"{scheme}://{host}:{connection.get_port()}/"
    home_origin = _origin(base)
    url = urljoin(base, value)

    for _ in range(6):
        origin = _origin(url)
        home_request = origin == home_origin
        headers = {"Authorization": "Bearer " + connection.get_token()} if home_request else {}
        context = ssl.create_default_context()
        if home_request and not connection.get_verify_certificate():
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
        try:
            with opener.open(Request(url, headers=headers), timeout=10) as response:
                data = response.read(MAX_IMAGE_BYTES + 1)
            if len(data) > MAX_IMAGE_BYTES:
                raise ValueError("Image is too large")
            with Image.open(BytesIO(data)) as image:
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image dimensions are too large")
                return image.convert("RGBA")
        except HTTPError as error:
            if error.code not in (301, 302, 303, 307, 308) or not error.headers.get("Location"):
                raise
            url = urljoin(url, error.headers["Location"])
    raise ValueError("Too many redirects")


class ShowImage(CustomizationCore):
    """Show an entity's image on a key."""

    def __init__(self, *args, **kwargs):
        self.attribute = None
        self.interval = None
        self._image_generation = 0
        self._update_timer = None
        super().__init__(window_implementation=ImageWindow, customization_implementation=ImageCustomization,
                         row_implementation=ImageRow, settings_implementation=ShowImageSettings, track_entity=True,
                         *args, **kwargs)

    def create_ui_elements(self):
        ShowImageSettings.normalize_interval(self)
        super().create_ui_elements()
        self.attribute = ComboRow(
            self, image_const.SETTING_IMAGE_ATTRIBUTE, image_const.DEFAULT_ATTRIBUTE, [],
            title=image_const.LABEL_ATTRIBUTE,
            on_change=self._reload, can_reset=False, complex_var_name=True
        )
        self.interval = EntryRow(
            self, image_const.SETTING_IMAGE_INTERVAL, str(image_const.DEFAULT_INTERVAL),
            title=image_const.LABEL_INTERVAL, on_change=self._reload,
            can_reset=False, complex_var_name=True
        )

    def get_config_rows(self):
        self.refresh_lists()
        return [self.domain_combo.widget, self.entity_combo.widget, self.attribute.widget,
                self.interval.widget, self.customization_expander.widget]

    def _get_domains(self):
        return self.plugin_base.backend.get_domains_for_entities(load_if_empty=False)

    @requires_initialization
    def set_enabled_disabled(self):
        super().set_enabled_disabled()
        is_entity_set = bool(self.settings.get_entity())
        self.attribute.widget.set_sensitive(is_entity_set)
        self.interval.widget.set_sensitive(is_entity_set)
        self.attribute.widget.set_subtitle(
            image_const.EMPTY_STRING if is_entity_set else self.lm.get(image_const.LABEL_NO_ENTITY))

    def _cancel_update_timer(self):
        timer = self._update_timer
        self._update_timer = None
        if timer is not None:
            timer.cancel()

    def _schedule_update(self, interval):
        self._cancel_update_timer()
        if not interval or interval <= 0:
            return
        timer = Timer(interval, lambda: GLib.idle_add(self._on_update_timer, timer))
        timer.daemon = True
        self._update_timer = timer
        timer.start()

    def _on_update_timer(self, timer):
        if timer is not self._update_timer:
            return False
        self._update_timer = None
        if not getattr(self, "is_removed", False):
            self.refresh(keep_image=True)
        return False

    def on_remove(self):
        self._cancel_update_timer()
        super().on_remove()

    @requires_initialization
    def on_change_domain(self, row, domain, old_domain):
        super().on_change_domain(row, domain, old_domain)
        self.refresh()

    @requires_initialization
    def refresh(self, state=None, keep_image=False):
        self._image_generation += 1
        generation = self._image_generation
        self._cancel_update_timer()
        entity = self.settings.get_entity()
        if (getattr(self, "is_removed", False) or self._refresh_cancelled
                or not entity or not self.plugin_base.backend.is_connected()):
            self.set_media()
            return

        if state is None:
            state = self.plugin_base.backend.get_entity(entity)
        state = state or {}
        attributes = state.get("attributes") or {}
        selected = self.settings.get_attribute()
        choices = ["state"] + sorted(key for key in attributes if key != "state")
        if selected and selected not in choices:
            choices.append(selected)
        current = [str(self.attribute.get_item_at(i)) for i in range(self.attribute.get_item_amount())]
        if current != choices:
            self.attribute.populate(choices, selected, trigger_callback=False)
        self._load_customizations()
        self.set_enabled_disabled()
        value = state.get("state") if selected == "state" else attributes.get(selected)
        show, interval = image_helper.get_image_settings(state, self.settings, self.plugin_base.backend.get_entity)
        has_image = show and isinstance(value, str) and bool(value.strip())
        # on auto-updates the old image stays until the new one is fully loaded
        if not (keep_image and has_image):
            self.set_media()
        if not show:
            return
        if not has_image:
            return

        def download():
            try:
                image = load_image(value.strip(), self.plugin_base.connection)
            except (OSError, ValueError, URLError, UnidentifiedImageError, Image.DecompressionBombError):
                image = None

            def apply_image():
                if generation == self._image_generation and not getattr(self, "is_removed", False):
                    if image is None:
                        self.set_media()
                    else:
                        self.set_media(image=image)
                    self._schedule_update(interval)
                return False

            GLib.idle_add(apply_image)

        Thread(target=download, daemon=True).start()
