"""Translates Yahoo's sectors to the ones of justETF.

The two group companies differently. With the same names, stocks and ETFs add up. It
is an approximation for unusual companies.
"""

SECTORS = {
    "basic-materials": "Non-Energy Materials",
    "communication-services": "Consumer Services",
    "consumer-cyclical": "Consumer Cyclicals",
    "consumer-defensive": "Consumer Non-Cyclicals",
    "energy": "Energy",
    "financial-services": "Finance",
    "healthcare": "Healthcare",
    "industrials": "Industrials",
    "real-estate": "Finance",
    "technology": "Technology",
    "utilities": "Utilities",
}

# Industries that belong to another sector than the rest of theirs.
INDUSTRIES = {
    "advertising-agencies": "Business Services",
    "consulting-services": "Business Services",
    "specialty-business-services": "Business Services",
    "staffing-employment-services": "Business Services",
    "education-training-services": "Consumer Services",
    "gambling": "Consumer Services",
    "lodging": "Consumer Services",
    "personal-services": "Consumer Services",
    "resorts-casinos": "Consumer Services",
    "restaurants": "Consumer Services",
    "travel-services": "Consumer Services",
    "internet-retail": "Consumer Non-Cyclicals",
    "electronic-gaming-multimedia": "Technology",
    "internet-content-information": "Technology",
    "telecom-services": "Telecommunication",
}


def translate_sector(sector: str | None, industry: str | None) -> str | None:
    return INDUSTRIES.get(industry or "") or SECTORS.get(sector or "")
