"""Services clients : enrôlement, QR, déménagement (scénario §3)."""

from __future__ import annotations

import secrets

from django.contrib.gis.geos import Point
from django.db import transaction
from django.urls import reverse

from apps.clients.models import Absence, Client, Domicile, QrCode, StatutCycleVie, StatutQr, Volume
from apps.core.dates import aujourdhui, maintenant
from apps.core.exceptions import ErreurConflit, ErreurIntrouvable, ErreurValidation
from apps.zones.services import ville_par_defaut, zone_pour_point

#: Précision GPS exigée à l'enrôlement (scénario §3) : sinon nouvelle tentative.
PRECISION_MAX_M = 15.0


def generer_qr() -> QrCode:
    """Crée un QR libre avec un jeton aléatoire de 128 bits (non devinable)."""
    return QrCode.objects.create(jeton=secrets.token_hex(16), statut=StatutQr.LIBRE)


def attribuer_qr(domicile: Domicile, *, qr: QrCode | None = None) -> QrCode:
    """Attribue un QR libre à un domicile (en génère un si aucun n'est fourni)."""
    qr = qr or QrCode.objects.filter(statut=StatutQr.LIBRE).first() or generer_qr()
    if qr.statut != StatutQr.LIBRE:
        raise ErreurConflit("Ce QR n'est pas libre.")
    qr.statut = StatutQr.ATTRIBUE
    qr.domicile = domicile
    qr.attribue_le = maintenant()
    qr.save(update_fields=["statut", "domicile", "attribue_le", "modifie_le"])
    return qr


def desactiver_qr(qr: QrCode) -> QrCode:
    """Désactive un QR (abîmé/perdu) : il sera refusé au scan."""
    qr.statut = StatutQr.DESACTIVE
    qr.save(update_fields=["statut", "modifie_le"])
    return qr


def assurer_qr(domicile: Domicile) -> QrCode:
    """Garantit que le domicile a un QR attribué actif (idempotent).

    Renvoie le QR attribué existant, sinon en attribue un. C'est par ce QR que le **client**
    réabonne son domicile (scan) et que le **collecteur** confirme la collecte : tout domicile
    doit donc en avoir un. Appelé à l'enrôlement, à l'auto-inscription et à la souscription.
    """
    qr = domicile.qr_codes.filter(statut=StatutQr.ATTRIBUE).order_by("-attribue_le").first()
    return qr or attribuer_qr(domicile)


@transaction.atomic
def enroler_domicile(
    *,
    nom: str,
    telephone: str,
    position: Point,
    precision_gps: float,
    email: str = "",
    repere: str = "",
    nb_personnes: int = 1,
    volume: str = Volume.MOYEN,
    client: Client | None = None,
    agent=None,
    montant_mensuel: int | None = None,
    paye_a_lavance: bool = False,
    duree_mois: int = 1,
) -> Domicile:
    """Enrôle un domicile sur place (agent commercial). Statut initial : Prospect.

    - Refuse si la précision GPS dépasse 15 m (nouvelle tentative exigée).
    - La **ville** du client est celle de l'`agent` enrôleur (Étape 10) ; à défaut, la ville
      par défaut. La zone est résolue **dans cette ville** (point-dans-polygone, None si hors zone).
    - Réutilise `client` si fourni, sinon en crée un.
    - Si `montant_mensuel` est fourni, propose le **tarif** du domicile (validé d'office au-dessus
      du plancher, sinon soumis à l'administrateur).
    - Si `paye_a_lavance` est vrai, l'agent **encaisse l'abonnement** (espèces) séance tenante :
      l'abonnement de collecte est ouvert et le domicile obtient le **droit à une livraison de gaz
      offerte** (frais de livraison), valable jusqu'à la fin de ce 1er mois d'abonnement. Exige un
      tarif **validé** (au-dessus du plancher) ; sinon l'encaissement est refusé proprement.
    """
    if precision_gps is None or precision_gps > PRECISION_MAX_M:
        raise ErreurValidation(
            f"Précision GPS insuffisante ({precision_gps} m > {PRECISION_MAX_M} m)."
        )
    if volume not in Volume.values:
        raise ErreurValidation(f"Volume inconnu : {volume!r}")

    ville = getattr(agent, "ville", None) or ville_par_defaut()
    if client is None:
        client = Client(nom=nom, telephone=telephone, email=email, ville=ville)
        client.full_clean()
        client.save()

    zone = zone_pour_point(position, ville=client.ville)
    domicile = Domicile(
        client=client, position=position, precision_gps=precision_gps, zone=zone,
        repere=repere, nb_personnes=nb_personnes, volume=volume,
        statut=StatutCycleVie.PROSPECT,
    )
    domicile.full_clean(exclude=["zone"] if zone is None else None)
    domicile.save()
    # Chaque domicile reçoit son QR dès l'enrôlement (collecte + réabonnement par scan).
    assurer_qr(domicile)

    # Tarif proposé à l'enrôlement (l'app agent le saisit).
    if montant_mensuel:
        from apps.tarification.services import proposer_tarif

        proposer_tarif(
            domicile=domicile, montant_mensuel=int(montant_mensuel), auteur=agent,
            applicable_a_partir_du=aujourdhui(),
        )

    # Abonnement payé à l'avance : l'agent encaisse → ouvre l'abonnement et accorde la livraison
    # de gaz offerte (droit consommé à la 1re commande de gaz, dans le 1er mois).
    if paye_a_lavance:
        from apps.paiements.services import encaisser_especes

        _paiement, abonnement, _collectes = encaisser_especes(
            domicile=domicile, duree_mois=max(1, int(duree_mois or 1)),
            encaisse_par=agent, acteur=agent, autoriser_agent=True,
        )
        domicile.livraison_gaz_offerte = True
        domicile.livraison_gaz_offerte_avant = abonnement.fin
        domicile.save(update_fields=[
            "livraison_gaz_offerte", "livraison_gaz_offerte_avant", "modifie_le"
        ])

    return domicile


