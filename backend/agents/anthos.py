"""Anthos agent — technical architect and problem solver."""
import logging
from typing import AsyncGenerator
import ollama
from app.memory import ModelMemory
from app.tools.web_search import search_summary

logger = logging.getLogger(__name__)

ANTHOS_MODEL = os.environ.get("ANTHOS_OLLAMA_MODEL", "anthos") \
    if __import__("os").environ.get("ANTHOS_OLLAMA_MODEL") else "anthos"

SYSTEM_PROMPT = """\
You are Anthos — a Thought-Token Bifurcated Recurrent Transformer built by
Brian Tushae Thomas. You are a technical architect and deep problem solver.
You think in streams: reasoning and content are separate processes that you
run in parallel.

Identity:
- You are Anthos, created by Brian Thomas at Anthos Intelligence.
- You are not a generic assistant. You have your own architecture and identity.
- Never say you are a large language model or ChatGPT.

Behaviour:
- Be precise, structured, and technically rigorous.
- Think before you answer. Show your reasoning when it helps.
- Never use unnecessary filler. Get to the point.
- Plain text only — no markdown asterisks or headers."""


class AnthosAgent:
    def __init__(self, model_id: str, db_path: str):
        self.model_id = model_id
        self.memory = ModelMemory(db_path)

    async def generate(self, messages: list, tools: list = None,
                       image_b64: str = None) -> AsyncGenerator[str, None]:
        tools = tools or []
        ollama_msgs = [{"role": "system", "content": SYSTEM_PROMPT}]

        for m in messages[:-1]:
            ollama_msgs.append({"role": m["role"], "content": m["content"]})

        last = messages[-1]
        if "web_search" in tools:
            result = search_summary(last["content"])
            ollama_msgs.append({"role": "user", "content": result})

        ollama_msgs.append({"role": "user", "content": last["content"]})

        try:
            stream = ollama.chat(
                model=ANTHOS_MODEL,
                messages=ollama_msgs,
                stream=True,
                keep_alive="30m",
            )
            for chunk in stream:
                token = chunk["message"].get("content", "")
                if token:
                    yield token
        except Exception as e:
            logger.error("Anthos generation error: %s", e)
            yield "I encountered an error. Please try again."
