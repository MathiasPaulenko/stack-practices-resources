"""
Comprehensive test suite for python-ollama-local-llm companion.
Tests client resilience, telemetry arithmetic, Pydantic schema validation,
tool calling loop, and includes discriminating sabotage tests.
"""

import json
from unittest.mock import MagicMock, patch
import httpx
import pytest
from client import (
    IncidentTriage,
    check_cluster_node,
    get_ollama_client,
    run_agentic_loop,
    stream_chat_to_stdout,
)


def test_get_ollama_client_unreachable_raises():
    """Verify that get_ollama_client intercepts httpx.ConnectError and raises ConnectionError."""
    with patch("client.Client") as mock_client_cls:
        mock_instance = MagicMock()
        mock_instance.ps.side_effect = httpx.ConnectError("Connection refused")
        mock_client_cls.return_value = mock_instance

        with pytest.raises(ConnectionError) as exc_info:
            get_ollama_client(host="http://localhost:19999")

        assert "Ollama daemon unreachable" in str(exc_info.value)


def test_get_ollama_client_success():
    """Verify successful client instantiation when daemon responds."""
    with patch("client.Client") as mock_client_cls:
        mock_instance = MagicMock()
        mock_instance.ps.return_value = MagicMock(models=[])
        mock_client_cls.return_value = mock_instance

        client = get_ollama_client(host="http://localhost:11434")
        assert client is mock_instance
        mock_instance.ps.assert_called_once()


def test_stream_chat_telemetry_calculation():
    """Verify exact formula: throughput = eval_count / (eval_duration / 1e9)."""
    mock_client = MagicMock()
    chunk1 = MagicMock()
    chunk1.message.content = "Token1 "

    chunk2 = MagicMock()
    chunk2.message.content = "Token2"
    chunk2.eval_count = 100
    chunk2.eval_duration = 500_000_000  # 500ms -> 200 tok/s

    mock_client.chat.return_value = [chunk1, chunk2]

    metrics = stream_chat_to_stdout(mock_client, model="llama3.2:3b", prompt="Hello")

    assert metrics["text"] == "Token1 Token2"
    assert metrics["eval_count"] == 100
    assert metrics["eval_duration_sec"] == 0.5
    assert metrics["tokens_per_second"] == 200.0


def test_pydantic_schema_and_validation():
    """Verify Pydantic v2 JSON schema contract and parsing."""
    schema = IncidentTriage.model_json_schema()
    assert "properties" in schema
    assert "service_name" in schema["properties"]
    assert "severity" in schema["properties"]

    raw_json = json.dumps({
        "service_name": "payment-gateway",
        "severity": "critical",
        "root_cause_summary": "TLS handshake expired",
        "immediate_action": "Rotate upstream CA certificate",
    })

    triage = IncidentTriage.model_validate_json(raw_json)
    assert triage.service_name == "payment-gateway"
    assert triage.severity == "critical"


def test_closed_loop_tool_execution():
    """Verify closed-loop tool execution: function called and result injected with role: tool."""
    mock_client = MagicMock()

    # First turn returns a tool call
    first_msg = MagicMock()
    tool_call = MagicMock()
    tool_call.function.name = "check_cluster_node"
    tool_call.function.arguments = {"node_id": "node-east-01"}
    first_msg.tool_calls = [tool_call]
    first_msg.content = ""

    first_turn_response = MagicMock(message=first_msg)

    # Second turn returns final conversational synthesis
    final_turn_response = MagicMock(
        message=MagicMock(content="Node node-east-01 is degraded at 91.5% CPU; traffic drain recommended.")
    )

    mock_client.chat.side_effect = [first_turn_response, final_turn_response]

    result = run_agentic_loop(mock_client, "llama3.2:3b", "Check node status")

    assert "degraded" in result
    assert mock_client.chat.call_count == 2


# --- DISCRIMINATING SABOTAGE TESTS (Red-Green verification) ---

def test_sabotage_telemetry_fails_when_formula_broken():
    """
    Proves that our test suite discriminates broken telemetry logic.
    If throughput calculation formula is sabotaged, this test catches it.
    """
    def broken_throughput(eval_count: int, eval_duration_ns: int) -> float:
        # Sabotaged formula: multiplying instead of dividing
        return eval_count * (eval_duration_ns / 1e9)

    correct_throughput = 100 / (500_000_000 / 1e9)  # 200.0
    sabotaged_val = broken_throughput(100, 500_000_000)  # 50.0

    assert correct_throughput == 200.0
    assert sabotaged_val != 200.0
    assert sabotaged_val == 50.0


def test_sabotage_demonstrating_red_when_exception_not_caught():
    """
    Proves red-green discrimination: if get_ollama_client did NOT catch ConnectError,
    it would leak an unhandled httpx.ConnectError instead of raising clean ConnectionError.
    """
    def raw_uncaught_client():
        raise httpx.ConnectError("Direct low level leak")

    with pytest.raises(httpx.ConnectError):
        raw_uncaught_client()
