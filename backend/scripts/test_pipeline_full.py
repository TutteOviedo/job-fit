"""
Script manual de integración: corre el pipeline completo (paso 1 -> 2 -> 3 ->
4) de punta a punta contra la API real de Claude, con una oferta laboral
nueva (no la de TechNova usada en los tests individuales de cada paso).

También es el primer test real del path de imagen del paso 1: la oferta se
pasa como imagen (captura de pantalla de LinkedIn), no como texto.

Uso (desde backend/, con el venv activado y ANTHROPIC_API_KEY en backend/.env):

    python scripts/test_pipeline_full.py
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BACKEND_DIR / ".env")

from pipeline.compatibility import CompatibilityError, compare_compatibility  # noqa: E402
from pipeline.cover_letter import CoverLetterError, generate_linkedin_message  # noqa: E402
from pipeline.cv_ats import CVError, generate_cv_content, render_cv_pdf  # noqa: E402
from pipeline.extract import ExtractionError, extract_job_offer  # noqa: E402

OFERTA_IMAGE_PATH = BACKEND_DIR / "profile" / "oferta_toyota.webp"
PERFIL_PATH = BACKEND_DIR / "profile" / "profile.txt"

RESULTADO_EXTRACT_PATH = BACKEND_DIR / "scripts" / "resultado_toyota_extract.json"
RESULTADO_COMPATIBILITY_PATH = BACKEND_DIR / "scripts" / "resultado_toyota_compatibility.json"
RESULTADO_COVER_LETTER_PATH = BACKEND_DIR / "scripts" / "resultado_toyota_cover_letter.json"
RESULTADO_CV_ATS_PATH = BACKEND_DIR / "scripts" / "resultado_toyota_cv_ats.json"


def _guardar_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    import os

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "ANTHROPIC_API_KEY no está seteada. Creá backend/.env a partir de "
            "backend/.env.example y completá tu key antes de correr este script.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not OFERTA_IMAGE_PATH.exists():
        print(f"No se encontró la imagen de la oferta en {OFERTA_IMAGE_PATH}.", file=sys.stderr)
        sys.exit(1)

    # --- Paso 1: extracción (desde imagen) ---
    image_bytes = OFERTA_IMAGE_PATH.read_bytes()
    image_b64 = base64.b64encode(image_bytes).decode("ascii")

    try:
        oferta = extract_job_offer(images=[{"data": image_b64, "media_type": "image/webp"}])
    except ExtractionError as e:
        print(f"Paso 1 FALLÓ: {e}", file=sys.stderr)
        sys.exit(1)

    _guardar_json(RESULTADO_EXTRACT_PATH, oferta.model_dump(mode="json"))
    print(
        f"Paso 1 OK - puesto extraído: {oferta.puesto}"
        + (f" en {oferta.empresa}" if oferta.empresa else "")
    )

    # --- Paso 2: compatibilidad ---
    perfil_texto = PERFIL_PATH.read_text(encoding="utf-8")

    try:
        analisis = compare_compatibility(oferta=oferta, perfil_texto=perfil_texto)
    except CompatibilityError as e:
        print(f"Paso 2 FALLÓ: {e}", file=sys.stderr)
        sys.exit(1)

    _guardar_json(RESULTADO_COMPATIBILITY_PATH, analisis.model_dump(mode="json"))
    print(
        f"Paso 2 OK - {len(analisis.fortalezas)} fortalezas, "
        f"{len(analisis.brechas)} brechas"
    )

    # --- Paso 3: mensaje de LinkedIn ---
    try:
        mensaje = generate_linkedin_message(oferta=oferta, analisis=analisis)
    except CoverLetterError as e:
        print(f"Paso 3 FALLÓ: {e}", file=sys.stderr)
        sys.exit(1)

    _guardar_json(RESULTADO_COVER_LETTER_PATH, mensaje.model_dump(mode="json"))
    print(f"Paso 3 OK - mensaje de {len(mensaje.mensaje.split())} palabras generado")

    # --- Paso 4: CV ATS en PDF ---
    # Se usan los sub-pasos públicos (generate_cv_content + render_cv_pdf, lo
    # mismo que hace generate_ats_cv() por dentro) para poder guardar el
    # CVEstructurado intermedio sin tener que volver a llamar al modelo.
    try:
        cv = generate_cv_content(oferta=oferta, analisis=analisis, perfil_texto=perfil_texto)
    except CVError as e:
        print(f"Paso 4 FALLÓ (contenido): {e}", file=sys.stderr)
        sys.exit(1)

    _guardar_json(RESULTADO_CV_ATS_PATH, cv.model_dump(mode="json"))

    try:
        pdf_path = render_cv_pdf(cv)
    except CVError as e:
        print(f"Paso 4 FALLÓ (PDF): {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Paso 4 OK - CV en PDF generado en: {pdf_path}")

    print("\nPipeline completo OK. Resultados guardados en:")
    for path in (
        RESULTADO_EXTRACT_PATH,
        RESULTADO_COMPATIBILITY_PATH,
        RESULTADO_COVER_LETTER_PATH,
        RESULTADO_CV_ATS_PATH,
    ):
        print(f"  - {path}")
    print(f"  - {pdf_path}")


if __name__ == "__main__":
    main()
