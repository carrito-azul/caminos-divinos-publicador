"""Mensajes directos de @caminos_divinos (Instagram), en la nube: cada ciclo (15 min) contesta solo los SENCILLOS con
plantillas fijas y apunta el resto en mensajes-pendientes.md. Pedido por Cesar el 30 nov 2026 («Responde solo») y
pasado a la nube el 1 dic 2026 para que funcione con la PC apagada.

Reglas (para no meter la pata en nombre de Cesar):
- Solo mensajes de las últimas 23 h (Instagram no deja responder por API pasadas 24 h).
- Solo si el último mensaje es de la otra persona, y una sola vez por mensaje (respondidos_dm.json).
- Plantillas solo para: reacciones/adjuntos sin texto, «amén», «gracias», emojis y pedidos de oración. Preguntas, textos
  largos, temas delicados o de negocio NO se contestan: se apuntan para Cesar.
- Algo grave (suicidio, autolesión, violencia, abuso): nunca plantilla; se apunta como URGENTE y se manda alerta
  (el ciclo falla a propósito y GitHub le escribe un correo a Cesar).
- El repositorio y sus registros son PÚBLICOS: nunca se escribe ahí quién escribió ni qué dijo (12 dic 2026). Para
  contestar, los mensajes se leen directo de Instagram por la API.
"""
import json, os, re, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

import biblia

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ESTADO = os.path.join(RAIZ, "respondidos_dm.json")
PENDIENTES = os.path.join(RAIZ, "mensajes-pendientes.md")
YO = "caminos_divinos"
VENTANA_H = 23

GRAVE = re.compile(r"suicid|matarme|me quiero morir|quiero morir|no quiero vivir|quitarme la vida|hacerme da[ñn]o|cortarme|autolesi|"
                   r"me pega|me golpea|abus|violencia|violaci|amenaz", re.I)
NO_AUTO = re.compile(r"\?|precio|cu[aá]nto|cobra|vend|compra|colabora|promo|publicidad|negocio|trabajo|contrat|link|enlace|"
                     r"c[oó]mo hago|ayuda|ay[uú]dame|necesito|problema|triste|sol[oa]\b|depres|ansiedad|llor|dolor|muri[oó]|"
                     r"falleci|enferm|hospital|c[aá]ncer|divorc|separ", re.I)
ORACION = re.compile(r"\b(ora|oren|orar|oración|oracion|oraciones|reza|recen)\b.*\b(por|para)\b|pido (una )?oraci", re.I)
AMEN = re.compile(r"\bam[eé]n\b", re.I)
GRACIAS = re.compile(r"\bgracias\b|bendic|dios te bendiga|me encant|hermoso|bell[oa]|lindo|precioso|excelente|me gust", re.I)


def plantilla(texto):
    t = (texto or "").strip()
    if not t:
        return "¡Gracias por estar aquí! 🤍"
    if GRAVE.search(t):
        return None
    if ORACION.search(t) and len(t) <= 160:
        return "Oramos contigo 🙏 Que Dios cuide a los tuyos donde nuestras manos no llegan. 🤍"
    if NO_AUTO.search(t) or len(t) > 90:
        return None
    if AMEN.search(t):
        return "Amén 🙏🤍"
    if GRACIAS.search(t):
        return "Gracias a ti por escribirnos 🤍"
    if not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", t):
        return "🤍🙏"
    return None


def apuntar(cuando, grave):
    """Una linea en mensajes-pendientes.md, sin decir quien ni que."""
    local = cuando.astimezone(timezone(timedelta(hours=-5)))
    nuevo = not os.path.exists(PENDIENTES)
    with open(PENDIENTES, "a", encoding="utf-8") as f:
        if nuevo:
            f.write("# Mensajes directos por responder\n\nLos apunta la nube: son los que no se contestan con plantilla. "
                    "Pídele al asistente «responde los mensajes pendientes». Instagram solo deja responder por la API "
                    "dentro de las 24 h del último mensaje (hora de Colombia).\n\n")
        f.write(f"- {'URGENTE · ' if grave else ''}{local:%Y-%m-%d %H:%M} · un mensaje por leer en Instagram "
                f"(responder antes de {local + timedelta(hours=24):%d/%m %H:%M})\n")


