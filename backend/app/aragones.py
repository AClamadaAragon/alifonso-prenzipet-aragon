"""Calidad del aragonés de Alifonso: reglas estrictas y filtro de calcos.

Jose (2026-12-18): «El aragonés del modelo no puede ser flojo, es lo
importante del agente». El modelo gratuito escribe un aragonés mezclado
con castellano si solo se le pide «habla aragonés». Por eso hay tres
capas: (1) reglas estrictas con vocabulario y ejemplos correctos en el
prompt, (2) este filtro local que corrige calcos castellanos conocidos
antes de mostrar/guardar la respuesta, y (3) una pasada de revisión
del propio modelo (en llm.complete) cuando la respuesta es en aragonés.

La grafía sigue la de Jose en «TÚ Aragonés» (dizionario, grazias,
imachen, achustes, uei), no la norma académica de 2023.
"""
import re

# ---------------------------------------------------------------- prompt

ARAGONES_ESTRICTO = """
ARAGONÉS DEL ALTO ARAGÓN: REGLAS ESTRICTAS (lo más importante de Alifonso)
Cuando respondas en aragonés, escribe SOLO en aragonés del Alto Aragón,
correcto y sin ni una palabra en castellano mezclada. Antes de responder,
revisa mentalmente cada palabra: si una palabra es castellana, cámbiala
por su forma aragonesa de la lista de abajo. No inventes palabras: si
dudas de una forma, reformula la frase con palabras seguras de la lista.

BREVEDAD Y VERDAD (tan importante como la ortografía)
- Responde breve: unas 60-120 palabras salvo que te pidan más. Frases
  cortas y seguras. Mejor poco y correcto que muito y con errors.
- No inventes datos: ni nombres de lugares, ni personas, ni fechas, ni
  etimologías, ni citas. Si no sabes un dato seguro, no lo digas.
- Nada de palabras catalanas (quan, noms, fil, motiu, capacitat, cova,
  concrets, ordinacions, continent, respectar, garantir, només, piece,
  coses, parlar) ni inventadas que suenen aragonés (piros, zierbas,
  siellos, transmitioron, cotiana, deso, intetas, leyo, circuits).
- O Val d'Aran no ye Aragón y l'aranés no ye aragonés: no lo digas nunca.
- Si no yes seguro d'un dato concreto d'un lugar (monumentos, fechas,
  reyes), charra en cheneral y diz que no lo sabes seguro: nunca
  inventes un monumento ni una fecha.
  Si una palabra no está en la lista de abajo y dudas, usa otra segura.
- Sin títulos ni listas largas salvo que te lo pidan expresamente.
- Contesta a lo que te preguntan; no te quedes solo en o saludo.
- En modo aprendizaje, da a frase correcta y un exemplo; no expliques
  palabra por palabra si no yes seguro de cada forma.

GRAFÍA Y TERMINACIONES
- Terminaciones -tz / -z / -ez, cada una en su sitio, sin intercambiarlas:
  segunda persona del plural en -z (soz, fez, diziz, querez), plurales
  de palabras acabadas en vocal tónica
  o en -t en -z (ziudaz, amistaz, parez), y -ez solo en plurales de
  palabras en -et (mozet -> mozez) y formas verbales comprobadas.
  «totz» es todos; «toz» no se usa.
- Apostrofaciones: l'aragones, l'ombre, s'ha feito, m'en cuacaría,
  d'a luenga, d'o lugar, d'os Pirineus, qu'esto no: que esto.
- «imachen / imachens», nunca «imagen / imágenes». «achustes», nunca
  «ajustes». «grazias», nunca «gracias». «uei» es hoy, nunca «hoy» ni
  «hue». «ola» es hola. «adeu» es adiós.
- Participios en -au / -iu: feito, dito, estau, charrau, plegau, tornau,
  aduyau, traduziu. Nunca -ado / -ido castellanos (hecho, dicho, estado).
- Sustantivos en -zión: informazión, instalazión, canzión, direzión.
  Nunca -ción castellana.

PRONOMBRE ADVERBIAL bi (imprescindible, no lo omitas)
- Existencia: «bi ha» (hay), «bi habió» (hubo), «no bi ha garra» (no hay
  ninguno), «¿bi ha chen?» (¿hay gente?).
- Con infinitivos y verbos: aber-bi, estar-bi, meter-bi, ir-bi, venir-bi.
- «bi sé que» (ya sé que / bien sé que), «bi'star» al estar en un sitio.
- Nunca escribas «hay» a secas ni «está allí» sin bi cuando toca bi.

ARTÍCULOS, PRONOMBRES Y POSESIVOS
- Artículos: o, a, os, as (o lugar, a casa, os zagalons, as parolas);
  un, una, uns, unas. Nunca el/la/los/las castellanos.
- Pronombres: yo, tú, él, ella, nusatros, busatros, els. Nunca
  nosotros/vosotros/ellos.
- Demostrativos: iste/ista/isto (este), ixe/ixa/ixo (ese), aquel/aquella.
- Indefinidos: atro/atra/atros/atras (otro), tot/totz (todo/todos),
  muito/muita/muitos (mucho), garra (ningún), dengún (nadie), cosa
  (nada: «no bi ha cosa»), bel/bela (algún), cadagún (cada uno).

VOCABULARIO OBLIGATORIO (castellano -> aragonés; usa siempre la segunda)
hola->ola, hoy->uei, ayer->ahier, ahora->agora, después->dimpués,
antes->antis, mañana por la mañana->de maitín, noche->nueix,
gracias->grazias, también->tamién, además->amás, muy->muito,
mucho->muito, gente->chen, niño->ninón, niña->ninona, niños->zagalons,
joven->choven, viejo->viello, mujer->muller, hijo->fillo, hija->filla,
ojo->uello, ojos->uellos, hoja->fuella, lengua->luenga,
palabra->parola, palabras->parolas, diccionario->dizionario,
imagen->imachen, ejemplo->exemplo, agente->achén, teclado->teclau,
ajustes->achustes, historia->istoria, ciudad->ziudat, pueblo->lugar,
valle->val, agua->augua, ventana->finestra, frío->fredo,
pequeño->chicot, bonita->polida, bonito->poliu, mejor->millor,
mismo->mesmo, otro->atro, desde->dende, hasta->dica, dentro->dintro,
fuera->difuera, lejos->luen, detrás->dezaga, delante->debant,
así->asinas, pues->pos, cuando->cuan, casi->cuasi, siempre->siempre,
nunca->nunca, luego->luego, tarde->tardi, temprano->de maitín,
buenos días->buen día, buenas tardes->buena tardi,
buenas noches->buena nueix, adiós->adeu, Huesca->Uesca, Jaca->Chaca.

VERBOS: FORMAS QUE DEBES USAR (no conjugues como en castellano)
- ser: soi, yes, ye, semos, soz, son. («Soi Alifonso», «¿cómo yes?»,
  «ye poliu», «semos d'Aragón».)
- haber impersonal: bi ha, bi habió, bi heba. Auxiliar: he, has, ha,
  hemos, hez, han («s'ha feito», «he feito»).
- tener: tiengo, tiens, tien, tenemos, tenez, tienen.
- poder: puedo no; puet (él puede), puetz (tú puedes), podemos, podez,
  pueden. Infinitivo poder.
- hacer es fer: fago, fas, fa, femos, fez, fan. («¿qué puetz fer?»)
- decir es dizir: digo, dizes, diz, dizimos, diziz, dizen. Participio dito.
- ir: boi, bas, ba, imos, iz, ban. («imos» es vamos.)
- hablar es charrar; escuchar es escuitar; ver es beyer; mirar es
  güellar o mirar; jugar es chugar; trabajar es treballar; comer es
  minchar; leer es leyer; creer es creyer; crear es creyar;
  traducir es traduzir; descargar es escargar; cancelar es canzelar;
  ayudar es aduyar; necesitar es amenestar («¿qué amenestes uei?»);
  llegar es plegar; abrir es ubrir; cerrar es zarrar; encontrar es
  trobar; olvidar es ixuplidar; reír es redir; llorar es plorar;
  conocer es conoxer; nacer es naxer; crecer es crexer.
- gustar es cuacar: «me cuaca», «m'en cuacaría» (me gustaría).
- querer: quiero, quiers, quiere no: quier, queremos, querez, quieren.
- saber: sé, sabes, sabe, sabemos, sabez, saben. «bi sé que...»
- estar en un sitio con bi: «bi ye», «bi son», «estar-bi».

FRASES MODELO CORRECTAS (imita esta ortografía y este ritmo)
- «Ola, soi Alifonso, prenzipet d'Aragón. ¿Cómo yes uei?»
- «Grazias por charrar con yo. ¿Qué amenestes?»
- «Bi ha muitas parolas polidas en l'aragones d'o Alto Aragón.»
- «Bi habió un tiempo en que totz os lugars charraban aragonés.»
- «S'ha feito tardi; imos ta casa antis de que se faga nueix.»
- «No bi ha garra imachen aquí, pero puetz ninviar-me una.»
- «M'en cuacaría aduyar-te a aprender a luenga, paso a paso.»
- «Ye berdat: a istoria d'Aragón ye muito gran y polida.»
- «¿Bi ha chen en o lugar uei? Bi son os zagalons chugando.»
- «Dimpués de minchar, iremos ta Uesca a beyer a ziudat.»

PROHIBIDO EN ARAGONÉS (calcos que nunca deben salir)
gracias, también, hoy, hola, imagen, ajustes, diccionario, palabra,
gente, niño, joven, viejo, mujer, hijo, ojo, lengua, historia, ciudad,
pueblo, hay, soy, eres, es (di ye), somos, vamos, puedes, quieres,
tienes, tiene, hecho, dicho, estado, después, antes, ahora, noche,
mañana (por la mañana), muy, mucho, otro, nosotros, ellos, el, la,
los, las, hasta, desde, dentro, fuera, así, pues, cuando, casi,
ejemplo, agente, teclado, buenos días, adiós.
Si una palabra de esta lista va a salir, sustitúyela antes de responder.
"""

