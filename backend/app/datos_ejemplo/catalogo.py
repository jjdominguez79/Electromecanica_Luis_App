"""Catálogos para generar datos de ejemplo verosímiles de un taller de electromecánica.

Todos los nombres de personas y empresas son ficticios. Los NIF se generan con
dígito de control correcto pero no corresponden a nadie concreto.
"""

from decimal import Decimal as D

NOMBRES_H = (
    "Antonio", "José", "Manuel", "Francisco", "David", "Juan", "Javier", "Daniel", "Carlos", "Jesús",
    "Alejandro", "Miguel", "Rafael", "Pedro", "Pablo", "Ángel", "Sergio", "Fernando", "Jorge", "Luis",
    "Alberto", "Álvaro", "Adrián", "Raúl", "Enrique", "Ramón", "Vicente", "Iván", "Rubén", "Óscar",
)
NOMBRES_M = (
    "María", "Carmen", "Ana", "Isabel", "Laura", "Cristina", "Marta", "Lucía", "Pilar", "Dolores",
    "Rosario", "Elena", "Raquel", "Sara", "Patricia", "Paula", "Beatriz", "Rocío", "Sonia", "Silvia",
    "Inmaculada", "Nuria", "Teresa", "Montserrat", "Eva", "Alicia", "Irene", "Andrea", "Mercedes", "Julia",
)
APELLIDOS = (
    "García", "Rodríguez", "González", "Fernández", "López", "Martínez", "Sánchez", "Pérez", "Gómez",
    "Martín", "Jiménez", "Ruiz", "Hernández", "Díaz", "Moreno", "Muñoz", "Álvarez", "Romero", "Alonso",
    "Gutiérrez", "Navarro", "Torres", "Domínguez", "Vázquez", "Ramos", "Gil", "Ramírez", "Serrano",
    "Blanco", "Molina", "Morales", "Suárez", "Ortega", "Delgado", "Castro", "Ortiz", "Rubio", "Marín",
    "Sanz", "Núñez", "Iglesias", "Medina", "Garrido", "Cortés", "Castillo", "Santos", "Lozano", "Guerrero",
)

VIAS = ("C/", "C/", "C/", "Avda.", "Paseo", "Plaza", "Barrio")
CALLES = (
    "Alta", "Castilla", "Vargas", "José María de Pereda", "Julián Ceballos", "de la Constitución",
    "San Fernando", "Cervantes", "Menéndez Pelayo", "Marqués de la Hermida", "de los Castros",
    "Juan de la Cosa", "La Llama", "Ruiz Tagle", "Pablo Garnica", "del Besaya", "San Roque",
    "La Iglesia", "El Campo", "La Estación", "Los Abedules", "Valdecilla", "Santa Lucía",
    "Ramón y Cajal", "Augusto González Linares",
)
# (población, código postal, provincia)
POBLACIONES = (
    ("Torrelavega", "39300", "Cantabria"),
    ("Torrelavega", "39301", "Cantabria"),
    ("Torrelavega", "39316", "Cantabria"),
    ("Santander", "39001", "Cantabria"),
    ("Santander", "39011", "Cantabria"),
    ("Camargo", "39600", "Cantabria"),
    ("El Astillero", "39610", "Cantabria"),
    ("Santa Cruz de Bezana", "39100", "Cantabria"),
    ("Piélagos", "39470", "Cantabria"),
    ("Polanco", "39313", "Cantabria"),
    ("Cartes", "39311", "Cantabria"),
    ("Los Corrales de Buelna", "39400", "Cantabria"),
    ("Reinosa", "39200", "Cantabria"),
    ("Suances", "39340", "Cantabria"),
)

