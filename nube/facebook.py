"""Facebook: publica en la pagina los Reels que ya salieron en Instagram (11 dic 2026).

- Va despues de Instagram y aparte: si Facebook falla, Instagram y YouTube no se enteran.
- Se manda el video original: queda en el release como fb-<asset> (ciclo.borrar_assets lo renombra en vez de borrarlo) y
  se borra al publicarse. Solo si no esta, se usa la copia de Instagram (720p y muy comprimida).
- Los nuevos salen en el ciclo siguiente a Instagram. Los anteriores, uno al dia, primero los de ORDEN.
- No van: los de prueba, los carruseles ni los de EXCLUIR.
- MODO: "" apagado | "uno" solo el primero de ORDEN (para comprobar que se ve) | "todo" normal.
"""
import csv, json, os, time, urllib.request
from datetime import datetime, timedelta

MODO = "todo"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRO = os.path.join(RAIZ, "facebook.csv")
COLS = ["carpeta", "fb_video_id", "estado", "intentos", "tipo", "fecha", "detalle"]
HORA_ANTERIORES = 12     # los anteriores, desde las 12:00 (hora Colombia)
HORAS_NUEVO = 24         # un Reel de Instagram de menos de 24 h es "nuevo"
MAX_INTENTOS = 3
# Por los seguidores que trajo cada uno (exportacion de Meta, 11 nov - 10 dic). El resto, por vistas a 24 h.
ORDEN = ["2026-11-24-personas-que-se-fueron", "2026-11-26-puertas-cerradas", "2026-11-15-me-llego-uno-mas",
         "2026-11-24-no-me-puedo-perdonar", "2026-11-24-vas-tarde", "2026-11-26-agotado"]
# Hablan de "mañana", de la otra parte o son un recorte: sueltos en Facebook no se entienden.
EXCLUIR = {"2026-11-08-persiguiendo", "2026-11-15-no-es-pereza", "2026-11-17-no-es-pereza-completo",
           "2026-11-19-manana-hablamos-parte-1", "2026-11-19-manana-hablamos-parte-2"}


def leer():
    if not os.path.exists(REGISTRO):
        return {}
    with open(REGISTRO, encoding="utf-8", newline="") as f:
        return {r["carpeta"]: r for r in csv.DictReader(f)}


def guardar(reg):
    with open(REGISTRO, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in COLS} for r in reg.values())


def elegir(filas, reg, ahora, modo):
    """El siguiente Reel para Facebook: (fila, "nuevo" | "anterior") o (None, "")."""
    def libre(r):
        h = reg.get(r["carpeta"], {})
        return not h.get("estado") or h["estado"] == "reintentar"
    listos = [r for r in filas if r["estado"] == "publicado" and r.get("ig_media_id") and r.get("publicado_real")
              and r.get("franja") not in ("prueba", "carrusel") and r["carpeta"] not in EXCLUIR]
    if modo == "uno":
        r = next((r for r in listos if r["carpeta"] == ORDEN[0]), None)
        return (r, "anterior") if r and libre(r) else (None, "")
    if modo != "todo":
        return None, ""
    real = lambda r: datetime.strptime(r["publicado_real"], "%Y-%m-%d %H:%M")
    limite = ahora - timedelta(hours=HORAS_NUEVO)
    nuevos = sorted((r for r in listos if real(r) >= limite and libre(r)), key=real)
    if nuevos:
        return nuevos[0], "nuevo"
    hoy = ahora.strftime("%Y-%m-%d")
    if ahora.hour < HORA_ANTERIORES or any(h.get("tipo") == "anterior" and h.get("fecha", "")[:10] == hoy
                                           and h.get("estado") != "reintentar" for h in reg.values()):
        return None, ""
    viejos = [r for r in listos if real(r) < limite and libre(r)]
    viejos.sort(key=lambda r: (ORDEN.index(r["carpeta"]) if r["carpeta"] in ORDEN else len(ORDEN),
                               -float(r.get("views_24h") or 0)))
    return (viejos[0], "anterior") if viejos else (None, "")


def va_a_facebook(r):
    """Para ciclo.borrar_assets: guardar el original hasta que salga en Facebook."""
    return MODO == "todo" and r.get("franja") not in ("prueba", "carrusel") and r["carpeta"] not in EXCLUIR