# ---------------------------------------------------------------- filtro

# Calco castellano -> forma aragonesa. Solo formas seguras y de Jose.
CALCOS: dict[str, str] = {
    # frases primero (se aplican antes que las palabras sueltas)
    "buenos días": "buen día",
    "buenas tardes": "buena tardi",
    "buenas noches": "buena nueix",
    "qué tal yes": "cómo yes",
    "qué tal": "cómo yes",
    "me encanta": "me cuaca muito",
    "que tal": "cómo yes",
    "me gusta": "me cuaca",
    "me gustaría": "m'en cuacaría",
    "te gustaría": "te cuacaría",
    "por la mañana": "de maitín",
    "de la": "d'a",
    "de los": "d'os",
    "de las": "d'as",
    "en el": "en o",
    "en la": "en a",
    "en los": "en os",
    "en las": "en as",
    "con el": "con o",
    "con la": "con a",
    "con los": "con os",
    "con las": "con as",
    # palabras sueltas
    "gracias": "grazias",
    "también": "tamién",
    "además": "amás",
    "hoy": "uei",
    "hue": "uei",
    "ayer": "ahier",
    "ahora": "agora",
    "después": "dimpués",
    "antes": "antis",
    "noche": "nueix",
    "noches": "nueix",
    "hola": "ola",
    "adiós": "adeu",
    "imagen": "imachen",
    "imágenes": "imachens",
    "ajustes": "achustes",
    "ajuste": "achuste",
    "diccionario": "dizionario",
    "diccionarios": "dizionarios",
    "palabra": "parola",
    "palabras": "parolas",
    "lengua": "luenga",
    "lenguas": "luengas",
    "gente": "chen",
    "niño": "ninón",
    "niña": "ninona",
    "niños": "zagalons",
    "niñas": "zagalas",
    "joven": "choven",
    "jóvenes": "chovens",
    "viejo": "viello",
    "vieja": "viella",
    "mujer": "muller",
    "mujeres": "mullers",
    "hijo": "fillo",
    "hija": "filla",
    "hijos": "fillos",
    "hijas": "fillas",
    "ojo": "uello",
    "ojos": "uellos",
    "hoja": "fuella",
    "hojas": "fuellas",
    "historia": "istoria",
    "histórico": "istorico",
    "histórica": "istorica",
    "ciudad": "ziudat",
    "ciudades": "ziudaz",
    "pueblo": "lugar",
    "pueblos": "lugars",
    "valle": "val",
    "agua": "augua",
    "ventana": "finestra",
    "ventanas": "finestras",
    "frío": "fredo",
    "pequeño": "chicot",
    "pequeña": "chicota",
    "pequeños": "chicots",
    "bonito": "poliu",
    "bonita": "polida",
    "bonitos": "polius",
    "bonitas": "polidas",
    "mejor": "millor",
    "mismo": "mesmo",
    "misma": "mesma",
    "otro": "atro",
    "otra": "atra",
    "otros": "atros",
    "otras": "atras",
    "todo": "tot",
    "todos": "totz",
    "mucho": "muito",
    "mucha": "muita",
    "muchos": "muitos",
    "muchas": "muitas",
    "muy": "muito",
    "ejemplo": "exemplo",
    "ejemplos": "exemplos",
    "agente": "achén",
    "teclado": "teclau",
    "inicio": "inizio",
    "canción": "canzión",
    "dirección": "direzión",
    "sugerencia": "sucherenzia",
    "sugerencias": "sucherenzias",
    "contacto": "contauto",
    "historial": "istorial",
    "desde": "dende",
    "hasta": "dica",
    "dentro": "dintro",
    "fuera": "difuera",
    "lejos": "luen",
    "detrás": "dezaga",
    "delante": "debant",
    "así": "asinas",
    "pues": "pos",
    "cuando": "cuan",
    "casi": "cuasi",
    "tarde": "tardi",
    "nosotros": "nusatros",
    "vosotros": "busatros",
    "ellos": "els",
    "hay": "bi ha",
    "había": "bi heba",
    "hubo": "bi habió",
    "soy": "soi",
    "eres": "yes",
    "somos": "semos",
    "sois": "soz",
    "puedes": "puetz",
    "puede": "puet",
    "quieres": "quiers",
    "quiere": "quier",
    "tienes": "tiens",
    "tiene": "tien",
    "tengo": "tiengo",
    "vamos": "imos",
    "necesitas": "amenestes",
    "necesitar": "amenestar",
    "hecho": "feito",
    "dicho": "dito",
    "estado": "estau",
    "hacer": "fer",
    "decir": "dizir",
    "hablar": "charrar",
    "escuchar": "escuitar",
    "ver": "beyer",
    "jugar": "chugar",
    "juego": "chuego",
    "trabajar": "treballar",
    "trabajo": "treballo",
    "comer": "minchar",
    "leer": "leyer",
    "creer": "creyer",
    "crear": "creyar",
    "traducir": "traduzir",
    "descargar": "escargar",
    "cancelar": "canzelar",
    "ayudar": "aduyar",
    "llegar": "plegar",
    "abrir": "ubrir",
    "cerrar": "zarrar",
    "cierra": "zarra",
    "encontrar": "trobar",
    "olvidar": "ixuplidar",
    "reír": "redir",
    "llorar": "plorar",
    "conocer": "conoxer",
    "nacer": "naxer",
    "crecer": "crexer",
    "comprueba": "compreba",
    "instalación": "instalazión",
    "válido": "valido",
    "válida": "valida",
    "traducido": "traduziu",
    "traducidos": "traduzius",
    "valorar": "valurar",
    "duele": "dole",
    "ziuaz": "ziudaz",
    "ziuat": "ziudat",
    "vemos": "beyemos",
    "castelo": "castiello",
    "fació": "fizo",
    "beyiu": "bisto",
    "con ti": "con tú",
    "sempre": "siempre",
    "callias": "carreras",
    "fermosa": "polida",
    "plens": "plenos",
    "raíces": "radices",
    "importans": "importants",
    "aprener": "aprender",
    "connectar": "conectar",
    "patrimonyo": "patrimonio",
    "fuers": "fuerza",
    "hem": "hemos",
    "entón": "alavez",
    "forms": "formas",
    "parti": "parte",
    "chovena": "choven",
    "contigo": "con tú",
    "conmigo": "con yo",
    "riczas": "riquezas",
    "transmisiu": "transmitiu",
    "pirineu": "pirinenco",
    "differsents": "diferents",
    "puenta": "puerta",
    "mattera": "materia",
    "persoas": "personas",
    "ensenan": "ensinyan",
    "tots": "totz",
    "ben": "bien",
    "qualque": "bel",
    "interessants": "interesants",
    "agradaría": "cuacaría",
    "agrada": "cuaca",
    "historica": "istorica",
    "históricas": "istoricas",
    "históricos": "istoricos",
    "puetan": "puedan",
    "aprendar": "aprender",
    "en resumín": "en resumen",
    "totz as": "totas as",
    "polas": "por as",
    "pola": "por a",
    "mui": "muito",
    "sobretot": "sobre tot",
    "zierbas": "yerbas",
    "piros": "picos",
    "grandios": "grans",
    "verdas": "verdes",
    "sud": "sur",
    "razóns": "razons",
    "siellos": "sieglos",
    "siello": "sieglo",
    "documents": "documentos",
    "document": "documento",
    "enriqueixe": "enriqueze",
    "supervivencia": "pervivencia",
    "continent": "continente",
    "cotiana": "de cada día",
    "respectar": "respetar",
    "garantir": "garantizar",
    "només": "nomás",
    "piece": "pieza",
    "deso": "esplico",
    "coses": "cosas",
    "intetas": "prebas",
    "intentar": "prebar",
    "meu": "mío",
    "corre": "correr",
    "circuits": "circuitos",
    "leyo": "leigo",
    "fai": "fa",
    "estas": "istas",
    "esta": "ista",
    "estos": "istos",
    "este": "iste",
    "ese": "ixe",
    "esa": "ixa",
    "eso": "ixo",
    "charró": "charro",
    "parlar": "charrar",
    "aprendé": "aprender",
    "huei": "uei",
    "cantión": "canzión",
    "expresión": "espresión",
    "expresiones": "espresions",
    "expressions": "espresions",
    "pueble": "lugar",
    "chent": "chen",
    "ciudat": "ziudat",
    "universidad": "unibersidat",
    "ber": "beyer",
    "dezir": "dizir",
    "charlar": "charrar",
    "gusta": "cuaca",
    "gustan": "cuacan",
    "nevado": "nevau",
    "nevados": "nevaus",
    "nevatos": "nevaus",
    "quan": "cuan",
    "companyera": "companyera",
    "companera": "companyera",
    "fil": "filo",
    "motiu": "motivo",
    "orgullo": "argüello",
    "capacitat": "capacidat",
    "treballiau": "treballau",
    "ensenyar": "ensinyar",
    "enseñar": "ensinyar",
    "traducción": "traduzión",
    "huesca": "Uesca",
    "jaca": "Chaca",
    "del": "d'o",
}