# Datos del taller: SOLO de ejemplo. Se sustituyen en la pantalla «Empresa».
TALLER = {
    "razon_social": "Luis Moreno Gil (DATOS DE EJEMPLO)",
    "nombre_comercial": "Electromecánica Luis",
    "direccion": "Pol. Ind. Tanos-Viérnoles, C/ Ejemplo 14, nave 3",
    "codigo_postal": "39316",
    "poblacion": "Torrelavega",
    "provincia": "Cantabria",
    "comunidad_autonoma": "Cantabria",
    "telefono": "942 000 000",
    "email": "taller@electromecanica-luis.example",
    "registro_industrial": "39/000000 (ejemplo)",
    "especialidades": "Mecánica y electricidad",
    "precio_hora": D("48.00"),
    "forma_juridica": "autonomo",
    "regimen_iva": "general",
    "tributacion_renta": "irpf_directa",
    "verifactu_activo": False,
    "programa_contable": "a3",
    "pie_documentos": "Datos de ejemplo: sustituir por los datos reales del taller en Empresa.",
}

# usuario, nombre, rol, categoría del empleado (None = sin ficha de empleado), coste hora
PLANTILLA = (
    ("luis", "Luis Moreno Gil", "gerente", "Gerente", D("30.00")),
    ("marta", "Marta Ruiz Domínguez", "recepcion", "Administrativa", None),
    ("antonio", "Antonio Navarro Ortega", "jefe_taller", "Jefe de taller", D("24.00")),
    ("jose", "José Ramos Castillo", "mecanico", "Oficial 1ª mecánico", D("19.50")),
    ("david", "David Medina Serrano", "mecanico", "Oficial 1ª electricista", D("19.50")),
    ("raul", "Raúl Garrido Santos", "mecanico", "Oficial 2ª mecánico", D("17.00")),
)
CLAVE_DEMO = "taller2026"

# El taller apenas trabaja con flotas, renting o aseguradoras: solo una pequeña flota.
EMPRESAS = (
    ("Construcciones Hermanos Ruiz, S.L.", "empresa"),
    ("Fontanería y Calefacción Martín, S.L.", "empresa"),
    ("Panadería La Espiga Pasiega, S.L.", "empresa"),
    ("Reformas Integrales Cantabria, S.L.", "empresa"),
    ("Distribuciones Agrícolas del Besaya, S.A.", "empresa"),
    ("Clínica Dental Sonrisa, S.L.P.", "empresa"),
    ("Jardinería Los Robles, S.Coop.", "empresa"),
    ("Electricidad Industrial Saja, S.L.", "empresa"),
    ("Transportes y Mudanzas Ejemplo, S.L.", "flota"),
)

