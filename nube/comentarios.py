"""Vigilante de comentarios de Instagram y YouTube, en la nube (cada 10 min, comentarios.yml).
Contesta los sencillos con plantillas fijas; lo delicado se deja sin contestar para Cesar. Pedido el 15 dic 2026.

- No guarda estado: un comentario esta atendido si ya tiene respuesta de la cuenta.
- El repositorio es PUBLICO: nunca se imprime quien escribio ni que dijo, solo cuentas.
- Algo grave (suicidio, violencia, abuso): sin plantilla; la ejecucion falla para que GitHub le escriba a Cesar.
- SOLO_PRUEBA=1: no publica nada.
"""
import json, os, random, re, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

YO = "caminos_divinos"
DIAS = 7            # no se contestan comentarios mas viejos
MAX_POR_VUELTA = 15 # tope por red y por vuelta, para no parecer spam
PRUEBA = os.environ.get("SOLO_PRUEBA") == "1"

GRAVE = re.compile(r"suicid|matarme|me quiero morir|quiero morir|no quiero vivir|quitarme la vida|hacerme da[ñn]o|cortarme|autolesi|"
                   r"me pega|me golpea|abus|violencia|violaci|amenaz", re.I)
# Para Cesar: preguntas, negocio, perdidas y enfermedades, criticas
NO_AUTO = re.compile(r"\?|precio|cu[aá]nto|cobra|vend|compra|colabora|promo|publicidad|negocio|contrat|link|enlace|whatsapp|"
                     r"muri[oó]|muerte|falleci|hospital|c[aá]ncer|divorc|"
                     r"mentira|fals[oa]|basura|estafa|cag|mierda|idiota|est[uú]pid|adoctrin|religi[oó]n|secta", re.I)
ORACION = re.compile(r"\b(ora|oren|orar|oración|oracion|oraciones|reza|recen)\b.*\b(por|para)\b|pido (una )?oraci", re.I)
DOLOR = re.compile(r"triste|trizte|duele|doli[oó]|dolor|llor|\bsol[oa]\b|depres|ansiedad|dif[ií]cil|cansad|enferm|separ|😢|😭|💔|🥺", re.I)
AMEN = re.compile(r"\bam[eé]n\b", re.I)
GRACIAS = re.compile(r"gracias|bendic|bendig|me encant|hermos|bell[oa]|lind[oa]|precios|excelente|me gust", re.I)
SIGUIENTE = re.compile(r"siguiente|parte 2|segunda parte|cap[ií]tulo|contin[uú]", re.I)
LETRAS = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]")

RESPUESTAS = {
    "emoji": ["🤍", "🙏🤍", "🤍🙌", "🫂🤍"],
    "amen": ["Amén 🙏🤍", "Amén 🤍 Gracias por estar aquí.", "Amén 🙏 Que así sea."],
    "oracion": ["Oramos contigo 🙏 Que Dios cuide a los tuyos donde nuestras manos no llegan. 🤍",
                "Nos unimos en oración 🙏 Que Dios te dé paz. 🤍"],
    "dolor": ["Te abrazamos 🤍 Oramos por ti 🙏", "No tienes que llevarlo sin compañía 🤍 Oramos por ti 🙏",
              "Que Dios vaya sanando esa herida poco a poco 🤍🙏"],
    "gracias": ["Gracias a ti por estar aquí 🤍", "¡Qué alegría leerte! Que Dios te bendiga 🤍🙌"],
    "siguiente": ["¡Gracias por seguirnos! 🤍 Pronto llega más."],
    "otro": ["Gracias por estar aquí 🤍", "Gracias por compartirlo 🤍🙏"],
}


def decidir(texto):
    """Devuelve (categoria, respuesta). Respuesta None = se deja para Cesar."""
    t = (texto or "").strip()
    if GRAVE.search(t):
        return "grave", None
    if ORACION.search(t) and len(t) <= 200:
        cat = "oracion"
    elif NO_AUTO.search(t) or len(t) > 90:
        return "cesar", None
    elif not LETRAS.search(re.sub(r"@[\w.]+", "", t)):
        cat = "dolor" if DOLOR.search(t) else "emoji"
    elif DOLOR.search(t):
        cat = "dolor"
    elif AMEN.search(t):
        cat = "amen"
    elif SIGUIENTE.search(t):
        cat = "siguiente"
    elif GRACIAS.search(t):
        cat = "gracias"
    else:
        cat = "otro"
    return cat, random.choice(RESPUESTAS[cat])


