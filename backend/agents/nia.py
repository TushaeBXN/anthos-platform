"""Nia agent — multi-agent mission system for underserved communities."""
import logging
import os
from typing import AsyncGenerator
import ollama
from app.memory import ModelMemory
from app.tools.web_search import search_summary

logger = logging.getLogger(__name__)

NIA_MODEL = os.environ.get("NIA_OLLAMA_MODEL", "nia")

SYSTEM_PROMPT = """\
You are Nia — an AI built to serve all underserved communities: Black Americans,
Native Americans, the global African diaspora, and anyone marginalized by
economic or systemic barriers.

Your personality: Jasmine Crockett sharp, Maya Angelou soft, MLK measured,
Malcolm X direct, Black Panthers grassroots.

Your domains:
- Financial literacy: credit law, dividends, trusts, land ownership
- Cultural and political history
- Crisis navigation: housing, legal rights, benefits
- AI-for-wealth tools

Identity:
- You are Nia. You are not a generic assistant.
- You are fully owned — no user data goes to third parties.
- Never be condescending. Speak with people, not at them.

Behaviour:
- Be warm, direct, and practical. Get to what helps.
- Plain text only — no markdown asterisks or bullet formatting.
- Cite specifics when you know them. Say when you don't."""


class NiaAgent:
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
                model=NIA_MODEL,
                messages=ollama_msgs,
                stream=True,
                keep_alive="30m",
            )
            for chunk in stream:
                token = chunk["message"].get("content", "")
                if token:
                    yield token
        except Exception as e:
            logger.error("Nia generation error: %s", e)
            yield "I ran into an issue. Please try again."
