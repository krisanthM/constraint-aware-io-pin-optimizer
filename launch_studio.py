"""
One-click launcher for PinOpt Studio.
Opens the interactive browser studio (no pip installs required).
"""
from pathlib import Path
import webbrowser

STUDIO_HTML = Path(__file__).resolve().parent / "studio" / "index.html"

if __name__ == "__main__":
    print(f"Opening PinOpt Studio: {STUDIO_HTML}")
    webbrowser.open(STUDIO_HTML.as_uri())
