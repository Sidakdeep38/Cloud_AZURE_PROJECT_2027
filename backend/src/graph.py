"""LangGraph workflow that turns a food image into a recipe."""

import logging
from typing import Literal

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from ..agents.image_prediction_agent import INVALID, classify_result
from ..agents.recipe_prediction_agent import format_recipe, generate_recipe
from .session_state import RecipeSessionState, new_session_state

logger = logging.getLogger(__name__)


def classify_image(state: RecipeSessionState) -> dict[str, object]:
    image_path = state.get("image_path")
    if not image_path:
        logger.error("Image classification skipped because image_path is missing")
        return {"error": "No image path was provided."}

    try:
        logger.info("Classifying image for session %s", state.get("session_id"))
        result = classify_result(image_path)
        return {"classification": result.model_dump(), "error": ""}
    except Exception as error:
        logger.exception("Image classification failed")
        return {"error": str(error)}


def route_after_classification(
    state: RecipeSessionState,
) -> Literal["recipe", "not_food", "failed"]:
    if state.get("error"):
        return "failed"
    if not state.get("classification", {}).get("is_food", False):
        return "not_food"
    return "recipe"


def generate_recipe_for_classification(
    state: RecipeSessionState,
) -> dict[str, object]:
    classification = state["classification"]
    dish_name = str(classification.get("dish_name", "")).strip()
    cuisine = str(classification.get("cuisine", "Unknown")).strip() or "Unknown"
    try:
        logger.info("Generating recipe for detected dish: %s", dish_name)
        recipe = generate_recipe(
            dish_name=dish_name,
            cuisine=cuisine,
            servings=state.get("servings", 2),
        )
        return {
            "recipe": recipe.model_dump(),
            "recipe_text": format_recipe(recipe),
            "error": "",
        }
    except Exception as error:
        logger.exception("Recipe generation failed")
        return {"error": str(error)}


def finish_not_food(_: RecipeSessionState) -> dict[str, str]:
    logger.info("Skipping recipe generation because the image is not food")
    return {"recipe_text": INVALID}


def build_recipe_graph(checkpointer: object | None = None):
    workflow = StateGraph(RecipeSessionState)
    workflow.add_node("classify_image", classify_image)
    workflow.add_node("generate_recipe", generate_recipe_for_classification)
    workflow.add_node("not_food", finish_not_food)
    workflow.add_edge(START, "classify_image")
    workflow.add_conditional_edges(
        "classify_image",
        route_after_classification,
        {
            "recipe": "generate_recipe",
            "not_food": "not_food",
            "failed": END,
        },
    )
    workflow.add_edge("generate_recipe", END)
    workflow.add_edge("not_food", END)
    return workflow.compile(checkpointer=checkpointer or InMemorySaver())


recipe_graph = build_recipe_graph()


def run_image_recipe_session(
    image_path: str,
    servings: int = 2,
    session_id: str | None = None,
) -> RecipeSessionState:
    initial_state = new_session_state(image_path, servings, session_id)
    current_session_id = initial_state["session_id"]
    logger.info("Starting image-to-recipe session %s", current_session_id)
    result = recipe_graph.invoke(
        initial_state,
        config={"configurable": {"thread_id": current_session_id}},
    )
    logger.info("Image-to-recipe session %s completed", current_session_id)
    return result