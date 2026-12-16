"""Pasarela simulada al estilo Stripe. Solo acepta números de tarjeta de prueba.

No realiza ninguna llamada externa ni guarda el PAN o el CVC.
"""

import re
import uuid
from datetime import date

from app.core.errors import PaymentDeclined, Unprocessable
from app.schemas.commerce import Card

TEST_CARDS: dict[str, str | None] = {
    "4242424242424242": None,  # aprobada
    "5555555555554444": None,  # aprobada (Mastercard)
    "4000000000000002": "card_declined",
    "4000000000009995": "insufficient_funds",
}


def luhn_valid(number: str) -> bool:
    total = 0
    for i, char in enumerate(reversed(number)):
        digit = int(char)
        if i % 2 == 1:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


def authorize(card: Card, *, today: date | None = None) -> str:
    """Valida la tarjeta y devuelve la referencia de la autorización."""
    today = today or date.today()
    number = re.sub(r"[ -]", "", card.number.get_secret_value())

    if not re.fullmatch(r"[0-9]{13,19}", number) or not luhn_valid(number):
        raise Unprocessable("El número de tarjeta no es válido", details={"field": "number"})
    if not re.fullmatch(r"[0-9]{3,4}", card.cvc.get_secret_value()):
        raise Unprocessable("El CVC no es válido", details={"field": "cvc"})
    if (card.exp_year, card.exp_month) < (today.year, today.month):
        raise Unprocessable("La tarjeta está caducada", details={"field": "exp"})
    if number not in TEST_CARDS:
        raise PaymentDeclined(
            "Esta tienda es una demo: usa una tarjeta de prueba (4242 4242 4242 4242)",
            details={"reason": "test_cards_only"},
        )
    if (reason := TEST_CARDS[number]) is not None:
        raise PaymentDeclined(details={"reason": reason})

    return f"sim_{uuid.uuid4().hex}"
