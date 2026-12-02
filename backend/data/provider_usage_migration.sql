-- Run once in the Supabase SQL Editor before deploying server-held provider keys.
CREATE TABLE IF NOT EXISTS public.provider_usage (
    user_id UUID NOT NULL,
    day TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day)
);
ALTER TABLE public.provider_usage ENABLE ROW LEVEL SECURITY;
-- No browser policies: only the backend's database connection may read or update this table.
