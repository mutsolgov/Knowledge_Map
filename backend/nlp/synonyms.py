"""Synonym mapping for Russian-English metallurgical terms."""

import logging

logger = logging.getLogger(__name__)

# Comprehensive RU ↔ EN synonym dictionary for mining & metallurgy
SYNONYM_MAP = {
    # Materials
    "никель": {"en": "nickel", "synonyms": ["Ni", "никелевый"]},
    "медь": {"en": "copper", "synonyms": ["Cu", "медный"]},
    "кобальт": {"en": "cobalt", "synonyms": ["Co", "кобальтовый"]},
    "цинк": {"en": "zinc", "synonyms": ["Zn", "цинковый"]},
    "свинец": {"en": "lead", "synonyms": ["Pb", "свинцовый"]},
    "золото": {"en": "gold", "synonyms": ["Au", "золотой"]},
    "серебро": {"en": "silver", "synonyms": ["Ag", "серебряный"]},
    "платина": {"en": "platinum", "synonyms": ["Pt", "платиновый"]},
    "палладий": {"en": "palladium", "synonyms": ["Pd"]},
    "железо": {"en": "iron", "synonyms": ["Fe", "железный"]},
    "сульфат": {"en": "sulfate", "synonyms": ["сульфаты", "SO4"]},
    "хлорид": {"en": "chloride", "synonyms": ["хлориды", "Cl"]},
    "штейн": {"en": "matte", "synonyms": ["штейна", "штейну"]},
    "шлак": {"en": "slag", "synonyms": ["шлака", "шлаку", "шлаковый"]},
    "концентрат": {"en": "concentrate", "synonyms": ["концентрата"]},
    "руда": {"en": "ore", "synonyms": ["руды", "рудный"]},
    "электролит": {"en": "electrolyte", "synonyms": ["электролита"]},
    "католит": {"en": "catholyte", "synonyms": ["католита"]},
    "анолит": {"en": "anolyte", "synonyms": ["анолита"]},
    "гипс": {"en": "gypsum", "synonyms": ["гипса", "техногенный гипс"]},
    "ангидрит": {"en": "anhydrite", "synonyms": ["ангидрита"]},
    "катод": {"en": "cathode", "synonyms": ["катода", "катодный"]},
    "анод": {"en": "anode", "synonyms": ["анода", "анодный"]},
    "шихта": {"en": "charge", "synonyms": ["шихты", "шихтовый"]},

    # Processes
    "выщелачивание": {"en": "leaching", "synonyms": ["выщелачивания"]},
    "кучное выщелачивание": {"en": "heap leaching", "synonyms": []},
    "электроэкстракция": {"en": "electrowinning", "synonyms": ["электроэкстракции", "EW"]},
    "электролиз": {"en": "electrolysis", "synonyms": ["электролиза"]},
    "плавка": {"en": "smelting", "synonyms": ["плавки"]},
    "флотация": {"en": "flotation", "synonyms": ["флотации"]},
    "обогащение": {"en": "beneficiation", "synonyms": ["обогащения"]},
    "обессоливание": {"en": "desalination", "synonyms": ["обессоливания"]},
    "грануляция": {"en": "granulation", "synonyms": ["грануляции"]},
    "измельчение": {"en": "grinding", "synonyms": ["измельчения"]},
    "дробление": {"en": "crushing", "synonyms": ["дробления"]},
    "конвертирование": {"en": "converting", "synonyms": ["конвертирования"]},
    "рафинирование": {"en": "refining", "synonyms": ["рафинирования"]},
    "сушка": {"en": "drying", "synonyms": ["сушки"]},
    "обжиг": {"en": "roasting", "synonyms": ["обжига"]},
    "хлорирование": {"en": "chlorination", "synonyms": ["хлорирования"]},
    "магнитная сепарация": {"en": "magnetic separation", "synonyms": []},

    # Equipment
    "печь ванюкова": {"en": "Vanyukov furnace", "synonyms": ["ПВ", "печи ванюкова"]},
    "печь взвешенной плавки": {"en": "flash smelting furnace", "synonyms": ["ПВП"]},
    "печь кипящего слоя": {"en": "fluidized bed furnace", "synonyms": ["печь КС", "КС"]},
    "электролизная ванна": {"en": "electrolytic cell", "synonyms": ["ванна электроэкстракции", "электролизер"]},
    "мельница": {"en": "mill", "synonyms": ["мельницы"]},
    "шаровая мельница": {"en": "ball mill", "synonyms": []},
    "конвертер": {"en": "converter", "synonyms": ["конвертера"]},
    "автоклав": {"en": "autoclave", "synonyms": ["автоклава"]},
    "фильтр": {"en": "filter", "synonyms": ["фильтра"]},
    "циклон": {"en": "cyclone", "synonyms": ["циклона"]},

    # Properties
    "концентрация": {"en": "concentration", "synonyms": ["содержание"]},
    "температура": {"en": "temperature", "synonyms": ["t", "T"]},
    "давление": {"en": "pressure", "synonyms": ["P"]},
    "скорость": {"en": "velocity", "synonyms": ["скорости"]},
    "производительность": {"en": "productivity", "synonyms": ["мощность"]},
    "извлечение": {"en": "recovery", "synonyms": ["извлечения"]},

    # Abbreviations
    "мпг": {"en": "PGM", "synonyms": ["металлы платиновой группы", "platinum group metals"]},
    "рзм": {"en": "REE", "synonyms": ["редкоземельные металлы", "rare earth elements"]},
    "нтд": {"en": "STD", "synonyms": ["научно-техническая документация"]},
}

# Build reverse lookup (EN → RU)
_EN_TO_RU = {}
for ru_term, data in SYNONYM_MAP.items():
    _EN_TO_RU[data["en"].lower()] = ru_term

# Build all-synonyms lookup
_ALL_SYNONYMS = {}
for ru_term, data in SYNONYM_MAP.items():
    canonical = ru_term.lower()
    _ALL_SYNONYMS[canonical] = canonical
    _ALL_SYNONYMS[data["en"].lower()] = canonical
    for syn in data["synonyms"]:
        _ALL_SYNONYMS[syn.lower()] = canonical


def normalize_term(term: str) -> str:
    """Normalize a term to its canonical Russian form."""
    term_lower = term.lower().strip()
    if term_lower in _ALL_SYNONYMS:
        return _ALL_SYNONYMS[term_lower].capitalize()
    return term.strip()


def get_english_name(ru_term: str) -> str:
    """Get English translation of a Russian term."""
    term_lower = ru_term.lower().strip()
    # Direct lookup
    if term_lower in SYNONYM_MAP:
        return SYNONYM_MAP[term_lower]["en"]
    # Check if it's already English
    if term_lower in _EN_TO_RU:
        return ru_term
    return ""


def get_russian_name(en_term: str) -> str:
    """Get Russian translation of an English term."""
    term_lower = en_term.lower().strip()
    if term_lower in _EN_TO_RU:
        return _EN_TO_RU[term_lower]
    return ""


def find_synonyms(term: str) -> list[str]:
    """Find all synonyms for a given term."""
    term_lower = term.lower().strip()
    canonical = _ALL_SYNONYMS.get(term_lower, term_lower)

    if canonical in SYNONYM_MAP:
        result = [canonical.capitalize(), SYNONYM_MAP[canonical]["en"]]
        result.extend(SYNONYM_MAP[canonical]["synonyms"])
        return list(set(result))

    return [term]
