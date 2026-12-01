"""
The module for the Home Assistant customization image window.
"""
from typing import Callable

from gi.repository.Gtk import Align

from HomeAssistantPlugin.actions.cores.customization_core.customization_window import CustomizationWindow
from HomeAssistantPlugin.actions.show_image import image_const
from HomeAssistantPlugin.actions.show_image.image_customization import ImageCustomization


class ImageWindow(CustomizationWindow):
    """
    Window to customize images.
    """

    def __init__(self, lm, attributes: list, callback: Callable,
                 current: ImageCustomization = None, index: int = None,
                 entities: list[str] = None, get_attributes: Callable[[str], list[str]] = None):
        super().__init__(lm, attributes, callback, current, index, entities, get_attributes)

        self.set_title(lm.get(image_const.CUSTOMIZATION_WINDOW_TITLE))

        self.check_show = self._create_check_button()
        self.check_interval = self._create_check_button()

        label_show = self._create_label(self.lm.get(image_const.LABEL_SHOW_IMAGE))
        label_interval = self._create_label(self.lm.get(image_const.LABEL_INTERVAL))

        self.show_image = self._create_switch(self.check_show)
        self.show_image.set_valign(Align.CENTER)

        self.interval = self._create_entry(self.check_interval)
        self.interval.set_margin_end(self.default_margin)
        self.interval.set_hexpand(True)

        self.grid_fields.attach(self.check_show, 2, 2, 1, 1)
        self.grid_fields.attach(label_show, 3, 2, 1, 1)
        self.grid_fields.attach(self.show_image, 4, 2, 1, 1)

        self.grid_fields.attach(self.check_interval, 2, 3, 1, 1)
        self.grid_fields.attach(label_interval, 3, 3, 1, 1)
        self.grid_fields.attach(self.interval, 4, 3, 1, 1)

        self._after_init()

    def set_default_values(self) -> None:
        super().set_default_values()

        self.show_image.set_active(True)
        self.interval.set_text(str(image_const.DEFAULT_INTERVAL))

    def set_current_values(self) -> None:
        if not self.current:
            return

        super().set_current_values()

        show = self.current.get_show()
        self.show_image.set_active(True if show is None else show)
        self.check_show.set_active(show is not None)

        interval = self.current.get_interval()
        self.interval.set_text(str(image_const.DEFAULT_INTERVAL if interval is None else interval))
        self.check_interval.set_active(interval is not None)

    def on_widget_changed(self, *_, **__) -> None:
        super().on_widget_changed()
        self.check_show.remove_css_class(image_const.ERROR)
        self.check_interval.remove_css_class(image_const.ERROR)
        self.interval.remove_css_class(image_const.ERROR)

    def on_add_button(self, *_, **__) -> None:
        if not super().on_add_button():
            return

        if not self.check_show.get_active() and not self.check_interval.get_active():
            self.check_show.add_css_class(image_const.ERROR)
            self.check_interval.add_css_class(image_const.ERROR)
            return

        interval = None
        if self.check_interval.get_active():
            text = self.interval.get_text().strip()
            if not text.isdigit() or not image_const.MIN_INTERVAL <= int(text) <= image_const.MAX_INTERVAL:
                self.interval.add_css_class(image_const.ERROR)
                return
            interval = int(text)

        show = self.show_image.get_active() if self.check_show.get_active() else None

        self.callback(customization=ImageCustomization(
            **self.get_condition_kwargs(), show=show, interval=interval), index=self.index)

        self.destroy()
