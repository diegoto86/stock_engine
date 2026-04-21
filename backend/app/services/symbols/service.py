COMMON_ALIASES = {
    "BRK.B": "BRK-B",
    "BRK/B": "BRK-B",
    "BRK B": "BRK-B",
    "BF.B": "BF-B",
    "BF/B": "BF-B",
    "BF B": "BF-B",
}


def normalize_symbol(symbol: str) -> str:
    value = symbol.strip().upper().removeprefix("$")
    if ":" in value:
        value = value.split(":", 1)[1]
    value = " ".join(value.split())
    if value in COMMON_ALIASES:
        return COMMON_ALIASES[value]
    if "/" in value and "." not in value:
        value = value.replace("/", "-")
    return value
