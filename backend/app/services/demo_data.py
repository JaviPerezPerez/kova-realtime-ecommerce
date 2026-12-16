"""Catálogo de demostración: 4 categorías, 16 productos. Marcas y modelos ficticios.

Variantes: (nombre, opciones, precio en céntimos, stock).
"""

CATEGORIES = [
    ("teclados", "Teclados mecánicos", "Switches, chasis y distribuciones para escribir todo el día."),
    ("monitores", "Monitores", "Paneles calibrados para código, diseño y lectura."),
    ("audio", "Audio", "Auriculares, micrófonos y altavoces de escritorio."),
    ("ergonomia", "Ergonomía", "Lo que sostiene el cuerpo mientras trabajas."),
]


def _p(category, slug, name, brand, tagline, description, specs, variants):
    return {
        "category": category, "slug": slug, "name": name, "brand": brand, "tagline": tagline,
        "description": description, "specs": specs, "variants": variants,
    }


PRODUCTS = [
    # ── Teclados ─────────────────────────────────────────────────
    _p("teclados", "kova-k75", "K75", "Kova", "75 % en aluminio, montaje gasket",
       "Chasis CNC, placa flotante y espuma multicapa. Hot-swap de 5 pines y conexión triple.",
       {"Distribución": "75 % ISO-ES", "Conexión": "USB-C, 2,4 GHz, Bluetooth 5.1", "Batería": "4.000 mAh", "Peso": "1,6 kg"},
       [("Grafito · Brown", {"color": "Grafito", "switch": "Brown"}, 18900, 42),
        ("Grafito · Red", {"color": "Grafito", "switch": "Red"}, 18900, 27),
        ("Arena · Brown", {"color": "Arena", "switch": "Brown"}, 19900, 3)]),
    _p("teclados", "nordlys-tkl", "TKL One", "Nordlys", "Tenkeyless silencioso para oficina",
       "Switches lineales lubricados de fábrica y estabilizadores de tornillo. Pensado para no oírse en una llamada.",
       {"Distribución": "TKL ISO-ES", "Conexión": "USB-C", "Keycaps": "PBT doble inyección", "Peso": "1,1 kg"},
       [("Blanco · Silent Red", {"color": "Blanco", "switch": "Silent Red"}, 13900, 31),
        ("Negro · Silent Red", {"color": "Negro", "switch": "Silent Red"}, 13900, 18)]),
    _p("teclados", "kova-lp60", "LP60", "Kova", "Perfil bajo, 17 mm de altura",
       "Un 60 % plano para mochila y escritorios pequeños, con switches ópticos de recorrido corto.",
       {"Distribución": "60 % ISO-ES", "Conexión": "USB-C, Bluetooth 5.1", "Batería": "2.200 mAh", "Peso": "540 g"},
       [("Plata · Optical Linear", {"color": "Plata", "switch": "Optical Linear"}, 10900, 4),
        ("Grafito · Optical Linear", {"color": "Grafito", "switch": "Optical Linear"}, 10900, 22)]),
    _p("teclados", "atelier-split", "Split 42", "Atelier", "Teclado partido columnar",
       "Dos mitades con disposición columnar y clúster de pulgar. Firmware abierto y remapeable.",
       {"Distribución": "Split 42 teclas", "Conexión": "USB-C", "Firmware": "QMK", "Peso": "690 g"},
       [("Negro · Tactile", {"color": "Negro", "switch": "Tactile"}, 24900, 9),
        ("Negro · Linear", {"color": "Negro", "switch": "Linear"}, 24900, 0)]),
    # ── Monitores ────────────────────────────────────────────────
    _p("monitores", "lumen-27q", "27Q", "Lumen", "27 pulgadas QHD calibrado de fábrica",
       "Panel IPS con ΔE < 2, USB-C de 90 W y peana con giro a vertical.",
       {"Panel": "IPS 27\"", "Resolución": "2560 × 1440", "Refresco": "120 Hz", "Puertos": "USB-C 90 W, DP 1.4, HDMI 2.0"},
       [("Plata", {"color": "Plata", "size": "27\""}, 42900, 15),
        ("Negro", {"color": "Negro", "size": "27\""}, 41900, 11)]),
    _p("monitores", "lumen-32k", "32K Studio", "Lumen", "4K de 32 pulgadas para trabajo de color",
       "Cobertura del 98 % DCI-P3, acabado antirreflejo y KVM integrado para dos equipos.",
       {"Panel": "IPS Black 32\"", "Resolución": "3840 × 2160", "Refresco": "60 Hz", "Puertos": "Thunderbolt 4, DP 1.4"},
       [("Plata", {"color": "Plata", "size": "32\""}, 89900, 6)]),
    _p("monitores", "lumen-34w", "34W Curve", "Lumen", "Ultrapanorámico curvo 21:9",
       "Curvatura 1900R y modo de imagen partida: editor a un lado, documentación al otro.",
       {"Panel": "VA 34\" curvo", "Resolución": "3440 × 1440", "Refresco": "144 Hz", "Puertos": "USB-C 65 W, DP 1.4"},
       [("Negro", {"color": "Negro", "size": "34\""}, 57900, 2)]),
    _p("monitores", "folio-16", "Folio 16", "Folio", "Monitor portátil de 16 pulgadas",
       "Un solo cable USB-C, 780 gramos y funda que hace de soporte.",
       {"Panel": "IPS 16\"", "Resolución": "1920 × 1200", "Refresco": "60 Hz", "Peso": "780 g"},
       [("Grafito", {"color": "Grafito", "size": "16\""}, 24900, 19)]),
    # ── Audio ────────────────────────────────────────────────────
    _p("audio", "tono-h1", "H1", "Tono", "Auriculares abiertos de referencia",
       "Drivers dinámicos de 40 mm y diadema de acero. Almohadillas y cable reemplazables.",
       {"Tipo": "Circumaurales abiertos", "Impedancia": "80 Ω", "Respuesta": "10 Hz – 38 kHz", "Peso": "285 g"},
       [("Negro", {"color": "Negro"}, 22900, 24),
        ("Marfil", {"color": "Marfil"}, 22900, 8)]),
    _p("audio", "tono-anc", "ANC Air", "Tono", "Inalámbricos con cancelación activa",
       "Cancelación híbrida, multipunto a dos dispositivos y 38 horas de autonomía.",
       {"Tipo": "Circumaurales cerrados", "Autonomía": "38 h", "Códecs": "AAC, aptX Adaptive", "Peso": "252 g"},
       [("Grafito", {"color": "Grafito"}, 27900, 33),
        ("Arena", {"color": "Arena"}, 27900, 1)]),
    _p("audio", "tono-m2", "M2", "Tono", "Micrófono dinámico USB-C",
       "Cápsula cardioide que ignora el teclado, salida de auriculares sin latencia y silencio táctil.",
       {"Cápsula": "Dinámica cardioide", "Conexión": "USB-C, XLR", "Muestreo": "24 bit / 96 kHz", "Peso": "580 g"},
       [("Negro", {"color": "Negro"}, 14900, 17)]),
    _p("audio", "cubo-s3", "S3", "Cubo", "Altavoces de escritorio en par",
       "Dos vías en recinto de aluminio, con control de volumen físico y entrada óptica.",
       {"Potencia": "2 × 25 W", "Entradas": "USB-C, óptica, Bluetooth 5.0", "Woofer": "3,5\"", "Peso": "2,9 kg"},
       [("Plata", {"color": "Plata"}, 31900, 0)]),
    # ── Ergonomía ────────────────────────────────────────────────
    _p("ergonomia", "eje-arm", "Arm", "Eje", "Brazo de monitor con pistón de gas",
       "Para pantallas de hasta 34 pulgadas y 9 kg. Gestión de cable interna.",
       {"Carga": "2 – 9 kg", "VESA": "75 × 75, 100 × 100", "Fijación": "Mordaza o pasante", "Material": "Aluminio"},
       [("Simple · Negro", {"size": "Simple", "color": "Negro"}, 11900, 28),
        ("Doble · Negro", {"size": "Doble", "color": "Negro"}, 19900, 12)]),
    _p("ergonomia", "eje-riser", "Riser", "Eje", "Elevador de portátil plegable",
       "Seis alturas y bisagra de fricción. Plegado ocupa lo mismo que una libreta.",
       {"Altura": "8 – 19 cm", "Carga": "6 kg", "Material": "Aluminio anodizado", "Peso": "310 g"},
       [("Plata", {"color": "Plata"}, 4900, 56),
        ("Grafito", {"color": "Grafito"}, 4900, 39)]),
    _p("ergonomia", "arco-mouse", "Vertical", "Arco", "Ratón vertical a 57 grados",
       "Mantiene el antebrazo en posición neutra. Sensor de 4.000 DPI y clics silenciosos.",
       {"Ángulo": "57°", "Conexión": "2,4 GHz, Bluetooth 5.1", "Autonomía": "70 días", "Peso": "125 g"},
       [("M · Grafito", {"size": "M", "color": "Grafito"}, 7900, 4),
        ("L · Grafito", {"size": "L", "color": "Grafito"}, 7900, 21)]),
    _p("ergonomia", "arco-desk-mat", "Desk Mat", "Arco", "Tapete de fieltro y corcho",
       "Fieltro de lana merino con base de corcho natural. Bordes sin costura.",
       {"Material": "Lana merino y corcho", "Grosor": "4 mm", "Cuidado": "Limpieza en seco"},
       [("80 × 30 · Gris", {"size": "80 × 30", "color": "Gris"}, 3900, 47),
        ("90 × 40 · Gris", {"size": "90 × 40", "color": "Gris"}, 4900, 35)]),
]

