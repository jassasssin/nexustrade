import random
import string


def rand_letters(n: int = 6) -> str:
    """Letters-only unique token (employee names may not contain digits)."""
    return "".join(random.choices(string.ascii_lowercase, k=n)).capitalize()


def unique_email(prefix: str = "newuser") -> str:
    """A never-used e-mail address (accounts cannot be deleted, so every run needs fresh ones)."""
    import uuid
    return f"{prefix}.{uuid.uuid4().hex[:10]}@example.com"