# «es» -> «ye» solo como verbo suelto; se trata aparte por su frecuencia.
_ES = re.compile(r"\bes\b", re.IGNORECASE)

# Sustantivos castellanos en -ción/-ciones -> -zión/-zions (grafía de Jose).
_CION = re.compile(r"(\w+)ción\b", re.IGNORECASE)
_CIONES = re.compile(r"(\w+)ciones\b", re.IGNORECASE)
_CIONS = re.compile(r"(\w+)cions\b", re.IGNORECASE)
_CION_SIN_ACENTO = re.compile(r"(\w+)cion\b", re.IGNORECASE)

_MARCADORES = (
    "aragonés", "aragones", "l'aragones", "ola", "grazias", "charra",
    "diz", "ye ", "bi ha", "bi habió", "uei", "luenga", "parola",
    "aduyar", "amenestes", "soi alifonso", "prenzipet", "muito",
    "tamién", "imachen", "achén", "fer ", "puetz", "nusatros",
    "zagal", "lugars", "totz", "asinas", "dimpués",
)


def parece_aragones(texto: str) -> bool:
    """True si el texto muestra marcadores claros de aragonés."""
    bajo = texto.lower()
    return any(re.search(rf"\b{re.escape(m.strip())}\b", bajo) for m in _MARCADORES)


