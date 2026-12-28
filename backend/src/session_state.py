"""Typed state and initialization for image-to-recipe sessions."""

from typing import Any, TypedDict
from uuid import uuid4


class RecipeSessionState(TypedDict, total=False):
    session_id: str
    image_path: str
    servings: int
    classification: dict[str, Any]
    recipe: dict[str, Any]
    recipe_text: str
    error: str


def new_session_state(
    image_path: str,
    servings: int = 2,
    session_id: str | None = None,
) -> RecipeSessionState:
    return {
        "session_id": session_id or str(uuid4()),
        "image_path": image_path,
        "servings": servings,
        "classification": {},
        "recipe": {},
        "recipe_text": "",
        "error": "",
    }