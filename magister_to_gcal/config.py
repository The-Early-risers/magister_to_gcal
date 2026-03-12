from dataclasses import dataclass
from dotenv import load_dotenv
import os

# Load variables from .env into environment
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """
    Central configuration for the application.
    Values come from .env with safe defaults.
    """

    # Google Calendar
    GCALENDAR_NAME: str = os.getenv("GCALENDAR_NAME", "School - Ella (Magister)")
    TIMEZONE: str = os.getenv("TIMEZONE", "Europe/Amsterdam")

    # Magister connection
    MAGISTER_BASE_URL: str = os.getenv("MAGISTER_BASE_URL", "https://zaam.magister.net")
    MAGISTER_PERSON_ID: int = int(os.getenv("MAGISTER_PERSON_ID", "263928"))

    # Magister credentials for automatic login
    MAGISTER_SCHOOL: str = os.getenv("MAGISTER_SCHOOL", "")
    MAGISTER_USERNAME: str = os.getenv("MAGISTER_USERNAME", "")
    MAGISTER_PASSWORD: str = os.getenv("MAGISTER_PASSWORD", "")

    # Base directory for runtime state files.
    # Set to /data in Docker (volume mount). Defaults to current directory.
    DATA_DIR: str = os.getenv("DATA_DIR", ".")


# Singleton-style settings object
settings = Settings()