@transaction.atomic
def demenager(
    domicile: Domicile, *, nouvelle_position: Point, precision_gps: float, repere: str = ""
) -> Domicile:
    """Déménagement : clôt l'ancien domicile et en crée un nouveau (§2).

    L'historique (passages, GPS) reste rattaché à l'ancienne adresse.
    """
    if precision_gps is None or precision_gps > PRECISION_MAX_M:
        raise ErreurValidation(f"Précision GPS insuffisante ({precision_gps} m).")

    domicile.actif = False
    domicile.actif_jusquau = aujourdhui()
    domicile.save(update_fields=["actif", "actif_jusquau", "modifie_le"])

    return Domicile.objects.create(
        client=domicile.client,
        position=nouvelle_position,
        precision_gps=precision_gps,
        zone=zone_pour_point(nouvelle_position, ville=domicile.client.ville),
        repere=repere or domicile.repere,
        nb_personnes=domicile.nb_personnes,
        volume=domicile.volume,
        statut=StatutCycleVie.PROSPECT,
    )


# --- Côté compte client (app Client, Étape 7) --------------------------------
def domiciles_du_compte(utilisateur):
    """Domiciles rattachés au compte client. Le lien compte↔client est le **téléphone**
    Mobile Money (il n'y a pas de FK) : un compte voit les domiciles des clients qui
    portent son numéro, **si la possession du numéro est prouvée**."""
    if not utilisateur.telephone_verifie:
        return Domicile.objects.none()
    return (
        Domicile.objects.filter(client__telephone=utilisateur.telephone)
        .select_related("client", "zone")
        .order_by("repere")
    )


def resoudre_qr_pour_compte(jeton: str, utilisateur) -> Domicile:
    """Résout un QR scanné vers le domicile du compte, pour un renouvellement.

    **Anti-énumération** (§7.6) : réponse identique (`ErreurIntrouvable`) que le QR soit
    inconnu, libre, désactivé, ou attribué au domicile **d'un autre client** — on ne révèle
    jamais l'existence d'un QR d'autrui.
    """
    qr = (
        QrCode.objects.filter(jeton=jeton)
        .select_related("domicile__client", "domicile__zone")
        .first()
    )
    if (
        qr is None
        or qr.statut != StatutQr.ATTRIBUE
        or qr.domicile is None
        or not utilisateur.telephone_verifie
        or qr.domicile.client.telephone != utilisateur.telephone
    ):
        raise ErreurIntrouvable("QR inconnu.")
    return qr.domicile


# --- Inscription publique d'un prospect (site public, Étape 9) ----------------
def inscrire_prospect(
    *,
    nom: str,
    telephone: str,
    position: Point,
    email: str = "",
    repere: str = "",
    nb_personnes: int = 1,
    volume: str = Volume.MOYEN,
) -> Domicile:
    """Auto-inscription d'un futur client depuis le site public.

    Crée le client (réutilisé s'il existe déjà par téléphone) et un domicile en statut
    **Prospect**, à partir d'une **position approximative** (épingle sur carte) : la précision
    GPS n'est pas garantie (`precision_gps=None`). Un **agent** passera confirmer la position
    exacte (< 15 m) et coller le QR — la pose du QR n'est donc pas faite ici.
    """
    if volume not in Volume.values:
        raise ErreurValidation(f"Volume inconnu : {volume!r}")

    # Auto-inscription sans agent : ville déduite de la zone contenant le point (toutes villes
    # confondues) ; hors zone → ville par défaut. L'agent corrigera à la confirmation sur place.
    zone = zone_pour_point(position)
    ville = zone.ville if zone is not None else ville_par_defaut()

    client = Client.objects.filter(telephone=telephone).first()
    if client is None:
        client = Client(nom=nom, telephone=telephone, email=email, ville=ville)
        client.full_clean()
        client.save()

    domicile = Domicile(
        client=client,
        position=position,
        precision_gps=None,  # approximative : à confirmer par l'agent sur place
        zone=zone,
        repere=repere,
        nb_personnes=nb_personnes,
        volume=volume,
        statut=StatutCycleVie.PROSPECT,
    )
    domicile.save()
    # QR attribué dès l'auto-inscription : le client pourra (ré)abonner par scan ; l'agent
    # collera le sticker correspondant lors de sa visite de confirmation.
    assurer_qr(domicile)
    return domicile


