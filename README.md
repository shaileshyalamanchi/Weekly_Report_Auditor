# Weekly Report Auditor (MVP)

A local web app that audits weekly reports (PDF / DOCX / TXT) using the Google
Gemini API. It extracts the report's text and asks Gemini to pull out only
what is explicitly written — completed work, pending work, blockers,
achievements — plus a summary and a 0–10 completeness score. The model is
instructed not to invent recommendations or assume anything not in the text.

## Tech Stack

- **Backend:** Python, FastAPI
- **Frontend:** HTML, Bootstrap 5, vanilla JavaScript
- **AI:** Google Gemini API
- **Extraction:** PyMuPDF (PDF), python-docx (DOCX), UTF-8 read (TXT)

No database, no auth, no Docker, no cloud deployment — everything runs
locally.

## Project Structure

```
project/
├── app.py              # FastAPI app + /audit endpoint
├── gemini.py            # Gemini API integration + JSON validation
├── extractor.py          # PDF/DOCX/TXT text extraction
├── templates/
│   └── index.html        # Single-page frontend
├── static/
│   ├── style.css
│   └── script.js
├── uploads/              # Temp storage for uploaded files (auto-cleaned)
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

### 1. Create a virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure your Gemini API key

```bash
cp .env.example .env
```

Open `.env` and paste your Google AI Studio API key:

```
GEMINI_API_KEY=your_actual_key_here
```

Get a key at https://aistudio.google.com/apikey if you don't have one.

> ⚠️ Never commit `.env` to version control. If a key is ever pasted into a
> chat, doc, or public repo, treat it as compromised and regenerate it.

### 4. Run the app

```bash
uvicorn app:app --reload
```

Then open **http://127.0.0.1:8000** in your browser.

## How It Works

1. You upload a PDF, DOCX, or TXT weekly report.
2. The backend extracts raw text using the matching library for that file type.
3. The extracted text is sent to Gemini with a strict extraction-only prompt
   (no critique, no invented advice — only what's in the report).
4. Gemini returns structured JSON: score, summary, completed work, pending
   work, blockers, achievements.
5. The frontend renders it as a result card.

## Notes / Limitations (MVP scope)

- Max upload size: 10 MB.
- Scanned/image-only PDFs won't extract text (no OCR in this MVP).
- No persistence — nothing is stored after the response is returned; the
  uploaded file is deleted from `uploads/` immediately after processing.
- Single-user, local-only — no auth, no multi-user support.

## Troubleshooting

- **"GEMINI_API_KEY is not set"** — make sure you created `.env` (not just
  `.env.example`) and restarted the server after editing it.
- **422 error on upload** — the file's text couldn't be extracted; check it
  isn't a scanned image PDF or an empty file.
- **502 error** — Gemini API call failed; check your key, quota, and network
  connection.
