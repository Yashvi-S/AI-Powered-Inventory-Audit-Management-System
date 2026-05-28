"""LLM client service - shared AsyncOpenAI client with SSL verify disabled."""
import os
import logging
from functools import lru_cache
from typing import Optional, List, Dict, Any
import httpx
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

LLM_BASE_URL = os.getenv("LLM_BASE_URL")
LLM_API_KEY = os.getenv("LLM_API_KEY")

MODELS = {
    "primary": "google/gemma-4-31B-it",
    "fast": "google/gemma-3-1b-it",
    "fallback": "deepseek-ai/DeepSeek-V4-Pro",
    "reasoning": "deepseek-ai/DeepSeek-R1",
    "general": "deepseek-ai/DeepSeek-V3-0324",
    "llama": "meta-llama/Llama-3.3-70B-Instruct",
    "phi": "microsoft/Phi-4-reasoning",
    "embedding": "sentence-transformers/all-MiniLM-L6-v2",
}


@lru_cache(maxsize=1)
def get_llm_client() -> AsyncOpenAI:
    """Get shared AsyncOpenAI client with SSL verification disabled."""
    transport = httpx.AsyncHTTPTransport(verify=False)
    client = AsyncOpenAI(
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        http_client=httpx.AsyncClient(transport=transport, verify=False, timeout=120.0),
    )
    return client


async def call_llm(
    messages: List[Dict[str, str]],
    model: str = MODELS["primary"],
    fallback_model: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 2000,
    response_format: Optional[Dict] = None,
) -> str:
    """Call LLM with fallback support."""
    client = get_llm_client()
    if fallback_model is None:
        fallback_model = MODELS["fast"]

    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format:
        kwargs["response_format"] = response_format

    try:
        response = await client.chat.completions.create(**kwargs)
        return response.choices[0].message.content or ""
    except Exception as e:
        logger.error(f"Primary model {model} failed: {e}. Trying fallback {fallback_model}")
        try:
            kwargs["model"] = fallback_model
            # Remove response_format for fallback to avoid compatibility issues
            kwargs.pop("response_format", None)
            response = await client.chat.completions.create(**kwargs)
            return response.choices[0].message.content or ""
        except Exception as e2:
            logger.error(f"Fallback model {fallback_model} also failed: {e2}")
            try:
                # Last resort: GPT-3.5
                kwargs["model"] = MODELS["fallback"]
                response = await client.chat.completions.create(**kwargs)
                return response.choices[0].message.content or ""
            except Exception as e3:
                logger.error(f"All models failed: {e3}")
                raise


async def call_llm_stream(
    messages: List[Dict[str, str]],
    model: str = MODELS["primary"],
    fallback_model: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 2000,
):
    """Stream LLM response."""
    client = get_llm_client()
    if fallback_model is None:
        fallback_model = MODELS["fast"]

    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    except Exception as e:
        logger.error(f"Streaming with {model} failed: {e}. Trying {fallback_model}")
        try:
            stream = await client.chat.completions.create(
                model=fallback_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e2:
            logger.error(f"Stream fallback failed: {e2}")
            yield f"[Error: LLM unavailable - {str(e2)[:100]}]"
