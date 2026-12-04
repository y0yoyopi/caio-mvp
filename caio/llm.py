"""Llamadas a Gemini: entrevista conversacional, transcripción, análisis y consolidación."""
import json
import time
from pathlib import Path

from google import genai
from google.genai import errors, types

from . import prompts
from .schemas import AnalisisEntrevista, MapaEmpresa

MIME_POR_EXTENSION = {
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",  # notas de voz de WhatsApp
    ".mp3": "audio/mp3",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
    ".webm": "audio/webm",
}


def modelos_disponibles(api_key: str) -> list[str]:
    """Modelos que esta key puede usar para generar contenido, ordenados con los Flash primero."""
    client = genai.Client(api_key=api_key)
    nombres = [
        m.name.removeprefix("models/")
        for m in client.models.list()
        if "generateContent" in (m.supported_actions or [])
    ]
    excluir = ("tts", "live", "image", "embedding", "audio", "omni", "translate", "banana")
    utiles = [n for n in nombres if not any(x in n for x in excluir)]

    def orden(n: str):
        # Flash estables primero (los más nuevos arriba), luego el resto
        es_flash = "flash" in n and "lite" not in n
        es_preview = "preview" in n or "exp" in n
        return (not es_flash, es_preview, [-ord(c) for c in n])

    return sorted(utiles or nombres, key=orden)


def mime_de(nombre_archivo: str) -> str:
    return MIME_POR_EXTENSION.get(Path(nombre_archivo).suffix.lower(), "audio/ogg")


class Caio:
    def __init__(self, api_key: str, modelo: str, respaldos: list[str] | None = None):
        # Desactivamos los reintentos internos del SDK: los manejamos en _generar para
        # poder saltar rápido a otro modelo cuando uno está saturado.
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1), timeout=90_000),
        )
        self.modelo = modelo
        self.respaldos = [m for m in (respaldos or []) if m != modelo]
        self.modelo_usado = modelo

    def _generar(self, contents, config):
        """Llama a Gemini con reintentos. Si el modelo está saturado (503) o sin cuota (429),
        reintenta con espera y luego pasa a los modelos de respaldo."""
        ultimo_error = None
        for modelo in [self.modelo, *self.respaldos]:
            for intento in range(2):
                try:
                    resp = self.client.models.generate_content(model=modelo, contents=contents, config=config)
                    self.modelo_usado = modelo
                    return resp
                except (errors.ServerError, errors.ClientError) as e:
                    if e.code not in (429, 500, 503, 504):
                        raise  # error real (key inválida, request mal formado): no tiene sentido reintentar
                    ultimo_error = e
                    time.sleep(2 * (intento + 1))
        raise ultimo_error

    # ---------- Entrevista conversacional ----------
    def siguiente_pregunta(self, historial: list[dict], empresa: str, nombre: str, rol: str) -> str:
        """historial: [{"rol": "agente"|"persona", "texto": "..."}]. Devuelve la siguiente pregunta."""
        contents = [
            types.Content(
                role="model" if m["rol"] == "agente" else "user",
                parts=[types.Part.from_text(text=m["texto"])],
            )
            for m in historial
        ]
        if not contents or contents[-1].role == "model":
            # Gemini necesita que el último turno sea del usuario
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text="(empieza la entrevista)")]))
        resp = self._generar(
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=prompts.ENTREVISTADOR.format(empresa=empresa, nombre=nombre, rol=rol),
                temperature=0.7,
            ),
        )
        return resp.text.strip()

    # ---------- Audio ----------
    def transcribir(self, audio: bytes, mime_type: str) -> str:
        resp = self._generar(
            contents=[types.Part.from_bytes(data=audio, mime_type=mime_type), prompts.TRANSCRIBIR],
            config=types.GenerateContentConfig(temperature=0.0),
        )
        return resp.text.strip()

    # ---------- Análisis ----------
    def analizar(self, transcripcion: str, empresa: str, sector: str) -> AnalisisEntrevista:
        resp = self._generar(
            contents=prompts.ANALIZAR.format(empresa=empresa, sector=sector, transcripcion=transcripcion),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AnalisisEntrevista,
                temperature=0.2,
            ),
        )
        return _parsear(resp, AnalisisEntrevista)

    def consolidar(self, analisis: list[AnalisisEntrevista], empresa: str, sector: str) -> MapaEmpresa:
        analisis_json = json.dumps([a.model_dump() for a in analisis], ensure_ascii=False, indent=1)
        resp = self._generar(
            contents=prompts.CONSOLIDAR.format(
                empresa=empresa, sector=sector, n=len(analisis), analisis_json=analisis_json
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=MapaEmpresa,
                temperature=0.2,
            ),
        )
        return _parsear(resp, MapaEmpresa)


def _parsear(resp, modelo_pydantic):
    if getattr(resp, "parsed", None) is not None:
        return resp.parsed
    return modelo_pydantic.model_validate_json(resp.text)
