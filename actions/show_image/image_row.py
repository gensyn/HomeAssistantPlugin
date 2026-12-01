"""
The module for the Home Assistant image customization row.
"""
from HomeAssistantPlugin.actions.cores.customization_core.customization_row import CustomizationRow
from HomeAssistantPlugin.actions.cores.customization_core.customization_settings import CustomizationSettings
from HomeAssistantPlugin.actions.show_image import image_const, image_helper
from HomeAssistantPlugin.actions.show_image.image_customization import ImageCustomization


class ImageRow(CustomizationRow):
    """
    Base for customization image rows
    """

    def __init__(self, lm, customization: ImageCustomization, customization_count: int, index: int, attributes: list,
                 state: dict, settings: CustomizationSettings, get_entity=None):
        super().__init__(lm, customization_count, index, attributes, state, settings, get_entity)

        title = self._init_title(customization, lambda c: image_helper.get_condition_value(state, c, get_entity))
        if customization.get_show() is not None:
            title += f"\n{self.lm.get(image_const.LABEL_SHOW_IMAGE)} {customization.get_show()}"

        if customization.get_interval() is not None:
            title += f"\n{self.lm.get(image_const.LABEL_INTERVAL_SHORT)} {customization.get_interval()}"

        self.set_title(title)
