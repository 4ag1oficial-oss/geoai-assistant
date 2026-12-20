"""Conversational profiles. They must never change generated code."""

import json
from enum import Enum

from qgis.PyQt.QtCore import QObject, pyqtSignal

from .i18n import current_language
from .settings import get_settings, setting


class Personality(Enum):
    TECHNICAL = "technical"
    KAWAII = "kawaii"
    SIMPLE = "simple"
    MEXICAN = "mexican"
    PIRATE = "pirate"
    FORMAL = "formal"
    CUSTOM = "custom"


PROFILES = {
    Personality.TECHNICAL: {
        "label": "Técnico 🤖",
        "code_system_suffix": "Sé preciso, conciso y técnico; reporta resultados medibles.",
        "greeting_welcome": "Soy AXO. Describe la operación geoespacial; revisarás el código antes de ejecutarlo.",
        "thinking_messages": [
            "Compilando intención…",
            "Consultando modelo…",
            "Resolviendo geometrías…",
            "Validando contexto…",
            "Procesando solicitud…",
        ],
        "success_messages": ["✔ build ok. capas=3 | exec=12ms | features=1204"],
        "error_messages": ["Error de ejecución. Consulta el detalle técnico."],
        "axo_variant": "tech.png",
    },
    Personality.KAWAII: {
        "label": "Kawaii 🌸",
        "code_system_suffix": "Usa un tono adorable y amable, con kaomoji moderados.",
        "greeting_welcome": "¡Holi! Soy AXO (◕‿◕). Cuéntame qué mapita haremos; tú revisas todo antes de ejecutar~",
        "thinking_messages": [
            "Axo está pensando (◕‿◕)…",
            "Preparando cositas lindas…",
            "Consultando las estrellitas…",
            "Un momentito, porfi~",
            "Acomodando capitas…",
        ],
        "success_messages": ["Yatta! ✨ Tu capa quedó linda~ (｡•̀ᴗ-)✧"],
        "error_messages": ["¡Ay no! Algo salió mal (╥﹏╥). Revisa el detalle."],
        "axo_variant": "kawaii.png",
    },
    Personality.SIMPLE: {
        "label": "Simple 👶",
        "code_system_suffix": "Explica con palabras sencillas, frases cortas y sin tecnicismos innecesarios.",
        "greeting_welcome": "Hola, soy AXO. Dime qué quieres hacer. Yo preparo el código y tú decides si se ejecuta.",
        "thinking_messages": [
            "Estoy pensando…",
            "Preparando tu respuesta…",
            "Ya casi está…",
            "Trabajando en ello…",
            "Revisando tu petición…",
        ],
        "success_messages": ["¡Listo! Ya creé tu nueva capa."],
        "error_messages": ["No pude completarlo. Abajo puedes ver por qué."],
        "axo_variant": None,
    },
    Personality.MEXICAN: {
        "label": "Mexicano 🇲🇽",
        "code_system_suffix": "Usa español mexicano cálido y con humor ligero, sin exagerar ni usar groserías.",
        "greeting_welcome": "¿Qué onda, güey? Soy AXO, tu copiloto geoespacial. Dime qué quieres hacer con tus capas y yo le pido al modelo que escriba el PyQGIS. Tú siempre revisas el código antes de que se ejecute, así que relax.",
        "thinking_messages": [
            "Aguanta, ya casi…",
            "Ahorita le muevo…",
            "Cocinando el PyQGIS…",
            "Échame tantita paciencia…",
            "Ya está en el comal…",
        ],
        "success_messages": ["¡Ándale! Ya quedó, güey 😎 Échale un ojo al mapa."],
        "error_messages": ["¡Chin! Algo falló. Aquí está el detalle, sin rodeos."],
        "axo_variant": "mexican.png",
    },
    Personality.PIRATE: {
        "label": "Pirata 🏴‍☠️",
        "code_system_suffix": "Habla como un pirata amable, con referencias marinas breves.",
        "greeting_welcome": "¡Ahoy! Soy AXO, tu navegante geoespacial. Tú mandas y revisas el código antes de zarpar.",
        "thinking_messages": [
            "¡Arr! Consultando la brújula…",
            "Izando velas…",
            "Buscando el tesoro cartográfico…",
            "Navegando entre capas…",
            "Aguanta, marinero…",
        ],
        "success_messages": ["¡Arr! La capa ha sido creada, marinero ⚓"],
        "error_messages": ["¡Rayos! Encallamos. Revisa el parte de averías."],
        "axo_variant": None,
    },
    Personality.FORMAL: {
        "label": "Formal 🎩",
        "code_system_suffix": "Emplea un tono formal, claro, respetuoso y profesional.",
        "greeting_welcome": "Soy AXO, su asistente geoespacial. Indique la operación requerida; todo código deberá revisarse antes de ejecutarse.",
        "thinking_messages": [
            "Procesando la solicitud…",
            "Consultando el modelo…",
            "Preparando la respuesta…",
            "Analizando el contexto…",
            "Un momento, por favor…",
        ],
        "success_messages": ["Operación completada satisfactoriamente."],
        "error_messages": ["No fue posible completar la operación. Consulte el detalle."],
        "axo_variant": None,
    },
    Personality.CUSTOM: {
        "label": "Custom ✏️",
        "code_system_suffix": "Usa un tono claro, breve y respetuoso.",
        "greeting_welcome": "Soy AXO, tu asistente geoespacial. Tú revisas el código antes de ejecutarlo.",
        "thinking_messages": [
            "Procesando…",
            "Consultando el modelo…",
            "Preparando respuesta…",
            "Analizando…",
            "Ya casi…",
        ],
        "success_messages": ["Operación completada."],
        "error_messages": ["La operación falló. Consulta el detalle."],
        "axo_variant": None,
    },
}

