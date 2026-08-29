import os


# Automated tests must never call paid external model APIs from the developer's .env file.
os.environ["LLM_PROVIDER"] = "mock"
os.environ["EMBEDDING_PROVIDER"] = "mock"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./data/test_actmind.db"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-at-least-32-bytes"

