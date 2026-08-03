import json


def format_sse(data) -> str:
    """Format a Server-Sent Event."""
    if data == "[DONE]":
        return "data: [DONE]\n\n"
    return f"data: {json.dumps(data)}\n\n"
