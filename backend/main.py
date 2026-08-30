"""
Punto de entrada de la API de JobFit.

Expone el pipeline completo (extracción -> compatibilidad -> mensaje de
LinkedIn -> CV ATS) a través de un único endpoint `POST /api/process`, más un
endpoint de descarga para el PDF del CV y un health check.

La lógica del pipeline vive en `pipeline/` y no se toca desde acá: este módulo
solo se encarga de recibir el request HTTP, orquestar los pasos en orden y
traducir los errores de cada paso a respuestas JSON con el status code
adecuado.
"""

from __future__ import annotations

import mimetypes
from base64 import b64encode
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from pipeline.compatibility import (
    AnalisisCompatibilidad,
    CompatibilityError,
    PerfilVacioError,
    compare_compatibility,
)
from pipeline.cover_letter import CoverLetterError, generate_linkedin_message
from pipeline.cv_ats import CVError, generate_ats_cv
from pipeline.extract import (
    EmptyJobOfferError,
    ExtractionError,
    ImageInput,
    OfertaExtraida,
    extract_job_offer,
)

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

PROFILE_PATH = BACKEND_DIR / "profile" / "profile.txt"
OUTPUTS_DIR = BACKEND_DIR / "outputs"

# Tipos de imagen que la API de Claude puede leer (ver pipeline/extract.py).
ALLOWED_IMAGE_MEDIA_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}

# Orígenes del frontend en desarrollo. Next.js suele levantar en :3000, pero
# también se soporta :3001 para cuando ese puerto está ocupado por otro proyecto.
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
]

app = FastAPI(title="JobFit API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {"status": "ok"}


def _error(status_code: int, mensaje: str, paso: str) -> JSONResponse:
    """Respuesta de error uniforme para cualquier paso del pipeline."""
    return JSONResponse(
        status_code=status_code,
        content={"error": mensaje, "paso": paso},
    )


def _leer_perfil() -> str:
    return PROFILE_PATH.read_text(encoding="utf-8")


def _media_type_de(imagen: UploadFile) -> Optional[str]:
    """Determina el media type de una imagen subida, con fallback a la extensión."""
    if imagen.content_type and imagen.content_type in ALLOWED_IMAGE_MEDIA_TYPES:
        return imagen.content_type
    adivinado, _ = mimetypes.guess_type(imagen.filename or "")
    if adivinado in ALLOWED_IMAGE_MEDIA_TYPES:
        return adivinado
    return None


@app.post("/api/process")
def process(
    texto: Optional[str] = Form(default=None),
    generar_mensaje_linkedin: bool = Form(default=False),
    generar_cv_ats: bool = Form(default=False),
    imagenes: Optional[List[UploadFile]] = File(default=None),
):
    """
    Corre el pipeline de JobFit sobre una oferta laboral (texto o imágenes).

    Pasos:
      1. `extract_job_offer` (siempre)
      2. `compare_compatibility` contra `profile/profile.txt` (siempre)
      3. `generate_linkedin_message` (si `generar_mensaje_linkedin`)
      4. `generate_ats_cv` -> PDF en `outputs/` (si `generar_cv_ats`)

    Un fallo en el paso 3 o 4 no invalida el resultado de los pasos 1 y 2: se
    devuelve igual el análisis y se informa el problema en `errores`.
    """
    # --- Preparación del input ---
    clean_text = texto.strip() if texto else None

    images_payload: Optional[List[ImageInput]] = None
    if imagenes:
        images_payload = []
        for imagen in imagenes:
            media_type = _media_type_de(imagen)
            if media_type is None:
                return _error(
                    400,
                    f"El archivo '{imagen.filename}' no es una imagen en un formato "
                    "soportado (PNG, JPEG, WEBP o GIF).",
                    "extraccion",
                )
            data = imagen.file.read()
            if not data:
                return _error(
                    400,
                    f"La imagen '{imagen.filename}' llegó vacía.",
                    "extraccion",
                )
            images_payload.append(
                {"data": b64encode(data).decode("ascii"), "media_type": media_type}
            )

    if not clean_text and not images_payload:
        return _error(
            400,
            "Tenés que mandar el texto de la oferta o al menos una imagen.",
            "extraccion",
        )

    # --- Paso 1: extracción ---
    try:
        oferta: OfertaExtraida = extract_job_offer(text=clean_text, images=images_payload)
    except EmptyJobOfferError as e:
        return _error(400, str(e), "extraccion")
    except ExtractionError as e:
        mensaje = str(e)
        # Una imagen ilegible o malformada se traduce como pedido inválido del
        # cliente (400); el resto (rate limit, conexión, schema) es un fallo
        # del lado del modelo (500).
        ilegible = mensaje.startswith("Solicitud inválida") or "rechazó" in mensaje
        return _error(400 if ilegible else 500, mensaje, "extraccion")

    # --- Paso 2: compatibilidad ---
    try:
        perfil_texto = _leer_perfil()
    except OSError as e:
        return _error(500, f"No se pudo leer el perfil del candidato: {e}", "compatibilidad")

    try:
        analisis: AnalisisCompatibilidad = compare_compatibility(
            oferta=oferta, perfil_texto=perfil_texto
        )
    except PerfilVacioError as e:
        return _error(500, str(e), "compatibilidad")
    except CompatibilityError as e:
        return _error(500, str(e), "compatibilidad")

    resultado = {
        "oferta": oferta.model_dump(mode="json"),
        "analisis": analisis.model_dump(mode="json"),
        "mensaje_linkedin": None,
        "cv_pdf_url": None,
        "errores": [],
    }

    # --- Paso 3: mensaje de LinkedIn (opcional) ---
    if generar_mensaje_linkedin:
        try:
            mensaje = generate_linkedin_message(oferta=oferta, analisis=analisis)
            resultado["mensaje_linkedin"] = mensaje.model_dump(mode="json")
        except CoverLetterError as e:
            resultado["errores"].append(
                {"paso": "mensaje_linkedin", "error": str(e)}
            )

    # --- Paso 4: CV ATS en PDF (opcional) ---
    if generar_cv_ats:
        try:
            pdf_path = generate_ats_cv(
                oferta=oferta, analisis=analisis, perfil_texto=perfil_texto
            )
            filename = Path(pdf_path).name
            resultado["cv_pdf_url"] = f"/api/download-cv/{filename}"
        except CVError as e:
            resultado["errores"].append({"paso": "cv_ats", "error": str(e)})

    return JSONResponse(status_code=200, content=resultado)


@app.get("/api/download-cv/{filename}")
def download_cv(filename: str):
    """Sirve un PDF de CV generado desde `outputs/`."""
    # Nos quedamos solo con el nombre de archivo para evitar path traversal.
    safe_name = Path(filename).name
    path = OUTPUTS_DIR / safe_name

    if path.suffix.lower() != ".pdf" or not path.is_file():
        return _error(404, "El CV solicitado no existe.", "descarga")

    return FileResponse(
        path,
        media_type="application/pdf",
        filename=safe_name,
    )
