"""Adaptateur CamPay (Mobile Money MTN/Orange via l'agrégateur, §9).

- Jeton d'API mis en cache (Redis) ~50 min.
- `POST /collect/` pour initier, `GET /transaction/{reference}/` pour relire le statut.
- Webhook : CamPay joint un **JWT HS256** (champ `signature`) signé avec la clé de l'app ;
  `verifier_webhook` le décode et refuse tout corps non signé.

Client HTTP **httpx**. Tout passe d'abord sur l'environnement **démo** CamPay ; un garde-fou
(`apps/integrations/checks.py`) refuse le démarrage en prod si l'URL de démo est configurée.
"""

from __future__ import annotations

import json
import logging

import httpx
import jwt
from django.conf import settings
from django.core.cache import cache

from apps.core.money import valider_fcfa
from apps.integrations.ports import (
    PaiementIncertain,
    PaiementRefuse,
    PasserellePaiement,
    ResultatPaiement,
    SoldeFournisseur,
    StatutPaiement,
)

logger = logging.getLogger("ecocity.integrations.campay")

_CLE_CACHE_JETON = "campay:token"
_TTL_JETON = 50 * 60  # le jeton CamPay vit 1 h ; on garde une marge

_STATUT = {
    "SUCCESSFUL": StatutPaiement.REUSSI,
    "FAILED": StatutPaiement.ECHEC,
    "PENDING": StatutPaiement.EN_ATTENTE,
}


