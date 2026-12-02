"""Only server-held credentials may reach provider calls."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from request_provider import Provider, ProviderMiddleware, current_provider
from tutor import llm

sys.path.insert(0, str(Path(__file__).parent))
from isolated import IsolatedTest  # noqa: E402


class PersonalProviderTests(IsolatedTest):
    def test_scoped_headers_and_rejection(self):
        import config
        app = FastAPI()
        app.add_middleware(ProviderMiddleware)

        @app.get("/api/provider")
        def provider():
            selected = current_provider.get()
            return {"name": selected.name if selected else None, "key": selected.key if selected else None}

        with patch.object(config, "OPENAI_API_KEY", "team-openai"), patch.object(config, "OPENROUTER_API_KEY", "team-router"), TestClient(app) as browser:
            self.assertEqual(browser.get("/api/provider", headers={"X-Tutor-Provider": "openai"}).json(),
                             {"name": "openai", "key": "team-openai"})
            self.assertEqual(browser.get("/api/provider", headers={"X-Tutor-Provider": "openrouter"}).json(),
                             {"name": "openrouter", "key": "team-router"})
            self.assertEqual(browser.get("/api/provider", headers={"X-Tutor-Api-Key": "user-a"}).status_code, 400)
            self.assertEqual(browser.get("/api/provider", headers={"X-Tutor-Provider": "unknown"}).status_code, 400)

    def test_public_pages_survive_missing_preferred_key(self):
        import config
        app = FastAPI()
        app.add_middleware(ProviderMiddleware)

        @app.get("/")
        def home():
            return {"ready": True}

        @app.get("/api/auth/config")
        def auth_config():
            return {"ready": True}

        @app.get("/api/provider/usage")
        def usage():
            return {"ready": True}

        @app.get("/api/choice")
        def choice():
            selected = current_provider.get()
            return {"name": selected.name if selected else None}

        with patch.object(config, "FAKE_LLM", False), patch.object(config, "AI_PROVIDER", "openai"), \
             patch.object(config, "OPENAI_API_KEY", ""), patch.object(config, "OPENROUTER_API_KEY", "router-key"), \
             TestClient(app) as browser:
            for path in ("/", "/api/auth/config", "/api/provider/usage"):
                self.assertEqual(browser.get(path, headers={"X-Tutor-Provider": "openai"}).status_code, 200)
            self.assertEqual(browser.get("/api/choice").json(), {"name": "openrouter"})
            self.assertEqual(browser.get("/api/choice", headers={"X-Tutor-Provider": "openai"}).status_code, 400)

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