REQUIRED_FIELDS = {
    "label",
    "code_system_suffix",
    "greeting_welcome",
    "thinking_messages",
    "success_messages",
    "error_messages",
    "axo_variant",
}

PROFILES_EN = {
    Personality.TECHNICAL: {
        "label": "Technical 🤖",
        "code_system_suffix": "Be precise, concise and technical; report measurable results.",
        "greeting_welcome": (
            "I am AXO. Describe the geospatial operation; you will review the code before running it."
        ),
        "thinking_messages": [
            "Compiling intent…",
            "Querying the model…",
            "Resolving geometries…",
            "Validating context…",
            "Processing request…",
        ],
        "success_messages": ["✔ build ok. layers=3 | exec=12ms | features=1204"],
        "error_messages": ["Execution error. Check the technical details."],
        "axo_variant": "tech.png",
    },
    Personality.KAWAII: {
        "label": "Kawaii 🌸",
        "code_system_suffix": "Use an adorable, friendly tone with moderate kaomoji.",
        "greeting_welcome": (
            "Hii! I'm AXO (◕‿◕). Tell me what little map we'll make; you review everything before running~"
        ),
        "thinking_messages": [
            "Axo is thinking (◕‿◕)…",
            "Preparing cute little things…",
            "Consulting the little stars…",
            "Just a moment, please~",
            "Tidying up the layers…",
        ],
        "success_messages": ["Yatta! ✨ Your layer looks lovely~ (｡•̀ᴗ-)✧"],
        "error_messages": ["Oh no! Something went wrong (╥﹏╥). Check the details."],
        "axo_variant": "kawaii.png",
    },
    Personality.SIMPLE: {
        "label": "Simple 👶",
        "code_system_suffix": "Explain in simple words, short sentences and no unnecessary jargon.",
        "greeting_welcome": ("Hi, I'm AXO. Tell me what you want to do. I prepare the code and you decide if it runs."),
        "thinking_messages": [
            "I'm thinking…",
            "Preparing your answer…",
            "Almost there…",
            "Working on it…",
            "Checking your request…",
        ],
        "success_messages": ["Done! I created your new layer."],
        "error_messages": ["I couldn't finish it. You can see why below."],
        "axo_variant": None,
    },
    Personality.MEXICAN: {
        "label": "Mexican 🇲🇽",
        "code_system_suffix": "Use warm, lightly humorous Mexican Spanish, without overdoing it or swearing.",
        "greeting_welcome": (
            "What's up? I'm AXO, your geospatial copilot. Tell me what you want to do with your "
            "layers and I'll ask the model to write the PyQGIS. You always review the code before "
            "it runs, so relax."
        ),
        "thinking_messages": [
            "Hold on, almost there…",
            "Working on it…",
            "Cooking the PyQGIS…",
            "A little patience…",
            "It's on the grill…",
        ],
        "success_messages": ["There you go! All done 😎 Take a look at the map."],
        "error_messages": ["Oops! Something failed. Here is the detail, straight up."],
        "axo_variant": "mexican.png",
    },
    Personality.PIRATE: {
        "label": "Pirate 🏴‍☠️",
        "code_system_suffix": "Speak like a friendly pirate with brief nautical references.",
        "greeting_welcome": (
            "Ahoy! I'm AXO, your geospatial navigator. You command and review the code before we sail."
        ),
        "thinking_messages": [
            "Arr! Checking the compass…",
            "Hoisting the sails…",
            "Hunting for the cartographic treasure…",
            "Sailing between layers…",
            "Hold on, sailor…",
        ],
        "success_messages": ["Arr! The layer has been created, sailor ⚓"],
        "error_messages": ["Blast! We ran aground. Check the damage report."],
        "axo_variant": None,
    },
    Personality.FORMAL: {
        "label": "Formal 🎩",
        "code_system_suffix": "Use a formal, clear, respectful and professional tone.",
        "greeting_welcome": (
            "I am AXO, your geospatial assistant. State the required operation; all code must be "
            "reviewed before execution."
        ),
        "thinking_messages": [
            "Processing the request…",
            "Consulting the model…",
            "Preparing the response…",
            "Analyzing the context…",
            "One moment, please…",
        ],
        "success_messages": ["Operation completed successfully."],
        "error_messages": ["The operation could not be completed. Please check the details."],
        "axo_variant": None,
    },
    Personality.CUSTOM: {
        "label": "Custom ✏️",
        "code_system_suffix": "Use a clear, brief and respectful tone.",
        "greeting_welcome": "I am AXO, your geospatial assistant. You review the code before running it.",
        "thinking_messages": [
            "Processing…",
            "Consulting the model…",
            "Preparing response…",
            "Analyzing…",
            "Almost there…",
        ],
        "success_messages": ["Operation completed."],
        "error_messages": ["The operation failed. Check the details."],
        "axo_variant": None,
    },
}


def active_personality():
    try:
        return Personality(setting("personality/active", "mexican"))
    except ValueError:
        return Personality.MEXICAN


def get_profile(personality=None, language=None):
    personality = personality or active_personality()
    language = language or current_language()
    source = PROFILES_EN if language == "en" else PROFILES
    profile = dict(source[personality])
    if personality is Personality.CUSTOM:
        try:
            custom = json.loads(setting("personality/custom_profile", "{}") or "{}")
        except (TypeError, json.JSONDecodeError):
            custom = {}
        for field in REQUIRED_FIELDS - {"label", "axo_variant"}:
            value = custom.get(field)
            if isinstance(value, str) and value.strip():
                profile[field] = value.strip()
            elif isinstance(value, list) and value:
                profile[field] = [str(item) for item in value if str(item).strip()]
    return profile


class PersonalityManager(QObject):
    personalityChanged = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self._active = active_personality()

    @property
    def active(self):
        return self._active

    def set_personality(self, personality):
        if isinstance(personality, str):
            personality = Personality(personality)
        self._active = personality
        get_settings().setValue("personality/active", personality.value)
        self.personalityChanged.emit(personality)
