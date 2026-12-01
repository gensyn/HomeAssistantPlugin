"""
Module for image related operations.
"""

from typing import Any, Callable

from HomeAssistantPlugin.actions.cores.customization_core import condition
from HomeAssistantPlugin.actions.show_image.image_settings import ShowImageSettings


def get_condition_value(state: dict, condition_: condition.Condition,
                        get_entity: Callable[[str], dict] = None) -> Any:
    """
    Gets the current value that the condition references.
    """
    return condition.get_state_value(condition.resolve_state(state, condition_.entity, get_entity),
                                     condition_.attribute)


def get_image_settings(state: dict, settings: ShowImageSettings,
                       get_entity: Callable[[str], dict] = None) -> tuple[bool, int]:
    """
    Evaluates the customizations in order. For each value the last matching customization that sets it wins.
    :return: whether the image is shown and the update interval in seconds (0 for no updates)
    """
    show = True
    interval = settings.get_interval()

    for customization in settings.get_customizations():
        if customization.matches(lambda c: get_condition_value(state, c, get_entity)):
            if customization.get_show() is not None:
                show = customization.get_show()
            if customization.get_interval() is not None:
                interval = customization.get_interval()

    return show, interval


def is_visible(state: dict, settings: ShowImageSettings, get_entity: Callable[[str], dict] = None) -> bool:
    """
    Whether the image is shown.
    """
    return get_image_settings(state, settings, get_entity)[0]
