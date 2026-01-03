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
    AGENDA_SOURCE: str = os.getenv("AGENDA_SOURCE", "magister_browser")
    GCALENDAR_NAME: str = os.getenv("GCALENDAR_NAME", "School - Ella (Magister)")
    TIMEZONE: str = os.getenv("TIMEZONE", "Europe/Amsterdam")


# Singleton-style settings object
settings = Settings()
