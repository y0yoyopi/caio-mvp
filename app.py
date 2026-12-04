"""Caio — MVP de un "Chief AI Officer" que entrevista a la gente de una empresa
y entrega un mapa priorizado de dónde aplicar IA.

Ejecutar:  streamlit run app.py
"""
import json
import os
from pathlib import Path

import altair as alt
import streamlit as st

from caio.llm import Caio, mime_de, modelos_disponibles
from caio.schemas import AnalisisEntrevista
from caio.scoring import tabla_oportunidades

st.set_page_config(page_title="Caio · Chief AI Officer", page_icon="🧭", layout="wide")

# ------------------------------------------------------------------ estado
ss = st.session_state
ss.setdefault("entrevistas", [])  # [{nombre, rol, fuente, transcripcion, analisis: dict|None}]
ss.setdefault("chat", [])  # [{"rol": "agente"|"persona", "texto": str}]
ss.setdefault("chat_meta", None)  # {"nombre", "rol"}
ss.setdefault("audio_key", 0)
ss.setdefault("mapa", None)


def _api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "")


@st.cache_data(ttl=3600, show_spinner=False)
def _modelos(api_key: str) -> list[str]:
    return modelos_disponibles(api_key)


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.title("🧭 Caio")
    st.caption("Tu Chief AI Officer: entrevista a tu equipo y te dice dónde aplicar IA primero.")

    api_key = _api_key() or st.text_input("Gemini API key", type="password", help="aistudio.google.com → Get API key")
    modelo, modelos = None, []
    if api_key:
        try:
            modelos = _modelos(api_key)
            modelo = st.selectbox("Modelo", modelos, help="Modelos disponibles para tu key")
        except Exception as e:
            st.error(f"No pude listar modelos: {e}")
            modelo = st.text_input("Modelo (escríbelo a mano)", value="gemini-2.5-flash")
    empresa = st.text_input("Empresa", value="Mi empresa")
    sector = st.text_input("Sector / tamaño", value="Empresa mediana en Perú")

    st.divider()
    if st.button("Cargar entrevistas de ejemplo", width="stretch"):
        demo = json.loads(Path(__file__).with_name("demo").joinpath("entrevistas_demo.json").read_text("utf-8"))
        ss.entrevistas = [
            {**e, "fuente": "demo (texto)", "analisis": None} for e in demo["entrevistas"]
        ]
        ss.mapa = None
        st.info(f"Empresa ficticia: {demo['empresa']}. Cambia 'Empresa' arriba si quieres.")

    analizadas = sum(e["analisis"] is not None for e in ss.entrevistas)
    st.metric("Entrevistas", len(ss.entrevistas), help="Analizadas / total")
    st.caption(f"{analizadas} analizadas")
    if st.button("Reiniciar todo", width="stretch"):
        for k in ("entrevistas", "chat", "chat_meta", "mapa"):
            ss.pop(k, None)
        st.rerun()

if not api_key:
    st.warning("Ingresa tu Gemini API key en la barra lateral para empezar.")
    st.stop()
if not modelo:
    st.warning("No encontré modelos disponibles para tu key. Revisa que la key sea de Google AI Studio.")
    st.stop()

class _ConManejoDeErrores:
    """Envuelve a Caio: si Gemini falla, muestra un mensaje claro y detiene esta ejecución
    sin perder lo que ya está en session_state."""

    def __init__(self, c):
        self._c = c

    def __getattr__(self, nombre):
        f = getattr(self._c, nombre)
        if not callable(f):
            return f

        def envuelta(*a, **k):
            try:
                return f(*a, **k)
            except Exception as e:
                codigo = getattr(e, "code", None)
                if codigo in (429, 500, 503, 504):
                    st.error(
                        f"Gemini está saturado ahora mismo (error {codigo}), incluso en los modelos de respaldo. "
                        "Lo avanzado se guardó: espera 1–2 minutos o elige otro modelo en la barra lateral, y vuelve a intentar."
                    )
                else:
                    st.error(f"Error de Gemini: {e}")
                st.stop()

        return envuelta


caio = _ConManejoDeErrores(Caio(api_key=api_key, modelo=modelo, respaldos=modelos[:6]))


def analizar_pendientes():
    pendientes = [e for e in ss.entrevistas if e["analisis"] is None]
    barra = st.progress(0.0, text=f"Analizando {len(pendientes)} entrevistas…")
    for i, e in enumerate(pendientes, 1):
        e["analisis"] = caio.analizar(e["transcripcion"], empresa, sector).model_dump()
        barra.progress(i / len(pendientes), text=f"Analizada: {e['rol']}")
    barra.empty()
    ss.mapa = None


