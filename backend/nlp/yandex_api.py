"""Yandex AI Studio integration for YandexGPT and Embeddings."""

import json
import logging
import asyncio
import time
from typing import Optional

import httpx

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Rate limiting
_last_request_time = 0
MIN_REQUEST_INTERVAL = 0.5  # seconds between requests


async def _rate_limit():
    """Simple rate limiter."""
    global _last_request_time
    now = time.time()
    elapsed = now - _last_request_time
    if elapsed < MIN_REQUEST_INTERVAL:
        await asyncio.sleep(MIN_REQUEST_INTERVAL - elapsed)
    _last_request_time = time.time()


async def generate_text(
    messages: list[dict],
    temperature: float = 0.1,
    max_tokens: int = 8000,
    model: str = None,
) -> str:
    """Generate text using YandexGPT.
    
    Args:
        messages: List of {role, text} dicts
        temperature: Sampling temperature
        max_tokens: Maximum output tokens
        model: Model name override
        
    Returns:
        Generated text string
    """
    await _rate_limit()

    model_name = model or settings.YANDEX_GPT_MODEL
    model_uri = f"gpt://{settings.YANDEX_FOLDER_ID}/{model_name}"

    payload = {
        "modelUri": model_uri,
        "completionOptions": {
            "stream": False,
            "temperature": temperature,
            "maxTokens": str(max_tokens),
        },
        "messages": messages,
    }

    headers = {
        "Authorization": f"Api-Key {settings.YANDEX_API_KEY}",
        "x-folder-id": settings.YANDEX_FOLDER_ID,
        "Content-Type": "application/json",
    }

    url = f"{settings.YANDEX_API_URL}/completion"

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=payload, headers=headers)

            if response.status_code == 200:
                result = response.json()
                alternatives = result.get("result", {}).get("alternatives", [])
                if alternatives:
                    return alternatives[0].get("message", {}).get("text", "")
                return ""
            else:
                logger.error(
                    f"YandexGPT API error {response.status_code}: {response.text}"
                )
                # Retry on 429 (rate limit)
                if response.status_code == 429:
                    await asyncio.sleep(5)
                    return await generate_text(messages, temperature, max_tokens, model)
                return ""
    except Exception as e:
        logger.error(f"YandexGPT request failed: {e}")
        return ""


async def get_embedding(
    text: str,
    model_type: str = "doc",
) -> list[float]:
    """Get text embedding using Yandex Embeddings API.
    
    Args:
        text: Input text
        model_type: 'doc' for documents, 'query' for search queries
        
    Returns:
        Embedding vector as list of floats
    """
    await _rate_limit()

    if model_type == "query":
        model_uri = f"emb://{settings.YANDEX_FOLDER_ID}/{settings.YANDEX_EMBED_QUERY_MODEL}"
    else:
        model_uri = f"emb://{settings.YANDEX_FOLDER_ID}/{settings.YANDEX_EMBED_DOC_MODEL}"

    payload = {
        "modelUri": model_uri,
        "text": text[:10000],  # API limit
    }

    headers = {
        "Authorization": f"Api-Key {settings.YANDEX_API_KEY}",
        "x-folder-id": settings.YANDEX_FOLDER_ID,
        "Content-Type": "application/json",
    }

    url = f"{settings.YANDEX_API_URL}/textEmbedding"

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload, headers=headers)

            if response.status_code == 200:
                result = response.json()
                embedding = result.get("embedding", [])
                return embedding
            else:
                logger.error(
                    f"Yandex Embeddings API error {response.status_code}: {response.text}"
                )
                if response.status_code == 429:
                    await asyncio.sleep(5)
                    return await get_embedding(text, model_type)
                return []
    except Exception as e:
        logger.error(f"Yandex Embeddings request failed: {e}")
        return []


async def get_embeddings_batch(
    texts: list[str],
    model_type: str = "doc",
) -> list[list[float]]:
    """Get embeddings for multiple texts (sequential with rate limiting)."""
    embeddings = []
    for text in texts:
        embedding = await get_embedding(text, model_type)
        embeddings.append(embedding)
    return embeddings
