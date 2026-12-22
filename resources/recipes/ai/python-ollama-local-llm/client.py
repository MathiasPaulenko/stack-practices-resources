"""
Resilient Python client for local Ollama inference.
Includes pre-flight healthcheck, streaming with telemetry,
Pydantic structured output, closed-loop tool calling, and VRAM management.
"""

import asyncio
import json
import time
from typing import Any, Callable
import httpx
from ollama import AsyncClient, Client, ResponseError
from pydantic import BaseModel, Field


def get_ollama_client(host: str = "http://localhost:11434", timeout: float = 60.0) -> Client:
    """Instantiate and verify an Ollama client connection."""
    client = Client(host=host, timeout=timeout)
    try:
        client.ps()
    except httpx.ConnectError as exc:
        raise ConnectionError(
            f"Ollama daemon unreachable at {host}. Verify that 'ollama serve' is running."
        ) from exc
    return client


def stream_chat_to_stdout(
    client: Client,
    model: str,
    prompt: str,
    system_prompt: str = "",
    keep_alive: str = "5m",
) -> dict[str, Any]:
    """Stream response tokens to stdout and return latency and throughput metrics."""
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    start_wall = time.perf_counter()
    first_token_time: float | None = None
    full_text: list[str] = []
    final_chunk: Any = None

    stream = client.chat(
        model=model,
        messages=messages,
        stream=True,
        keep_alive=keep_alive,
    )

    for chunk in stream:
        content = chunk.message.content
        if content:
            if first_token_time is None:
                first_token_time = time.perf_counter()
            print(content, end="", flush=True)
            full_text.append(content)
        final_chunk = chunk

    print()

    total_wall_sec = time.perf_counter() - start_wall
    ttft_sec = (first_token_time - start_wall) if first_token_time else 0.0

    eval_count = getattr(final_chunk, "eval_count", 0) or 0
    eval_duration_ns = getattr(final_chunk, "eval_duration", 0) or 1
    eval_duration_sec = eval_duration_ns / 1e9
    throughput = eval_count / eval_duration_sec if eval_duration_sec > 0 else 0.0

    return {
        "text": "".join(full_text),
        "eval_count": eval_count,
        "eval_duration_sec": round(eval_duration_sec, 3),
        "tokens_per_second": round(throughput, 2),
        "time_to_first_token_sec": round(ttft_sec, 3),
        "total_wall_time_sec": round(total_wall_sec, 3),
    }


class IncidentTriage(BaseModel):
    service_name: str = Field(description="Impacted microservice or component")
    severity: str = Field(description="Must be critical, high, medium, or low")
    root_cause_summary: str = Field(description="Brief technical explanation of the failure")
    immediate_action: str = Field(description="First diagnostic or recovery command")


def parse_server_incident(client: Client, model: str, raw_log: str) -> IncidentTriage:
    """Parse unstructured log lines into a typed, validated Pydantic model."""
    response = client.chat(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "Extract structured diagnostic triage data from the provided log.",
            },
            {"role": "user", "content": raw_log},
        ],
        format=IncidentTriage.model_json_schema(),
        options={"temperature": 0.0},
    )

    return IncidentTriage.model_validate_json(response.message.content)


def check_cluster_node(node_id: str) -> dict[str, Any]:
    """Inspect CPU utilization and memory state for a target cluster node."""
    inventory = {
        "node-east-01": {"cpu_percent": 91.5, "memory_gb_used": 28.2, "status": "degraded"},
        "node-east-02": {"cpu_percent": 22.0, "memory_gb_used": 11.4, "status": "healthy"},
    }
    return inventory.get(node_id, {"error": f"Node '{node_id}' not found in registry"})


def run_agentic_loop(client: Client, model: str, query: str) -> str:
    """Execute query, handle tool invocation, and return conversational synthesis."""
    tool_registry: dict[str, Callable[..., Any]] = {
        "check_cluster_node": check_cluster_node,
    }

    messages: list[dict[str, Any]] = [{"role": "user", "content": query}]

    first_turn = client.chat(
        model=model,
        messages=messages,
        tools=[check_cluster_node],
    )
    messages.append(first_turn.message)

    if first_turn.message.tool_calls:
        for call in first_turn.message.tool_calls:
            fn_name = call.function.name
            fn_args = call.function.arguments
            fn_callable = tool_registry.get(fn_name)

            if fn_callable:
                tool_output = fn_callable(**fn_args)
                messages.append({
                    "role": "tool",
                    "content": json.dumps(tool_output),
                })

        final_turn = client.chat(model=model, messages=messages)
        return final_turn.message.content

    return first_turn.message.content


async def run_bounded_inference(
    client: AsyncClient,
    semaphore: asyncio.Semaphore,
    model: str,
    prompt: str,
) -> str:
    """Execute inference with bounded concurrency to protect local VRAM."""
    async with semaphore:
        response = await client.chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            keep_alive="5m",
            options={"num_ctx": 4096, "temperature": 0.2},
        )
        return response.message.content


if __name__ == "__main__":
    client = get_ollama_client()
    metrics = stream_chat_to_stdout(
        client=client,
        model="llama3.2:3b",
        prompt="Explain the difference between TCP and UDP in two bullet points.",
        system_prompt="You are a systems engineer. Be concise.",
        keep_alive="10m",
    )
    print(f"\n[Metrics] {metrics['eval_count']} tokens at {metrics['tokens_per_second']} tok/s (TTFT: {metrics['time_to_first_token_sec']}s)")

