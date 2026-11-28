"""
LLM Factory for OpsAgent supporting OpenAI, Anthropic, and Gemini (Google).
"""

import os
from typing import Any
from dotenv import load_dotenv

load_dotenv()

def get_llm(provider: str = None, api_key: str = None, model_name: str = None, temperature: float = 0.0) -> Any:
    """
    Instantiate and return a LangChain chat model based on provider.
    Supported providers: 'openai', 'anthropic', 'gemini' (or 'google').
    Falls back to environment variables if parameters are not explicitly passed.
    """
    selected_provider = (provider or os.getenv("LLM_PROVIDER") or "openai").lower()

    if selected_provider == "openai":
        key = api_key or os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("OPENAI_API_KEY is not set.")
        from langchain_openai import ChatOpenAI
        model = model_name or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        return ChatOpenAI(api_key=key, model=model, temperature=temperature, timeout=20, max_retries=3, max_tokens=1000)

    elif selected_provider in ["anthropic", "claude"]:
        key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError("ANTHROPIC_API_KEY is not set.")
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError:
            raise ImportError("langchain-anthropic package is required for Anthropic models. Install it via pip install langchain-anthropic.")
        model = model_name or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
        return ChatAnthropic(api_key=key, model_name=model, temperature=temperature, timeout=20, max_retries=3, max_tokens=1000)

    elif selected_provider in ["gemini", "google"]:
        key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise ValueError("GEMINI_API_KEY (or GOOGLE_API_KEY) is not set.")
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError:
            raise ImportError("langchain-google-genai package is required for Gemini models. Install it via pip install langchain-google-genai.")
        model = model_name or os.getenv("GEMINI_MODEL")
        if not model:
            raise ValueError("Set GEMINI_MODEL to a model available to your project.")
        return ChatGoogleGenerativeAI(google_api_key=key, model=model, temperature=temperature, timeout=20, max_retries=3, max_output_tokens=1000)

    else:
        raise ValueError(f"Unsupported LLM provider: {selected_provider}. Choose from 'openai', 'anthropic', or 'gemini'.")
