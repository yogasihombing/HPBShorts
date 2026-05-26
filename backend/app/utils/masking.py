def mask_secret(value: str, visible: int = 4) -> str:
    text = str(value or "")
    if len(text) <= visible:
        return "*" * len(text)
    return ("*" * (len(text) - visible)) + text[-visible:]
