"""
Paso 3 del pipeline: generación de mensaje corto para LinkedIn.

No es una carta de presentación formal tipo PDF: es un mensaje directo breve
para enviarle a un reclutador por LinkedIn. Toma la `OfertaExtraida` (paso 1)
y el `AnalisisCompatibilidad` (paso 2), y genera un mensaje que destaca UNA
sola fortaleza — la de mayor impacto respecto a lo que la oferta enfatiza —
mencionada como área de experiencia en una frase corta, sin detalle técnico
de implementación ni tono de pitch de venta, y en vez de resumir todo el
análisis.
"""

from __future__ import annotations

from typing import Optional

import anthropic
from pydantic import BaseModel

from pipeline.compatibility import AnalisisCompatibilidad
from pipeline.extract import OfertaExtraida

MODEL = "claude-opus-5"
MAX_TOKENS = 16000


class CoverLetterError(Exception):
    """Error base para cualquier falla durante la generación del mensaje."""


class ModelResponseError(CoverLetterError):
    """El modelo rechazó la solicitud o la respuesta no matcheó el schema."""


class MensajeLinkedIn(BaseModel):
    mensaje: str
    fortaleza_elegida: str
    justificacion_eleccion: str


SYSTEM_PROMPT = """\
Sos un asistente que redacta mensajes directos breves de LinkedIn, en \
nombre de un candidato, para enviarle a un reclutador sobre una oferta \
laboral puntual. NO es una carta de presentación formal ni un mensaje \
genérico: tiene que sonar como lo escribiría una persona real en un mensaje \
directo, cercano y natural — alguien contándole a otra persona por qué se \
postuló, NO un discurso de ventas ni un pitch.

Recibís la oferta laboral ya extraída (estructurada) y un análisis de \
compatibilidad ya hecho (con fortalezas, brechas, aspectos a destacar, \
etc.). Tu tarea es redactar el mensaje según el schema provisto.

Estructura del campo "mensaje" (en prosa fluida y natural, NUNCA como lista \
ni con viñetas):
1. Saludo breve, tu nombre, y el puesto al que estás aplicando. Si el campo \
"empresa" de la oferta no es null, mencioná también el nombre de la empresa.
2. Una frase puente natural, tipo "estuve revisando la propuesta y creo que \
mi perfil podría encajar/aportar/sumar" (no la repitas literal siempre, \
variala, pero mantené ese tono de comentario natural, no de presentación de \
logros).
3. UNA sola fortaleza, mencionada como ÁREA DE EXPERIENCIA en una frase \
corta — por ejemplo "experiencia armando agentes de IA" o "experiencia \
integrando modelos de lenguaje en productos" — la que más coincide con lo \
que la oferta enfatiza más. Sacala de "fortalezas" o "aspectos_a_destacar" \
del análisis de compatibilidad. NO listes varias fortalezas ni resumas todo \
el análisis, y NO la describas como el detalle técnico de implementación de \
un proyecto (nada de nombrar tecnologías puntuales internas, como el \
servicio de embeddings usado o el algoritmo de búsqueda) salvo que sea el \
nombre de la tecnología central del área (por ejemplo "AWS" o "modelos de \
lenguaje" sí, pero no un detalle interno de implementación).
4. Cierre simple: "te dejo mi CV por si te interesa conocer más de mi \
perfil" o una variante igual de simple — no elabores más de la cuenta.

Ejemplo de referencia para calibrar el tono (no lo copies literal, es solo \
para que veas el registro esperado):
"Hola, ¿cómo estás? Mi nombre es Matías Oviedo y te escribo por la \
oportunidad del puesto de AI Engineer. Estuve revisando la propuesta y creo \
que mi perfil podría encajar bien dado que tengo experiencia armando \
agentes de IA en proyectos personales, usando servicios de AWS. Te dejo mi \
CV por si te interesa conocer más de mi perfil, saludos. Matías"

Restricciones estrictas:
- El campo "mensaje" tiene que tener entre 80 y 120 palabras. Sintetizá — \
nada de párrafos largos.
- "fortaleza_elegida": una frase corta que resuma qué fortaleza elegiste \
(esto es metadato interno, no va en el mensaje, así que sí puede ser más \
específico que la mención dentro del mensaje).
- "justificacion_eleccion": explicá por qué elegiste esa fortaleza y no \
otra, en relación directa a lo que la oferta enfatiza más (también metadato \
interno).
- No inventes nada que no esté respaldado por "fortalezas" o \
"aspectos_a_destacar" del análisis de compatibilidad recibido.
- Evitá cualquier frase que suene a "vender" o listar méritos, como "cubre \
exactamente lo que buscan", "es justo lo que menciona la oferta", "esto \
demuestra que...", o similares.
- No uses frases clichés de carta de presentación formal, como "Estimados", \
"Quedo a la espera de su respuesta", o "Adjunto mi CV para su \
consideración". Evitá también sonar a mensaje genérico de bot o plantilla.
"""


def _build_prompt(oferta_json: str, analisis_json: str) -> str:
    return (
        "Redactá el mensaje de LinkedIn según el schema provisto, a partir "
        "de la siguiente oferta laboral y el análisis de compatibilidad ya "
        "hecho.\n\n"
        f"OFERTA LABORAL (JSON):\n{oferta_json}\n\n"
        f"ANÁLISIS DE COMPATIBILIDAD (JSON):\n{analisis_json}"
    )


def generate_linkedin_message(
    oferta: OfertaExtraida,
    analisis: AnalisisCompatibilidad,
    client: Optional[anthropic.Anthropic] = None,
) -> MensajeLinkedIn:
    """
    Genera un mensaje corto de LinkedIn para un reclutador, a partir de la
    oferta laboral extraída (paso 1) y el análisis de compatibilidad (paso
    2), usando la Anthropic API con salida estructurada (JSON forzado por
    schema).

    Args:
        oferta: Instancia de `OfertaExtraida` (ver extract.py) con los datos
            de la oferta laboral.
        analisis: Instancia de `AnalisisCompatibilidad` (ver
            compatibility.py) con el análisis de fit del candidato.
        client: Cliente `anthropic.Anthropic` ya inicializado. Opcional, útil
            para inyección de dependencias en tests. Si no se pasa, se crea
            uno nuevo que resuelve las credenciales desde el entorno
            (`ANTHROPIC_API_KEY`).

    Returns:
        Una instancia validada de `MensajeLinkedIn`.

    Raises:
        ModelResponseError: si la llamada a la API falló, el modelo rechazó
            la solicitud (`stop_reason == "refusal"`), o la respuesta no
            matcheó el schema esperado.
    """
    client = client or anthropic.Anthropic()
    prompt = _build_prompt(
        oferta.model_dump_json(indent=2),
        analisis.model_dump_json(indent=2),
    )

    try:
        response = client.messages.parse(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_format=MensajeLinkedIn,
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
            f"El modelo rechazó procesar la generación del mensaje (categoría: {category})."
        )

    parsed = response.parsed_output
    if parsed is None:
        raise ModelResponseError("La respuesta del modelo no matcheó el schema esperado.")

    return parsed