# marca, modelo, versión, motor, combustible, años (desde, hasta), prefijo VIN, tipo
MODELOS = (
    ("SEAT", "León", "1.5 TSI 130 CV FR", "DADA", "gasolina", (2018, 2025), "VSS", "turismo"),
    ("SEAT", "Ibiza", "1.0 TSI 95 CV Style", "DKLA", "gasolina", (2017, 2025), "VSS", "turismo"),
    ("SEAT", "Ibiza", "1.6 TDI 90 CV", "CAYB", "diesel", (2009, 2016), "VSS", "turismo"),
    ("Volkswagen", "Golf", "2.0 TDI 150 CV Advance", "CRBC", "diesel", (2013, 2020), "WVW", "turismo"),
    ("Volkswagen", "Polo", "1.0 TSI 95 CV", "DKLA", "gasolina", (2018, 2025), "WVW", "turismo"),
    ("Volkswagen", "Caddy", "2.0 TDI 102 CV", "DFSD", "diesel", (2016, 2024), "WV1", "furgoneta"),
    ("Renault", "Clio", "1.5 dCi 90 CV", "K9K", "diesel", (2013, 2021), "VF1", "turismo"),
    ("Renault", "Mégane", "1.3 TCe 140 CV", "H5H", "gasolina", (2019, 2024), "VF1", "turismo"),
    ("Renault", "Kangoo", "1.5 dCi 95 CV", "K9K", "diesel", (2012, 2022), "VF1", "furgoneta"),
    ("Peugeot", "208", "1.2 PureTech 100 CV Allure", "EB2", "gasolina", (2019, 2025), "VF3", "turismo"),
    ("Peugeot", "308", "1.5 BlueHDi 130 CV", "DV5", "diesel", (2017, 2023), "VF3", "turismo"),
    ("Peugeot", "Partner", "1.6 HDi 90 CV", "DV6", "diesel", (2010, 2018), "VF3", "furgoneta"),
    ("Citroën", "C4", "1.6 HDi 110 CV", "DV6", "diesel", (2008, 2015), "VF7", "turismo"),
    ("Citroën", "Berlingo", "1.5 BlueHDi 100 CV", "DV5", "diesel", (2018, 2025), "VF7", "furgoneta"),
    ("Ford", "Focus", "1.0 EcoBoost 125 CV Titanium", "M1DA", "gasolina", (2015, 2024), "WF0", "turismo"),
    ("Ford", "Transit Custom", "2.0 TDCi 130 CV", "YLF6", "diesel", (2016, 2024), "WF0", "furgoneta"),
    ("Toyota", "Corolla", "1.8 Hybrid 122 CV", "2ZR-FXE", "hibrido", (2019, 2025), "SB1", "turismo"),
    ("Toyota", "C-HR", "1.8 Hybrid 122 CV", "2ZR-FXE", "hibrido", (2017, 2024), "NMT", "turismo"),
    ("Opel", "Corsa", "1.2 75 CV", "A12XEL", "gasolina", (2010, 2019), "W0L", "turismo"),
    ("Opel", "Astra", "1.6 CDTi 110 CV", "B16DTH", "diesel", (2016, 2021), "W0L", "turismo"),
    ("Dacia", "Sandero", "1.0 TCe 90 CV", "H4D", "gasolina", (2021, 2025), "UU1", "turismo"),
    ("Dacia", "Duster", "1.5 dCi 115 CV", "K9K", "diesel", (2018, 2024), "UU1", "turismo"),
    ("Hyundai", "Tucson", "1.6 CRDi 136 CV", "D4FE", "diesel", (2019, 2024), "KMH", "turismo"),
    ("Kia", "Sportage", "1.6 T-GDi 150 CV", "G4FJ", "gasolina", (2018, 2025), "U5Y", "turismo"),
    ("Kia", "Ceed", "1.6 CRDi 115 CV", "D4FB", "diesel", (2013, 2019), "U5Y", "turismo"),
    ("Nissan", "Qashqai", "1.3 DIG-T 140 CV", "HR13DDT", "gasolina", (2019, 2025), "SJN", "turismo"),
    ("Nissan", "Qashqai", "1.5 dCi 110 CV", "K9K", "diesel", (2010, 2017), "SJN", "turismo"),
    ("Fiat", "Ducato", "2.3 Multijet 130 CV", "F1AGL411", "diesel", (2015, 2024), "ZFA", "furgoneta"),
    ("Mercedes-Benz", "Vito", "114 CDI", "OM651", "diesel", (2015, 2023), "WDF", "furgoneta"),
    ("Mercedes-Benz", "Clase C", "C 220 d", "OM651", "diesel", (2012, 2018), "WDD", "turismo"),
    ("Skoda", "Octavia", "2.0 TDI 150 CV", "DFGA", "diesel", (2017, 2024), "TMB", "turismo"),
    ("BMW", "Serie 3", "320d 190 CV", "B47D20", "diesel", (2015, 2022), "WBA", "turismo"),
    ("Audi", "A3 Sportback", "30 TDI 116 CV", "DCZA", "diesel", (2018, 2024), "WAU", "turismo"),
    ("MG", "ZS EV", "Eléctrico 177 CV", "TZ180XS", "electrico", (2021, 2025), "LSJ", "turismo"),
)

# Primera letra aproximada de las matrículas por año (sistema de 2000)
LETRA_MATRICULA = {
    2005: "D", 2006: "D", 2007: "F", 2008: "G", 2009: "G", 2010: "G", 2011: "H", 2012: "H", 2013: "H",
    2014: "J", 2015: "J", 2016: "J", 2017: "K", 2018: "K", 2019: "L", 2020: "L", 2021: "L", 2022: "M",
    2023: "M", 2024: "N", 2025: "N", 2026: "P",
}
CONSONANTES = "BCDFGHJKLMNPRSTVWXYZ"

