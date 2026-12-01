"""Personal API keys must not leak between requests or replace server credentials."""
import unittest
import asyncio
import httpx
from unittest.mock import patch

from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.testclient import TestClient
from fastapi.responses import StreamingResponse

from request_provider import Provider, ProviderMiddleware, VoiceProvider, current_provider, current_voice
from tutor import llm


class PersonalProviderTests(unittest.TestCase):
    def test_usage_reads_each_personal_account_without_returning_credentials(self):
        from api import provider_usage

        def respond(request):
            if request.url.host == "openrouter.ai":
                self.assertEqual(request.headers["authorization"], "Bearer private-chat-key")
                return httpx.Response(200, json={"data": {"usage": 1.5, "limit": 10,
                                                         "limit_remaining": 8.5, "limit_reset": "monthly"}})
            self.assertEqual(request.headers["xi-api-key"], "private-voice-key")
            return httpx.Response(200, json={"character_count": 100, "character_limit": 1000,
                                             "next_character_count_reset_unix": 1790000000})

        client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        chat_token = current_provider.set(Provider("openrouter", "private-chat-key"))
        voice_token = current_voice.set(VoiceProvider("elevenlabs", "private-voice-key", "Voice123"))
        try:
            with patch("api.httpx.AsyncClient", return_value=client):
                result = asyncio.run(provider_usage())
            self.assertEqual(result["chat"]["remaining"], 8.5)
            self.assertEqual(result["voice"]["limit"], 1000)
            self.assertNotIn("private-chat-key", str(result))
            self.assertNotIn("private-voice-key", str(result))
        finally:
            current_voice.reset(voice_token)
            current_provider.reset(chat_token)

    def test_missing_personal_and_server_key_rejected_before_session_write(self):
        import config
        from api import start_session
        from schemas import SessionStart

        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TEXT_ONLY", False), \
             patch.object(config, "OPENAI_API_KEY", ""), \
             patch("api._learner_or_404", side_effect=AssertionError("database touched")):
            with self.assertRaises(HTTPException) as result:
                start_session(SessionStart(learner_id=1))
        self.assertEqual(result.exception.status_code, 400)
        self.assertIn("Advanced settings", result.exception.detail)

    def test_scoped_headers_and_rejection(self):
        app = FastAPI()
        app.add_middleware(ProviderMiddleware)

        @app.get("/provider")
        def provider():
            selected = current_provider.get()
            voice = current_voice.get()
            return {"name": selected.name if selected else None, "key": selected.key if selected else None,
                    "voice_id": voice.voice_id if voice else None}

        with TestClient(app) as browser:
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Provider": "openai", "X-Tutor-Api-Key": "user-a"}).json(),
                             {"name": "openai", "key": "user-a", "voice_id": None})
            self.assertEqual(browser.get("/provider").json(), {"name": None, "key": None, "voice_id": None})
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Provider": "openrouter", "X-Tutor-Api-Key": "user-b",
                                                             "X-Tutor-Voice-Key": "voice-a", "X-Tutor-Voice-Id": "Voice123"}).json(),
                             {"name": "openrouter", "key": "user-b", "voice_id": "Voice123"})
            self.assertEqual(browser.get("/provider").json(), {"name": None, "key": None, "voice_id": None})
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Api-Key": "orphan"}).status_code, 400)
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Voice-Key": "orphan"}).status_code, 400)
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Voice-Key": "secret", "X-Tutor-Voice-Id": "../other"}).status_code, 400)

    def test_personal_elevenlabs_uses_its_own_voice_key_with_either_chat_provider(self):
        import config

        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TTS_PROVIDER", "elevenlabs"), \
             patch.object(config, "ELEVENLABS_API_KEY", "shared-secret"), \
             patch.object(llm, "urlopen") as opener, patch.object(llm, "OpenAI", side_effect=AssertionError("OpenAI speech used")):
            opener.return_value.__enter__.return_value.read.return_value = b"personal-voice-mp3"
            for name in ("openai", "openrouter"):
                chat_token = current_provider.set(Provider(name, "chat-secret"))
                voice_token = current_voice.set(VoiceProvider("elevenlabs", "personal-voice-secret", "Voice123"))
                try:
                    self.assertEqual(llm.synthesize("Ciao!"), b"personal-voice-mp3")
                    request = opener.call_args.args[0]
                    self.assertIn("/Voice123?", request.full_url)
                    self.assertEqual(request.get_header("Xi-api-key"), "personal-voice-secret")
                finally:
                    current_voice.reset(voice_token)
                    current_provider.reset(chat_token)

    def test_voice_credentials_survive_a_streaming_response(self):
        app = FastAPI()
        app.add_middleware(ProviderMiddleware)

        @app.get("/stream")
        async def stream():
            async def chunks():
                yield current_voice.get().voice_id
            return StreamingResponse(chunks())

        with TestClient(app) as browser:
            reply = browser.get("/stream", headers={"X-Tutor-Voice-Key": "personal", "X-Tutor-Voice-Id": "Voice123"})
            self.assertEqual(reply.text, "Voice123")
            self.assertIsNone(current_voice.get())

    def test_explicit_voice_selection_scopes_keys_and_rejects_missing_openai_key(self):
        app = FastAPI()
        app.add_middleware(ProviderMiddleware)

        @app.get("/voice")
        def voice():
            selected = current_voice.get()
            return {"provider": selected.provider if selected else None, "key": selected.key if selected else None}

        with TestClient(app) as browser:
            self.assertEqual(browser.get("/voice", headers={"X-Tutor-Voice-Provider": "browser"}).json(),
                             {"provider": "browser", "key": ""})
            self.assertEqual(browser.get("/voice", headers={"X-Tutor-Voice-Provider": "openai", "X-Tutor-Provider": "openai", "X-Tutor-Api-Key": "chat-key"}).json(),
                             {"provider": "openai", "key": ""})
            self.assertEqual(browser.get("/voice", headers={"X-Tutor-Voice-Provider": "openai", "X-Tutor-Voice-Key": "voice-key"}).json(),
                             {"provider": "openai", "key": "voice-key"})
            self.assertEqual(browser.get("/voice", headers={"X-Tutor-Voice-Provider": "openai", "X-Tutor-Provider": "openrouter", "X-Tutor-Api-Key": "router-key"}).status_code, 400)
            self.assertEqual(browser.get("/voice").json(), {"provider": None, "key": None})

    def test_openai_voice_uses_personal_key_even_with_openrouter_chat(self):
        import config
        with patch.object(config, "FAKE_LLM", False), patch.object(llm, "OpenAI") as factory:
            factory.return_value.audio.speech.create.return_value.content = b"openai-mp3"
            chat_token = current_provider.set(Provider("openrouter", "router-key"))
            voice_token = current_voice.set(VoiceProvider("openai", "separate-openai-key", ""))
            try:
                self.assertEqual(llm.synthesize("Ciao!"), b"openai-mp3")
                self.assertEqual(factory.call_args.kwargs["api_key"], "separate-openai-key")
                self.assertEqual(factory.return_value.audio.speech.create.call_args.kwargs["model"], config.TTS_MODEL)
            finally:
                current_voice.reset(voice_token)
                current_provider.reset(chat_token)

    def test_personal_openai_selects_own_client_and_models(self):
        token = current_provider.set(Provider("openai", "personal-secret"))
        try:
            with patch.object(llm, "OpenAI") as factory:
                instance = factory.return_value
                instance.chat.completions.create.return_value.choices = [type("Choice", (), {"message": type("Message", (), {"content": "Hello"})()})()]
                instance.chat.completions.create.return_value.usage = None
                self.assertEqual(llm.call_llm([{"role": "user", "content": "Hi"}]), "Hello")
                self.assertEqual(factory.call_args.kwargs["api_key"], "personal-secret")
                self.assertEqual(instance.chat.completions.create.call_args.kwargs["model"], "gpt-4o-mini")
        finally:
            current_provider.reset(token)

    def test_personal_voice_does_not_use_the_shared_elevenlabs_key(self):
        import config
        from voice import tts

        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TTS_PROVIDER", "elevenlabs"), \
             patch.object(llm, "OpenAI") as factory, patch.object(llm, "urlopen", side_effect=AssertionError("shared voice used")):
            factory.return_value.audio.speech.create.return_value.content = b"personal-mp3"
            token = current_provider.set(Provider("openai", "personal-openai-key"))
            try:
                self.assertEqual(llm.synthesize("Ciao!"), b"personal-mp3")
                self.assertEqual(factory.call_args.kwargs["api_key"], "personal-openai-key")
                self.assertEqual(factory.return_value.audio.speech.create.call_args.kwargs["model"], config.TTS_MODEL)
                self.assertEqual(tts.cached_tts_b64("Ciao!", "Italian"), "cGVyc29uYWwtbXAz")
            finally:
                current_provider.reset(token)
            token = current_provider.set(Provider("openrouter", "personal-router-key"))
            try:
                self.assertEqual(llm.synthesize("Ciao!"), b"")
            finally:
                current_provider.reset(token)

    def test_switching_providers_keeps_vector_dimensions_separate(self):
        import config
        from memory import store

        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TEXT_ONLY", False):
            self.assertEqual(store.collection_name("memories"), "memories")
            token = current_provider.set(Provider("openrouter", "router-key"))
            try:
                self.assertEqual(store.collection_name("memories"), "memories_local")
            finally:
                current_provider.reset(token)
        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TEXT_ONLY", True):
            self.assertEqual(store.collection_name("errors"), "errors")
            token = current_provider.set(Provider("openai", "openai-key"))
            try:
                self.assertEqual(store.collection_name("errors"), "errors_openai")
            finally:
                current_provider.reset(token)


if __name__ == "__main__":
    unittest.main()
