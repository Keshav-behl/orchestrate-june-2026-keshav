"""
Anthropic async wrapper with retries, caching, and structured tool_use calls.
"""
from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from typing import Any, Optional

from anthropic import AsyncAnthropic
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from infra.config import CFG
from infra.cache import CACHE
from .image_utils import encode_for_api

_client: Optional[AsyncAnthropic] = None


def client() -> AsyncAnthropic:
    global _client
    if _client is None:
        _client = AsyncAnthropic(
            api_key=CFG.anthropic_api_key(),
            timeout=CFG.request_timeout_s,
        )
    return _client


def _image_block(media_type: str, data: bytes) -> dict:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": base64.standard_b64encode(data).decode(),
        },
    }


@retry(
    stop=stop_after_attempt(CFG.max_retries),
    wait=wait_exponential_jitter(initial=2, max=30),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
async def _call(
    model: str,
    system: str,
    messages: list[dict],
    tools: list[dict],
    tool_choice: dict,
    thinking: dict | None = None,
    max_tokens: int = 4000,
) -> Any:
    kwargs = dict(
        model=model,
        system=system,
        messages=messages,
        tools=tools,
        tool_choice=tool_choice,
        max_tokens=max_tokens,
    )
    if thinking:
        kwargs["thinking"] = thinking
        # Extended thinking requires betas header
        kwargs["betas"] = ["interleaved-thinking-2025-05-14"]
    return await client().messages.create(**kwargs)


def _extract_tool_input(resp) -> dict:
    for block in resp.content:
        if getattr(block, "type", None) == "tool_use":
            return block.input
    raise ValueError(f"No tool_use block in response. Content: {resp.content}")


async def call_with_images(
    *,
    op: str,
    model: str,
    image_paths: list[Path],
    image_sha256s: list[str],
    system: str,
    user_text: str,
    tool: dict,
    extended_thinking: bool = False,
    max_image_long_edge: int | None = None,
    shuffle_images: bool = False,
    cache_extra: dict | None = None,
) -> dict:
    long_edge = max_image_long_edge or CFG.max_image_long_edge

    cached = CACHE.get_vlm(image_sha256s, op, model, cache_extra)
    if cached is not None:
        return cached

    working_paths = list(image_paths)
    working_sha256s = list(image_sha256s)

    if shuffle_images:
        order = sorted(range(len(working_paths)), key=lambda i: working_sha256s[i])
        working_paths = [working_paths[i] for i in order]
        working_sha256s = [working_sha256s[i] for i in order]

    content_blocks: list[dict] = []
    for p in working_paths:
        if not p.exists():
            continue
        mt, data = encode_for_api(p, long_edge)
        content_blocks.append(_image_block(mt, data))
        content_blocks.append({"type": "text", "text": f"[image_id: {p.stem}]"})
    content_blocks.append({"type": "text", "text": user_text})

    if not content_blocks or (len(content_blocks) == 1 and content_blocks[0]["type"] == "text"):
        raise ValueError(f"No valid images found for paths: {image_paths}")

    messages = [{"role": "user", "content": content_blocks}]
    tool_choice = {"type": "tool", "name": tool["name"]}
    thinking = None
    if extended_thinking and "haiku" not in model:
        thinking = {
            "type": "enabled",
            "budget_tokens": CFG.extended_thinking_budget_tokens,
        }

    resp = await _call(
        model=model,
        system=system,
        messages=messages,
        tools=[tool],
        tool_choice=tool_choice,
        thinking=thinking,
        max_tokens=8000 if extended_thinking else 4000,
    )
    parsed = _extract_tool_input(resp)
    CACHE.set_vlm(image_sha256s, op, model, parsed, cache_extra)
    return parsed