# Trabajos tipo. Cada pieza: (código, descripción, cantidad, precio). La mano de obra
# se valora al precio hora del taller. «solo» restringe a un tipo de combustible.
TRABAJOS = (
    {
        "nombre": "Revisión con cambio de aceite y filtros",
        "horas": D("0.8"),
        "piezas": [
            ("ACE-5W30", "Aceite sintético 5W30 (litros)", D("4.5"), D("11.50")),
            ("FIL-ACE", "Filtro de aceite", D("1"), D("12.90")),
            ("FIL-AIR", "Filtro de aire", D("1"), D("18.50")),
            ("FIL-HAB", "Filtro de habitáculo (polen)", D("1"), D("16.90")),
        ],
        "extra_diesel": [("FIL-GAS", "Filtro de gasoil", D("1"), D("29.90"))],
        "peso": 30,
        "solicitud": "Revisión de mantenimiento",
    },
    {
        "nombre": "Sustitución de pastillas de freno delanteras",
        "horas": D("1.0"),
        "piezas": [("PAS-DEL", "Juego de pastillas de freno delanteras", D("1"), D("54.00"))],
        "peso": 12,
        "solicitud": "Ruido al frenar",
    },
    {
        "nombre": "Sustitución de discos y pastillas delanteros",
        "horas": D("1.6"),
        "piezas": [
            ("DIS-DEL", "Disco de freno delantero", D("2"), D("48.50")),
            ("PAS-DEL", "Juego de pastillas de freno delanteras", D("1"), D("54.00")),
            ("LIQ-FRE", "Líquido de frenos DOT 4 (1 l)", D("1"), D("9.80")),
        ],
        "peso": 8,
        "solicitud": "Vibración en el volante al frenar",
    },
    {
        "nombre": "Kit de distribución con bomba de agua",
        "horas": D("4.5"),
        "piezas": [
            ("KIT-DIS", "Kit de distribución con bomba de agua", D("1"), D("245.00")),
            ("ANT-G12", "Anticongelante orgánico G12 (litros)", D("5"), D("4.20")),
        ],
        "peso": 5,
        "solicitud": "Cambio de distribución por kilometraje",
        "no": ("electrico",),
    },
    {
        "nombre": "Sustitución de kit de embrague",
        "horas": D("6.0"),
        "piezas": [("KIT-EMB", "Kit de embrague (disco, maza y collarín)", D("1"), D("289.00"))],
        "peso": 3,
        "solicitud": "El embrague patina",
        "no": ("hibrido", "electrico"),
    },
    {
        "nombre": "Sustitución de batería",
        "horas": D("0.3"),
        "piezas": [("BAT-70", "Batería 12 V 70 Ah 640 A", D("1"), D("115.00"))],
        "peso": 8,
        "solicitud": "No arranca por las mañanas",
    },
    {
        "nombre": "Montaje y equilibrado de neumáticos",
        "horas": D("0.5"),
        "piezas": [
            ("NEU-20555", "Neumático 205/55 R16 91V", D("2"), D("79.00")),
            ("VAL-NEU", "Válvula de neumático", D("2"), D("3.50")),
        ],
        "otros": [("TAS-NFU", "Tasa de gestión de neumático fuera de uso", D("2"), D("1.50"))],
        "peso": 10,
        "solicitud": "Cambiar ruedas delanteras",
    },
    {
        "nombre": "Recarga de aire acondicionado",
        "horas": D("0.7"),
        "piezas": [("GAS-1234", "Gas refrigerante R1234yf (100 g)", D("5"), D("18.00"))],
        "peso": 6,
        "solicitud": "El aire acondicionado no enfría",
    },
    {
        "nombre": "Diagnosis electrónica con equipo de diagnosis",
        "horas": D("0.5"),
        "piezas": [],
        "peso": 9,
        "solicitud": "Testigo de avería del motor encendido",
    },
    {
        "nombre": "Sustitución de amortiguadores traseros",
        "horas": D("1.5"),
        "piezas": [("AMO-TRA", "Amortiguador trasero", D("2"), D("62.00"))],
        "peso": 4,
        "solicitud": "Ruido en la suspensión trasera",
    },
    {
        "nombre": "Sustitución de bujías",
        "horas": D("0.8"),
        "piezas": [("BUJ-IRI", "Bujía de iridio", D("4"), D("12.40"))],
        "peso": 4,
        "solo": ("gasolina", "hibrido"),
        "solicitud": "Tirones al acelerar",
    },
    {
        "nombre": "Sustitución de calentadores",
        "horas": D("1.5"),
        "piezas": [("CAL-GLO", "Calentador (bujía de precalentamiento)", D("4"), D("19.50"))],
        "peso": 3,
        "solo": ("diesel",),
        "solicitud": "Cuesta arrancar en frío",
    },
    {
        "nombre": "Limpieza de válvula EGR",
        "horas": D("2.5"),
        "piezas": [("JUN-EGR", "Junta de válvula EGR", D("1"), D("12.40"))],
        "peso": 3,
        "solo": ("diesel",),
        "solicitud": "Pierde potencia y humo negro",
    },
    {
        "nombre": "Sustitución de alternador",
        "horas": D("2.0"),
        "piezas": [("ALT-REC", "Alternador reconstruido (con casco)", D("1"), D("215.00"))],
        "peso": 2,
        "solicitud": "Se enciende el testigo de batería",
        "no": ("electrico",),
    },
    {
        "nombre": "Sustitución de motor de arranque",
        "horas": D("1.8"),
        "piezas": [("ARR-REC", "Motor de arranque reconstruido", D("1"), D("189.00"))],
        "peso": 2,
        "solicitud": "No arranca, hace clic",
        "no": ("electrico", "hibrido"),
    },
    {
        "nombre": "Correa de accesorios y tensor",
        "horas": D("0.9"),
        "piezas": [
            ("COR-ACC", "Correa poli-V de accesorios", D("1"), D("32.50")),
            ("TEN-ACC", "Tensor de correa de accesorios", D("1"), D("58.00")),
        ],
        "peso": 3,
        "solicitud": "Chirrido al arrancar",
        "no": ("electrico",),
    },
    {
        "nombre": "Revisión pre-ITV y reglaje de faros",
        "horas": D("0.8"),
        "piezas": [("LAM-H7", "Lámpara H7 12 V 55 W", D("2"), D("6.50"))],
        "peso": 6,
        "solicitud": "Revisar antes de la ITV",
    },
    {
        "nombre": "Sustitución de escobillas limpiaparabrisas",
        "horas": D("0.2"),
        "piezas": [("ESC-JGO", "Juego de escobillas planas", D("1"), D("24.90"))],
        "peso": 4,
        "solicitud": "Las escobillas no limpian bien",
    },
)

AVERIAS_OCULTAS = (
    ("Al desmontar se observa el latiguillo de freno trasero agrietado",
     [("LAT-FRE", "Latiguillo de freno trasero", D("2"), D("14.80"))], D("0.8")),
    ("Fuga de líquido refrigerante por la bomba de agua",
     [("BOM-AGU", "Bomba de agua", D("1"), D("78.00")), ("ANT-G12", "Anticongelante orgánico G12 (litros)", D("5"), D("4.20"))], D("1.8")),
    ("Rótula de suspensión delantera con holgura",
     [("ROT-SUS", "Rótula de suspensión delantera", D("1"), D("34.50"))], D("0.9")),
)

DANOS = (
    None, None, None, "Arañazo en paragolpes trasero", "Golpe leve en puerta del conductor",
    "Llanta delantera derecha rozada", "Luna con impacto pequeño", None,
)
OBJETOS = (None, None, "Silla infantil", "Gafas de sol en la guantera", "Carro de la compra en el maletero", None)
COMBUSTIBLE_NIVEL = ("reserva", "1/4", "1/2", "3/4", "lleno")