def pedir(url, datos=None, headers=None):
    req = urllib.request.Request(url, data=datos, headers=headers or {}, method="POST" if datos is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='ignore')[:200]}")


def reciente(fecha):
    f = datetime.strptime(fecha.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
    return datetime.now(timezone.utc) - f


def atender(red, pendientes, publicar):
    """pendientes: [(id, texto, fecha)]. Devuelve (hechos, para_cesar, graves_nuevos)."""
    hechos = cesar = graves = 0
    for cid, texto, fecha in pendientes:
        edad = reciente(fecha)
        if edad > timedelta(days=DIAS):
            continue
        cat, resp = decidir(texto)
        if resp is None:
            cesar += 1
            if cat == "grave" and edad < timedelta(minutes=45):
                graves += 1
            continue
        if hechos >= MAX_POR_VUELTA:
            break
        if PRUEBA:
            print(f"[prueba] {red}: {cat} -> {resp}")
        else:
            publicar(cid, resp)
        hechos += 1
    print(f"{red}: respondidos {hechos}, para Cesar {cesar}")
    return graves


def instagram(env):
    base = f"https://graph.facebook.com/{env.get('GRAPH_VERSION') or 'v25.0'}"
    token = env["FB_PAGE_TOKEN"]
    q = urllib.parse.urlencode({"access_token": token, "limit": 30,
                                "fields": "comments.limit(50){id,text,username,timestamp,replies{username}}"})
    pendientes = []
    for m in pedir(f"{base}/{env['IG_USER_ID']}/media?{q}").get("data", []):
        com = m.get("comments", {}).get("data", [])
        mios = [c.get("text", "") for c in com if c.get("username") == YO]
        for c in com:
            quien = c.get("username")
            if not quien or quien == YO:
                continue
            if any(r.get("username") == YO for r in c.get("replies", {}).get("data", [])):
                continue
            if any(re.search("@" + re.escape(quien) + r"(?![\w.]*\w)", t) for t in mios):
                continue
            pendientes.append((c["id"], c.get("text", ""), c["timestamp"]))

    def publicar(cid, texto):
        pedir(f"{base}/{cid}/replies", urllib.parse.urlencode({"message": texto, "access_token": token}).encode())

    return atender("Instagram", pendientes, publicar)


def youtube(env):
    datos = urllib.parse.urlencode({"client_id": env["GOOGLE_CLIENT_ID"], "client_secret": env["GOOGLE_CLIENT_SECRET"],
                                    "refresh_token": env["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    auth = {"Authorization": "Bearer " + pedir("https://oauth2.googleapis.com/token", datos)["access_token"]}
    api = "https://www.googleapis.com/youtube/v3/"
    canal = pedir(api + "channels?part=id&mine=true", headers=auth)["items"][0]["id"]
    q = urllib.parse.urlencode({"part": "snippet,replies", "allThreadsRelatedToChannelId": canal,
                                "order": "time", "maxResults": 100})
    pendientes = []
    for h in pedir(api + "commentThreads?" + q, headers=auth).get("items", []):
        top = h["snippet"]["topLevelComment"]["snippet"]
        respuestas = h.get("replies", {}).get("comments", [])
        if top.get("authorChannelId", {}).get("value") == canal:
            continue
        if any(r["snippet"].get("authorChannelId", {}).get("value") == canal for r in respuestas):
            continue
        pendientes.append((h["id"], top.get("textOriginal", ""), re.sub(r"\.\d+", "", top["publishedAt"])))

    def publicar(cid, texto):
        pedir(api + "comments?part=snippet", json.dumps({"snippet": {"parentId": cid, "textOriginal": texto}}).encode(),
              dict(auth, **{"Content-Type": "application/json"}))

    return atender("YouTube", pendientes, publicar)


def main(env):
    graves = fallos = 0
    for red in (instagram, youtube):
        try:
            graves += red(env)
        except Exception as e:
            fallos += 1
            print(f"ERROR en {red.__name__}: {type(e).__name__}: {e}")
    if graves:
        print("::error::Hay un comentario URGENTE en Instagram o YouTube. Abrelo y respondelo tu cuanto antes.")
    return 1 if graves or fallos else 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
