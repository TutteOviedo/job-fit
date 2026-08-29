"""
Script manual para probar `generate_cv_content` + `render_cv_pdf` (paso 4)
contra la API real de Claude, usando la oferta ya extraída en
`resultado_test.json` (paso 1), el análisis de compatibilidad ya generado en
`resultado_compatibility.json` (paso 2), y el perfil real en
`profile/profile.txt`.

No vuelve a llamar a los pasos anteriores: reutiliza esos resultados ya
guardados en disco para no gastar crédito de nuevo.

Uso (desde backend/, con el venv activado y ANTHROPIC_API_KEY en backend/.env):

    python scripts/test_cv_ats.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BACKEND_DIR / ".env")

from pipeline.compatibility import AnalisisCompatibilidad  # noqa: E402
from pipeline.cv_ats import (  # noqa: E402
    CVError,
    PDFGenerationError,
    generate_cv_content,
    render_cv_pdf,
)
from pipeline.extract import OfertaExtraida  # noqa: E402

OFERTA_JSON_PATH = BACKEND_DIR / "scripts" / "resultado_test.json"
ANALISIS_JSON_PATH = BACKEND_DIR / "scripts" / "resultado_compatibility.json"
PERFIL_PATH = BACKEND_DIR / "profile" / "profile.txt"
RESULTADO_PATH = BACKEND_DIR / "scripts" / "resultado_cv_ats.json"


def main() -> None:
    import os

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "ANTHROPIC_API_KEY no está seteada. Creá backend/.env a partir de "
            "backend/.env.example y completá tu key antes de correr este script.",
            file=sys.stderr,
        )
        sys.exit(1)

    for path in (OFERTA_JSON_PATH, ANALISIS_JSON_PATH):
        if not path.exists():
            print(
                f"No se encontró {path}. Corré primero los scripts de los "
                "pasos anteriores para generarlo.",
                file=sys.stderr,
            )
            sys.exit(1)

    oferta = OfertaExtraida.model_validate_json(OFERTA_JSON_PATH.read_text(encoding="utf-8"))
    analisis = AnalisisCompatibilidad.model_validate_json(
        ANALISIS_JSON_PATH.read_text(encoding="utf-8")
    )
    perfil_texto = PERFIL_PATH.read_text(encoding="utf-8")

    try:
        cv = generate_cv_content(oferta=oferta, analisis=analisis, perfil_texto=perfil_texto)
    except CVError as e:
        print(f"Error durante la generación del contenido del CV: {e}", file=sys.stderr)
        sys.exit(1)

    RESULTADO_PATH.write_text(
        json.dumps(cv.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Contenido estructurado del CV guardado en: {RESULTADO_PATH}")

    try:
        pdf_path = render_cv_pdf(cv)
    except PDFGenerationError as e:
        print(f"Error al generar el PDF del CV: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"CV en PDF generado en: {pdf_path}")


if __name__ == "__main__":
    main()
