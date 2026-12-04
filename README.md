# Caio — un Chief AI Officer para empresas medianas

[![Abrir demo](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://caio-mvpgit.streamlit.app)

**Problema.** Toda empresa mediana en LatAm sabe que "tiene que usar IA", pero no sabe dónde. Una consultora cobra caro y tarda meses en el diagnóstico, y preguntarle al equipo no sirve: son expertos en su trabajo, no en IA.

**Idea.** Un agente que **entrevista a la gente de la empresa** (por voz o texto, como en WhatsApp), entiende qué tareas hacen, cuánto tiempo les toman y qué les frustra, y entrega un **mapa priorizado de oportunidades de IA** con impacto en horas y un piloto de 2 semanas para cada una.


## Qué hace este MVP

1. **Entrevista con Caio.** El agente hace la entrevista pregunta por pregunta. El trabajador responde con una nota de voz o por texto. El agente repregunta sobre frecuencia, tiempo, herramientas y frustraciones. Explica desde el inicio que el objetivo es quitar tareas aburridas, no recortar puestos.
2. **Notas de voz.** También se pueden subir audios de WhatsApp (`.opus`/`.ogg`), `.m4a`, `.mp3`, o pegar transcripciones. Caio transcribe y extrae cada tarea de forma estructurada: horas por semana, herramientas, dolor, potencial de IA (1–5), complejidad (1–5) y una cita textual que la respalda.
3. **Mapa de IA.** Cruza todas las entrevistas y agrupa tareas parecidas de distintas personas. Si tres áreas copian datos de PDFs a Excel, eso es **una** oportunidad. Después las prioriza por *horas recuperables ÷ complejidad*, marca los *quick wins* y señala los riesgos de adopción. El reporte se puede exportar.

Incluye 5 entrevistas de ejemplo de una distribuidora ficticia de 250 empleados (contabilidad, atención al cliente, almacén, RR.HH., ventas).

## Cómo correrlo

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="tu_key"   # o pégala en la barra lateral; se saca gratis en aistudio.google.com
streamlit run app.py
```

## Arquitectura

```
Nota de voz / chat ──► Gemini (transcripción multimodal)
                         │
                         ▼
          Análisis por entrevista (salida JSON con esquema Pydantic)
                         │
                         ▼
     Consolidación entre entrevistas (agrupar + sumar horas)
                         │
                         ▼
   Priorización (horas recuperables / complejidad) ──► Mapa + reporte
```

- `caio/prompts.py`: prompts del entrevistador, del analista y del consolidador.
- `caio/schemas.py`: esquemas de salida estructurada (Tarea, AnalisisEntrevista, Oportunidad, MapaEmpresa).
- `caio/llm.py`: llamadas a Gemini.
- `caio/scoring.py`: fórmula de priorización.
![description](img/img0.png)
![description](img/img1.png)
![description](img/img2.png)
![description](img/img3.png)


## Siguientes pasos

- **WhatsApp real** (WhatsApp Business API): entrevistas asíncronas a 50 personas en una semana, sin talleres.
- **Mapa de procesos por industria**: cada empresa diagnosticada mejora el diagnóstico de la siguiente. Ese mapa es la ventaja que se acumula.
- **Productizar las automatizaciones más repetidas** (lectura de facturas, bot de "¿dónde está mi pedido?", consultas de RR.HH.), para no terminar siendo una consultoría.
- **Privacidad**: anonimizar en origen, NDA, datos en la región y borrado bajo solicitud.
- **Validación**: entrevistar a 20 empleados de una empresa real en 2 semanas y lograr que pague por implementar 1 flujo.

---
Aaron Rojas Durand - Ciencias de la Computación, UTEC