CUSTOMERS = [
    "Lucía Herrero", "Marcos Vidal", "Elena Soler", "Diego Campos", "Sara Molina", "Pablo Iglesias",
    "Nuria Ferrer", "Álvaro Rey", "Irene Pastor", "Hugo Benítez", "Clara Domínguez", "Adrián Lozano",
]

CITIES = [
    ("Madrid", "28004"), ("Barcelona", "08012"), ("Valencia", "46003"), ("Sevilla", "41001"),
    ("Bilbao", "48005"), ("Zaragoza", "50001"), ("Málaga", "29015"), ("A Coruña", "15003"),
]

# (valoración, título, texto)
REVIEWS = [
    (5, "Mejor de lo que esperaba", "Acabados impecables y llegó en tres días. Lo uso a diario desde que lo abrí."),
    (5, "Repetiría", "Es el segundo que compro, este para la oficina. Cero quejas."),
    (4, "Muy sólido", "Construcción excelente. Le quito una estrella porque el manual es escueto."),
    (5, "Justo lo que buscaba", "Sobrio, bien hecho y sin luces innecesarias."),
    (4, "Buena compra", "Cumple con lo que promete. El embalaje podría ser más compacto."),
    (3, "Correcto", "Funciona bien, aunque por el precio esperaba algún accesorio más en la caja."),
    (5, "Se nota la diferencia", "Llevo un mes trabajando ocho horas con él y no vuelvo atrás."),
    (4, "Recomendable", "Montaje sencillo y materiales de calidad."),
]
