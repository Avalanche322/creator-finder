"""Regions, countries and their largest cities, with the spellings creators use in bios.

Edit freely: a city's first name is what Instagram is searched for; every name and the
country's names and flag count as a match in a profile's city or bio.
"""

from __future__ import annotations

from dataclasses import dataclass

from .i18n import pick


@dataclass(frozen=True)
class City:
    names: tuple[str, ...]

    @property
    def name(self) -> str:
        return self.names[0]


@dataclass(frozen=True)
class Country:
    code: str  # ISO 3166-1 alpha-2
    label_uk: str  # also the label kept in the database, see `stored_label`
    names: tuple[str, ...]  # English first, then local spellings
    region: str
    cities: tuple[City, ...]

    @property
    def flag(self) -> str:
        return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in self.code.upper())

    @property
    def name(self) -> str:
        return self.names[0]

    @property
    def label(self) -> str:
        """The name in the interface language."""
        return pick(self.label_uk, self.name)

    @property
    def stored_label(self) -> str:
        """What "found in" keeps for the country, the same in every language."""
        return f"{self.flag} {self.label_uk}"

    def match_names(self) -> list[str]:
        """Names that place a profile, bio or geotag in this country: its names, its states or
        provinces (geotags read "Austin, Texas", not "United States") and its flag."""
        return [*self.names, *SUBDIVISIONS.get(self.code, ()), self.flag]


# key: (Ukrainian, English)
REGIONS: dict[str, tuple[str, str]] = {
    "north_america": ("Північна Америка", "North America"),
    "latam": ("Латинська Америка", "Latin America"),
    "caribbean": ("Кариби", "Caribbean"),
    "europe": ("Європа", "Europe"),
    "mena": ("Близький Схід і Північна Африка", "Middle East and North Africa"),
    "africa": ("Африка на південь від Сахари", "Sub-Saharan Africa"),
    "central_asia": ("Центральна Азія", "Central Asia"),
    "south_asia": ("Південна Азія", "South Asia"),
    "east_asia": ("Східна Азія", "East Asia"),
    "southeast_asia": ("Південно-Східна Азія", "Southeast Asia"),
    "oceania": ("Океанія", "Oceania"),
}


def _c(code: str, label: str, names: tuple[str, ...], region: str, *cities: tuple[str, ...]) -> Country:
    return Country(code, label, names, region, tuple(City(c) for c in cities))


