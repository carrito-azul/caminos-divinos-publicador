"""Vigilante de comentarios de Instagram y YouTube, en la nube (cada 10 min, comentarios.yml).
Contesta los sencillos con plantillas fijas; lo delicado se deja sin contestar para Cesar. Pedido el 15 dic 2026.

- No guarda estado: un comentario esta atendido si ya tiene respuesta de la cuenta.
- El repositorio es PUBLICO: nunca se imprime quien escribio ni que dijo, solo cuentas.
- Algo grave (suicidio, violencia, abuso): sin plantilla; la ejecucion falla para que GitHub le escriba a Cesar.
- SOLO_PRUEBA=1: no publica nada.
"""
import json, os, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

import biblia

YO = "caminos_divinos"
DIAS = 7            # no se contestan comentarios mas viejos
MAX_POR_VUELTA = 15 # tope por red y por vuelta, para no parecer spam
MAX_REGALOS = 20    # pedidos de BIBLIA por red y por vuelta
PAUSA = 4           # segundos entre envios, para no mandar rafagas
PRUEBA = os.environ.get("SOLO_PRUEBA") == "1"

GRAVE = re.compile(r"suicid|matarme|me quiero morir|quiero morir|no quiero vivir|quitarme la vida|hacerme da[ñn]o|cortarme|autolesi|"
                   r"me pega|me golpea|abus|violencia|violaci|amenaz", re.I)
# Para Cesar: negocio, perdidas y enfermedades, criticas. Las preguntas tambien (salvo las retoricas de IDENTIFICADO)
NO_AUTO = re.compile(r"precio|cu[aá]nto|cobra|vend|compra|colabora|promo|publicidad|negocio|contrat|link|enlace|whatsapp|"
                     r"muri[oó]|muerte|falleci|hospital|c[aá]ncer|divorc|"
                     r"mentira|fals[oa]|basura|estafa|cag|mierda|idiota|est[uú]pid|adoctrin|religi[oó]n|secta", re.I)
BROMA = re.compile(r"c[aá]mara|esp[ií]a|brujer", re.I)
IDENTIFICADO = re.compile(r"c[aá]mara|esp[ií]a|brujer|espec[ií]fic|certer|personal|proyect|soy yo|muy yo|es yo|mi vida|mi historia|"
                          r"qui[eé]n te (cont|dijo)|c[oó]mo (lo )?(sabe|supi)|sabes? todo|de m[ií]\b|me le[ií]|me describ|justo (a m[ií]|lo que)|"
                          r"me lleg|me identific|as[ií] (mismo|estoy|me)|tal cual|literal|exact|igualit|me cont[eé]|lo mismo|somos (varios|muchos)|fechas?\b|meses|se[ñn]al|coincid|atin[oó]|me conoces|qui[eé]n eres|seguimiento|me escuch|te lo cont|me hablas|me habl[oó]", re.I)
FUERZA = re.compile(r"aqu[ií] sigo|me levant|levantad|super[eé]|sobreviv|sal[ií] adelante|de pie|se logr|lo logr|sigo (en )?pie|no me rend|lo logr|superar", re.I)
ALEGRIA = re.compile(r"mejor a[ñn]o|mejores a[ñn]os|feliz|felicidad|bendecid|maravillos|buen a[ñn]o", re.I)
ESPERANZA = re.compile(r"2027|pr[oó]ximo a[ñn]o|a[ñn]o nuevo|conf[ií]o|esperanza|ser[aá] mejor|vendr[aá]", re.I)
FE = re.compile(r"\bdios\b|jes[uú]s|cristo|se[ñn]or\b|\bfe\b|gloria a", re.I)
SALUDO = re.compile(r"\bhola\b|\bholi\b|\bhey\b|saludo|salud[aá]|buen[oa]s? (d[ií]a|tarde|noche)|buenas\b|qu[eé] tal|desde (m[eé]xico|colombia|per[uú]|chile|argentina|espa[ñn]a|venezuela|ecuador|bolivia|usa|estados unidos)", re.I)
RISA = re.compile(r"(ja){2,}|jsj|ajj|(je){2,}|\bxd\b|😂|🤣", re.I)
ORACION = re.compile(r"\b(ora|oren|orar|oración|oracion|oraciones|reza|recen)\b.*\b(por|para)\b|pido (una )?oraci", re.I)
DOLOR = re.compile(r"triste|trizte|duele|doli[oó]|dolor|llor|\bsol[oa]\b|depres|ansiedad|dif[ií]cil|cansad|enferm|separ|😢|😭|💔|🥺", re.I)
AMEN = re.compile(r"\bam[eé]n\b", re.I)
GRACIAS = re.compile(r"gracias|bendic|bendig|me encant|hermos|bell[oa]|lind[oa]|precios|excelente|me gust", re.I)
SIGUIENTE = re.compile(r"siguiente|parte 2|segunda parte|cap[ií]tulo|contin[uú]", re.I)
LETRAS = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]")

