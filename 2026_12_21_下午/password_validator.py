def is_valid_password(password: str) -> bool:
    if len(password) < 9:
        return False

    has_upper = any("A" <= ch <= "Z" for ch in password)
    has_lower = any("a" <= ch <= "z" for ch in password)
    has_digit = any("0" <= ch <= "9" for ch in password)

    return has_upper and has_lower and has_digit
