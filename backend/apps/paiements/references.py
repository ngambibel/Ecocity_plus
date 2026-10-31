"""Références de paiement : préfixe + ULID (plan Étape 7).

Un ULID (26 car. Crockford base32) est trié par le temps (préfixe horodaté 48 bits) et
aléatoire sur 80 bits : identifiant opaque, non devinable, servant aussi de
`external_reference` envoyée au fournisseur (idempotence de bout en bout).
"""

from __future__ import annotations

import os
import time

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encoder(nombre: int, longueur: int) -> str:
    chars = []
    for _ in range(longueur):
        chars.append(_CROCKFORD[nombre & 0x1F])
        nombre >>= 5
    return "".join(reversed(chars))


def ulid() -> str:
    """ULID : 48 bits d'horodatage (ms) + 80 bits aléatoires, en base32 Crockford (26 car.)."""
    horodatage = int(time.time() * 1000) & ((1 << 48) - 1)
    aleatoire = int.from_bytes(os.urandom(10), "big")  # 80 bits
    return _encoder(horodatage, 10) + _encoder(aleatoire, 16)


def nouvelle_reference(prefixe: str = "PAY") -> str:
    return f"{prefixe}-{ulid()}"