# fmt: off
COUNTRIES: tuple[Country, ...] = (
    # Latin America and the Caribbean
    _c("MX", "Мексика", ("Mexico", "México"), "latam",
       ("Mexico City", "Ciudad de México", "CDMX", "Mexico DF"), ("Guadalajara", "GDL"), ("Monterrey", "MTY")),
    _c("BR", "Бразилія", ("Brazil", "Brasil"), "latam",
       ("São Paulo", "Sao Paulo", "Sampa"), ("Rio de Janeiro", "Rio"), ("Belo Horizonte", "BH")),
    _c("AR", "Аргентина", ("Argentina",), "latam",
       ("Buenos Aires", "CABA", "Bs As"), ("Córdoba", "Cordoba"), ("Rosario",)),
    _c("CO", "Колумбія", ("Colombia",), "latam", ("Bogotá", "Bogota"), ("Medellín", "Medellin"), ("Cali",)),
    _c("CL", "Чилі", ("Chile",), "latam", ("Santiago", "Santiago de Chile"), ("Valparaíso", "Valparaiso")),
    _c("PE", "Перу", ("Peru", "Perú"), "latam", ("Lima",), ("Arequipa",), ("Cusco", "Cuzco")),
    _c("EC", "Еквадор", ("Ecuador",), "latam", ("Quito",), ("Guayaquil",)),
    _c("VE", "Венесуела", ("Venezuela",), "latam", ("Caracas",), ("Maracaibo",)),
    _c("UY", "Уругвай", ("Uruguay",), "latam", ("Montevideo",), ("Punta del Este",)),
    _c("PY", "Парагвай", ("Paraguay",), "latam", ("Asunción", "Asuncion")),
    _c("BO", "Болівія", ("Bolivia",), "latam", ("La Paz",), ("Santa Cruz de la Sierra", "Santa Cruz")),
    _c("CR", "Коста-Рика", ("Costa Rica",), "latam", ("San José", "San Jose")),
    _c("PA", "Панама", ("Panama", "Panamá"), "latam", ("Panama City", "Ciudad de Panamá")),
    _c("GT", "Гватемала", ("Guatemala",), "latam", ("Guatemala City", "Ciudad de Guatemala")),
    _c("SV", "Сальвадор", ("El Salvador",), "latam", ("San Salvador",)),
    _c("HN", "Гондурас", ("Honduras",), "latam", ("Tegucigalpa",), ("San Pedro Sula",)),
    _c("DO", "Домініканська Республіка", ("Dominican Republic", "República Dominicana"), "caribbean",
       ("Santo Domingo",), ("Punta Cana",)),
    _c("PR", "Пуерто-Рико", ("Puerto Rico",), "caribbean", ("San Juan",)),
    # North America
    _c("US", "США", ("United States", "USA"), "north_america",
       ("New York", "NYC"), ("Los Angeles",), ("Miami",), ("Chicago",)),
    _c("CA", "Канада", ("Canada",), "north_america", ("Toronto",), ("Vancouver",), ("Montreal", "Montréal")),
    # Europe
    _c("UA", "Україна", ("Ukraine", "Україна"), "europe",
       ("Kyiv", "Київ", "Києв", "Kiev"), ("Lviv", "Львів", "Львов"), ("Odesa", "Одеса", "Odessa", "Одесса"),
       ("Kharkiv", "Харків", "Харков"), ("Dnipro", "Дніпро", "Днепр")),
    _c("PL", "Польща", ("Poland", "Polska"), "europe",
       ("Warsaw", "Warszawa", "Варшава"), ("Kraków", "Krakow", "Краків"), ("Wrocław", "Wroclaw", "Вроцлав")),
    _c("DE", "Німеччина", ("Germany", "Deutschland"), "europe",
       ("Berlin", "Берлін"), ("Munich", "München"), ("Hamburg",)),
    _c("GB", "Велика Британія", ("United Kingdom", "England"), "europe", ("London", "Лондон"), ("Manchester",)),
    _c("FR", "Франція", ("France",), "europe", ("Paris", "Париж"), ("Lyon",), ("Marseille",)),
    _c("ES", "Іспанія", ("Spain", "España"), "europe", ("Madrid",), ("Barcelona",), ("Valencia",)),
    _c("IT", "Італія", ("Italy", "Italia"), "europe", ("Rome", "Roma"), ("Milan", "Milano")),
    _c("PT", "Португалія", ("Portugal",), "europe", ("Lisbon", "Lisboa"), ("Porto",)),
    _c("NL", "Нідерланди", ("Netherlands", "Nederland"), "europe", ("Amsterdam",), ("Rotterdam",)),
    _c("CZ", "Чехія", ("Czech Republic", "Czechia", "Česko"), "europe", ("Prague", "Praha", "Прага")),
    _c("RO", "Румунія", ("Romania", "România"), "europe", ("Bucharest", "București")),
    _c("TR", "Туреччина", ("Turkey", "Türkiye"), "europe", ("Istanbul", "İstanbul"), ("Antalya",)),
    # Middle East and North Africa
    _c("AE", "ОАЕ", ("United Arab Emirates", "UAE"), "mena", ("Dubai",), ("Abu Dhabi",)),
    _c("SA", "Саудівська Аравія", ("Saudi Arabia", "KSA"), "mena", ("Riyadh",), ("Jeddah",)),
    _c("IL", "Ізраїль", ("Israel",), "mena", ("Tel Aviv",), ("Jerusalem",)),
    _c("EG", "Єгипет", ("Egypt",), "mena", ("Cairo",), ("Alexandria",)),
    _c("MA", "Марокко", ("Morocco", "Maroc"), "mena", ("Casablanca",), ("Marrakech", "Marrakesh")),
    # Asia
    _c("IN", "Індія", ("India",), "south_asia", ("Mumbai", "Bombay"), ("Delhi", "New Delhi"), ("Bangalore", "Bengaluru")),
    _c("ID", "Індонезія", ("Indonesia",), "southeast_asia", ("Jakarta",), ("Bali",)),
    _c("TH", "Таїланд", ("Thailand",), "southeast_asia", ("Bangkok",), ("Phuket",)),
    _c("PH", "Філіппіни", ("Philippines",), "southeast_asia", ("Manila",), ("Cebu",)),
    _c("JP", "Японія", ("Japan",), "east_asia", ("Tokyo",), ("Osaka",)),
    _c("KR", "Південна Корея", ("South Korea", "Korea"), "east_asia", ("Seoul",), ("Busan",)),
    _c("KZ", "Казахстан", ("Kazakhstan", "Қазақстан"), "central_asia", ("Almaty", "Алмати"), ("Astana", "Астана")),
    # Oceania
    _c("AU", "Австралія", ("Australia",), "oceania", ("Sydney",), ("Melbourne",)),
    _c("NZ", "Нова Зеландія", ("New Zealand",), "oceania", ("Auckland",)),
    # Africa
    _c("NG", "Нігерія", ("Nigeria",), "africa", ("Lagos",), ("Abuja",)),
    _c("ZA", "ПАР", ("South Africa",), "africa", ("Johannesburg", "Joburg"), ("Cape Town",)),
    _c("KE", "Кенія", ("Kenya",), "africa", ("Nairobi",)),
)
# fmt: on

