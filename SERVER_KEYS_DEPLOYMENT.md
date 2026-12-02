# Server-held provider keys

This branch requires a database migration and server-side credentials before production deployment.

1. Run `backend/data/provider_usage_migration.sql` in the Supabase SQL Editor. The table has no browser RLS policy; the FastAPI database connection updates it atomically.
2. In Vercel Project Settings > Environment Variables, create **Sensitive** variables for Production: `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`. Use a dedicated, restricted team/project key, never a teammate's personal key. Only configure providers that are ready to use. Keep the existing Supabase/Auth variables.
3. Set `AI_PROVIDER=openai` for the default conversation provider. Set `DAILY_PROVIDER_UNITS=60` (or a smaller allowance). A session start reserves 3 units, a turn 2, session completion 8, card audio 1, semantic search 2. Units are a conservative application allowance, **not** tokens or USD. Failed requests may consume the reserved units. Configure hard billing limits at each provider too.
4. Deploy the branch and test sign-in, approval, provider selection, typed and spoken turns, session completion, and quota rejection with a test account. Verify no `X-Tutor-Api-Key`, `X-Tutor-Voice-Key`, or `X-Tutor-Voice-Id` header is sent.

The provider endpoint exposes only availability and the signed-in user's remaining Yapper units. It never exposes team credit balances. OpenRouter conversations use the OpenAI key for backend speech recognition when present; browser speech is available without a speech API. Keys remain on the server and must never be pasted into the Yapper UI or committed to Git.
