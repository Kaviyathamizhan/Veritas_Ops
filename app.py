"""Root entrypoint for Hugging Face Spaces / Streamlit deployment."""

from src.ui.app import render_app

if __name__ == "__main__":
    render_app()
