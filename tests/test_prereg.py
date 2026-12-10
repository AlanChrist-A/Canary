# Checks that the pre-registration file keeps every required part.
from pathlib import Path  # file paths

# Where the pre-registered questions live.
QUESTIONS = Path(__file__).resolve().parents[1] / "docs" / "results" / "questions.md"


def test_questions_file_has_every_part():
    # Read the whole file as text.
    text = QUESTIONS.read_text(encoding="utf-8")
    # Each heading the Phase 4 plan asks for must still be there.
    for part in ("## 1. Q1", "## 2. Q2", "## 3. Q3", "Multiple testing", "Keep-ML rule", "never claim"):
        # Fail with the missing part's name.
        assert part in text, part