RESPUESTAS = {
    "emoji": ["🤍", "🙏🤍", "🤍🙌", "🫂🤍", "🙌🤍", "✨🤍", "🤗🤍", "🙏✨",
        "🕊️🤍",
        "💛✨"],
    "amen": ["Amén 🙏🤍", "Amén 🤍 Gracias por estar aquí.", "Amén 🙏 Que así sea.", "Amén y amén 🙌",
             "Amén 🤍 Que Dios lo cumpla en tu vida.", "Así sea 🙏✨", "Amén 🙏 Recibido con fe.", "Amén 🤍 Dios te acompañe hoy.",
        "Amén 🕊️ Paz para tu casa.",
        "Amén 🙌 Que se note en tu semana.",
        "Amén 💛 Que la paz se quede contigo.",
        "Amén ✨ Hecho está en su tiempo."],
    "oracion": ["Oramos contigo 🙏 Que Dios cuide a los tuyos donde nuestras manos no llegan. 🤍", "Nos unimos en oración 🙏 Que Dios te dé paz. 🤍",
                "Ya estamos orando contigo 🙏 No estás cargando esto sin compañía.", "Lo ponemos en las manos de Dios 🤍🙏",
                "Cuenta con nuestra oración 🙏 Que Dios responda a su tiempo. 🤍", "Oramos hoy por esa intención 🤍 Que Dios les dé fuerza. 🙏",
        "Desde aquí te acompañamos en oración 🕯️🤍",
        "Que llegue consuelo donde más hace falta 🙏",
        "Elevamos esa petición contigo 🙏✨",
        "Que la paz de Dios rodee ese nombre 🕊️🙏"],
    "dolor": ["Te abrazamos 🤍 Oramos por ti 🙏", "No tienes que llevarlo sin compañía 🤍 Oramos por ti 🙏",
              "Que Dios vaya sanando esa herida poco a poco 🤍🙏", "Sentimos que haya dolido tanto 🫂 Dios vio cada lágrima.",
              "Lo que sientes importa 🤍 Que hoy Dios te regale un poco de descanso. 🙏", "Un abrazo grande 🫂 No tienes que poder con todo hoy.",
              "Que Dios esté muy cerca de ti en estos días 🤍🙏", "Llorar también es parte de sanar 🤍 Dios no te suelta.",
        "Hoy no hace falta tener todas las respuestas 🤍",
        "Aquí hay un abrazo para ti, sin preguntas 🫂",
        "Que esta noche puedas descansar un poquito 🌙🤍",
        "Un día a la vez, con eso basta 🌿",
        "Mereces consuelo y calma 🕊️ Ojalá lleguen pronto.",
        "Después de la noche más larga también amanece 🌅"],
    "broma": ["Sin cámaras 😄 Es que muchos hemos pasado por lo mismo. 🤍", "No te estábamos espiando 😅 A veces el mensaje llega justo a quien lo necesita. 🤍",
              "No fue brujería 😄 Somos muchos sintiendo lo mismo. 🤍", "Ni cámaras ni magia 😄 Es que le pasa a mucha gente. 🤍",
              "Prometemos que no hay cámaras 😅🤍", "Jaja a muchos nos pasó igual 😄 Por eso llega tan directo. 🤍",
        "El algoritmo anda muy atento 😄 Pero lo que sientes es bien real. 🤍",
        "Cero micrófonos, puro corazón 😄🤍",
        "Jaja parece que nos pusimos de acuerdo, ¿no? 🙌",
        "Alerta: video demasiado directo 🚨😄",
        "Palabra que no leímos tu diario 📔😅",
        "Pura coincidencia de las bonitas 😄✨"],
    "identificado": ["Si te llegó, era para ti 🤍", "Parece que este llevaba tu nombre 🤍🙏", "Dios sí conoce tu historia completa 🤍 Y sigue contigo en ella.",
                     "Qué bueno que te llegó 🤍 Que te deje un poco de paz. 🙏", "Somos muchos viéndonos ahí 🫂 No te pasa solo a ti.",
                     "Cuando un mensaje toca así, vale la pena guardarlo 🤍", "Te leemos 🤍 Y ojalá te quedes con esto: aquí sigues. 🙌",
                     "Ojalá te haya abrazado un poco 🫂🤍",
        "A veces Dios habla en un video de pocos segundos 🤍",
        "Guárdalo para el día que lo necesites otra vez 📌🤍",
        "Hay mensajes que llegan sin pedir permiso 🫂",
        "Si removió algo, respira: no hay afán 🤍",
        "Qué curioso cómo unas palabras pueden encontrar a alguien 🤍",
        "Quédate con la frase que más te movió ✍️🤍",
        "Eso que sentiste al verlo también cuenta 🫶"],
    "fuerza": ["¡Y aquí sigues! 🙌 Eso ya dice muchísimo. 🤍", "Qué fuerza 🤍 Dios ha estado sosteniéndote. 🙏", "Levantarse también es un milagro ✨🙌",
               "Eso es valentía 🤍 Sigue adelante, paso a paso.", "Nos alegra leer eso 🙌 Lo que viene te encuentra más fuerte.",
        "Mira todo lo que ya cruzaste 🙌🤍",
        "Cada paso cuenta, y ya llevas muchos 👣🙌",
        "De pie y con la frente en alto 💪🤍"],
    "alegria": ["¡Qué alegría leer eso! 🤍🙌", "Cómo nos gusta saberlo ✨ Que sigan las bendiciones. 🙏", "¡Gloria a Dios por eso! 🙌🤍",
                "Disfrútalo mucho 🤍 Y gracias por compartir la buena noticia.", "Que lo que viene sea igual de bonito ✨🙏",
        "¡Eso se celebra! 🎉🤍",
        "Que esa sonrisa dure mucho 😊✨"],
    "esperanza": ["Que así sea 🙏 Lo que viene puede traer mucho bien. 🤍", "Con fe en lo que viene ✨🙏", "Dios ya está en ese mañana 🤍",
                  "Nos quedamos con tu esperanza 🙌 Que se cumpla. 🙏", "Un paso a la vez 🤍 Que llegue lo bueno.",
        "Lo mejor todavía puede estar en camino 🌅",
        "Que se abran puertas buenas 🚪✨"],
    "fe": ["Así es 🤍 Dios no se ha ido. 🙏", "Qué bonito tener esa fe 🙌🤍", "Gloria a Dios 🙌✨", "Él sabe el momento de cada cosa 🤍🙏",
           "Que esa confianza te acompañe siempre 🤍", "Dios es fiel 🙏 Gracias por recordarlo aquí.",
        "Que su paz te acompañe hoy 🕊️",
        "Paso a paso y de su mano 🤍",
        "Qué lindo recordarlo juntos 🙏✨",
        "Su amor no se cansa 💛",
        "Confiar también es descansar 🌿🙏",
        "Que esa fe siga encendida 🕯️"],
    "risa": ["Jaja te entendemos 😄🤍", "😂 Toca reír para no llorar, ¿no? 🤍", "Jaja nos pasa a muchos 😄🙌", "😄 Gracias por sacarnos una sonrisa.",
             "Jaja que también te deje algo bonito 🤍",
        "Jajaja esa risa se contagia 😄",
        "😂 Aquí también nos reímos, y luego pensamos. 🤍",
        "Jaja buena esa 😄👏",
        "🤭 Esa no la vimos venir."],
    "gracias": ["Gracias a ti por estar aquí 🤍", "¡Qué alegría leerte! Que Dios te bendiga 🤍🙌", "Con mucho cariño 🤍 Que Dios te bendiga. 🙏",
                "Gracias a ti, de corazón 🫂🤍", "Bendiciones para ti también 🙏✨", "Qué bonito leer eso 🤍 Gracias.",
        "Tus palabras nos animan mucho 🤍",
        "Nos alegraste el día 🙌",
        "El cariño va de vuelta 🫂✨",
        "Ese mensaje nos llenó el corazón 💛",
        "Lo recibimos con mucha gratitud 🙏💛",
        "Con gente así da gusto compartir ✨"],
    "saludo": ["¡Hola! 👋 Gracias por pasar por aquí 🤍", "¡Un saludo grande para ti! 🙌🤍", "¡Hola! Qué gusto tenerte por aquí ✨",
               "Saludos con mucho cariño 🤗🤍", "¡Hola! Que Dios te bendiga hoy 🙏🤍", "Te saludamos con un abrazo 🫂🤍",
               "¡Hola! Que tengas un día lleno de paz 🌤️🤍"],
    "siguiente": ["¡Gracias por seguirnos! 🤍 Pronto llega más.", "Vienen más pronto 🙌 Quédate por aquí. 🤍", "¡Claro! Atentos a lo que viene ✨🤍",
        "Se viene más contenido 🎬🤍"],
    "otro": ["Gracias por estar aquí 🤍", "Gracias por compartirlo 🤍🙏", "Te leemos 🤍", "Qué bueno tenerte por aquí 🙌",
             "Que tengas un día en paz 🤍🙏", "Un abrazo para ti 🫂", "Dios te acompañe 🙏🤍", "Gracias por comentar ✨🤍",
        "Qué alegría que pases por aquí ✨",
        "Aquí siempre hay un lugar para ti 🤍",
        "Que hoy te pase algo bonito 🌷",
        "Un saludo con mucho cariño 🙌🤍",
        "Nos gusta leerte 📖🤍",
        "Sigue caminando, vale la pena 👣✨",
        "Luz para tu camino 🕯️"],
}


