"""
Script manual para probar `compare_compatibility` (paso 2) contra la API real
de Claude, usando la oferta ya extraída en `resultado_test.json` (paso 1) y el
perfil real del candidato en `profile/profile.txt`.

No vuelve a llamar a `extract_job_offer`: reutiliza el resultado del paso 1
que ya está guardado en disco para no gastar crédito de nuevo.

Uso (desde backend/, con el venv activado y ANTHROPIC_API_KEY en backend/.env):

    python scripts/test_compatibility.py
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

from pipeline.compatibility import CompatibilityError, compare_compatibility  # noqa: E402
from pipeline.extract import OfertaExtraida  # noqa: E402

OFERTA_JSON_PATH = BACKEND_DIR / "scripts" / "resultado_test.json"
PERFIL_PATH = BACKEND_DIR / "profile" / "profile.txt"
RESULTADO_PATH = BACKEND_DIR / "scripts" / "resultado_compatibility.json"


def main() -> None:
    import os

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "ANTHROPIC_API_KEY no está seteada. Creá backend/.env a partir de "
            "backend/.env.example y completá tu key antes de correr este script.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not OFERTA_JSON_PATH.exists():
        print(
            f"No se encontró {OFERTA_JSON_PATH}. Corré primero "
            "scripts/test_extract.py para generarlo.",
            file=sys.stderr,
        )
        sys.exit(1)

    oferta_data = json.loads(OFERTA_JSON_PATH.read_text(encoding="utf-8"))
    oferta = OfertaExtraida.model_validate(oferta_data)

    perfil_texto = PERFIL_PATH.read_text(encoding="utf-8")

    try:
        resultado = compare_compatibility(oferta=oferta, perfil_texto=perfil_texto)
    except CompatibilityError as e:
        print(f"Error durante el análisis de compatibilidad: {e}", file=sys.stderr)
        sys.exit(1)

    salida = resultado.model_dump_json(indent=2)
    print(salida)

    RESULTADO_PATH.write_text(
        json.dumps(resultado.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
