"""Select server-held provider credentials for one request."""
from contextvars import ContextVar
from dataclasses import dataclass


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
        # Sign-in and static assets must load even if a remembered provider is
        # unavailable. The usage page can then show which choices are enabled.
        path = scope.get("path", "")
        if not path.startswith("/api/") or path in ("/api/auth/config", "/api/auth/access", "/api/provider/usage"):
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        name = headers.get(b"x-tutor-provider", b"").decode("ascii", errors="ignore")
        voice_name = headers.get(b"x-tutor-voice-provider", b"").decode("ascii", errors="ignore")
        import config
        if not name and not config.FAKE_LLM:
            preferred = config.AI_PROVIDER
            name = (preferred if (preferred == "openai" and config.OPENAI_API_KEY or
                                  preferred == "openrouter" and config.OPENROUTER_API_KEY)
                    else "openai" if config.OPENAI_API_KEY
                    else "openrouter" if config.OPENROUTER_API_KEY else "")
        if not voice_name and not config.FAKE_LLM:
            voice_name = ("elevenlabs" if config.ELEVENLABS_API_KEY and config.ELEVENLABS_VOICE_ID else
                          "openai" if config.OPENAI_API_KEY else "browser")
        if b"x-tutor-api-key" in headers or b"x-tutor-voice-key" in headers or b"x-tutor-voice-id" in headers:
            body = b'{"detail":"Personal API keys are no longer accepted. Reload the page."}'
        elif name not in ("", "openai", "openrouter") or voice_name not in ("", "browser", "openai", "elevenlabs"):
            body = b'{"detail":"Invalid provider choice."}'
        elif (name == "openai" and not config.OPENAI_API_KEY or name == "openrouter" and not config.OPENROUTER_API_KEY
              or voice_name == "openai" and not config.OPENAI_API_KEY
              or voice_name == "elevenlabs" and not (config.ELEVENLABS_API_KEY and config.ELEVENLABS_VOICE_ID)):
            body = b'{"detail":"The selected provider is not configured on the server."}'
        else:
            body = None
        if body:
            await send({"type": "http.response.start", "status": 400, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            return await send({"type": "http.response.body", "body": body})
        token = current_provider.set(Provider(name, config.OPENAI_API_KEY if name == "openai" else config.OPENROUTER_API_KEY) if name else None)
        voice_token = current_voice.set(VoiceProvider(voice_name, config.OPENAI_API_KEY if voice_name == "openai" else config.ELEVENLABS_API_KEY if voice_name == "elevenlabs" else "", config.ELEVENLABS_VOICE_ID if voice_name == "elevenlabs" else "") if voice_name else None)
        try:
            await self.app(scope, receive, send)
        finally:
            current_provider.reset(token)
            current_voice.reset(voice_token)
