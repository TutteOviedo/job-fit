"""
Paso 2 del pipeline: análisis de compatibilidad entre la oferta laboral
extraída (paso 1) y el perfil del usuario.

Compara una `OfertaExtraida` (ver extract.py) contra el perfil del candidato
(texto plano en prosa, ver backend/profile/) y devuelve un análisis
cualitativo de compatibilidad (`AnalisisCompatibilidad`) — sin score, puntaje
ni porcentaje numérico: es una decisión de diseño a propósito, para que el
resultado sea siempre una explicación legible en vez de un número que invite
a comparar ofertas entre sí de forma superficial.
"""

from __future__ import annotations

from typing import List, Optional

import anthropic
from pydantic import BaseModel

from pipeline.extract import OfertaExtraida

MODEL = "claude-opus-5"
MAX_TOKENS = 16000


class CompatibilityError(Exception):
    """Error base para cualquier falla durante el análisis de compatibilidad."""


class PerfilVacioError(CompatibilityError):
    """El perfil del candidato llegó vacío o en blanco."""


class ModelResponseError(CompatibilityError):
    """El modelo rechazó la solicitud o la respuesta no matcheó el schema."""


class Fortaleza(BaseModel):
    requisito: str
    evidencia_perfil: str
    comentario: Optional[str] = None


class Brecha(BaseModel):
    requisito: str
    tipo: str  # "obligatorio" | "deseable"
    comentario: str


class AnalisisCompatibilidad(BaseModel):
    resumen: str
    fortalezas: List[Fortaleza]
    brechas: List[Brecha]
    aspectos_a_destacar: List[str]
    riesgos_o_dudas: List[str]


SYSTEM_PROMPT = """\
Sos un analista que compara una oferta laboral (ya extraída y estructurada) \
contra el perfil de un candidato, y devuelve un análisis cualitativo de \
compatibilidad según el schema provisto.

Sobre el perfil del candidato:
- Te llega como texto en prosa narrativa, NO como datos tabulados ni JSON \
estructurado. Cada párrafo es autocontenido y repite el nombre y contexto \
básico de la persona. Leelo como contexto de fondo y extraé de ahí lo \
relevante para cada requisito de la oferta — no asumas que existe una \
estructura de campos fija ni busques etiquetas.

Reglas para completar el schema:
- "resumen": una síntesis breve y honesta de qué tan bien encaja el \
candidato con esta oferta en particular, en prosa, sin score ni porcentaje.
- "fortalezas": por cada requisito de la oferta (obligatorio o deseable) que \
esté respaldado por el perfil, generá una entrada. "evidencia_perfil" tiene \
que ser una referencia CONCRETA a lo que dice el perfil (por ejemplo un rol, \
una tecnología, un proyecto o una tarea puntual que aparece en el texto), \
nunca una afirmación genérica tipo "tiene experiencia relevante". \
"comentario" es opcional: usalo solo si hace falta matizar (por ejemplo, la \
experiencia es parcial o en un contexto distinto al pedido).
- "brechas": por cada requisito de la oferta que NO esté respaldado por el \
perfil, generá una entrada con "tipo" en "obligatorio" o "deseable" según \
corresponda, y un "comentario" que explique la brecha.
- "aspectos_a_destacar": cosas del perfil que son un plus fuerte para este \
candidato aunque la oferta no las pida explícitamente (por ejemplo, \
proyectos personales relevantes, certificaciones en curso, o experiencia \
adyacente que suma valor).
- "riesgos_o_dudas": señalá ambigüedades que convendría que el candidato \
revise antes de postularse. Incluí explícitamente los casos donde el paso \
de extracción dejó campos en null o sin datos claros en la oferta (por \
ejemplo seniority no especificado, modalidad no clara, o salario que no \
figura), ya que eso también es información relevante para decidir si \
postularse.

Restricciones estrictas:
- PROHIBIDO generar cualquier score, puntaje, porcentaje o escala numérica \
de compatibilidad en cualquier campo de la respuesta. El análisis es 100% \
cualitativo.
- No inventes experiencia, skills, ni logros que no estén presentes en el \
perfil. Si algo no está en el perfil, es una brecha, no una fortaleza.
"""


def _build_prompt(oferta_json: str, perfil_texto: str) -> str:
    return (
        "Compará la siguiente oferta laboral (ya extraída en formato "
        "estructurado) contra el perfil del candidato, y devolvé el análisis "
        "de compatibilidad según el schema provisto.\n\n"
        f"OFERTA LABORAL (JSON):\n{oferta_json}\n\n"
        f"PERFIL DEL CANDIDATO (texto en prosa):\n{perfil_texto}"
    )


def compare_compatibility(
    oferta: OfertaExtraida,
    perfil_texto: str,
    client: Optional[anthropic.Anthropic] = None,
) -> AnalisisCompatibilidad:
    """
    Compara una oferta laboral extraída (paso 1) contra el perfil del
    candidato y devuelve un análisis cualitativo de compatibilidad, usando la
    Anthropic API con salida estructurada (JSON forzado por schema).

    Args:
        oferta: Instancia de `OfertaExtraida` (ver extract.py) con los datos
            de la oferta laboral.
        perfil_texto: Perfil del candidato en texto plano (prosa narrativa,
            ver backend/profile/profile.txt).
        client: Cliente `anthropic.Anthropic` ya inicializado. Opcional, útil
            para inyección de dependencias en tests. Si no se pasa, se crea
            uno nuevo que resuelve las credenciales desde el entorno
            (`ANTHROPIC_API_KEY`).

    Returns:
        Una instancia validada de `AnalisisCompatibilidad`.

    Raises:
        PerfilVacioError: si `perfil_texto` está vacío o en blanco.
        ModelResponseError: si la llamada a la API falló, el modelo rechazó
            la solicitud (`stop_reason == "refusal"`), o la respuesta no
            matcheó el schema esperado.
    """
    clean_perfil = perfil_texto.strip() if perfil_texto else ""
    if not clean_perfil:
        raise PerfilVacioError("El perfil del candidato está vacío.")

    client = client or anthropic.Anthropic()
    prompt = _build_prompt(oferta.model_dump_json(indent=2), clean_perfil)

    try:
        response = client.messages.parse(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_format=AnalisisCompatibilidad,
        )
    except anthropic.BadRequestError as e:
        raise ModelResponseError(f"Solicitud inválida a la API de Claude: {e.message}") from e
    except anthropic.RateLimitError as e:
        raise ModelResponseError("Límite de rate excedido en la API de Claude.") from e
    except anthropic.APIConnectionError as e:
        raise ModelResponseError("No se pudo conectar con la API de Claude.") from e
    except anthropic.APIStatusError as e:
        raise ModelResponseError(f"Error de la API de Claude ({e.status_code}): {e.message}") from e

    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None)
        raise ModelResponseError(
            f"El modelo rechazó procesar la comparación de compatibilidad (categoría: {category})."
        )

    parsed = response.parsed_output
    if parsed is None:
        raise ModelResponseError("La respuesta del modelo no matcheó el schema esperado.")

    return parsed
