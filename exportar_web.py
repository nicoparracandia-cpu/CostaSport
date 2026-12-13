"""
exportar_web.py — Costa Sport
-----------------------------
Publica la escalerilla en la landing (landing/index.html) sin Streamlit.

    .venv/bin/python exportar_web.py --whatsapp chat.txt   # lo habitual
    .venv/bin/python exportar_web.py                       # solo revisa la bandeja y publica
    .venv/bin/python exportar_web.py --solo-publicar

Flujo:
  0. (--whatsapp) Lee el chat exportado del grupo. Los socios mandan su
     resultado desde la página, que escribe el mensaje en un formato fijo;
     esos y los escritos a mano pasan a la bandeja `resultados_forms`.
  1. Lee la bandeja y busca el partido pendiente de cada resultado.
  2. Te muestra cada resultado y pregunta si aplicarlo. Los aprobados se
     registran en el historial con la misma lógica de la app y quedan
     marcados como procesados.
  3. Calcula ranking, fecha actual y torneo activo y los incrusta en la
     página. Después solo hay que subir landing/index.html.

Usa la clave privada de .streamlit/secrets.toml: nunca va a la página.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import tomllib
import unicodedata
from datetime import datetime
from pathlib import Path

from supabase import create_client

from resultados import (
    calcular_ranking,
    registrar_resultado,
    validar_sets,
    formatear_marcador,
)

RAIZ = Path(__file__).parent
PAGINA = RAIZ / "landing" / "index.html"
HISTORIAL_ID = 1
MARCA_DATOS = re.compile(
    r'(<script id="datos-escalerilla" type="application/json">)(.*?)(</script>)', re.S
)
NOMBRES_FASE = {
    "sesentaicuatroavos": "64avos", "treintaidosavos": "32avos",
    "dieciseisavos": "16avos", "octavos": "Octavos", "cuartos": "Cuartos",
    "semifinal": "Semifinal", "final": "Final",
}
ORDEN_FASE = list(NOMBRES_FASE)


def _norm(s: str) -> str:
    return unicodedata.normalize("NFD", (s or "").lower()).encode("ascii", "ignore").decode().strip()


def conectar():
    secretos = tomllib.load(open(RAIZ / ".streamlit" / "secrets.toml", "rb"))
    return create_client(secretos["SUPABASE_URL"], secretos["SUPABASE_KEY"])


def cargar_historial(sb) -> dict:
    resp = sb.table("historial").select("data").eq("id", HISTORIAL_ID).execute()
    return json.loads(resp.data[0]["data"]) if resp.data else {}


def guardar_historial(sb, historial: dict) -> None:
    sb.table("historial").upsert(
        {"id": HISTORIAL_ID, "data": json.dumps(historial, ensure_ascii=False)},
        on_conflict="id",
    ).execute()


# ---------------------------------------------------------------------------
#  1-2. Bandeja de resultados
# ---------------------------------------------------------------------------
def parsear_marcador(marcador: str) -> list[tuple[int, int]] | str | None:
    """'6-3, 4-6, 10-8' -> [(6,3),(4,6),(10,8)] desde quien reporta.
    'WO' -> 'wo' (quien reporta gana por W.O.)."""
    if re.search(r"\bw\.?\s*o\b", marcador or "", re.I):
        return "wo"
    sets = [(int(a), int(b)) for a, b in re.findall(r"(\d{1,2})\s*-\s*(\d{1,2})", marcador or "")]
    return sets or None


def buscar_partido(historial: dict, reporta: str, rival: str, partido_id: str | None):
    pendientes = [p for p in historial.get("partidos", []) if p["resultado"] is None]
    if partido_id:
        p = next((p for p in pendientes if p["id"] == partido_id), None)
        if p:
            return p
    par = {_norm(reporta), _norm(rival)}
    candidatos = [
        p for p in pendientes
        if {_norm(p["jugador_1"]["Jugador"]), _norm(p["jugador_2"]["Jugador"])} == par
    ]
    # Si hay más de uno, el más antiguo: es el que debe jugarse primero.
    return candidatos[0] if candidatos else None


RE_MENSAJE_WEB = re.compile(
    r"Resultado escalerilla:\s*(?P<reporta>.+?)\s+vs\s+(?P<rival>.+?)\s+·\s+(?P<marcador>.+?)"
    r"(?:\s+·\s+ref\s+(?P<ref>p_\d+))?\s*$"
)


def importar_chat(sb, historial: dict, ruta: str) -> int:
    """Lee un chat exportado de WhatsApp (.txt, sin archivos) y deja en la bandeja
    los resultados de partidos que siguen pendientes.
    - Mensajes de la página ('🎾 Resultado escalerilla: ...'): se leen exactos.
    - Mensajes escritos a mano: autor = quien reporta, rival y marcador se deducen
      con la misma lógica que la pestaña WhatsApp de la app."""
    from importar_whatsapp import parsear_chat, extraer_marcador, match_jugador, normalizar_autor

    texto = Path(ruta).read_text(encoding="utf-8", errors="replace")
    jugadores = [j["nombre"] for j in sb.table("jugadores").select("nombre").execute().data]
    ya = {
        (_norm(f["reporta"]), _norm(f["rival"]), (f["marcador"] or "").replace(" ", ""))
        for f in sb.table("resultados_forms").select("reporta, rival, marcador").execute().data
    }

    nuevos, sin_partido = [], 0
    for m in parsear_chat(texto):
        web = RE_MENSAJE_WEB.search(m["mensaje"])
        if web:
            reporta, rival, ref = web["reporta"], web["rival"], web["ref"]
            marcador = "WO" if re.search(r"\bw\.?\s*o\b", web["marcador"], re.I) else web["marcador"]
        else:
            marcador = extraer_marcador(m["mensaje"])
            if not marcador:
                continue
            reporta = normalizar_autor(m["autor"], jugadores)
            rival = match_jugador(m["mensaje"], jugadores, excluir=reporta)
            ref = None
            if not rival:
                continue
        # Solo partidos que aún no tienen resultado: así el chat completo se puede
        # importar una y otra vez sin duplicar lo ya cargado.
        if buscar_partido(historial, reporta, rival, ref) is None:
            sin_partido += 1
            continue
        clave = (_norm(reporta), _norm(rival), marcador.replace(" ", ""))
        if clave in ya:
            continue
        ya.add(clave)
        nuevos.append({"jornada": ref, "reporta": reporta, "rival": rival,
                       "marcador": marcador, "procesado": False})

    if nuevos:
        sb.table("resultados_forms").insert(nuevos).execute()
    print(f"Chat leído: {len(nuevos)} resultado(s) nuevo(s) a la bandeja"
          f" · {sin_partido} mensaje(s) con marcador ignorados (sin partido pendiente).")
    return len(nuevos)


def revisar_bandeja(sb, historial: dict, aprobar_todo: bool) -> int:
    filas = (
        sb.table("resultados_forms").select("*").eq("procesado", False).order("id").execute().data
    )
    if not filas:
        print("Bandeja vacía: no hay resultados nuevos.")
        return 0

    print(f"\n{len(filas)} resultado(s) en la bandeja:\n")
    aplicados = 0
    for f in filas:
        partido = buscar_partido(historial, f["reporta"], f["rival"], f.get("jornada"))
        cabecera = f"#{f['id']}  {f['reporta']} vs {f['rival']}  ·  {f['marcador']}"
        if partido is None:
            print(f"  ✗ {cabecera}\n    No hay partido pendiente entre ellos. Queda en la bandeja.")
            continue

        j1 = partido["jugador_1"]["Jugador"]
        reporta_es_j1 = _norm(f["reporta"]) == _norm(j1)
        marcador = parsear_marcador(f["marcador"])

        if marcador == "wo":
            tipo, sets = ("wo_j1" if reporta_es_j1 else "wo_j2"), None
        elif marcador:
            tipo = "normal"
            sets = [
                {"games_1": a, "games_2": b} if reporta_es_j1 else {"games_1": b, "games_2": a}
                for a, b in marcador
            ]
            errores = validar_sets(sets)
            if errores:
                print(f"  ✗ {cabecera}\n    Marcador inválido: {' '.join(errores)} Queda en la bandeja.")
                continue
        else:
            print(f"  ✗ {cabecera}\n    No se entiende el marcador. Queda en la bandeja.")
            continue

        print(f"  • {cabecera}\n    Partido {partido['id']} · {partido['tipo']} {partido['bloque']}")
        if not aprobar_todo:
            resp = input("    ¿Aplicar? [s = sí / n = descartar / Enter = dejar en bandeja] ").strip().lower()
            if resp == "n":
                sb.table("resultados_forms").update({"procesado": True}).eq("id", f["id"]).execute()
                print("    Descartado.")
                continue
            if resp != "s":
                continue

        registrar_resultado(historial, partido["id"], tipo, sets=sets,
                            nota_wo="Reportado desde la web" if tipo != "normal" else None)
        sb.table("resultados_forms").update({"procesado": True}).eq("id", f["id"]).execute()
        print(f"    ✓ Aplicado: {formatear_marcador(partido['resultado'])}")
        aplicados += 1

    if aplicados:
        guardar_historial(sb, historial)
        print(f"\n{aplicados} resultado(s) guardado(s) en el historial.")
    return aplicados


# ---------------------------------------------------------------------------
#  3. Datos para la página
# ---------------------------------------------------------------------------
def datos_ranking(sb, historial: dict) -> list[dict]:
    # Igual que la pestaña Ranking de la app: todos los jugadores, activos e inactivos.
    base = [
        {"Ranking": j["ranking"], "Jugador": j["nombre"],
         "performance": j.get("performance") or 0, "puntos_base": j.get("puntos_base") or 0}
        for j in sb.table("jugadores").select("nombre, ranking, performance, puntos_base")
        .order("ranking").execute().data
    ]
    df = calcular_ranking(historial, base)
    return [
        {"pos": int(r["Pos."]), "nombre": r["Jugador"], "pj": int(r["PJ"]),
         "g": int(r["G"]), "p": int(r["P"]), "pts": int(r["Puntos"])}
        for _, r in df.iterrows() if r["PJ"] > 0 or r["Puntos"] > 0
    ]


def datos_fecha(historial: dict) -> dict:
    partidos = historial.get("partidos", [])
    if not partidos:
        return {"generada": None, "partidos": []}
    ultima = max(p["fecha_generado"] for p in partidos)
    salida = []
    for p in partidos:
        if p["fecha_generado"] != ultima:
            continue
        res = p["resultado"]
        salida.append({
            "id": p["id"], "tipo": p["tipo"], "bloque": p["bloque"],
            "ronda": p.get("ronda_bloque"), "ciclo": p.get("ciclo_bloque"),
            "j1": p["jugador_1"]["Jugador"], "j2": p["jugador_2"]["Jugador"],
            "estado": "pendiente" if res is None else res["tipo"],
            "ganador": res.get("ganador") if res else None,
            # Sin la nota del W.O.: puede traer detalles que no son para publicar.
            "marcador": ("W.O." if res["tipo"] == "wo" else formatear_marcador(res))
                        if res and res["tipo"] != "no_jugado" else None,
        })
    return {"generada": ultima, "partidos": salida}


def datos_torneo(sb) -> dict | None:
    activo = sb.table("torneos").select("id, nombre, tipo, formato").eq("estado", "activo").execute().data
    if not activo:
        return None
    t = activo[0]
    participantes = {
        p["id"]: p for p in
        sb.table("torneo_participantes").select("id, jugador1_nombre, jugador2_nombre, seed")
        .eq("torneo_id", t["id"]).execute().data
    }

    def nombre(pid):
        p = participantes.get(pid)
        if not p:
            return None
        n = p["jugador1_nombre"]
        if t["tipo"] == "dobles" and p.get("jugador2_nombre"):
            n += " / " + p["jugador2_nombre"]
        return n

    partidos = (
        sb.table("torneo_partidos").select("fase, grupo, orden, participante1_id, participante2_id, ganador_id, resultado")
        .eq("torneo_id", t["id"]).order("orden").execute().data
    )
    fases = {}
    for p in partidos:
        sets = (p.get("resultado") or {}).get("sets") or []
        fases.setdefault(p["fase"], []).append({
            "j1": nombre(p["participante1_id"]), "j2": nombre(p["participante2_id"]),
            "s1": (participantes.get(p["participante1_id"]) or {}).get("seed") or 0,
            "s2": (participantes.get(p["participante2_id"]) or {}).get("seed") or 0,
            "ganador": nombre(p["ganador_id"]),
            "marcador": " ".join(f"{s['games_1']}-{s['games_2']}" for s in sets) or None,
        })
    orden = sorted(fases, key=lambda f: ORDEN_FASE.index(f) if f in ORDEN_FASE else -1)
    return {
        "nombre": t["nombre"], "tipo": t["tipo"], "formato": t["formato"],
        "fases": [{"clave": f, "nombre": NOMBRES_FASE.get(f, f.replace("_", " ").title()),
                   "partidos": fases[f]} for f in orden],
    }


def incrustar_imagenes(html: str) -> str:
    """Mete las fotos de landing/img dentro del HTML, así la página funciona
    como un solo archivo. Las URLs absolutas (og:image) no se tocan."""
    def reemplazar(m):
        ruta = PAGINA.parent / "img" / m.group(2)
        if not ruta.exists():
            return m.group(0)
        mime = "image/png" if ruta.suffix == ".png" else "image/jpeg"
        return f'{m.group(1)}="data:{mime};base64,{base64.b64encode(ruta.read_bytes()).decode()}"'
    return re.sub(r'\b(src|href)="img/([^"]+)"', reemplazar, html)


def publicar(sb, historial: dict) -> None:
    activos = sb.table("jugadores").select("nombre").eq("activo", True).order("nombre").execute().data
    datos = {
        "actualizado": datetime.now().isoformat(timespec="minutes"),
        "activos": [j["nombre"] for j in activos],
        "ranking": datos_ranking(sb, historial),
        "fecha": datos_fecha(historial),
        "torneo": datos_torneo(sb),
    }
    html = PAGINA.read_text(encoding="utf-8")
    if not MARCA_DATOS.search(html):
        sys.exit(f"No encontré el bloque de datos en {PAGINA}.")
    # Evita que un nombre con '</' cierre el <script> antes de tiempo.
    contenido = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    html = MARCA_DATOS.sub(lambda m: m.group(1) + contenido + m.group(3), html, count=1)
    html = incrustar_imagenes(html)
    PAGINA.write_text(html, encoding="utf-8")
    pend = sum(1 for p in datos["fecha"]["partidos"] if p["estado"] == "pendiente")
    print(f"\nPágina actualizada: {PAGINA}")
    print(f"  Ranking: {len(datos['ranking'])} jugadores · Fecha: {len(datos['fecha']['partidos'])} partidos "
          f"({pend} pendientes) · Torneo: {datos['torneo']['nombre'] if datos['torneo'] else 'ninguno'}")
    print("  Sube landing/index.html a tu hosting para que se vea el cambio.")


def main():
    ap = argparse.ArgumentParser(description="Publica la escalerilla en la landing.")
    ap.add_argument("--solo-publicar", action="store_true", help="no revisa la bandeja")
    ap.add_argument("--aprobar-todo", action="store_true", help="aplica sin preguntar los resultados válidos")
    ap.add_argument("--whatsapp", metavar="CHAT.txt", help="chat exportado del grupo: sus resultados pasan a la bandeja")
    args = ap.parse_args()

    sb = conectar()
    historial = cargar_historial(sb)
    if args.whatsapp:
        importar_chat(sb, historial, args.whatsapp)
    if not args.solo_publicar:
        revisar_bandeja(sb, historial, args.aprobar_todo)
    publicar(sb, historial)


if __name__ == "__main__":
    main()
