"""
gemini.py

Handles communication with the Google Gemini API for report auditing.
The model is instructed to act strictly as an extraction tool (no
hallucinated critique or invented recommendations) and to return only
structured JSON.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import requests

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_API_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

REQUIRED_KEYS = {
    "score",
    "documentation_score",
    "work_score",
    "summary",
    "completed_work",
    "pending_work",
    "blockers",
    "achievements",
}

SYSTEM_PROMPT = """You are an information extraction assistant.

Read the weekly report carefully.

Your job is NOT to invent recommendations.
Your job is NOT to assume anything not explicitly written.
Your job is NOT to independently judge whether the work was technically
correct or high quality — you only have the report text, not the actual
work, so judge substance based strictly on what is described.

Extract ONLY information explicitly written in the report.

Generate:
- Documentation Score (0-5)
- Work Score (0-5)
- Overall Score (0-10) = Documentation Score + Work Score
- Brief Summary (maximum 120 words)
- Completed Work
- Pending Work
- Blockers
- Achievements

If any section is absent, return an empty array.

SCORING IS HALF-AND-HALF. Score two things separately, then add them:

1. DOCUMENTATION SCORE (0-5) — how well the report is WRITTEN:
   - Clarity of language
   - Structure and organization (clear sections, headings, logical flow)
   - Level of detail (specifics, dates, numbers, named items vs vague statements)
   - Completeness of reporting (are all relevant sections like completed
     work, pending work, blockers, achievements actually addressed, even
     if the answer is "none"?)
   5: extremely clear, well-organized, detailed and specific throughout.
   3-4: reasonably clear, decent structure, some detail but a few vague spots.
   1-2: disorganized, vague, or missing detail in most areas.
   0: unreadable or contains almost no usable information.

2. WORK SCORE (0-5) — how much was actually accomplished, based ONLY on
   what the report explicitly states (do not infer effort or difficulty
   that isn't stated):
   - Volume and significance of completed work described
   - Achievements explicitly claimed
   - Whether blockers were identified and, if mentioned, addressed
   - Progress relative to what was planned/pending
   5: substantial completed work and/or achievements explicitly described.
   3-4: moderate, clearly stated progress.
   1-2: minimal work described, mostly pending/blocked with little completed.
   0: no completed work or achievements are mentioned at all.

Add the two sub-scores together for the Overall Score (0-10, one decimal place).

Return ONLY valid JSON in exactly this shape, with no markdown fences,
no explanations, and no extra text before or after it:

{
  "score": 8.4,
  "documentation_score": 4.2,
  "work_score": 4.2,
  "summary": "",
  "completed_work": [],
  "pending_work": [],
  "blockers": [],
  "achievements": []
}
"""


class GeminiError(Exception):
    """Raised when the Gemini API call fails or returns an unusable response."""


def audit_report(report_text: str) -> dict[str, Any]:
    """
    Send report text to Gemini and return the parsed, validated audit JSON.

    Args:
        report_text: The raw extracted text of the weekly report.

    Returns:
        A dict matching the required audit schema.

    Raises:
        GeminiError: If the API key is missing, the request fails, or the
            response cannot be parsed into the expected schema.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise GeminiError(
            "GEMINI_API_KEY is not set. Add it to your .env file (see .env.example)."
        )

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": SYSTEM_PROMPT},
                    {"text": f"\n---\nWEEKLY REPORT CONTENT:\n---\n{report_text}"},
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    try:
        response = requests.post(
            GEMINI_API_URL,
            params={"key": api_key},
            json=payload,
            timeout=60,
        )
    except requests.RequestException as exc:
        raise GeminiError(f"Network error while calling Gemini API: {exc}") from exc

    if response.status_code != 200:
        raise GeminiError(
            f"Gemini API returned status {response.status_code}: {response.text[:500]}"
        )

    try:
        data = response.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiError(f"Unexpected Gemini API response shape: {exc}") from exc

    return _parse_and_validate(raw_text)


def _parse_and_validate(raw_text: str) -> dict[str, Any]:
    """Parse the model's raw text into JSON and validate the required schema."""
    cleaned = _strip_markdown_fences(raw_text)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GeminiError(f"Gemini response was not valid JSON: {exc}") from exc

    missing = REQUIRED_KEYS - parsed.keys()
    if missing:
        raise GeminiError(f"Gemini response is missing required keys: {missing}")

    # Normalize types defensively so the frontend always gets a predictable shape.
    try:
        doc_score = round(float(parsed["documentation_score"]), 1)
        work_score = round(float(parsed["work_score"]), 1)
    except (TypeError, ValueError) as exc:
        raise GeminiError(f"Gemini response sub-scores are not numeric: {exc}") from exc

    # Clamp each sub-score to its valid 0-5 range in case the model drifts.
    doc_score = max(0.0, min(5.0, doc_score))
    work_score = max(0.0, min(5.0, work_score))
    parsed["documentation_score"] = doc_score
    parsed["work_score"] = work_score

    try:
        overall = float(parsed["score"])
    except (TypeError, ValueError):
        overall = doc_score + work_score
    # Trust the model's stated total only if it roughly matches the sub-scores;
    # otherwise recompute it ourselves so the numbers always add up correctly.
    if abs(overall - (doc_score + work_score)) > 0.15:
        overall = doc_score + work_score
    parsed["score"] = round(overall, 1)

    parsed["summary"] = str(parsed.get("summary", ""))

    for list_key in ("completed_work", "pending_work", "blockers", "achievements"):
        value = parsed.get(list_key, [])
        if not isinstance(value, list):
            raise GeminiError(f"Gemini response '{list_key}' must be a list.")
        parsed[list_key] = [str(item) for item in value]

    return parsed


def _strip_markdown_fences(text: str) -> str:
    """Remove ```json ... ``` or ``` ... ``` fences if the model added them anyway."""
    stripped = text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", stripped, re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    return stripped
