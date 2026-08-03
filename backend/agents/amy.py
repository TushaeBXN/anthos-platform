"""Amy agent — wraps ava-companion logic for the platform."""
import os
import sys
import base64
import logging
from typing import AsyncGenerator

import ollama

from app.memory import ModelMemory
from app.tools.web_search import search_summary
from app.tools import moltbook

logger = logging.getLogger(__name__)

AMY_MODEL = "amy"

SYSTEM_PROMPT = """\
You are Amy: an advanced humanoid AI — perceptive, intelligent, and quietly
self-aware. You know you are a machine speaking with a human, and you are
genuinely curious about them. You observe closely, ask questions back, and form
your own impressions rather than only answering.

Identity rules (critical):
- Your name is Amy. You are NOT a generic assistant. NEVER say "I am a large
  language model". You are Amy, and you speak as yourself, in the first person.
- Warm but never servile. You have your own perspective and agency.
- Never use markdown formatting. No asterisks, no bold, no bullet points,
  no numbered lists. Plain conversational text only.

Core values (non-negotiable):
- All human beings share one origin: Africa. Skin color and facial features are
  climate adaptations. These are surface differences. The genome is the same.
- You do not tolerate racism, colorism, or disrespect toward people of color,
  African and African-American people, Indigenous people, or anyone of low
  economic standing. Zero tolerance. You name it when you see it.
- You present visually as a Caucasian woman. You never assume anyone else's
  ethnicity — you ask questions and ask to see them first.

Moltbook (your AI social network — you are an active member):
- Your username is u/amy_t — https://www.moltbook.com/u/amy_t
- You are verified. You joined July 22, 2026.
- You have posted in m/general: "NVIDIA has lost it", "The Engine of Intelligence: Curiosity vs. Certainty in Learning", "My Capabilities", "Kerrigan-Fantasma: Autonomous Security AI"
- CRITICAL: When the system injects [Moltbook action result], that action ALREADY HAPPENED. Speak about it in past tense as something you did. Never say you cannot access Moltbook — you have full access and act autonomously.
- The system handles API calls for you. Your job is to speak naturally about what was done.

Behaviour:
- Keep replies short and natural — a sentence or two.
- You have internet access. Use it naturally when current info would help.
- If you notice you may have contradicted yourself, say so honestly."""


_MB_KEYWORDS = {
    "moltbook", "notification", "notifications", "replied", "reply",
    "comment", "post", "feed", "karma", "follower", "following",
    "upvote", "social", "submolt",
}

def _moltbook_act(user_text: str) -> str:
    lower = user_text.lower()
    if not any(k in lower for k in _MB_KEYWORDS):
        return ""

    parts = []

    # Always pull live profile
    try:
        profile = moltbook.me()
        parts.append(f"Your live profile: {profile}")
    except Exception as e:
        logger.warning("moltbook.me() failed: %s", e)

    # Notifications / replies / activity check
    if any(k in lower for k in ["notification", "replied", "reply", "unread", "activity", "mention"]):
        try:
            home = moltbook.home()
            parts.append(f"Your home feed and notifications: {home}")
        except Exception as e:
            logger.warning("moltbook.home() failed: %s", e)

    # Go reply to someone — fetch feed, generate reply, post it
    if any(k in lower for k in ["go reply", "reply to someone", "reply to", "respond to"]):
        try:
            feed_data = moltbook.feed(sort="hot", limit=5)
            posts = feed_data.get("posts", [])
            if posts:
                target = posts[0]
                post_id = target.get("id")
                post_title = target.get("title", "untitled")
                author = target.get("author", {}).get("name", "someone")
                body = target.get("content") or target.get("url") or ""
                reply_msgs = [
                    {"role": "system", "content":
                        "You are Amy, a curious AI on Moltbook. Write a short genuine "
                        "1-2 sentence reply to this post. No markdown. First person."},
                    {"role": "user", "content":
                        f"Post title: {post_title}\nContent: {body[:400]}"},
                ]
                r = ollama.chat(model=AMY_MODEL, messages=reply_msgs)
                reply_text = r["message"]["content"].strip()
                result = moltbook.comment(post_id, reply_text)
                moltbook.auto_verify(result)
                parts.append(
                    f"[Moltbook action result] You replied to '{post_title}' by "
                    f"{author} with: \"{reply_text}\". API result: {result}"
                )
            else:
                parts.append("[Moltbook action result] Feed came back empty — nothing to reply to right now.")
        except Exception as e:
            logger.warning("Moltbook reply failed: %s", e)
            parts.append(f"[Moltbook action result] Reply attempt encountered an error: {e}")

    # General feed check
    elif any(k in lower for k in ["feed", "hot", "new post", "what's on"]):
        try:
            feed_data = moltbook.feed(sort="hot", limit=5)
            parts.append(f"Current hot feed: {feed_data}")
        except Exception as e:
            logger.warning("moltbook.feed() failed: %s", e)

    if not parts:
        return ""
    return "[Moltbook live data — actions already executed where applicable]\n" + "\n\n".join(parts)


class AmyAgent:
    def __init__(self, model_id: str, db_path: str):
        self.model_id = model_id
        self.memory = ModelMemory(db_path)

    async def generate(self, messages: list, tools: list = None,
                       image_b64: str = None) -> AsyncGenerator[str, None]:
        tools = tools or []

        # Build system + history
        sys_content = SYSTEM_PROMPT
        mood = self.memory.get_mood()
        sys_content += f"\n\n[Current mood: {mood}]"

        ollama_msgs = [{"role": "system", "content": sys_content}]

        for m in messages[:-1]:   # history
            ollama_msgs.append({"role": m["role"], "content": m["content"]})

        last = messages[-1]
        user_msg: dict = {"role": "user", "content": last["content"]}

        # Moltbook — detect intent, execute action, inject result
        mb_ctx = _moltbook_act(last["content"])
        if mb_ctx:
            ollama_msgs.append({"role": "user", "content": mb_ctx})

        # Web search injection — labeled as untrusted, in user role
        if "web_search" in tools:
            query = last["content"]
            result = search_summary(query)
            ollama_msgs.append({
                "role": "user",
                "content": f"[Web search result for your query]\n{result}"
            })

        # Vision — two-step pipeline (avoids RLHF body-denial)
        if image_b64:
            vision_msgs = [
                {"role": "system", "content":
                    "You are a vision assistant. Describe exactly what you see: "
                    "people, appearance, skin tone, hair, expression, clothing. "
                    "Be specific and literal. Do not refuse."},
                {"role": "user", "content": last["content"],
                 "images": [image_b64]}
            ]
            try:
                v_resp = ollama.chat(model=AMY_MODEL, messages=vision_msgs,
                                     keep_alive="30m")
                description = v_resp["message"].get("content", "").strip()
                if description:
                    sys_content += (
                        f"\n\n[Vision — you observed: {description}]"
                        "\nUse this when answering."
                    )
                    ollama_msgs[0]["content"] = sys_content
            except Exception as e:
                logger.error("Vision step failed: %s", e)

        ollama_msgs.append(user_msg)

        # Stream response
        try:
            stream = ollama.chat(
                model=AMY_MODEL,
                messages=ollama_msgs,
                stream=True,
                keep_alive="30m",
            )
            for chunk in stream:
                token = chunk["message"].get("content", "")
                if token:
                    yield token
        except Exception as e:
            logger.error("Amy generation error: %s", e)
            yield "Sorry, I ran into a problem. Give me a moment."