class AdaptateurCamPay(PasserellePaiement):
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self.base_url = settings.CAMPAY_BASE_URL.rstrip("/")
        self.username = settings.CAMPAY_APP_USERNAME
        self.password = settings.CAMPAY_APP_PASSWORD
        self.webhook_key = settings.CAMPAY_WEBHOOK_KEY
        self.timeout = httpx.Timeout(20.0)
        self._transport = transport  # injecté en test (httpx.MockTransport)

    # --- HTTP ---------------------------------------------------------------
    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self.base_url, timeout=self.timeout, transport=self._transport)

    def _jeton(self) -> str:
        jeton = cache.get(_CLE_CACHE_JETON)
        if jeton:
            return jeton
        with self._client() as c:
            r = c.post("/token/", json={"username": self.username, "password": self.password})
            r.raise_for_status()
            jeton = r.json()["token"]
        cache.set(_CLE_CACHE_JETON, jeton, _TTL_JETON)
        return jeton

    def _entetes(self) -> dict:
        return {"Authorization": f"Token {self._jeton()}"}

    # --- Port ---------------------------------------------------------------
    def collecter(self, *, reference, telephone, montant, description) -> ResultatPaiement:
        montant = valider_fcfa(montant)
        charge = {
            "amount": str(montant),
            "currency": "XAF",
            "from": telephone.lstrip("+"),
            "description": description,
            "external_reference": reference,
        }
        try:
            entetes = self._entetes()
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise PaiementRefuse("Authentification CamPay impossible.") from exc
        try:
            with self._client() as c:
                r = c.post("/collect/", json=charge, headers=entetes)
            r.raise_for_status()
            d = r.json()
            if not d.get("reference"):
                raise ValueError("référence absente")
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise PaiementRefuse("CamPay injoignable.") from exc
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 401:
                cache.delete(_CLE_CACHE_JETON)
            if 400 <= code < 500 and code not in (408, 409, 429):
                raise PaiementRefuse(f"CamPay a refusé la collecte (HTTP {code}).") from exc
            raise PaiementIncertain(f"CamPay HTTP {code}.") from exc
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            raise PaiementIncertain("Réponse CamPay non reçue.") from exc
        logger.info("CamPay collect %s -> %s", reference, d.get("reference"))
        return ResultatPaiement(
            reference=reference,
            statut=StatutPaiement.EN_ATTENTE,
            montant=montant,
            reference_externe=d.get("reference", ""),
            brut=d,
        )

    def statut(self, *, reference) -> ResultatPaiement:
        with self._client() as c:
            r = c.get(f"/transaction/{reference}/", headers=self._entetes())
            r.raise_for_status()
            d = r.json()
        return ResultatPaiement(
            reference=d.get("external_reference", ""),
            statut=_STATUT.get(d.get("status", ""), StatutPaiement.EN_ATTENTE),
            montant=int(float(d.get("amount", 0))),
            reference_externe=reference,
            brut=d,
        )

    def verifier_webhook(self, *, corps, entetes) -> dict | None:
        try:
            data = json.loads(corps or b"{}")
        except (ValueError, TypeError):
            return None
        signature = data.get("signature") or entetes.get("X-Campay-Signature", "")
        if not signature:
            return None
        try:
            claims = jwt.decode(signature, self.webhook_key, algorithms=["HS256"])
        except jwt.PyJWTError:
            logger.warning("Webhook CamPay : signature JWT invalide.")
            return None
        # Les champs utiles (reference, status, external_reference, amount) sont dans le corps ;
        # le JWT prouve l'authenticité.
        return {**data, "_claims": claims}

    def lien_paiement(self, *, reference) -> str:
        # CamPay privilégie le prompt USSD sur le téléphone du payeur ; pas de lien ici.
        return ""

    # --- Solde & décaissement (argent réel sortant) -------------------------
    @staticmethod
    def _entier(valeur) -> int:
        try:
            return int(float(valeur))
        except (TypeError, ValueError):
            return 0

    def solde(self) -> SoldeFournisseur:
        """Lit le solde **global** du compte CamPay (`GET /balance/`). Lève en cas d'échec."""
        try:
            with self._client() as c:
                r = c.get("/balance/", headers=self._entetes())
            r.raise_for_status()
            d = r.json()
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise PaiementRefuse("Solde CamPay indisponible.") from exc
        # Clés défensives : l'API renvoie des libellés variables selon les comptes.
        disponible = self._entier(
            d.get("available_balance", d.get("total_balance", d.get("balance", 0)))
        )
        total = self._entier(d.get("total_balance", d.get("available_balance", disponible)))
        return SoldeFournisseur(
            disponible=disponible, total=total, devise=d.get("currency", "XAF"), brut=d,
        )

    def decaisser(self, *, reference, telephone, montant, description) -> ResultatPaiement:
        """Décaisse `montant` FCFA vers `telephone` (`POST /withdraw/`). Argent réel **sortant**.

        Mêmes garanties que `collecter` : un 4xx « franc » = refus certain (`PaiementRefuse`) ;
        un 5xx / délai / réseau après envoi = issue incertaine (`PaiementIncertain`) à réconcilier.
        """
        montant = valider_fcfa(montant)
        charge = {
            "amount": str(montant),
            "to": telephone.lstrip("+"),
            "description": description,
            "external_reference": reference,
        }
        try:
            entetes = self._entetes()
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise PaiementRefuse("Authentification CamPay impossible.") from exc
        try:
            with self._client() as c:
                r = c.post("/withdraw/", json=charge, headers=entetes)
            r.raise_for_status()
            d = r.json()
            if not d.get("reference"):
                raise ValueError("référence absente")
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise PaiementRefuse("CamPay injoignable.") from exc
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 401:
                cache.delete(_CLE_CACHE_JETON)
            if 400 <= code < 500 and code not in (408, 409, 429):
                raise PaiementRefuse(f"CamPay a refusé le décaissement (HTTP {code}).") from exc
            raise PaiementIncertain(f"CamPay HTTP {code}.") from exc
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            raise PaiementIncertain("Réponse CamPay non reçue.") from exc
        logger.info("CamPay withdraw %s -> %s", reference, d.get("reference"))
        return ResultatPaiement(
            reference=reference,
            statut=StatutPaiement.EN_ATTENTE,
            montant=montant,
            reference_externe=d.get("reference", ""),
            brut=d,
        )
