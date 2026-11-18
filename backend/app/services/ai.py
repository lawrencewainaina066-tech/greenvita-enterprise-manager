"""AI provider boundary. Keep enterprise permissions and deterministic calculations outside the LLM."""
from app.core.config import settings

async def answer_question(question: str, permitted_context: str = "") -> dict:
    if settings.ai_provider == "disabled" or not settings.ai_api_key:
        return {
            "status": "not_configured",
            "answer": "The GREENVITA AI assistant is scaffolded but no AI provider is configured yet.",
            "next_step": "Configure an approved AI provider and API key in the server environment.",
            "question": question,
        }
    # Implement provider-specific calls here. Never expose secrets to the frontend.
    return {"status": "provider_adapter_pending", "answer": "AI provider adapter is not yet implemented."}
