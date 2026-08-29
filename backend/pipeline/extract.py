"""
Paso 1 del pipeline: extracción de datos estructurados de una oferta laboral.

Recibe la oferta como texto plano y/o como una o más imágenes (capturas de
pantalla) y devuelve un objeto validado (`OfertaExtraida`) con el schema
acordado para el resto del pipeline. Usa la Anthropic API con salida
estructurada (`output_format` con un modelo Pydantic) para forzar el JSON de
respuesta en vez de parsear texto libre.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional, TypedDict

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-opus-5"
MAX_TOKENS = 16000


class ExtractionError(Exception):
    """Error base para cualquier falla durante la extracción."""


class EmptyJobOfferError(ExtractionError):
    """No se proporcionó texto ni imágenes, o el texto estaba vacío."""


class ModelResponseError(ExtractionError):
    """El modelo rechazó la solicitud o la respuesta no matcheó el schema."""


class Seniority(str, Enum):
    JUNIOR = "junior"
    SEMI_SENIOR = "semi-senior"
    SENIOR = "senior"
    LEAD = "lead"


class ModalidadTipo(str, Enum):
    REMOTO = "remoto"
    HIBRIDO = "hibrido"
    PRESENCIAL = "presencial"


class FuenteTipo(str, Enum):
    TEXTO = "texto"
    IMAGEN = "imagen"


class Modalidad(BaseModel):
    tipo: Optional[ModalidadTipo] = None
    ubicacion: Optional[str] = None


class Salario(BaseModel):
    figura: bool
    detalle: Optional[str] = None


class Fuente(BaseModel):
    tipo: FuenteTipo
    notas_extraccion: Optional[str] = None


class OfertaExtraida(BaseModel):
    puesto: str
    empresa: Optional[str] = None
    seniority: Optional[Seniority] = None
    modalidad: Modalidad
    salario: Salario
    requisitos_obligatorios: List[str] = Field(default_factory=list)
    requisitos_deseables: List[str] = Field(default_factory=list)
    responsabilidades: List[str] = Field(default_factory=list)
    beneficios: List[str] = Field(default_factory=list)
    tecnologias_mencionadas: List[str] = Field(default_factory=list)
    idiomas: List[str] = Field(default_factory=list)
    fuente: Fuente


class ImageInput(TypedDict):
    """Una imagen de la oferta laboral en base64, lista para la API de Claude."""

    data: str  # contenido de la imagen codificado en base64 (sin prefijo data:)
    media_type: str  # p.ej. "image/png", "image/jpeg", "image/webp"


SYSTEM_PROMPT = """\
Sos un extractor de información de ofertas laborales. Tu única tarea es leer \
la oferta laboral que te pasa el usuario (texto y/o imágenes de capturas de \
pantalla) y devolver los datos estructurados según el schema provisto.

Reglas importantes:
- Si un dato no está explícito ni se puede inferir razonablemente de la oferta, \
dejalo en null (o lista vacía para los campos de listas). No inventes ni \
asumas datos que no están presentes en la oferta.
- Si tuviste que inferir o adivinar algo con cualquier grado de ambigüedad \
(por ejemplo: seniority a partir de años de experiencia pedidos en vez de un \
título explícito, o un salario mencionado de forma poco clara), completá \
"notas_extraccion" explicando qué inferiste y por qué. Si no hiciste ninguna \
inferencia ni hubo ambigüedad, dejá "notas_extraccion" en null.
- Si la oferta viene en varias imágenes (capturas de pantalla consecutivas), \
tratalas como partes de una misma oferta y combiná la información de todas \
antes de responder.
- No repitas el mismo requisito en "requisitos_obligatorios" y \
"requisitos_deseables" a la vez: elegí la lista que corresponda según cómo \
está planteado en la oferta.
"""


def _build_content(text: Optional[str], images: Optional[List[ImageInput]]) -> list:
    content: list = []

    if images:
        for image in images:
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": image["media_type"],
                        "data": image["data"],
                    },
                }
            )

    if text:
        instruction = f"Extraé la información estructurada de la siguiente oferta laboral:\n\n{text}"
    else:
        instruction = (
            "Extraé la información estructurada de la oferta laboral que se muestra "
            "en la(s) imagen(es) adjunta(s)."
        )
    content.append({"type": "text", "text": instruction})

    return content


def extract_job_offer(
    text: Optional[str] = None,
    images: Optional[List[ImageInput]] = None,
    client: Optional[anthropic.Anthropic] = None,
) -> OfertaExtraida:
    """
    Extrae datos estructurados de una oferta laboral usando la Anthropic API
    con salida estructurada (JSON forzado por schema).

    Se debe proporcionar `text`, `images`, o ambos. Si se proporcionan ambos
    (por ejemplo texto pegado más una captura de pantalla de un beneficio no
    mencionado en el texto), se combinan en la misma llamada al modelo.

    Args:
        text: Oferta laboral en texto plano.
        images: Una o más capturas de pantalla de la oferta, en el orden en que
            deben leerse. Cada elemento es un dict {"data": <base64>,
            "media_type": <str>}.
        client: Cliente `anthropic.Anthropic` ya inicializado. Opcional, útil
            para inyección de dependencias en tests. Si no se pasa, se crea uno
            nuevo que resuelve las credenciales desde el entorno
            (`ANTHROPIC_API_KEY`).

    Returns:
        Una instancia validada de `OfertaExtraida`.

    Raises:
        EmptyJobOfferError: si no se pasó texto ni imágenes, o el texto estaba
            vacío/en blanco.
        ModelResponseError: si la llamada a la API falló, el modelo rechazó la
            solicitud (`stop_reason == "refusal"`, p.ej. por una imagen
            ilegible o contenido no procesable), o la respuesta no matcheó el
            schema esperado.
    """
    clean_text = text.strip() if text else None
    has_images = bool(images)

    if not clean_text and not has_images:
        raise EmptyJobOfferError(
            "Se debe proporcionar el texto de la oferta laboral, al menos una imagen, o ambos."
        )

    fuente_tipo = FuenteTipo.IMAGEN if has_images else FuenteTipo.TEXTO

    client = client or anthropic.Anthropic()
    content = _build_content(clean_text, images)

    try:
        response = client.messages.parse(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}],
            output_format=OfertaExtraida,
        )
    except anthropic.BadRequestError as e:
        # Cubre, entre otros casos, imágenes malformadas o ilegibles para la API.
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
            f"El modelo rechazó procesar la oferta laboral (categoría: {category})."
        )

    parsed = response.parsed_output
    if parsed is None:
        raise ModelResponseError("La respuesta del modelo no matcheó el schema esperado.")

    # El tipo de fuente lo determinamos nosotros a partir del input real, no
    # confiamos en que el modelo lo infiera correctamente.
    parsed.fuente.tipo = fuente_tipo

    return parsed
