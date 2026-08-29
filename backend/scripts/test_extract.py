"""
Script manual para probar `extract_job_offer` (paso 1) contra la API real de
Claude, con una oferta laboral de ejemplo en texto plano.

Uso (desde backend/, con el venv activado y ANTHROPIC_API_KEY en backend/.env):

    python scripts/test_extract.py
"""

from __future__ import annotations

import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BACKEND_DIR / ".env")

from pipeline.extract import ExtractionError, extract_job_offer  # noqa: E402

EJEMPLO_OFERTA = """\
Buscamos AI Engineer para sumarse a nuestro equipo de Producto en TechNova.

Sobre el rol:
Vas a trabajar diseñando e implementando pipelines de IA generativa, integrando
modelos de lenguaje (OpenAI, Anthropic) en nuestros productos core, y
colaborando con el equipo de Backend para llevar prototipos a producción.

Modalidad: Híbrida (2 días por semana en nuestra oficina de Palermo, CABA).

Responsabilidades:
- Diseñar y mantener pipelines de procesamiento de lenguaje natural
- Integrar APIs de modelos de lenguaje (Anthropic, OpenAI) en productos existentes
- Optimizar prompts y evaluar la calidad de las respuestas de los modelos
- Colaborar con Data Science y Backend para escalar soluciones a producción
- Documentar arquitecturas y decisiones técnicas

Requisitos obligatorios:
- 3 a 5 años de experiencia en desarrollo de software
- Experiencia sólida con Python
- Experiencia integrando APIs de terceros (REST)
- Conocimientos de Git y metodologías ágiles
- Inglés técnico (lectura de documentación)

Requisitos deseables:
- Experiencia previa con LLMs (OpenAI, Anthropic, Cohere, etc.)
- Conocimientos de frameworks como LangChain o LlamaIndex
- Experiencia con Docker y despliegue en la nube (AWS o GCP)
- Familiaridad con bases de datos vectoriales (Pinecone, Weaviate, pgvector)

Beneficios:
- Obra social premium
- Día de cumpleaños libre
- Presupuesto anual para capacitación
- Horario flexible

Ofrecemos remuneración competitiva acorde a la experiencia, a convenir en la
entrevista.

Sumate a un equipo en crecimiento donde vas a poder experimentar con las
últimas tecnologías de IA generativa.
"""


def main() -> None:
    import os

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "ANTHROPIC_API_KEY no está seteada. Creá backend/.env a partir de "
            "backend/.env.example y completá tu key antes de correr este script.",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        resultado = extract_job_offer(text=EJEMPLO_OFERTA)
    except ExtractionError as e:
        print(f"Error durante la extracción: {e}", file=sys.stderr)
        sys.exit(1)

    print(resultado.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