def decidir(texto, usadas=()):
    """Devuelve (categoria, respuesta). Respuesta None = se deja para Cesar. usadas: respuestas ya puestas, para no repetir."""
    t = (texto or "").strip()
    if GRAVE.search(t):
        return "grave", None
    if ORACION.search(t) and len(t) <= 200:
        cat = "oracion"
    elif NO_AUTO.search(t) or len(t) > 90:
        return "cesar", None
    elif IDENTIFICADO.search(t):
        cat = "broma" if BROMA.search(t) and not DOLOR.search(t) else "identificado"
    elif "?" in t:
        return "cesar", None
    elif not LETRAS.search(re.sub(r"@[\w.]+", "", t)):
        cat = "dolor" if DOLOR.search(t) else "risa" if RISA.search(t) else "emoji"
    elif FUERZA.search(t):
        cat = "fuerza"
    elif DOLOR.search(t):
        cat = "dolor"
    elif RISA.search(t):
        cat = "risa"
    elif AMEN.search(t):
        cat = "amen"
    elif SIGUIENTE.search(t):
        cat = "siguiente"
    elif ALEGRIA.search(t):
        cat = "alegria"
    elif ESPERANZA.search(t):
        cat = "esperanza"
    elif GRACIAS.search(t):
        cat = "gracias"
    elif FE.search(t):
        cat = "fe"
    elif SALUDO.search(t):
        cat = "saludo"
    else:
        cat = "otro"
    libres = [r for r in RESPUESTAS[cat] if r not in usadas]
    return cat, random.choice(libres or RESPUESTAS[cat])


