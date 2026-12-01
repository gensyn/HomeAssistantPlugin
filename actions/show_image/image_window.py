"""
The module for the Home Assistant customization image window.
"""
from typing import Callable

from gi.repository.Gtk import Switch, Align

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

        label_show = self._create_label(self.lm.get(image_const.LABEL_SHOW_IMAGE))

        self.show_image = Switch()
        self.show_image.set_margin_top(self.default_margin)
        self.show_image.set_margin_bottom(self.default_margin)
        self.show_image.set_margin_start(self.default_margin)
        self.show_image.set_margin_end(self.default_margin)
        self.show_image.set_halign(Align.START)
        self.show_image.set_valign(Align.CENTER)

        self.grid_fields.attach(label_show, 3, 2, 1, 1)
        self.grid_fields.attach(self.show_image, 4, 2, 1, 1)

        self._after_init()

    def set_default_values(self) -> None:
        super().set_default_values()

        self.show_image.set_active(True)

    def set_current_values(self) -> None:
        if not self.current:
            return

        super().set_current_values()

        self.show_image.set_active(self.current.get_show())

    def on_add_button(self, *_, **__) -> None:
        if not super().on_add_button():
            return

        self.callback(customization=ImageCustomization(
            **self.get_condition_kwargs(), show=self.show_image.get_active()), index=self.index)

        self.destroy()
