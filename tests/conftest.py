import os

# Import-time requirements in app.py / claude_client.py. Tests never open a
# real database or call Claude; these values only keep imports from failing.
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "postgresql://unused")
os.environ.setdefault("SECRET_KEY", "test-secret")
