"""Chatbot multi-turn, structured response, error handling, and rate-limit tests."""

from app.ai.gemini_client import GeminiServiceError
from app.services.chat_service import process_chat_turn
from tests.conftest import MockGeminiClient


def test_multi_turn_chat_and_structured_response(db_session, seeded_users):
    customer = seeded_users["customer"]
    mock_client = MockGeminiClient()

    turn1 = process_chat_turn(
        db=db_session,
        customer=customer,
        message_text="What is your refund policy?",
        gemini_client=mock_client,
    )
    assert turn1.structured_ai.issue_category == "Billing"
    assert turn1.structured_ai.confidence_score == 0.92

    turn2 = process_chat_turn(
        db=db_session,
        customer=customer,
        message_text="Thanks, where do I find my invoice?",
        conversation_id=turn1.conversation.conversation_id,
        gemini_client=mock_client,
    )
    assert turn2.conversation.conversation_id == turn1.conversation.conversation_id
    # Second prompt should include prior conversation history
    assert "What is your refund policy?" in mock_client.calls[1]


def test_invalid_model_json_falls_back_safely(db_session, seeded_users):
    customer = seeded_users["customer"]
    bad_client = MockGeminiClient(raw_override="NOT VALID JSON")

    turn = process_chat_turn(
        db=db_session,
        customer=customer,
        message_text="Help me",
        gemini_client=bad_client,
    )
    assert turn.structured_ai.escalation_recommended is True
    assert turn.requires_customer_confirmation is True


def test_gemini_rate_limit_error_handled(db_session, seeded_users):
    customer = seeded_users["customer"]
    failing_client = MockGeminiClient(
        fail_with=GeminiServiceError("Gemini API rate limit reached.")
    )

    turn = process_chat_turn(
        db=db_session,
        customer=customer,
        message_text="My app crashed",
        gemini_client=failing_client,
    )
    assert "rate limit" in turn.structured_ai.answer.lower()
    assert turn.suggest_ticket_creation is True