# Every other country, without cities: searched by its own location page and matched by name or flag.
# (code, Ukrainian label, English name and other spellings, region)
_MORE: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("GL", "Гренландія", ("Greenland",), "north_america"),
    ("BM", "Бермуди", ("Bermuda",), "north_america"),
    ("NI", "Нікарагуа", ("Nicaragua",), "latam"),
    ("BZ", "Беліз", ("Belize",), "latam"),
    ("CU", "Куба", ("Cuba",), "caribbean"),
    ("HT", "Гаїті", ("Haiti", "Haïti"), "caribbean"),
    ("JM", "Ямайка", ("Jamaica",), "caribbean"),
    ("BS", "Багамські Острови", ("Bahamas", "The Bahamas"), "caribbean"),
    ("BB", "Барбадос", ("Barbados",), "caribbean"),
    ("TT", "Тринідад і Тобаго", ("Trinidad and Tobago", "Trinidad"), "caribbean"),
    ("LC", "Сент-Люсія", ("Saint Lucia", "St Lucia"), "caribbean"),
    ("VC", "Сент-Вінсент і Гренадини", ("Saint Vincent and the Grenadines",), "caribbean"),
    ("GD", "Гренада", ("Grenada",), "caribbean"),
    ("AG", "Антигуа і Барбуда", ("Antigua and Barbuda", "Antigua"), "caribbean"),
    ("DM", "Домініка", ("Dominica",), "caribbean"),
    ("KN", "Сент-Кіттс і Невіс", ("Saint Kitts and Nevis", "St Kitts"), "caribbean"),
    ("AW", "Аруба", ("Aruba",), "caribbean"),
    ("CW", "Кюрасао", ("Curaçao", "Curacao"), "caribbean"),
    ("KY", "Кайманові Острови", ("Cayman Islands",), "caribbean"),
    ("GY", "Гаяна", ("Guyana",), "caribbean"),
    ("SR", "Суринам", ("Suriname",), "caribbean"),
    ("IE", "Ірландія", ("Ireland", "Éire"), "europe"),
    ("BE", "Бельгія", ("Belgium", "België", "Belgique"), "europe"),
    ("LU", "Люксембург", ("Luxembourg",), "europe"),
    ("CH", "Швейцарія", ("Switzerland", "Schweiz", "Suisse", "Svizzera"), "europe"),
    ("AT", "Австрія", ("Austria", "Österreich"), "europe"),
    ("DK", "Данія", ("Denmark", "Danmark"), "europe"),
    ("NO", "Норвегія", ("Norway", "Norge"), "europe"),
    ("SE", "Швеція", ("Sweden", "Sverige"), "europe"),
    ("FI", "Фінляндія", ("Finland", "Suomi"), "europe"),
    ("IS", "Ісландія", ("Iceland", "Ísland"), "europe"),
    ("EE", "Естонія", ("Estonia", "Eesti"), "europe"),
    ("LV", "Латвія", ("Latvia", "Latvija"), "europe"),
    ("LT", "Литва", ("Lithuania", "Lietuva"), "europe"),
    ("BY", "Білорусь", ("Belarus", "Беларусь"), "europe"),
    ("MD", "Молдова", ("Moldova",), "europe"),
    ("SK", "Словаччина", ("Slovakia", "Slovensko"), "europe"),
    ("HU", "Угорщина", ("Hungary", "Magyarország"), "europe"),
    ("SI", "Словенія", ("Slovenia", "Slovenija"), "europe"),
    ("HR", "Хорватія", ("Croatia", "Hrvatska"), "europe"),
    ("BA", "Боснія і Герцеговина", ("Bosnia and Herzegovina", "Bosnia"), "europe"),
    ("RS", "Сербія", ("Serbia", "Srbija"), "europe"),
    ("ME", "Чорногорія", ("Montenegro", "Crna Gora"), "europe"),
    ("MK", "Північна Македонія", ("North Macedonia", "Macedonia"), "europe"),
    ("AL", "Албанія", ("Albania", "Shqipëria"), "europe"),
    ("XK", "Косово", ("Kosovo",), "europe"),
    ("GR", "Греція", ("Greece", "Ελλάδα", "Hellas"), "europe"),
    ("BG", "Болгарія", ("Bulgaria", "България"), "europe"),
    ("CY", "Кіпр", ("Cyprus",), "europe"),
    ("MT", "Мальта", ("Malta",), "europe"),
    ("MC", "Монако", ("Monaco",), "europe"),
    ("LI", "Ліхтенштейн", ("Liechtenstein",), "europe"),
    ("AD", "Андорра", ("Andorra",), "europe"),
    ("SM", "Сан-Марино", ("San Marino",), "europe"),
    ("GE", "Грузія", ("Georgia", "Sakartvelo"), "europe"),
    ("AM", "Вірменія", ("Armenia", "Hayastan"), "europe"),
    ("AZ", "Азербайджан", ("Azerbaijan", "Azərbaycan"), "europe"),
    ("QA", "Катар", ("Qatar",), "mena"),
    ("KW", "Кувейт", ("Kuwait",), "mena"),
    ("BH", "Бахрейн", ("Bahrain",), "mena"),
    ("OM", "Оман", ("Oman",), "mena"),
    ("JO", "Йорданія", ("Jordan",), "mena"),
    ("LB", "Ліван", ("Lebanon", "Liban"), "mena"),
    ("IQ", "Ірак", ("Iraq",), "mena"),
    ("IR", "Іран", ("Iran",), "mena"),
    ("SY", "Сирія", ("Syria",), "mena"),
    ("YE", "Ємен", ("Yemen",), "mena"),
    ("PS", "Палестина", ("Palestine",), "mena"),
    ("DZ", "Алжир", ("Algeria", "Algérie"), "mena"),
    ("TN", "Туніс", ("Tunisia", "Tunisie"), "mena"),
    ("LY", "Лівія", ("Libya",), "mena"),
    ("GH", "Гана", ("Ghana",), "africa"),
    ("CI", "Кот-д'Івуар", ("Ivory Coast", "Côte d'Ivoire"), "africa"),
    ("SN", "Сенегал", ("Senegal", "Sénégal"), "africa"),
    ("CM", "Камерун", ("Cameroon", "Cameroun"), "africa"),
    ("ET", "Ефіопія", ("Ethiopia",), "africa"),
    ("TZ", "Танзанія", ("Tanzania",), "africa"),
    ("UG", "Уганда", ("Uganda",), "africa"),
    ("RW", "Руанда", ("Rwanda",), "africa"),
    ("AO", "Ангола", ("Angola",), "africa"),
    ("MZ", "Мозамбік", ("Mozambique", "Moçambique"), "africa"),
    ("ZW", "Зімбабве", ("Zimbabwe",), "africa"),
    ("ZM", "Замбія", ("Zambia",), "africa"),
    ("BW", "Ботсвана", ("Botswana",), "africa"),
    ("NA", "Намібія", ("Namibia",), "africa"),
    ("MG", "Мадагаскар", ("Madagascar",), "africa"),
    ("MU", "Маврикій", ("Mauritius", "Maurice"), "africa"),
    ("SC", "Сейшельські Острови", ("Seychelles",), "africa"),
    ("SD", "Судан", ("Sudan",), "africa"),
    ("SS", "Південний Судан", ("South Sudan",), "africa"),
    ("SO", "Сомалі", ("Somalia",), "africa"),
    ("DJ", "Джибуті", ("Djibouti",), "africa"),
    ("ER", "Еритрея", ("Eritrea",), "africa"),
    ("ML", "Малі", ("Mali",), "africa"),
    ("BF", "Буркіна-Фасо", ("Burkina Faso",), "africa"),
    ("NE", "Нігер", ("Niger",), "africa"),
    ("TD", "Чад", ("Chad", "Tchad"), "africa"),
    ("CF", "Центральноафриканська Республіка", ("Central African Republic",), "africa"),
    ("CG", "Республіка Конго", ("Republic of the Congo", "Republic of Congo", "Congo-Brazzaville"), "africa"),
    (
        "CD",
        "ДР Конго",
        ("DR Congo", "Democratic Republic of the Congo", "Democratic Republic of Congo", "Congo-Kinshasa"),
        "africa",
    ),
    ("GA", "Габон", ("Gabon",), "africa"),
    ("GQ", "Екваторіальна Гвінея", ("Equatorial Guinea",), "africa"),
    ("BJ", "Бенін", ("Benin", "Bénin"), "africa"),
    ("TG", "Того", ("Togo",), "africa"),
    ("LR", "Ліберія", ("Liberia",), "africa"),
    ("SL", "Сьєрра-Леоне", ("Sierra Leone",), "africa"),
    ("GN", "Гвінея", ("Guinea", "Guinée"), "africa"),
    ("GW", "Гвінея-Бісау", ("Guinea-Bissau",), "africa"),
    ("GM", "Гамбія", ("Gambia", "The Gambia"), "africa"),
    ("CV", "Кабо-Верде", ("Cape Verde", "Cabo Verde"), "africa"),
    ("MR", "Мавританія", ("Mauritania",), "africa"),
    ("MW", "Малаві", ("Malawi",), "africa"),
    ("LS", "Лесото", ("Lesotho",), "africa"),
    ("SZ", "Есватіні", ("Eswatini", "Swaziland"), "africa"),
    ("BI", "Бурунді", ("Burundi",), "africa"),
    ("KM", "Коморські Острови", ("Comoros",), "africa"),
    ("ST", "Сан-Томе і Принсіпі", ("São Tomé and Príncipe", "Sao Tome"), "africa"),
    ("RE", "Реюньйон", ("Réunion", "La Réunion", "Reunion Island"), "africa"),
    ("YT", "Майотта", ("Mayotte",), "africa"),
    ("EH", "Західна Сахара", ("Western Sahara",), "africa"),
    ("SH", "Острів Святої Єлени", ("Saint Helena", "St. Helena"), "africa"),
    ("UZ", "Узбекистан", ("Uzbekistan", "Oʻzbekiston", "Узбекистан"), "central_asia"),
    ("KG", "Киргизстан", ("Kyrgyzstan", "Кыргызстан"), "central_asia"),
    ("TJ", "Таджикистан", ("Tajikistan", "Тоҷикистон"), "central_asia"),
    ("TM", "Туркменістан", ("Turkmenistan",), "central_asia"),
    ("MN", "Монголія", ("Mongolia", "Монгол"), "east_asia"),
    ("PK", "Пакистан", ("Pakistan",), "south_asia"),
    ("BD", "Бангладеш", ("Bangladesh",), "south_asia"),
    ("LK", "Шрі-Ланка", ("Sri Lanka",), "south_asia"),
    ("NP", "Непал", ("Nepal",), "south_asia"),
    ("BT", "Бутан", ("Bhutan",), "south_asia"),
    ("MV", "Мальдіви", ("Maldives",), "south_asia"),
    ("AF", "Афганістан", ("Afghanistan",), "south_asia"),
    ("CN", "Китай", ("China", "中国"), "east_asia"),
    ("TW", "Тайвань", ("Taiwan", "台灣"), "east_asia"),
    ("HK", "Гонконг", ("Hong Kong", "香港"), "east_asia"),
    ("MO", "Макао", ("Macau", "Macao"), "east_asia"),
    ("KP", "Північна Корея", ("North Korea",), "east_asia"),
    ("VN", "Вʼєтнам", ("Vietnam", "Việt Nam"), "southeast_asia"),
    ("MY", "Малайзія", ("Malaysia",), "southeast_asia"),
    ("SG", "Сингапур", ("Singapore",), "southeast_asia"),
    ("KH", "Камбоджа", ("Cambodia",), "southeast_asia"),
    ("LA", "Лаос", ("Laos",), "southeast_asia"),
    ("MM", "Мʼянма", ("Myanmar", "Burma"), "southeast_asia"),
    ("BN", "Бруней", ("Brunei",), "southeast_asia"),
    ("TL", "Східний Тимор", ("Timor-Leste", "East Timor"), "southeast_asia"),
    ("FJ", "Фіджі", ("Fiji",), "oceania"),
    ("PG", "Папуа Нова Гвінея", ("Papua New Guinea",), "oceania"),
    ("WS", "Самоа", ("Samoa",), "oceania"),
    ("TO", "Тонга", ("Tonga",), "oceania"),
    ("VU", "Вануату", ("Vanuatu",), "oceania"),
    ("SB", "Соломонові Острови", ("Solomon Islands",), "oceania"),
    ("PF", "Французька Полінезія", ("French Polynesia", "Tahiti"), "oceania"),
)

