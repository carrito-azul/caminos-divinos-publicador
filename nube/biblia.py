"""Regla BIBLIA: quien escribe la palabra recibe el enlace del regalo, sin que nadie intervenga. Activa desde el 27 dic 2026.

La usan comentarios.py (comentarios de Instagram y YouTube) y mensajes.py (mensajes de Instagram).
- Lo grave (crisis, violencia) manda siempre: nunca recibe el regalo ni una oferta.
- Solo cuenta como pedido un texto corto con la palabra sola o con «quiero», «dame», etc. «La Biblia dice que...» no lo es.
- Instagram deja mandar UN mensaje privado por comentario, hasta 7 dias despues. Si Meta lo rechaza, la respuesta publica
  manda al enlace del perfil. (Contestar por API un mensaje directo falla con el error 10: probado el 27 dic 2026.)
- El repositorio es publico: no se imprime quien escribio ni que dijo.
"""
import json, re, urllib.parse

PAGINA = "https://carrito-azul.github.io/caminos-divinos-publicador/biblia/"

PALABRA = re.compile(r"\bb[ií]bl[ií]a\b", re.I)
PIDE = re.compile(r"\b(quiero|quisiera|deseo|dame|me das|env[ií]a|env[ií]ame|manda|m[aá]ndame|regal|gratis|gu[ií]a|libros?|por favor|"
                  r"porfa|porfis|pf|interesad[oa]|yo|me interesa)", re.I)
RELLENO = re.compile(r"\b(la|mi|hola|holi|buen[oa]s?|d[ií]as?|tardes?|noches?|am[eé]n|gracias|dios|bendiciones|please)\b", re.I)

DM = ("Respuesta automática de Caminos Divinos 🤍\n\nAquí tienes tu regalo: Job, Rut y Salmos explicados en palabras de hoy, para leer en el celular.\n\n"
      "{enlace}\n\nDeja tu correo y lo descargas ahí mismo. Es gratis.\n\n¿Prefieres hablar con una persona? Escríbelo aquí y te leemos.")
PUBLICAS = ["Te lo enviamos por mensaje 🤍 Si no lo ves, revisa tus solicitudes.", "¡Listo! 📖 Mira tus mensajes. Si no está, busca en solicitudes. 🤍",
            "Ya te escribimos por privado 🤍 Que te acompañe.", "Te llegó por mensaje 📖 Ojalá te sirva mucho.",
            "Enviado 🤍 Empieza por el libro que más necesites.", "Tu guía te espera en los mensajes 🤍 Gracias por pedirla.",
            "Ya va en camino a tus mensajes 🤍📖", "Revisa tus mensajes, ahí está tu regalo 🎁🤍"]
RESPALDO = ["Está en el enlace de nuestro perfil 📖🤍", "¡Claro! Entra al enlace de nuestro perfil y descárgalo 🤍",
            "Lo encuentras en el enlace de nuestro perfil 🤍 Es gratis."]
YOUTUBE = ["¡Es tuyo! 📖 El enlace está en el perfil del canal 🤍", "Lo encuentras en el enlace del perfil del canal 🤍 Es gratis.",
           "Entra al enlace del perfil del canal y descárgalo gratis 📖🤍"]


class Alto(Exception):
    """Meta o YouTube pidieron parar (limite, spam o bloqueo): la vuelta se corta y no se insiste."""


FRENO = re.compile(r"HTTP 429|\"code\": ?(4|17|32|341|368|613|80002|80006)\b|quotaExceeded|rateLimit|commentsSpam|processingFailure", re.I)


def frenar(e):
    if FRENO.search(str(e)):
        raise Alto("la red pidio parar")


def pide_regalo(texto, grave):
    """True si el texto pide el regalo. grave: la expresion regular de temas graves de cada archivo."""
    t = (texto or "").strip()
    if grave.search(t) or not PALABRA.search(t) or len(t) > 80:
        return False
    if PIDE.search(t):
        return True
    resto = RELLENO.sub(" ", PALABRA.sub(" ", t))
    return not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", resto)   # la palabra sola, con saludo o emojis


def elegir(opciones, usadas, n):
    libres = [o for o in opciones if o not in usadas] or opciones
    return libres[n % len(libres)]


def enlace(origen):
    return PAGINA + "?" + urllib.parse.urlencode({"de": origen})


def texto_dm(origen="ig-mensaje"):
    return DM.format(enlace=enlace(origen))


def privado_a_comentario(pedir, base, pagina_id, token, comentario_id):
    """Manda el regalo por privado a quien comento. Devuelve True si Meta lo acepto."""
    if not pagina_id:
        return False
    try:
        pedir(f"{base}/{pagina_id}/messages?" + urllib.parse.urlencode({"access_token": token}),
              json.dumps({"recipient": {"comment_id": comentario_id}, "message": {"text": texto_dm("ig-comentario")}}).encode(),
              {"Content-Type": "application/json"})
        return True
    except Exception as e:
        frenar(e)
        codigo = re.search(r"HTTP \d+", str(e))
        print("Privado BIBLIA rechazado:", codigo.group(0) if codigo else type(e).__name__)
        return False
