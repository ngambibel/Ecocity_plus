"""Ports d'intégration (architecture §9/§10).

Le reste de l'application ne connaît jamais CamPay, Firebase ou tel fournisseur SMS :
il parle à ces **ports** (interfaces abstraites). Les adaptateurs réels (CamPay, FCM…)
et les simulateurs de développement les implémentent. On change de fournisseur sans
toucher au métier.

Argent : les montants restent des **entiers FCFA** (jamais de centimes).
"""

from __future__ import annotations

import abc
import enum
from dataclasses import dataclass, field


class StatutPaiement(enum.StrEnum):
    EN_ATTENTE = "en_attente"
    REUSSI = "reussi"
    ECHEC = "echec"


class PaiementRefuse(Exception):
    """La collecte n'a **certainement pas** été initiée (refus, ou fournisseur non joint)."""


class PaiementIncertain(Exception):
    """Issue inconnue (délai dépassé, 5xx) : le client a peut-être été sollicité ou débité."""


@dataclass(frozen=True)
class ResultatPaiement:
    """Réponse normalisée d'une passerelle de paiement."""

    reference: str
    statut: StatutPaiement
    montant: int  # FCFA, entier
    reference_externe: str = ""
    brut: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SoldeFournisseur:
    """Solde d'un compte chez le fournisseur de paiement (CamPay), en entier FCFA.

    `disponible` est le montant réellement retirable ; `total` inclut les fonds non encore
    disponibles. Un seul solde **global** côté fournisseur (il ne connaît pas les villes).
    """

    disponible: int
    total: int = 0
    devise: str = "XAF"
    brut: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ResultatEnvoi:
    """Réponse normalisée d'un envoi (SMS, e-mail, push)."""

    accepte: bool
    identifiant_externe: str = ""
    erreur: str = ""
    brut: dict = field(default_factory=dict)


class PasserellePaiement(abc.ABC):
    """Collecte Mobile Money (MTN/Orange via l'agrégateur) et consultation de statut."""

    @abc.abstractmethod
    def collecter(
        self, *, reference: str, telephone: str, montant: int, description: str
    ) -> ResultatPaiement:
        """Initie une collecte. `montant` en entier FCFA. Idempotent sur `reference`."""

    @abc.abstractmethod
    def statut(self, *, reference: str) -> ResultatPaiement:
        """Re-vérifie le statut côté fournisseur (utilisé par le webhook, §5).

        `reference` est la **référence fournisseur** (reference_externe) renvoyée par `collecter`.
        """

    def lien_paiement(self, *, reference: str) -> str:
        """Lien de paiement hébergé (optionnel) ; vide par défaut (prompt USSD opérateur)."""
        return ""

    def solde(self) -> SoldeFournisseur:
        """Solde **global** du compte fournisseur (argent réel). À surcharger par l'adaptateur."""
        raise NotImplementedError("Consultation de solde non supportée par cette passerelle.")

    def decaisser(
        self, *, reference: str, telephone: str, montant: int, description: str
    ) -> ResultatPaiement:
        """Décaisse (retrait) `montant` FCFA vers `telephone` (Mobile Money). Argent réel **sortant**.

        Même sémantique d'erreurs que `collecter` : `PaiementRefuse` = décaissement certainement
        non initié ; `PaiementIncertain` = issue inconnue (l'argent a **peut-être** été envoyé),
        à réconcilier via `statut`. À surcharger par l'adaptateur.
        """
        raise NotImplementedError("Décaissement non supporté par cette passerelle.")

    def verifier_webhook(self, *, corps: bytes, entetes: dict) -> dict | None:
        """Vérifie l'authenticité d'un webhook et renvoie ses claims, ou `None` si invalide.

        Défaut prudent : rejette (None). Les adaptateurs réels vérifient la signature
        (CamPay : JWT HS256 dans le corps, clé partagée)."""
        return None


class PasserelleSMS(abc.ABC):
    @abc.abstractmethod
    def envoyer(self, *, destinataire: str, texte: str) -> ResultatEnvoi: ...


class PasserelleCode(abc.ABC):
    """Envoi d'un code à usage unique (WhatsApp) : le canal impose son propre texte."""

    @abc.abstractmethod
    def envoyer_code(self, *, destinataire: str, code: str) -> ResultatEnvoi: ...


class PasserelleEmail(abc.ABC):
    @abc.abstractmethod
    def envoyer(self, *, destinataire: str, sujet: str, corps: str) -> ResultatEnvoi: ...


class PasserellePush(abc.ABC):
    @abc.abstractmethod
    def envoyer(
        self, *, jeton_fcm: str, titre: str, corps: str, donnees: dict | None = None
    ) -> ResultatEnvoi: ...


class CalculItineraire(abc.ABC):
    """Ordonne les arrêts d'une tournée depuis le dépôt (§4 : plus proche voisin v1)."""

    @abc.abstractmethod
    def ordonner(
        self, *, depart: tuple[float, float], arrets: list[tuple[float, float]]
    ) -> list[int]:
        """Retourne les indices de `arrets` dans l'ordre de visite."""
