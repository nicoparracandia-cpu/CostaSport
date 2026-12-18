# CLAUDE.md — Costa Sport (Escalerilla)

## Qué es el proyecto

App **Streamlit (Python 3)** de la escalerilla de tenis de Costa Sport Tennis Club: genera
emparejamientos por categoría, carga resultados, lleva el ranking de la temporada y arma torneos
con llaves. Repo remoto: `nicoparracandia-cpu/CostaSport`.

| Archivo | Rol |
|---|---|
| `app.py` (~2.000 líneas) | Toda la UI Streamlit, en pestañas (`st.tabs`): Generar Ronda, Cargar Resultados, Ranking, Descargar historial, Perfiles, Torneos, Jugadores, WhatsApp |
| `db.py` | Acceso a Supabase (jugadores e historial) |
| `pairing.py`, `emparejador.py` | Emparejamiento de la escalerilla |
| `resultados.py` | Puntaje y resultados |
| `torneos.py`, `bracket.py`, `bracket_pdf.py` | Torneos, llaves y PDF de la llave |
| `historial_export.py` | Exportación del historial |
| `importar_whatsapp.py` | Importa resultados desde un export de WhatsApp (.txt) |
| `exportar_web.py` | Publica la escalerilla en `landing/index.html` (HTML estático, sin Streamlit) |
| `diagnostico_ranking.py` | Script de diagnóstico del ranking (consola) |

## Cómo se ejecuta

```bash
pip install -r requirements.txt
streamlit run app.py
```

Secrets de Supabase en `.streamlit/secrets.toml` (está en `.gitignore`; no subirlo).

## Validación antes de entregar un cambio

No hay tests automáticos.

1. Compilación: `python -m py_compile <archivos .py tocados>`
2. Humo de la app con `streamlit.testing.v1.AppTest.from_file("app.py").run()`, con 0 excepciones.
   Sin secrets de Supabase puede fallar al leer datos: en ese caso, decirlo.
3. Si se toca `exportar_web.py` o `landing/`, abrir `landing/index.html` en el navegador y revisarlo.

## Reglas de trabajo

- Todo cambio va en rama `fix/*` o `feat/*`, nunca directo a `main`.
- Lógica (emparejamiento, puntaje, llaves) en los módulos; `app.py` solo orquesta la UI.
- No subir datos personales de jugadores (listas, teléfonos, exports de WhatsApp) ni credenciales.
- Textos de la app y comentarios en español.
- Commits con prefijo `fix(...)` / `feat(...)`, en español.

## Forma de trabajo: supervisor

- **Trabajos grandes** (varios archivos, varios pasos o más de una tarea): usar la skill
  `repartir`. Claude coordina (plan, encargos, revisión) y los agentes hacen las partes:
  `Explore` lee, `escritor` ejecuta y `vigilador` revisa.
- **Los agentes no ven esta conversación.** Cada encargo lleva todo lo que necesitan: el
  pedido del usuario con sus palabras, el plan aprobado, los archivos y ubicaciones exactas
  (`ruta:línea`), las decisiones ya tomadas, cómo validar y qué no tocar.
- **Cierre "Aprendí":** cada encargo termina pidiendo al agente que cierre con una sección
  "Aprendí" de máximo tres líneas.
- **APRENDIZAJES.md:** con eso, Claude anota solo lo que sirva para la próxima vez:
  decisiones, correcciones del usuario y errores que no hay que repetir. Una línea por
  aprendizaje, sin repetir lo que ya dice este archivo.
- **Límite:** si APRENDIZAJES.md pasa de una página (~50 líneas), Claude le propone al
  usuario qué quitar antes de seguir agregando.

@APRENDIZAJES.md