tab_chat, tab_audio, tab_mapa = st.tabs(["🎙️ Entrevista con Caio", "📁 Notas de voz y entrevistas", "🗺️ Mapa de IA"])

# ------------------------------------------------------------------ 1. entrevista conversacional
with tab_chat:
    st.subheader("Entrevista guiada")
    st.caption(
        "Caio entrevista a un trabajador, por texto o voz. Pregunta qué hace, cuánto tiempo le toma "
        "y qué le frustra. Así funcionaría por WhatsApp."
    )

    if ss.chat_meta is None:
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre del entrevistado", value="Ana")
        rol = c2.text_input("Puesto", value="Asistente administrativa")
        if st.button("Iniciar entrevista", type="primary"):
            ss.chat_meta = {"nombre": nombre, "rol": rol}
            ss.chat = [{"rol": "agente", "texto": caio.siguiente_pregunta([], empresa, nombre, rol)}]
            st.rerun()
    else:
        meta = ss.chat_meta
        for m in ss.chat:
            with st.chat_message("assistant" if m["rol"] == "agente" else "user"):
                st.write(m["texto"])

        if ss.chat and ss.chat[-1]["rol"] == "persona":
            if st.button("🔄 Reintentar siguiente pregunta"):
                ss.chat.append(
                    {"rol": "agente", "texto": caio.siguiente_pregunta(ss.chat, empresa, meta["nombre"], meta["rol"])}
                )
                st.rerun()

        respuesta = None
        audio = st.audio_input("Responde con una nota de voz", key=f"audio_{ss.audio_key}")
        if audio is not None:
            with st.spinner("Transcribiendo…"):
                respuesta = caio.transcribir(audio.getvalue(), audio.type or "audio/wav")
            ss.audio_key += 1  # limpia el grabador para el siguiente turno
        texto = st.chat_input("…o escribe tu respuesta")
        if texto:
            respuesta = texto

        if respuesta:
            ss.chat.append({"rol": "persona", "texto": respuesta})
            with st.spinner("Caio está pensando…"):
                ss.chat.append(
                    {"rol": "agente", "texto": caio.siguiente_pregunta(ss.chat, empresa, meta["nombre"], meta["rol"])}
                )
            st.rerun()

        c1, c2 = st.columns(2)
        if c1.button("✅ Terminar y analizar", type="primary", disabled=len(ss.chat) < 3):
            transcripcion = "\n".join(
                f"{'Entrevistador' if m['rol'] == 'agente' else meta['rol']}: {m['texto']}" for m in ss.chat
            )
            with st.spinner("Analizando entrevista…"):
                analisis = caio.analizar(transcripcion, empresa, sector)
            ss.entrevistas.append(
                {**meta, "fuente": "entrevista con Caio", "transcripcion": transcripcion, "analisis": analisis.model_dump()}
            )
            ss.chat, ss.chat_meta, ss.mapa = [], None, None
            st.success("Entrevista analizada. Mírala en la pestaña 'Notas de voz y entrevistas'.")
        if c2.button("Descartar"):
            ss.chat, ss.chat_meta = [], None
            st.rerun()

# ------------------------------------------------------------------ 2. subir notas de voz / transcripciones
with tab_audio:
    st.subheader("Agregar entrevistas")
    st.caption("Sube notas de voz (WhatsApp .opus/.ogg, .m4a, .mp3, .wav) o pega una transcripción.")
    with st.form("nueva", clear_on_submit=True):
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre o alias")
        rol = c2.text_input("Puesto")
        archivo = st.file_uploader("Nota de voz", type=["ogg", "opus", "m4a", "mp3", "wav", "aac", "webm"])
        texto = st.text_area("…o transcripción", height=120)
        if st.form_submit_button("Agregar y analizar", type="primary"):
            if not rol or (archivo is None and not texto.strip()):
                st.error("Pon el puesto y un audio o una transcripción.")
            else:
                with st.spinner("Procesando…"):
                    if archivo is not None:
                        texto = caio.transcribir(archivo.getvalue(), mime_de(archivo.name))
                    analisis = caio.analizar(texto, empresa, sector)
                ss.entrevistas.append(
                    {
                        "nombre": nombre or rol,
                        "rol": rol,
                        "fuente": "nota de voz" if archivo else "texto",
                        "transcripcion": texto,
                        "analisis": analisis.model_dump(),
                    }
                )
                ss.mapa = None

    if any(e["analisis"] is None for e in ss.entrevistas):
        if st.button("Analizar entrevistas pendientes", type="primary"):
            analizar_pendientes()
            st.rerun()

    for e in ss.entrevistas:
        estado = "✅" if e["analisis"] else "⏳"
        with st.expander(f"{estado} {e['rol']} — {e['nombre']} ({e['fuente']})"):
            if e["analisis"]:
                a = AnalisisEntrevista.model_validate(e["analisis"])
                st.write(f"**Área:** {a.area}. {a.resumen}")
                st.dataframe(
                    [
                        {
                            "Tarea": t.nombre,
                            "Frecuencia": t.frecuencia,
                            "h/semana": t.horas_semana,
                            "Herramientas": ", ".join(t.herramientas),
                            "Potencial IA": t.potencial_ia,
                            "Complejidad": t.complejidad,
                            "Solución sugerida": t.solucion_sugerida,
                        }
                        for t in a.tareas
                    ],
                    width="stretch",
                    hide_index=True,
                )
                if a.preocupaciones:
                    st.warning("Preocupaciones: " + "; ".join(a.preocupaciones))
            with st.popover("Ver transcripción"):
                st.write(e["transcripcion"])