COUNTRIES = COUNTRIES + tuple(Country(code, label, names, region, ()) for code, label, names, region in _MORE)

BY_CODE: dict[str, Country] = {c.code: c for c in COUNTRIES}


def region_name(region: str) -> str:
    return pick(*(REGIONS.get(region) or GROUPS[region][0]))


# Offered next to the regions, for a choice that crosses them: name and country codes. A country
# still belongs to one region.
GROUPS: dict[str, tuple[tuple[str, str], tuple[str, ...]]] = {
    "whole_africa": (
        ("Уся Африка", "All of Africa"),
        ("DZ", "EG", "LY", "MA", "TN", *(c.code for c in COUNTRIES if c.region == "africa")),
    ),
}


_BY_STORED_LABEL = {c.stored_label: c for c in COUNTRIES}


def shown_match(matched: str) -> str:
    """A stored "found in" value for the reader: country names in the interface language."""
    country = _BY_STORED_LABEL.get(matched)
    return f"{country.flag} {country.label}" if country else matched


def countries_in(region: str) -> list[Country]:
    """Countries of a region or a group, alphabetically by their name in the interface language."""
    codes = GROUPS[region][1] if region in GROUPS else ()
    return sorted((c for c in COUNTRIES if c.region == region or c.code in codes), key=lambda c: c.label)