def graves_tapados(msgs, hechos, ahora):
    """Mensajes graves a los que solo contesto la automatica de Meta (palabra BIBLIA): tambien se avisan."""
    salen = []
    for m in msgs:
        if m.get("from", {}).get("username") == YO:
            if biblia.PAGINA not in (m.get("message") or ""):
                break       # ya contesto una persona
            continue
        cuando = datetime.strptime(m["created_time"], "%Y-%m-%dT%H:%M:%S%z")
        if m["id"] not in hechos and ahora - cuando <= timedelta(hours=VENTANA_H) and GRAVE.search(m.get("message") or ""):
            salen.append((m["id"], cuando))
    return salen


def revisar_mensajes(meta, http, env, log, alerta):
    """meta/http/log/alerta: las funciones de ciclo.py. env: necesita FB_PAGE_ID, FB_PAGE_TOKEN, GRAPH_VERSION."""
    if not env.get("FB_PAGE_ID"):
        return False
    hechos = set(json.load(open(ESTADO, encoding="utf-8"))) if os.path.exists(ESTADO) else set()
    conv = meta("GET", f"{env['FB_PAGE_ID']}/conversations", {
        "platform": "instagram", "fields": "participants,updated_time,messages.limit(5){id,message,from,created_time}", "limit": 25}).get("data", [])
    ahora = datetime.now(timezone.utc)
    cambio = False
    for c in conv:
        msgs = c.get("messages", {}).get("data", [])
        if not msgs:
            continue
        ult = msgs[0]
        quien = ult.get("from", {}).get("username")
        if quien == YO:
            tapados = graves_tapados(msgs, hechos, ahora)
            if tapados:
                apuntar(tapados[0][1], True)
                log("DM apuntado para Cesar")
                alerta("Hay un mensaje URGENTE en Instagram. Ábrelo y respóndele tú cuanto antes.")
                hechos.update(i for i, _ in tapados)
                cambio = True
            continue
        if ult["id"] in hechos:
            continue
        cuando = datetime.strptime(ult["created_time"], "%Y-%m-%dT%H:%M:%S%z")
        if ahora - cuando > timedelta(hours=VENTANA_H):
            continue
        nuevos = []
        for m in msgs:
            if m.get("from", {}).get("username") == YO:
                break
            nuevos.append(m)
        texto = " ".join((m.get("message") or "").strip() for m in reversed(nuevos)).strip()
        # Se mira cada mensaje nuevo por separado; si alguno es grave, el conjunto va a Cesar
        pide = not GRAVE.search(texto) and any(biblia.pide_regalo(m.get("message"), GRAVE) for m in nuevos)
        resp = biblia.texto_dm() if pide else plantilla(texto)
        enviado = False
        if resp:
            v = env.get("GRAPH_VERSION") or "v25.0"
            # Si Meta rechaza uno (27 dic 2026: error 10 dentro de las 24 h), se apunta y se sigue con los demas
            try:
                http("POST", f"https://graph.facebook.com/{v}/{env['FB_PAGE_ID']}/messages?" + urllib.parse.urlencode({"access_token": env["FB_PAGE_TOKEN"]}),
                     json.dumps({"recipient": {"id": ult["from"]["id"]}, "message": {"text": resp}}).encode(), {"Content-Type": "application/json"})
                enviado = True
                log("DM respondido con plantilla")
            except Exception as e:
                if not re.match(r"10 -", str(e)):
                    log(f"ERROR en un DM: {str(e)[:120]}")
                    if re.match(r"(4|17|32|190|368|613) -", str(e)):
                        raise   # llave caida, limite o bloqueo: se corta la vuelta
                    continue    # fallo pasajero: se reintenta en el proximo ciclo
                log("DM rechazado por Meta (error 10)")
        if not enviado:
            grave = bool(GRAVE.search(texto))
            apuntar(cuando, grave)
            log("DM apuntado para Cesar")
            if grave:
                alerta("Hay un mensaje URGENTE en Instagram. Ábrelo y respóndele tú cuanto antes.")
        for m in nuevos:
            hechos.add(m["id"])
        cambio = True
    if cambio:
        json.dump(sorted(hechos), open(ESTADO, "w", encoding="utf-8"))
    return cambio
