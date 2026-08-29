# JobFit

Pipeline de 4 pasos que toma una oferta laboral (texto o imagen) y genera:

1. **Extracción** (`backend/pipeline/extract.py`) — parsea la oferta laboral a JSON estructurado.
2. **Compatibilidad** (`backend/pipeline/compatibility.py`) — analiza el fit entre la oferta y el perfil del usuario. _(no implementado aún)_
3. **Carta de presentación** (`backend/pipeline/cover_letter.py`) — genera una carta personalizada. _(no implementado aún)_
4. **CV ATS** (`backend/pipeline/cv_ats.py`) — genera un CV optimizado para sistemas ATS. _(no implementado aún)_

## Stack

- Backend: Python + FastAPI
- Frontend: HTML/CSS/JS plano
- Modelo: Claude (Anthropic API), vía el SDK oficial `anthropic` — lee imágenes nativamente, sin OCR

## Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env          # y completar ANTHROPIC_API_KEY
```

Levantar el servidor (solo health check por ahora):

```bash
uvicorn main:app --reload
```

## Estructura

```
job-fit-assistant/
  backend/
    main.py                  # FastAPI — placeholder con health check
    pipeline/
      extract.py             # paso 1 — implementado
      compatibility.py       # paso 2 — stub
      cover_letter.py        # paso 3 — stub
      cv_ats.py               # paso 4 — stub
    profile/                 # perfil del usuario para los pasos 2-4
    requirements.txt
    .env.example
  frontend/
    index.html
    style.css
    app.js
```
