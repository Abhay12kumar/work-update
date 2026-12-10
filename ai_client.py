"""
Single place that talks to either OpenAI or Claude (Anthropic), depending on
which provider is selected. Switching providers is just changing a dropdown
in the app (or AI_PROVIDER in .env for scripts) -- no code changes needed.

.env fields used:
    AI_PROVIDER=openai        # or "claude" -- default provider on startup
    OPENAI_API_KEY=sk-...
    OPENAI_MODEL=gpt-4o       # optional, defaults to gpt-4o
    ANTHROPIC_API_KEY=sk-ant-...
    CLAUDE_MODEL=claude-sonnet-5   # optional, defaults to claude-sonnet-5
"""
import os


def get_default_provider():
    return os.environ.get("AI_PROVIDER", "openai").lower()


def call_ai(system_prompt: str, user_prompt: str, provider: str = None,
            api_keys: dict = None, models: dict = None, temperature: float = 0.5,
            max_tokens: int = 2000) -> str:
    """
    provider: "openai" or "claude". Defaults to AI_PROVIDER env var, then "openai".
    api_keys: optional dict like {"openai": "...", "claude": "..."} to override env vars
              (used when keys were typed into the sidebar instead of .env).
    models:   optional dict like {"openai": "gpt-4o", "claude": "claude-sonnet-5"}
    """
    provider = (provider or get_default_provider()).lower()
    api_keys = api_keys or {}
    models = models or {}

    if provider == "claude":
        return _call_claude(system_prompt, user_prompt, api_keys, models, temperature, max_tokens)
    else:
        return _call_openai(system_prompt, user_prompt, api_keys, models, temperature, max_tokens)


def _call_openai(system_prompt, user_prompt, api_keys, models, temperature, max_tokens):
    from openai import OpenAI
    key = api_keys.get("openai") or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("No OpenAI API key found (set OPENAI_API_KEY in .env or enter it in the sidebar).")
    model = models.get("openai") or os.environ.get("OPENAI_MODEL", "gpt-4o")
    client = OpenAI(api_key=key)
    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content


def _call_claude(system_prompt, user_prompt, api_keys, models, temperature, max_tokens):
    import anthropic
    key = api_keys.get("claude") or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("No Anthropic API key found (set ANTHROPIC_API_KEY in .env or enter it in the sidebar).")
    model = models.get("claude") or os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
    client = anthropic.Anthropic(api_key=key)
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")