def city_names(country: Country, city: str) -> list[str]:
    """All known spellings of a city, or just the given name if it is not in the list."""
    wanted = city.strip().casefold()
    for known in country.cities:
        if wanted in (n.casefold() for n in known.names):
            return list(known.names)
    return [city.strip()]


# A point inside each country (its capital). Instagram's place search ranks by the text, so any
# point in the country finds its cities too; the point only has to be somewhere sensible.
# fmt: off
CAPITALS: dict[str, tuple[float, float]] = {
    "US": (38.90, -77.04), "CA": (45.42, -75.70), "GL": (64.18, -51.72), "BM": (32.29, -64.78),
    "MX": (19.43, -99.13), "GT": (14.63, -90.51), "BZ": (17.25, -88.77), "SV": (13.69, -89.22),
    "HN": (14.07, -87.19), "NI": (12.11, -86.24), "CR": (9.93, -84.08), "PA": (8.98, -79.52),
    "CO": (4.71, -74.07), "VE": (10.48, -66.90), "EC": (-0.18, -78.47), "PE": (-12.05, -77.04),
    "BO": (-16.50, -68.15), "PY": (-25.26, -57.58), "CL": (-33.45, -70.67), "AR": (-34.60, -58.38),
    "UY": (-34.90, -56.16), "BR": (-15.79, -47.88),
    "CU": (23.11, -82.37), "DO": (18.49, -69.93), "PR": (18.47, -66.11), "HT": (18.59, -72.31),
    "JM": (18.02, -76.80), "BS": (25.05, -77.35), "BB": (13.10, -59.62), "TT": (10.65, -61.50),
    "LC": (14.01, -60.99), "VC": (13.16, -61.22), "GD": (12.05, -61.75), "AG": (17.12, -61.85),
    "DM": (15.30, -61.39), "KN": (17.30, -62.72), "AW": (12.52, -70.03), "CW": (12.11, -68.93),
    "KY": (19.29, -81.37), "GY": (6.80, -58.16), "SR": (5.85, -55.20),
    "UA": (50.45, 30.52), "PL": (52.23, 21.01), "DE": (52.52, 13.40), "GB": (51.51, -0.13),
    "FR": (48.86, 2.35), "ES": (40.42, -3.70), "IT": (41.90, 12.50), "PT": (38.72, -9.14),
    "NL": (52.37, 4.90), "CZ": (50.08, 14.44), "RO": (44.43, 26.10), "TR": (39.93, 32.86),
    "IE": (53.35, -6.26), "BE": (50.85, 4.35), "LU": (49.61, 6.13), "CH": (46.95, 7.45),
    "AT": (48.21, 16.37), "DK": (55.68, 12.57), "NO": (59.91, 10.75), "SE": (59.33, 18.07),
    "FI": (60.17, 24.94), "IS": (64.15, -21.94), "EE": (59.44, 24.75), "LV": (56.95, 24.11),
    "LT": (54.69, 25.28), "BY": (53.90, 27.56), "MD": (47.01, 28.86), "SK": (48.15, 17.11),
    "HU": (47.50, 19.04), "SI": (46.06, 14.51), "HR": (45.81, 15.98), "BA": (43.86, 18.41),
    "RS": (44.79, 20.45), "ME": (42.44, 19.26), "MK": (42.00, 21.43), "AL": (41.33, 19.82),
    "XK": (42.66, 21.17), "GR": (37.98, 23.73), "BG": (42.70, 23.32), "CY": (35.19, 33.38),
    "MT": (35.90, 14.51), "MC": (43.74, 7.42), "LI": (47.14, 9.52), "AD": (42.51, 1.52),
    "SM": (43.94, 12.45), "GE": (41.72, 44.79), "AM": (40.18, 44.51), "AZ": (40.41, 49.87),
    "AE": (24.45, 54.38), "SA": (24.71, 46.68), "IL": (31.77, 35.21), "EG": (30.04, 31.24),
    "MA": (34.02, -6.83), "QA": (25.29, 51.53), "KW": (29.38, 47.99), "BH": (26.23, 50.59),
    "OM": (23.59, 58.41), "JO": (31.95, 35.93), "LB": (33.89, 35.50), "IQ": (33.31, 44.37),
    "IR": (35.69, 51.39), "SY": (33.51, 36.28), "YE": (15.37, 44.19), "PS": (31.90, 35.20),
    "DZ": (36.75, 3.06), "TN": (36.81, 10.18), "LY": (32.89, 13.19),
    "NG": (9.08, 7.40), "ZA": (-25.75, 28.19), "KE": (-1.29, 36.82), "GH": (5.60, -0.19),
    "CI": (5.36, -4.01), "SN": (14.72, -17.47), "CM": (3.85, 11.50), "ET": (9.03, 38.74),
    "TZ": (-6.79, 39.21), "UG": (0.35, 32.58), "RW": (-1.95, 30.06), "AO": (-8.84, 13.23),
    "MZ": (-25.97, 32.57), "ZW": (-17.83, 31.05), "ZM": (-15.39, 28.32), "BW": (-24.63, 25.92),
    "NA": (-22.56, 17.08), "MG": (-18.88, 47.51), "MU": (-20.16, 57.50), "SC": (-4.62, 55.45),
    "SD": (15.50, 32.56), "SS": (4.85, 31.58), "SO": (2.05, 45.32), "DJ": (11.59, 43.15),
    "ER": (15.32, 38.93), "ML": (12.64, -8.00), "BF": (12.37, -1.52), "NE": (13.51, 2.11),
    "TD": (12.13, 15.06), "CF": (4.39, 18.56), "CG": (-4.26, 15.24), "CD": (-4.32, 15.31),
    "GA": (0.42, 9.47), "GQ": (3.75, 8.78), "BJ": (6.50, 2.60), "TG": (6.13, 1.22),
    "LR": (6.30, -10.80), "SL": (8.48, -13.23), "GN": (9.64, -13.58), "GW": (11.86, -15.60),
    "GM": (13.45, -16.58), "CV": (14.93, -23.51), "MR": (18.08, -15.98), "MW": (-13.96, 33.79),
    "LS": (-29.31, 27.48), "SZ": (-26.31, 31.14), "BI": (-3.38, 29.36), "KM": (-11.70, 43.26),
    "ST": (0.34, 6.73), "RE": (-20.88, 55.45), "YT": (-12.78, 45.23), "EH": (27.15, -13.20),
    "SH": (-15.92, -5.72),
    "KZ": (51.17, 71.45), "UZ": (41.30, 69.24), "KG": (42.87, 74.59), "TJ": (38.56, 68.79),
    "TM": (37.96, 58.33),
    "IN": (28.61, 77.21), "PK": (33.68, 73.05), "BD": (23.81, 90.41), "LK": (6.93, 79.86),
    "NP": (27.72, 85.32), "BT": (27.47, 89.64), "MV": (4.18, 73.51), "AF": (34.56, 69.21),
    "JP": (35.68, 139.69), "KR": (37.57, 126.98), "CN": (39.90, 116.40), "TW": (25.03, 121.57),
    "HK": (22.32, 114.17), "MO": (22.20, 113.54), "MN": (47.89, 106.91), "KP": (39.04, 125.76),
    "ID": (-6.21, 106.85), "TH": (13.76, 100.50), "PH": (14.60, 120.98), "VN": (21.03, 105.85),
    "MY": (3.14, 101.69), "SG": (1.35, 103.82), "KH": (11.56, 104.92), "LA": (17.97, 102.63),
    "MM": (19.76, 96.08), "BN": (4.90, 114.94), "TL": (-8.56, 125.56),
    "AU": (-35.28, 149.13), "NZ": (-41.29, 174.78), "FJ": (-18.14, 178.44), "PG": (-9.44, 147.18),
    "WS": (-13.83, -171.76), "TO": (-21.14, -175.20), "VU": (-17.73, 168.32), "SB": (-9.43, 159.95),
    "PF": (-17.54, -149.57),
}
# fmt: on


def point_in(country: Country) -> tuple[float, float]:
    return CAPITALS[country.code]


# States and provinces as geotags and bios name them. Left out: names that are also countries
# ("Georgia") or too common as words.
# fmt: off
SUBDIVISIONS: dict[str, tuple[str, ...]] = {
    "US": (
        "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
        "Florida", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana",
        "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana",
        "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina",
        "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina",
        "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington", "West Virginia",
        "Wisconsin", "Wyoming", "USA", "U.S.", "NYC",
    ),
    "CA": (
        "Ontario", "Quebec", "Québec", "British Columbia", "Alberta", "Manitoba", "Saskatchewan",
        "Nova Scotia", "New Brunswick", "Newfoundland", "Prince Edward Island", "Yukon", "Nunavut",
        "Northwest Territories",
    ),
    "AU": (
        "New South Wales", "Victoria", "Queensland", "Western Australia", "South Australia", "Tasmania",
        "Australian Capital Territory", "Northern Territory",
    ),
    "MX": ("CDMX", "Jalisco", "Nuevo León", "Nuevo Leon", "Puebla", "Yucatán", "Yucatan", "Quintana Roo"),
    "GB": ("England", "Scotland", "Wales", "Northern Ireland", "UK"),
}
# fmt: on
