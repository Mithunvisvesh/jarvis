import re

def clean_fact_offline(prompt: str) -> str:
    """Extracts the core fact from declarations like 'Remember that my capstone deadline is July 6' offline."""
    cleaned = prompt
    prefixes = [
        r"^remember\s+that\s+my\s+",
        r"^remember\s+that\s+",
        r"^remember\s+my\s+",
        r"^remember\s+",
        r"^store\s+that\s+",
        r"^store\s+my\s+",
        r"^store\s+",
        r"^save\s+the\s+fact\s+that\s+",
        r"^save\s+that\s+",
        r"^save\s+"
    ]
    for p in prefixes:
        matched = re.match(p, cleaned, re.IGNORECASE)
        if matched:
            cleaned = cleaned[matched.end():]
            if "my" in p:
                cleaned = "my " + cleaned
            break
            
    return cleaned.strip()
