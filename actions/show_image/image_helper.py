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


def is_visible(state: dict, settings: ShowImageSettings, get_entity: Callable[[str], dict] = None) -> bool:
    """
    Evaluates the customizations in order; the last matching one decides whether the image is shown.
    """
    show = True

    for customization in settings.get_customizations():
        if customization.matches(lambda c: get_condition_value(state, c, get_entity)):
            show = customization.get_show()

    return show
