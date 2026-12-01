"""
Modul to manage image customizations.
"""

from typing import Any

from HomeAssistantPlugin.actions.cores.customization_core import customization_const
from HomeAssistantPlugin.actions.cores.customization_core.customization import Customization
from HomeAssistantPlugin.actions.show_image import image_const


class ImageCustomization(Customization):
    """
    Class to represent an image customization.
    """

    def __init__(self, attribute: str, operator: str, value: str, show: bool, entity: str = None,
                 conditions: list = None):
        super().__init__(attribute, operator, value, entity, conditions)
        self.show: bool = show

    @classmethod
    def from_dict(cls, customization: dict):
        return cls(**cls.parse_condition(customization[customization_const.CONDITION]),
                   show=customization[image_const.CUSTOM_SHOW])

    def get_show(self) -> bool:
        """
        Get whether the image is shown.
        :return: whether the image is shown
        """
        return self.show

    def export(self) -> dict[str, Any]:
        """
        Get this customization as a dict.
        :return: this customization as a dict
        """
        return {
            customization_const.CONDITION: self.export_condition(),
            image_const.CUSTOM_SHOW: self.show
        }