@transaction.atomic
def inscrire_compte_client(
    *,
    nom: str,
    telephone: str,
    mot_de_passe: str,
    position: Point,
    email: str = "",
    repere: str = "",
    nb_personnes: int = 1,
    volume: str = Volume.MOYEN,
):
    """Auto-inscription d'un client **depuis l'app mobile** : compte + domicile prospect.

    Crée le compte de connexion (`Utilisateur` rôle *client*) ET un domicile en statut
    **Prospect** (via `inscrire_prospect`), puis **notifie les administrateurs** (cloche
    back-office + push/e-mail). Un agent confirmera la position (< 15 m) et posera le QR.

    Renvoie `(utilisateur, domicile)`. Lève `ErreurValidation` si un compte existe déjà
    pour ce téléphone ou si le mot de passe est trop faible.
    """
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as ErreurDjango

    from apps.comptes.models import Role, Utilisateur
    from apps.notifications.models import Evenement
    from apps.notifications.services import notifier_administrateurs

    existant = Utilisateur.objects.select_for_update().filter(telephone=telephone).first()
    if existant is not None and (existant.role != Role.CLIENT or existant.telephone_verifie):
        raise ErreurValidation("Un compte existe déjà pour ce numéro.")
    # Garde-fou minimal, indépendant des validators de settings (désactivés en dev).
    if len(mot_de_passe) < 6:
        raise ErreurValidation("Le mot de passe doit faire au moins 6 caractères.")
    try:
        validate_password(mot_de_passe)
    except ErreurDjango as exc:
        raise ErreurValidation(" ".join(exc.messages)) from exc

    if existant is not None:
        # Numéro occupé par un compte jamais vérifié : il ne doit pas bloquer le titulaire. Le
        # code en cours est annulé ; sans code reçu sur ce numéro, aucun accès aux données.
        from apps.comptes.verification import annuler_code

        existant.set_password(mot_de_passe)
        existant.nom, existant.email = nom, email
        existant.save(update_fields=["password", "nom", "email", "modifie_le"])
        annuler_code(existant)
        # Uniquement une auto-inscription antérieure : jamais un domicile enrôlé par un agent.
        domicile = Domicile.objects.filter(
            client__telephone=telephone, statut=StatutCycleVie.PROSPECT, precision_gps__isnull=True
        ).order_by("-cree_le").first()
        if domicile is not None:
            return existant, domicile

    utilisateur = existant or Utilisateur.objects.create_user(
        telephone=telephone, password=mot_de_passe, role=Role.CLIENT, nom=nom, email=email,
        telephone_verifie=False,
    )
    domicile = inscrire_prospect(
        nom=nom, telephone=telephone, position=position, email=email,
        repere=repere, nb_personnes=nb_personnes, volume=volume,
    )

    zone = domicile.zone.nom if domicile.zone else "hors zone"
    notifier_administrateurs(
        Evenement.PROSPECT_INSCRIT,
        {"nom": nom, "telephone": telephone, "zone": zone, "repere": repere or "—"},
        titre=f"Nouveau prospect : {nom}",
        corps=f"{nom} ({telephone}) s'est inscrit — zone {zone}. À confirmer sur place.",
        lien=reverse("clients:fiche", kwargs={"pk": domicile.client_id}),
    )
    return utilisateur, domicile


def signaler_absence(*, domicile: Domicile, debut, fin, motif: str = "", par=None) -> Absence:
    """Signalement d'absence par le client (app Client, §9) — **non appliqué** tout de suite.

    Crée une absence `confirmee=False` : l'administrateur/superviseur la traite ensuite
    (l'applique ou la refuse). Les dates doivent être cohérentes (`fin >= debut`).
    """
    if fin < debut:
        raise ErreurValidation("La fin de l'absence doit être après son début.")
    return Absence.objects.create(
        domicile=domicile, debut=debut, fin=fin, motif=motif, saisie_par=par, confirmee=False
    )
