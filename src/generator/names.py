"""Builders for clearly fictional business, partner and person names.

Business names start with an invented root word made from syllables (for example "Velmora").
That keeps them from matching real businesses. Person names are random first and last
name pairs, not real individuals.
"""
import numpy as np

ROOT_STARTS = ["Vel", "Zar", "Tam", "Quil", "Ard", "Mor", "Lun", "Sel", "Kes", "Orv", "Dal", "Ner",
               "Bre", "Cal", "Fen", "Jas", "Kor", "Lir", "Ost", "Pel", "Qir", "Ros", "Sor", "Ulv",
               "Van", "Xel", "Yar", "Zen", "Hal", "Mav"]
ROOT_ENDS = ["mora", "vella", "rine", "lon", "dessa", "vain", "vik", "varo", "trin", "vessa",
             "vory", "risca", "vane", "mira", "quent", "dara"]

DESCRIPTORS = ["", "", "", "Family", "City", "Bay", "Prime", "Garden", "Marina", "Oasis", "Crescent", "Al Noor"]

VERTICAL_NOUNS = {
    "clinic": ["Medical Centre", "Family Clinic", "Polyclinic", "Physio Clinic"],
    "dental": ["Dental Clinic", "Dental Care", "Smile Studio", "Dental Centre"],
    "nursery": ["Nursery", "Early Learning Centre", "Kids Nursery"],
    "school": ["Private School", "Academy", "Learning Institute"],
    "garage": ["Auto Garage", "Auto Service Centre", "Motor Works"],
    "tyres_parts": ["Tyres & Parts", "Auto Parts Trading", "Tyre Centre"],
    "detailing": ["Car Care", "Detailing Studio", "Auto Spa"],
    "salon": ["Beauty Salon", "Barbershop", "Nail Lounge", "Hair Studio"],
    "spa": ["Spa", "Wellness Spa", "Massage Lounge"],
    "fitness": ["Fitness Studio", "Pilates Studio", "Gym"],
    "fashion": ["Boutique", "Fashion House", "Abaya Studio"],
    "electronics": ["Electronics", "Mobile Hub", "Tech Store"],
    "home": ["Home Store", "Furniture Gallery", "Decor House"],
    "optics": ["Optics", "Eyewear Studio"],
    "casual_dining": ["Kitchen", "Grill", "Bistro", "Shawarma House"],
    "cafe": ["Café", "Coffee Roasters", "Bakehouse"],
    "quick_service": ["Burger Co", "Express Kitchen", "Pizza Corner"],
    "online_and_stores": ["Lifestyle", "Collective", "Marketplace", "Home & Living"],
}
LEGAL_SUFFIXES = ["LLC", "LLC", "Trading LLC", "FZ-LLC", ""]

FIRST_NAMES = ["Aisha", "Omar", "Fatima", "Yusuf", "Mariam", "Khalid", "Layla", "Hassan", "Noura", "Rashid",
               "Priya", "Arjun", "Ananya", "Rohan", "Sana", "Imran", "Meera", "Vikram", "Zara", "Farhan",
               "Maria", "Jose", "Grace", "Paolo", "Elena", "Daniel", "Sophie", "Liam", "Hannah", "Lucas",
               "Chen", "Mei", "Amir", "Dina", "Tariq", "Rania", "Karim", "Huda", "Sami", "Leila"]
LAST_NAMES = ["Haddad", "Rahman", "Nair", "Fernandes", "Khan", "Mansour", "Iyer", "Santos", "Qureshi", "Saleh",
              "Menon", "Reyes", "Aziz", "Pillai", "Costa", "Hamdan", "Sharma", "Cruz", "Farouk", "Das",
              "Bakr", "Kapoor", "Lim", "Nasser", "Joseph", "Ortiz", "Yousef", "Bose", "Wong", "Darwish"]

PARTNERS = [
    # (partner name, partner type, vertical focus)
    ("Veltrino POS Systems", "pos_reseller", "restaurant"),
    ("Korvane Retail Tech", "pos_reseller", "retail"),
    ("Lirasoft Clinic Cloud", "software_platform", "healthcare"),
    ("Dalmira Dental Suite", "software_platform", "healthcare"),
    ("Ostrin School Manager", "software_platform", "education"),
    ("Pelvory Salon Booking", "software_platform", "beauty_wellness"),
    ("Quentaro Garage Desk", "software_platform", "automotive_aftermarket"),
    ("Sorelvik Accounting", "accounting_firm", None),
    ("Halquent Business Advisors", "accounting_firm", None),
    ("Zenvara Commerce Builder", "software_platform", "omnichannel"),
    ("Morlane Hospitality Group Services", "pos_reseller", "restaurant"),
    ("Brevora Fit Systems", "software_platform", "beauty_wellness"),
]


def make_root(rng: np.random.Generator) -> str:
    return str(rng.choice(ROOT_STARTS)) + str(rng.choice(ROOT_ENDS))


def make_business_name(rng: np.random.Generator, sub_segment: str, used: set[str]) -> str:
    """Return a unique invented business name such as 'Velmora Family Dental Clinic LLC'."""
    for _ in range(1000):
        parts = [make_root(rng), str(rng.choice(DESCRIPTORS)), str(rng.choice(VERTICAL_NOUNS[sub_segment])),
                 str(rng.choice(LEGAL_SUFFIXES))]
        name = " ".join(p for p in parts if p)
        if name not in used:
            used.add(name)
            return name
    raise RuntimeError("could not create a unique business name")


def make_person(rng: np.random.Generator) -> tuple[str, str]:
    return str(rng.choice(FIRST_NAMES)), str(rng.choice(LAST_NAMES))


def slugify(name: str) -> str:
    keep = [c.lower() if c.isalnum() else "-" for c in name]
    slug = "".join(keep)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")[:40].strip("-")
