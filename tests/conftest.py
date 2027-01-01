import os
import sys
from pathlib import Path

# claude_client builds its client at import time. Tests never call the API.
os.environ["ANTHROPIC_API_KEY"] = "test-key-not-real"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
