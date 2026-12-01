"""Credentials scoped to one HTTP request, never persisted on the server."""
from contextvars import ContextVar
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Provider:
    name: str
    key: str


current_provider: ContextVar[Provider | None] = ContextVar("current_provider", default=None)


@dataclass(frozen=True)
class VoiceProvider:
    provider: str
    key: str
    voice_id: str


current_voice: ContextVar[VoiceProvider | None] = ContextVar("current_voice", default=None)


class ProviderMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        name = headers.get(b"x-tutor-provider", b"").decode("ascii", errors="ignore")
        key = headers.get(b"x-tutor-api-key", b"").decode("utf-8", errors="ignore")
        voice_key = headers.get(b"x-tutor-voice-key", b"").decode("utf-8", errors="ignore")
        voice_id = headers.get(b"x-tutor-voice-id", b"").decode("ascii", errors="ignore")
        voice_name = headers.get(b"x-tutor-voice-provider", b"").decode("ascii", errors="ignore")
        if not voice_name and (voice_key or voice_id):
            voice_name = "elevenlabs"  # Existing browser sessions remain valid.
        if name or key:
            if name not in ("openai", "openrouter") or not key or len(key) > 512 or "\n" in key or "\r" in key:
                body = b'{"detail":"Choose a provider and a valid API key in Advanced settings."}'
                await send({"type": "http.response.start", "status": 400, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                return await send({"type": "http.response.body", "body": body})
        voice_valid = voice_name in ("", "browser", "openai", "elevenlabs") and len(voice_key) <= 512 and "\n" not in voice_key and "\r" not in voice_key
        if voice_name == "elevenlabs":
            voice_valid = voice_valid and bool(voice_key) and bool(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", voice_id))
        elif voice_name == "openai":
            voice_valid = voice_valid and not voice_id and bool(voice_key or name == "openai")
        else:
            voice_valid = voice_valid and not voice_key and not voice_id
        if not voice_valid:
            body = b'{"detail":"Choose a voice provider and valid credentials in Advanced settings. OpenAI voice needs an OpenAI key."}'
            await send({"type": "http.response.start", "status": 400, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            return await send({"type": "http.response.body", "body": body})
        token = current_provider.set(Provider(name, key) if name else None)
        voice_token = current_voice.set(VoiceProvider(voice_name, voice_key, voice_id) if voice_name else None)
        try:
            await self.app(scope, receive, send)
        finally:
            current_provider.reset(token)
            current_voice.reset(voice_token)