# ------------------------------------------------------------------ 3. mapa priorizado
with tab_mapa:
    st.subheader(f"Mapa de oportunidades de IA · {empresa}")
    listas = [AnalisisEntrevista.model_validate(e["analisis"]) for e in ss.entrevistas if e["analisis"]]
    if len(listas) < 2:
        st.info("Necesitas al menos 2 entrevistas analizadas. Prueba con 'Cargar entrevistas de ejemplo'.")
    else:
        if st.button(f"Generar mapa con {len(listas)} entrevistas", type="primary"):
            with st.spinner("Cruzando entrevistas y priorizando…"):
                ss.mapa = caio.consolidar(listas, empresa, sector).model_dump()

    if ss.mapa:
        from caio.schemas import MapaEmpresa

        mapa = MapaEmpresa.model_validate(ss.mapa)
        df = tabla_oportunidades(mapa)

        st.info(mapa.resumen_ejecutivo)
        c1, c2, c3 = st.columns(3)
        c1.metric("Oportunidades", len(df))
        c2.metric("Horas/mes recuperables", f"{df['Horas/mes recuperables'].sum():,.0f}")
        c3.metric("Quick wins", int(df["Quick win"].sum()))

        grafico = (
            alt.Chart(df.reset_index(names="#"))
            .mark_circle(opacity=0.8)
            .encode(
                x=alt.X("Complejidad:Q", scale=alt.Scale(domain=[0.5, 5.5]), title="Complejidad (esfuerzo)"),
                y=alt.Y("Horas/mes recuperables:Q", title="Horas/mes recuperables (impacto)"),
                size=alt.Size("Roles:Q", legend=None, scale=alt.Scale(range=[150, 1200])),
                color=alt.Color("Quick win:N", scale=alt.Scale(domain=[True, False], range=["#16a34a", "#64748b"])),
                tooltip=["Oportunidad", "Áreas", "Horas/mes recuperables", "Complejidad", "Primer paso"],
            )
            .properties(height=360)
        )
        etiquetas = grafico.mark_text(dy=-14, fontSize=11).encode(text="#:N", size=alt.value(11))
        st.altair_chart(grafico + etiquetas, width="stretch")
        st.caption("Arriba a la izquierda = mucho impacto, poco esfuerzo: por ahí empezar.")

        st.dataframe(df, width="stretch")

        for i, o in enumerate(mapa.oportunidades, 1):
            with st.expander(f"{o.titulo}"):
                st.write(o.descripcion)
                st.write(f"**Solución:** {o.solucion}")
                st.write(f"**Piloto de 2 semanas:** {o.primer_paso}")
                st.caption("Roles: " + ", ".join(o.roles_afectados))

        if mapa.riesgos_adopcion:
            st.warning("**Riesgos de adopción:**\n\n" + "\n".join(f"- {r}" for r in mapa.riesgos_adopcion))

        md = [f"# Mapa de oportunidades de IA — {empresa}\n", mapa.resumen_ejecutivo, "\n## Priorización\n", df.to_markdown()]
        for o in mapa.oportunidades:
            md += [f"\n### {o.titulo}\n", o.descripcion, f"\n- **Solución:** {o.solucion}", f"- **Primer paso:** {o.primer_paso}"]
        st.download_button("Descargar reporte (.md)", "\n".join(md), file_name="mapa_ia.md")
