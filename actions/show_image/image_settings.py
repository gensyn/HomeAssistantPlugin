"""Module to manage action settings."""

from HomeAssistantPlugin.actions.cores.customization_core import customization_const
from HomeAssistantPlugin.actions.cores.customization_core.customization_settings import CustomizationSettings
from HomeAssistantPlugin.actions.show_image import image_const
from HomeAssistantPlugin.actions.show_image.image_customization import ImageCustomization


class ShowImageSettings(CustomizationSettings):
    """
    Class to manage all settings for a "Show Image" action.
    :param action: the action whose settings are being managed
    """

    def __init__(self, action):
        super().__init__(action, image_const.SETTING_IMAGE, ImageCustomization)
        self.normalize_interval(action)

        settings = self._action.get_settings()
        image = settings.get(image_const.SETTING_IMAGE)
        if not isinstance(image, dict):
            image = {}
        # actions created before customizations existed only have the attribute stored
        if (image_const.SETTING_ATTRIBUTE in image
                and image_const.SETTING_INTERVAL in image
                and customization_const.SETTING_CUSTOMIZATIONS in image):
            return
        image.setdefault(image_const.SETTING_ATTRIBUTE, image_const.DEFAULT_ATTRIBUTE)
        image.setdefault(image_const.SETTING_INTERVAL, str(image_const.DEFAULT_INTERVAL))
        image.setdefault(customization_const.SETTING_CUSTOMIZATIONS, [])
        settings[image_const.SETTING_IMAGE] = image
        self._action.set_settings(settings)

    @staticmethod
    def normalize_interval(action) -> None:
        """Convert older numeric intervals before the text row loads its saved value."""
        settings = action.get_settings()
        image = settings.get(image_const.SETTING_IMAGE)
        if not isinstance(image, dict) or image_const.SETTING_INTERVAL not in image:
            return
        interval = image[image_const.SETTING_INTERVAL]
        if not isinstance(interval, str):
            if isinstance(interval, float) and interval.is_integer():
                interval = int(interval)
            image[image_const.SETTING_INTERVAL] = str(interval)
            action.set_settings(settings)

    def get_attribute(self) -> str:
        """
        Get the attribute that contains the image.
        :return: the attribute
        """
        return self._action.get_settings()[image_const.SETTING_IMAGE][image_const.SETTING_ATTRIBUTE]

    def get_interval(self) -> int:
        """
        Get the update interval in seconds.
        :return: a valid interval, or 0 if the setting is invalid
        """
        value = self._action.get_settings()[image_const.SETTING_IMAGE][image_const.SETTING_INTERVAL]
        try:
            interval = int(value)
        except (TypeError, ValueError):
            return image_const.DEFAULT_INTERVAL
        if not image_const.MIN_INTERVAL <= interval <= image_const.MAX_INTERVAL:
            return image_const.DEFAULT_INTERVAL
        return interval