def bajar(meta, r, asset_de):
    """(video, texto, copia): el video original y el texto que se publico en Instagram."""
    m = meta("GET", r["ig_media_id"], {"fields": "media_url,caption"})
    copia = asset_de("fb-" + r["asset"])
    a = copia or asset_de(r["asset"])
    if a:
        with urllib.request.urlopen(a["browser_download_url"], timeout=300) as f:
            return f.read(), m.get("caption") or "", copia
    if not m.get("media_url"):
        raise RuntimeError("Instagram no entrego el video")
    with urllib.request.urlopen(m["media_url"], timeout=300) as f:
        return f.read(), m.get("caption") or "", None


def ya_esta(meta, pagina, texto):
    """Id del Reel si ya esta en la pagina (un ciclo se corto despues de publicarlo). Si no se puede comprobar, falla:
    mejor esperar al ciclo siguiente que publicar dos veces."""
    inicio = " ".join(texto.split())[:80]
    for v in meta("GET", f"{pagina}/video_reels", {"fields": "id,description", "limit": 50}).get("data", []):
        if inicio and " ".join((v.get("description") or "").split())[:80] == inicio:
            return v["id"]
    return None


def subir(meta, http, env, video, texto):
    pagina = env["FB_PAGE_ID"]
    ini = meta("POST", f"{pagina}/video_reels", {"upload_phase": "start"})
    http("POST", ini["upload_url"], video, {"Authorization": f"OAuth {env['FB_PAGE_TOKEN']}", "offset": "0",
                                            "file_size": str(len(video)), "Content-Type": "application/octet-stream"})
    meta("POST", f"{pagina}/video_reels", {"upload_phase": "finish", "video_id": ini["video_id"],
                                           "video_state": "PUBLISHED", "description": texto})
    return ini["video_id"]


def revisar_procesando(meta, reg, log, alerta):
    """Facebook procesa el video despues de aceptarlo: aqui se confirma que salio. Devuelve True si algo cambio."""
    cambio = False
    for h in reg.values():
        if h.get("estado") != "procesando":
            continue
        v = meta("GET", h["fb_video_id"], {"fields": "status,permalink_url"})
        st = v.get("status") or {}
        if (st.get("publishing_phase") or {}).get("status") == "complete" or st.get("video_status") == "ready":
            h.update(estado="publicado", detalle="https://www.facebook.com" + (v.get("permalink_url") or ""))
            log(f"Facebook: {h['carpeta']} publicado: {h['detalle']}")
            cambio = True
        elif st.get("video_status") in ("error", "expired", "upload_failed"):
            h.update(estado="error", detalle=json.dumps(st)[:300])
            alerta(f"Facebook rechazo {h['carpeta']}: {h['detalle']}")
            cambio = True
    return cambio


def publicar_facebook(filas, meta, http, env, log, alerta, ahora, asset_de, github, modo=None):
    modo = MODO if modo is None else modo
    if not modo:
        return
    reg = leer()
    if revisar_procesando(meta, reg, log, alerta):
        guardar(reg)
    r, tipo = elegir(filas, reg, ahora, modo)
    if not r:
        return
    h = reg.setdefault(r["carpeta"], {"carpeta": r["carpeta"], "intentos": 0})
    try:
        video, texto, copia = bajar(meta, r, asset_de)
        vid = ya_esta(meta, env["FB_PAGE_ID"], texto) or subir(meta, http, env, video, texto)
        h.update(fb_video_id=vid, estado="procesando", detalle="")
        log(f"Facebook: {r['carpeta']} enviado ({tipo}), video {vid}")
    except Exception as e:
        n = int(h.get("intentos") or 0) + 1
        h.update(intentos=n, estado="error" if n >= MAX_INTENTOS else "reintentar", detalle=str(e)[:300])
        if n >= MAX_INTENTOS:
            alerta(f"No se pudo publicar {r['carpeta']} en Facebook tras {n} intentos: {str(e)[:300]}")
        else:
            log(f"ERROR en Facebook con {r['carpeta']} (intento {n} de {MAX_INTENTOS}): {e}")
    h.update(tipo=tipo, fecha=ahora.strftime("%Y-%m-%d %H:%M"))
    guardar(reg)
    if h["estado"] == "procesando" and copia:
        github("DELETE", f"/releases/assets/{copia['id']}")
