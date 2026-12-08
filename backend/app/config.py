import os
from pathlib import Path
from urllib.parse import quote
from dotenv import load_dotenv


class Settings:
    ROOT_DIR: Path = Path(__file__).parent.parent.resolve()

    MAX_CHUNKS_PER_DOCUMENT = 2000
    CHUNK_SIZE = 900  # characters, ~200-400 tokens
    CHUNK_OVERLAP = 150
    MAX_PDFS_PER_CHAT = 5
    MAX_PDF_SIZE_MB = 50
    MAX_PDF_PAGES = 30  # LlamaParse is 3 credits a page

    RAG_TOP_K = 6  # ~1.5K tokens per answer, keeps Groq's free quota at ~130 answers per model per day
    # p90 of off-topic questions against 100 random web PDFs from outside the benchmark (SafeDocs CC-MAIN-2021-31,
    # backend/calibration/calibrate_cutoff.py). Only valid for granite-small-r2: recalibrate if the embedder changes.
    RELEVANCE_MIN_SIMILARITY = 0.73

    MAX_MESSAGES_PER_HOUR = 60
    MAX_UPLOADS_PER_DAY = 10
    LLAMAPARSE_PAGES_PER_DAY = 360  # 12 recruiters x a 30-page PDF
    MAX_QUESTIONS_PER_CHAT = 30
    RETENTION_DAYS = 7  # chats and their PDFs are deleted a week after their last message

    def __init__(self):
        load_dotenv(self.ROOT_DIR / ".env")
        self.APP_ENV = os.getenv("APP_ENV", "development")
        self.SENTRY_DSN = os.getenv("SENTRY_DSN", "")
        self.GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")  # optional: without it answers are just the passages
        self.LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY", "")  # optional: without it scanned PDFs are refused

        user = os.getenv("POSTGRES_USER", "postgres")
        pwd = os.getenv("POSTGRES_PASSWORD", "postgres")
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        db = os.getenv("POSTGRES_DB", "ragchat")
        # quoted: a password with @ or : in it would otherwise break the URL
        self.DATABASE_URL = os.getenv("DATABASE_URL", f"postgresql://{quote(user, safe='')}:{quote(pwd, safe='')}@{host}:{port}/{db}")

        # changing this means re-embedding every document and recalibrating RELEVANCE_MIN_SIMILARITY
        self.EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "ibm-granite/granite-embedding-small-english-r2")
        self.EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")  # MPS runs out of memory on long runs
        self.CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", self.CHUNK_SIZE))
        self.CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", self.CHUNK_OVERLAP))
        self.RELEVANCE_MIN_SIMILARITY = float(os.getenv("RELEVANCE_MIN_SIMILARITY", self.RELEVANCE_MIN_SIMILARITY))

        self.WEAVIATE_HOST = os.getenv("WEAVIATE_HOST", "localhost")
        self.WEAVIATE_PORT = int(os.getenv("WEAVIATE_PORT", "8081"))
        self.WEAVIATE_GRPC_PORT = int(os.getenv("WEAVIATE_GRPC_PORT", "50051"))
        self.FRONTEND_ORIGINS = [o.strip() for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(",")]


settings = Settings()

# nothing a visitor typed or uploaded: locals and SQL values carry document text
SENTRY_PRIVACY = {"user_info": False, "http_bodies": [], "stack_frame_variables": False, "database_query_data": False}