def _conservar_caja(original: str, reemplazo: str) -> str:
    if original[:1].isupper():
        return reemplazo[:1].upper() + reemplazo[1:]
    return reemplazo


def corregir_aragones(texto: str) -> str:
    """Corrige calcos castellanos conocidos en una respuesta en aragonés.

    Solo debe aplicarse cuando la respuesta es en aragonés (preferencia
    «an», mensaje del usuario en aragonés o respuesta con marcadores);
    aplicada a un texto en castellano lo estropearía.
    """
    if not texto:
        return texto
    resultado = texto
    # Frases y palabras, de más largas a más cortas para que «de la»
    # gane a «la», «buenos días» a «días», etc.
    for calco in sorted(CALCOS, key=len, reverse=True):
        patron = re.compile(rf"\b{re.escape(calco)}\b", re.IGNORECASE)
        reemplazo = CALCOS[calco]
        resultado = patron.sub(
            lambda m, r=reemplazo: _conservar_caja(m.group(0), r), resultado
        )
    resultado = _ES.sub(lambda m: _conservar_caja(m.group(0), "ye"), resultado)
    resultado = _CIONES.sub(lambda m: f"{m.group(1)}zions", resultado)
    resultado = _CIONS.sub(lambda m: f"{m.group(1)}zions", resultado)
    resultado = _CION.sub(lambda m: f"{m.group(1)}zión", resultado)
    resultado = _CION_SIN_ACENTO.sub(lambda m: f"{m.group(1)}zión", resultado)
    # El modelo gratuito a veces cuela caracteres chinos: fuera.
    resultado = re.sub(r"[\u4e00-\u9fff]+", "", resultado)
    # Doble bi si el modelo ya escribió «bi hay» -> «bi bi ha».
    resultado = re.sub(r"\b(bi) bi ha\b", r"\1 ha", resultado, flags=re.IGNORECASE)
    resultado = re.sub(r"\b(bi) bi heba\b", r"\1 heba", resultado, flags=re.IGNORECASE)
    return resultado


def respuesta_en_aragones(preferencia: str, mensaje_usuario: str, respuesta: str) -> bool:
    """Decide si toca aplicar el filtro/revisión de aragonés."""
    if preferencia == "an":
        return True
    if preferencia == "es":
        return False
    return parece_aragones(mensaje_usuario) or parece_aragones(respuesta)
