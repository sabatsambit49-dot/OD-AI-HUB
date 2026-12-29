"""The AI provider behind the Team Daily Plan.

The planner only knows this interface. A provider module offers:
    is_configured() -> bool
    model_name() -> str
    input_budget_chars() -> int      how much text one request may carry
    generate_json(system, user, schema, name) -> parsed JSON, or raises AIError
To change provider, write such a module and return it from provider().
"""


class AIError(RuntimeError):
    """The provider could not be reached or returned something unusable (message is safe to show)."""


def provider():
    from app.services import groq_service
    return groq_service