def pedir(url, datos=None, headers=None):
    req = urllib.request.Request(url, data=datos, headers=headers or {}, method="POST" if datos is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        error = RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='ignore')[:400]}")
        biblia.frenar(error)
        raise error


def reciente(fecha):
    f = datetime.strptime(fecha.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
    return datetime.now(timezone.utc) - f


def atender(red, pendientes, publicar, usadas, regalar):
    """pendientes: [(id, texto, fecha)]. Devuelve (hechos, para_cesar, graves_nuevos)."""
    hechos = cesar = graves = regalos = 0
    # Los pedidos del regalo van primero, con su propio tope
    for cid, texto, fecha in pendientes:
        if regalos >= MAX_REGALOS or reciente(fecha) > timedelta(days=DIAS) or not biblia.pide_regalo(texto, GRAVE):
            continue
        if PRUEBA:
            print(f"[prueba] {red}: regalo")
        else:
            resp = regalar(cid, regalos)
            publicar(cid, resp)
            usadas.add(resp)
            time.sleep(PAUSA)
        regalos += 1
    pendientes = [p for p in pendientes if not biblia.pide_regalo(p[1], GRAVE)]
    for cid, texto, fecha in pendientes:
        edad = reciente(fecha)
        if edad > timedelta(days=DIAS):
            continue
        cat, resp = decidir(texto, usadas)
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
            time.sleep(PAUSA)
        usadas.add(resp)
        hechos += 1
    print(f"{red}: regalos {regalos}, respondidos {hechos}, para Cesar {cesar}")
    return graves


def instagram(env):
    base = f"https://graph.facebook.com/{env.get('GRAPH_VERSION') or 'v25.0'}"
    token = env["FB_PAGE_TOKEN"]
    q = urllib.parse.urlencode({"access_token": token, "limit": 30,
                                "fields": "comments.limit(50){id,text,username,timestamp,replies{username,text}}"})
    pendientes, usadas = [], set()
    for m in pedir(f"{base}/{env['IG_USER_ID']}/media?{q}").get("data", []):
        com = m.get("comments", {}).get("data", [])
        mios = [c.get("text", "") for c in com if c.get("username") == YO]
        for c in com:
            usadas.update(r.get("text", "") for r in c.get("replies", {}).get("data", []) if r.get("username") == YO)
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

    def regalar(cid, n):
        ok = biblia.privado_a_comentario(pedir, base, env.get("FB_PAGE_ID"), token, cid)
        return biblia.elegir(biblia.PUBLICAS if ok else biblia.RESPALDO, usadas, n)

    return atender("Instagram", pendientes, publicar, usadas, regalar)


def youtube(env):
    datos = urllib.parse.urlencode({"client_id": env["GOOGLE_CLIENT_ID"], "client_secret": env["GOOGLE_CLIENT_SECRET"],
                                    "refresh_token": env["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    auth = {"Authorization": "Bearer " + pedir("https://oauth2.googleapis.com/token", datos)["access_token"]}
    api = "https://www.googleapis.com/youtube/v3/"
    canal = pedir(api + "channels?part=id&mine=true", headers=auth)["items"][0]["id"]
    q = urllib.parse.urlencode({"part": "snippet,replies", "allThreadsRelatedToChannelId": canal,
                                "order": "time", "maxResults": 100})
    pendientes, usadas = [], set()
    for h in pedir(api + "commentThreads?" + q, headers=auth).get("items", []):
        top = h["snippet"]["topLevelComment"]["snippet"]
        respuestas = h.get("replies", {}).get("comments", [])
        if top.get("authorChannelId", {}).get("value") == canal:
            continue
        usadas.update(r["snippet"].get("textOriginal", "") for r in respuestas
                      if r["snippet"].get("authorChannelId", {}).get("value") == canal)
        if any(r["snippet"].get("authorChannelId", {}).get("value") == canal for r in respuestas):
            continue
        pendientes.append((h["id"], top.get("textOriginal", ""), re.sub(r"\.\d+", "", top["publishedAt"])))

    def publicar(cid, texto):
        pedir(api + "comments?part=snippet", json.dumps({"snippet": {"parentId": cid, "textOriginal": texto}}).encode(),
              dict(auth, **{"Content-Type": "application/json"}))

    return atender("YouTube", pendientes, publicar, usadas, lambda cid, n: biblia.elegir(biblia.YOUTUBE, usadas, n))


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
