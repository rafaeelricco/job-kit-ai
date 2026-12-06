"""Reusable pdftotext extraction boundary for evaluate_pdf.py: ``extract`` and ``normalize``."""
import re
import subprocess

FOLD = str.maketrans({
    "–": "-", "—": "-",          # en dash, em dash
    "‘": "'", "’": "'",          # curly single quotes
    "“": '"', "”": '"',          # curly double quotes
})
WHITESPACE = re.compile(r"\s+")


def normalize(text):
    """Fold dashes and quotes, then collapse whitespace so wrapped lines compare equal."""
    return WHITESPACE.sub(" ", text.translate(FOLD).replace("--", "-")).strip()


def extract(pdf_path, layout=False):
    """Return pdftotext text for the PDF, optionally using ``-layout``.

    Keep the subprocess boundary explicit and bounded so callers can safely
    reuse it for diagnostics. A missing pdftotext raises ``FileNotFoundError``;
    decode and timeout failures are represented as ``RuntimeError``.
    """
    command = ["pdftotext", "-enc", "UTF-8", "-eol", "unix"]
    if layout:
        command.append("-layout")
    command.extend([pdf_path, "-"])
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("pdftotext timed out") from error
    except UnicodeDecodeError as error:
        raise RuntimeError("invalid UTF-8 output") from error
    if result.returncode != 0:
        raise RuntimeError(f"pdftotext failed: {result.stderr.strip()}")
    return result.stdout
