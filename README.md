# JobFit

Pipeline de 4 pasos que toma una oferta laboral (texto o imagen) y genera:

1. **Extracción** (`backend/pipeline/extract.py`) — parsea la oferta laboral a JSON estructurado.
2. **Compatibilidad** (`backend/pipeline/compatibility.py`) — analiza el fit entre la oferta y el perfil del usuario (100% cualitativo, sin score).
3. **Mensaje de LinkedIn** (`backend/pipeline/cover_letter.py`) — genera un mensaje directo breve para un reclutador.
4. **CV ATS** (`backend/pipeline/cv_ats.py`) — genera un CV optimizado para sistemas ATS, en PDF.

El pipeline se expone vía `POST /api/process` en `backend/main.py` y se consume desde un frontend Next.js en `frontend/`.

## Stack

- Backend: Python + FastAPI
- Frontend: Next.js (App Router) + TypeScript + Tailwind CSS
- Modelo: Claude (Anthropic API), vía el SDK oficial `anthropic` — lee imágenes nativamente, sin OCR

## Setup

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env          # y completar ANTHROPIC_API_KEY
uvicorn main:app --reload     # queda en http://localhost:8000
```

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local   # ajustar NEXT_PUBLIC_API_BASE si el backend no corre en :8000
npm run dev                        # queda en http://localhost:3000
```

Con el backend en `:8000` y el frontend en `:3000`, CORS ya está configurado en `main.py` para esos orígenes.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

Prueban la API sin llamar al modelo, así que no hace falta una API key. Corren en cada push junto con el
build del frontend.

## API

### `POST /api/process` — `multipart/form-data`

| campo | tipo | descripción |
| --- | --- | --- |
| `texto` | string (opcional) | oferta laboral en texto plano |
| `imagenes` | file[] (opcional) | una o más capturas de la oferta (PNG/JPEG/WEBP/GIF) |
| `generar_mensaje_linkedin` | bool | corre el paso 3 |
| `generar_cv_ats` | bool | corre el paso 4 (genera el PDF en `backend/outputs/`) |

Se debe mandar `texto` o al menos una imagen. Respuesta:

```json
{
  "oferta": { /* resultado del paso 1 */ },
  "analisis": { /* resultado del paso 2 */ },
  "mensaje_linkedin": { /* paso 3, o null */ },
  "cv_pdf_url": "/api/download-cv/cv_<timestamp>.pdf",
  "errores": [ { "paso": "cv_ats", "error": "..." } ]
}
```

Un fallo en el paso 3 o 4 no invalida los pasos 1 y 2: el análisis se devuelve igual y el problema se informa en `errores`. Errores de los pasos 1 y 2 devuelven `{ "error": "...", "paso": "..." }` con status 400 (oferta vacía / imagen ilegible) o 500 (error del modelo).

### `GET /api/download-cv/{filename}`

Sirve el PDF del CV generado desde `backend/outputs/`.

## Estructura

```
job-fit-assistant/
  backend/
    main.py                  # FastAPI — endpoints del pipeline + CORS
    pipeline/
      extract.py             # paso 1
      compatibility.py       # paso 2
      cover_letter.py        # paso 3
      cv_ats.py              # paso 4
    profile/                 # perfil del usuario para los pasos 2-4
    outputs/                 # CVs en PDF generados (gitignored)
    requirements.txt
    .env.example
  frontend/                  # Next.js App Router + Tailwind
    app/
      layout.tsx
      page.tsx               # pantalla única: input, checkboxes, resultados
      globals.css
    components/
      OfertaInput.tsx        # textarea / drag & drop de imágenes con preview
      Resultados.tsx         # análisis, mensaje de LinkedIn, descarga de CV
      ThemeToggle.tsx        # modo claro / oscuro
    lib/
      api.ts                 # cliente de POST /api/process
      types.ts
```
