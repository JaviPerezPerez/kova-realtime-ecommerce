import os

# Valores ficticios: los tests unitarios no hablan con ningún Supabase.
os.environ.update(
    SUPABASE_URL="http://supabase.test",
    SUPABASE_PUBLISHABLE_KEY="sb_publishable_test",
    SUPABASE_SECRET_KEY="sb_secret_test",
    SUPABASE_REALTIME_KEY="",
    ENVIRONMENT="test",
    DEMO_SEED_ENABLED="false",
)
