"""Shared interface bootstrap/factory utilities."""

from dotenv import load_dotenv

from src.application.container import AppContainer


def create_container() -> AppContainer:
    """Load env and create the shared application container."""
    load_dotenv()
    return AppContainer.from_env()

