import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://pipeline:pipeline@localhost:5433/warehouse"
)
