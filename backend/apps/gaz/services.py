"""Services de la livraison de gaz : commande, cycle de livraison et gestion du stock.

Règles métier (jamais dans les vues) :
- **Commander** exige un **abonnement de collecte actif** couvrant aujourd'hui (le droit de
  commander est débloqué par l'abonnement). Le prix est **figé** à la commande.
- **1re commande de la période** → prépaiement **Mobile Money** ; **suivantes** de la même
  période → **espèces à la livraison**. Le choix est **déduit serveur** (jamais fourni par le
  client), en sérialisant sur l'abonnement (`select_for_update`) pour éviter deux « premières ».
- **Stock** décrémenté à l'**enlèvement au dépôt** (réservation réelle), sous verrou de ligne ;
  restitué si la commande est annulée après enlèvement. Chaque variation laisse un `MouvementStock`.
- **Prise/enlèvement/livraison** réservés au **livreur assigné** (même garde que le terrain).
"""

from __future__ import annotations

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.clients.services import domiciles_du_compte
from apps.core.dates import aujourdhui
from apps.core.exceptions import (
    ErreurAutorisation,
    ErreurConflit,
    ErreurIntrouvable,
    ErreurMetier,
    ErreurValidation,
)
from apps.gaz.models import (
    CommandeGaz,
    DepotPartenaire,
    MouvementStock,
    Reglement,
    StatutCommande,
    StockBouteille,
    TypeMouvement,
)


# --- Notifications -----------------------------------------------------------
def _planifier_notification(commande_id) -> None:
    """Programme la notification « nouvelle commande » **après commit** (best-effort).

    La tâche Celery prévient le personnel de la ville. Si le courtier est indisponible, on
    n'interrompt jamais le flux métier : on avale l'erreur de planification.
    """
    from apps.gaz.tasks import notifier_commande_gaz

    def _envoyer():
        try:
            notifier_commande_gaz.delay(str(commande_id))
        except Exception:  # noqa: BLE001 — un courtier indisponible ne casse pas la commande
            pass

    transaction.on_commit(_envoyer)


# --- Commande ----------------------------------------------------------------
def _abonnement_actif_verrouille(domicile):
    """Abonnement de collecte encore en cours pour ce domicile (fin > aujourd'hui), **verrouillé**.

    Même définition canonique que `abonnements.services._abonnement_courant` (statut actif, période
    non terminée : `periode__endswith__gt`), mais sous `select_for_update` pour sérialiser le calcul
    « 1re commande de la période ». Renvoie None s'il n'y a pas d'abonnement en cours.
    """
    return (
        Abonnement.objects.select_for_update()
        .filter(
            domicile=domicile, statut=StatutAbonnement.ACTIF,
            periode__endswith__gt=aujourdhui(),
        )
        .order_by("-periode")
        .first()
    )


def _meilleur_stock(ville, format: str, quantite: int):
    """Ligne de stock active la **moins chère** de la ville couvrant `quantite` du format."""
    return (
        StockBouteille.objects.filter(
            depot__ville=ville, depot__actif=True, actif=True,
            format=format, quantite__gte=quantite,
        )
        .order_by("prix_unitaire")
        .select_related("depot")
        .first()
    )


def creer_commande(*, utilisateur_client, domicile_id, format: str, quantite: int = 1,
                   operateur: str | None = None, adresse_ip: str | None = None):
    """Crée une commande de gaz pour un domicile du compte client.

    **Toutes** les commandes se règlent **à la livraison** (espèces) ; un abonnement de collecte
    actif reste exigé. Le montant figé = prix du gaz (dépôt le moins cher de la ville) + **frais
    de livraison** du dépôt. La **1re livraison** d'un domicile **fournit** la bouteille ; les
    suivantes sont un **échange** (vide↔pleine). Si le domicile a droit à une **livraison offerte**
    (abonnement payé à l'avance) encore valable, les **frais de livraison** de cette 1re commande
    sont **offerts** et le droit est consommé.

    `operateur` est ignoré (conservé pour compatibilité d'API). Retourne `(commande, None, None)`.
    """
    if quantite < 1:
        raise ErreurValidation("Quantité invalide.")
    domicile = domiciles_du_compte(utilisateur_client).filter(pk=domicile_id).first()
    if domicile is None:
        raise ErreurIntrouvable("Domicile introuvable.")

    with transaction.atomic():
        # Verrou de ligne du domicile : sérialise le calcul « 1re livraison » et la consommation
        # du droit à la livraison offerte (pas de double consommation en cas de commandes simultanées).
        domicile = type(domicile).objects.select_for_update().select_related("client__ville").get(pk=domicile.pk)
        abonnement = _abonnement_actif_verrouille(domicile)
        if abonnement is None:
            raise ErreurMetier("Un abonnement de collecte actif est requis pour commander du gaz.")

        # Une seule commande de gaz « en cours de traitement » par domicile : tant qu'une
        # commande n'est ni livrée ni annulée (en attente de paiement, à livrer ou en cours),
        # le client ne peut pas en passer une autre pour ce domicile. Le verrou de ligne du
        # domicile pris ci-dessus sérialise deux créations simultanées, ce qui empêche aussi
        # le doublon en cas de double-tap ou de requêtes concurrentes.
        if (
            CommandeGaz.objects.filter(domicile=domicile)
            .filter(
                statut__in=(
                    StatutCommande.EN_ATTENTE_PAIEMENT,
                    StatutCommande.A_LIVRER,
                    StatutCommande.EN_COURS,
                )
            )
            .exists()
        ):
            raise ErreurConflit(
                "Une commande de gaz est déjà en cours pour ce domicile. "
                "Attendez sa livraison (ou son annulation) avant d'en passer une autre."
            )

        # 1re commande de gaz de ce domicile (toutes périodes, hors annulées) → fournit la bouteille.
        premiere_gaz = not (
            CommandeGaz.objects.filter(domicile=domicile)
            .exclude(statut=StatutCommande.ANNULEE)
            .exists()
        )

        stock = _meilleur_stock(domicile.client.ville, format, quantite)
        if stock is None:
            raise ErreurConflit("Aucun dépôt ne dispose de ce format en stock pour le moment.")

        # Livraison offerte : droit actif, encore valable (1er mois d'abonnement), et c'est la
        # toute 1re livraison du domicile. Dans ce cas les **frais de livraison** sont offerts.
        offerte = bool(
            premiere_gaz
            and domicile.livraison_gaz_offerte
            and domicile.livraison_gaz_offerte_avant
            and aujourdhui() <= domicile.livraison_gaz_offerte_avant
        )
        frais = 0 if offerte else stock.depot.frais_livraison
        montant = stock.prix_unitaire * quantite + frais

        commande = CommandeGaz.objects.create(
            client=domicile.client,
            domicile=domicile,
            abonnement=abonnement,
            format=format,
            quantite=quantite,
            prix_unitaire=stock.prix_unitaire,
            frais_livraison=frais,
            livraison_offerte=offerte,
            avec_echange=not premiere_gaz,  # échange vide↔pleine dès la 2e livraison
            montant=montant,
            reglement=Reglement.A_LA_LIVRAISON,
            depot=stock.depot,  # dépôt suggéré (le livreur confirme à l'enlèvement)
            statut=StatutCommande.A_LIVRER,
        )
        if offerte:
            # Droit à la livraison offerte consommé (une seule fois).
            type(domicile).objects.filter(pk=domicile.pk).update(
                livraison_gaz_offerte=False, modifie_le=timezone.now()
            )
        journaliser(
            acteur=utilisateur_client, action=Action.GAZ_COMMANDE, objet=commande,
            apres={
                "format": format, "quantite": quantite, "montant": commande.montant,
                "frais_livraison": frais, "livraison_offerte": offerte,
                "avec_echange": commande.avec_echange, "domicile": str(domicile.pk),
            },
            adresse_ip=adresse_ip,
        )
        # La commande entre tout de suite dans la file « à livrer » → on prévient le personnel
        # de la ville (gérants, agents, livreurs) après commit.
        _planifier_notification(commande.pk)

    return commande, None, None


def confirmer_commande_gaz(commande) -> None:
    """Crédit Mobile Money confirmé → la commande entre dans la file de livraison.

    Idempotent : rejouer le crédit (webhook/réconciliation) ne change rien une fois « à livrer ».
    Appelé par `paiements.services.crediter_paiement` (branche nature=gaz).
    """
    if commande is None:
        return
    bascule = CommandeGaz.objects.filter(
        pk=commande.pk, statut=StatutCommande.EN_ATTENTE_PAIEMENT
    ).update(statut=StatutCommande.A_LIVRER, modifie_le=timezone.now())
    # La commande vient d'entrer dans la file de livraison : on prévient la ville (après commit).
    if bascule:
        _planifier_notification(commande.pk)


# --- Cycle de livraison (livreur) --------------------------------------------
def prendre(*, commande, livreur):
    """Le livreur prend une commande « à livrer » de sa file. Réservé : pas de vol d'une commande
    déjà prise par un autre (garde « un seul livreur », cf. correctif tournées)."""
    with transaction.atomic():
        commande = CommandeGaz.objects.select_for_update().get(pk=commande.pk)
        if commande.statut != StatutCommande.A_LIVRER:
            raise ErreurConflit("Cette commande n'est pas (ou plus) à prendre.")
        if commande.livreur_id not in (None, livreur.pk):
            raise ErreurConflit("Commande déjà prise par un autre livreur.")
        commande.livreur = livreur
        commande.assignee_le = timezone.now()
        commande.save(update_fields=["livreur", "assignee_le", "modifie_le"])
    return commande


def _assigne_a(commande, livreur) -> None:
    if commande.livreur_id != livreur.pk:
        raise ErreurAutorisation("Commande non assignée à ce livreur.")


def enlever_au_depot(*, commande, livreur, depot_id: str):
    """Le livreur enlève la bouteille au dépôt : décrémente le stock sous verrou et passe la
    commande « en cours ». Refus si stock insuffisant."""
    with transaction.atomic():
        commande = CommandeGaz.objects.select_for_update().get(pk=commande.pk)
        _assigne_a(commande, livreur)
        if commande.statut != StatutCommande.A_LIVRER:
            raise ErreurConflit("La commande doit être « à livrer » pour un enlèvement.")
        depot = DepotPartenaire.objects.filter(
            pk=depot_id, ville=commande.client.ville, actif=True
        ).first()
        if depot is None:
            raise ErreurIntrouvable("Dépôt introuvable.")
        stock = (
            StockBouteille.objects.select_for_update()
            .filter(depot=depot, format=commande.format, actif=True)
            .first()
        )
        if stock is None or stock.quantite < commande.quantite:
            raise ErreurConflit("Stock insuffisant dans ce dépôt pour ce format.")

        StockBouteille.objects.filter(pk=stock.pk).update(
            quantite=F("quantite") - commande.quantite, modifie_le=timezone.now()
        )
        stock.refresh_from_db(fields=["quantite"])
        MouvementStock.objects.create(
            stock=stock, type=TypeMouvement.SORTIE, delta=-commande.quantite,
            quantite_apres=stock.quantite, commande=commande, par=livreur,
            motif="Enlèvement pour livraison",
        )
        commande.depot = depot
        commande.statut = StatutCommande.EN_COURS
        commande.enlevee_le = timezone.now()
        commande.save(update_fields=["depot", "statut", "enlevee_le", "modifie_le"])
        journaliser(
            acteur=livreur, action=Action.GAZ_STOCK_MOUVEMENT, objet=stock,
            apres={"type": TypeMouvement.SORTIE, "delta": -commande.quantite,
                   "quantite_apres": stock.quantite, "commande": str(commande.pk)},
        )
    return commande


def livrer(*, commande, livreur, adresse_ip: str | None = None):
    """Le livreur remet la bouteille. Encaisse en **espèces** si la commande se règle à la
    livraison ; une commande prépayée est simplement marquée livrée."""
    from apps.paiements.services import encaisser_gaz_especes

    with transaction.atomic():
        commande = CommandeGaz.objects.select_for_update().get(pk=commande.pk)
        _assigne_a(commande, livreur)
        if commande.statut != StatutCommande.EN_COURS:
            raise ErreurConflit("La commande doit être « en cours » pour être livrée.")

        if commande.reglement == Reglement.A_LA_LIVRAISON:
            paiement = encaisser_gaz_especes(commande=commande, encaisse_par=livreur)
            commande.paiement = paiement
            journaliser(
                acteur=livreur, action=Action.GAZ_LIVRAISON_ESPECES, objet=paiement,
                apres={"recu": paiement.recu, "montant": paiement.montant,
                       "commande": str(commande.pk)},
                adresse_ip=adresse_ip,
            )
        commande.statut = StatutCommande.LIVREE
        commande.livree_le = timezone.now()
        commande.save(update_fields=["paiement", "statut", "livree_le", "modifie_le"])
    return commande


def annuler(*, commande, par=None):
    """Annule une commande non livrée. Restitue le stock si elle avait été enlevée au dépôt."""
    with transaction.atomic():
        commande = CommandeGaz.objects.select_for_update().get(pk=commande.pk)
        if commande.statut == StatutCommande.LIVREE:
            raise ErreurConflit("Une commande livrée ne s'annule pas.")
        if commande.statut == StatutCommande.ANNULEE:
            return commande
        if commande.statut == StatutCommande.EN_COURS and commande.depot_id:
            stock = (
                StockBouteille.objects.select_for_update()
                .filter(depot_id=commande.depot_id, format=commande.format)
                .first()
            )
            if stock is not None:
                StockBouteille.objects.filter(pk=stock.pk).update(
                    quantite=F("quantite") + commande.quantite, modifie_le=timezone.now()
                )
                stock.refresh_from_db(fields=["quantite"])
                MouvementStock.objects.create(
                    stock=stock, type=TypeMouvement.ENTREE, delta=commande.quantite,
                    quantite_apres=stock.quantite, commande=commande, par=par,
                    motif="Restitution (commande annulée)",
                )
        commande.statut = StatutCommande.ANNULEE
        commande.save(update_fields=["statut", "modifie_le"])
    return commande


# --- Dépôts & création de stock (gérant, back-office) ------------------------
@transaction.atomic
def creer_depot(*, ville, nom: str, lat, lng, telephone: str = "", adresse: str = "",
                frais_livraison: int = 0, acteur=None):
    """Enregistre un dépôt partenaire géolocalisé dans une ville (avec frais de livraison)."""
    from django.contrib.gis.geos import Point

    nom = (nom or "").strip()
    if ville is None:
        raise ErreurValidation("Une ville est obligatoire.")
    if not nom:
        raise ErreurValidation("Le nom du dépôt est obligatoire.")
    try:
        point = Point(float(lng), float(lat))
    except (TypeError, ValueError) as exc:
        raise ErreurValidation("Position GPS (lat, lng) invalide.") from exc
    try:
        frais = int(frais_livraison or 0)
    except (TypeError, ValueError) as exc:
        raise ErreurValidation("Frais de livraison invalides.") from exc
    if frais < 0:
        raise ErreurValidation("Frais de livraison invalides.")
    return DepotPartenaire.objects.create(
        ville=ville, nom=nom, position=point, telephone=(telephone or "").strip(),
        adresse=(adresse or "").strip(), frais_livraison=frais, cree_par=acteur,
    )


@transaction.atomic
def creer_stock(*, depot, format: str, quantite: int, prix_unitaire: int):
    """Crée (ou met à jour) une ligne de stock d'un format pour un dépôt."""
    if prix_unitaire < 0:
        raise ErreurValidation("Prix invalide.")
    if quantite < 0:
        raise ErreurValidation("Quantité invalide.")
    stock, cree = StockBouteille.objects.get_or_create(
        depot=depot, format=format,
        defaults={"quantite": quantite, "prix_unitaire": prix_unitaire},
    )
    if not cree:
        raise ErreurConflit("Ce format existe déjà pour ce dépôt (utilisez entrée/inventaire).")
    return stock


# --- Stock (gérant, back-office) ---------------------------------------------
@transaction.atomic
def mouvement_entree(*, stock, quantite: int, par=None, motif: str = ""):
    """Réassort : ajoute `quantite` au stock et trace un mouvement d'entrée."""
    if quantite <= 0:
        raise ErreurValidation("Quantité d'entrée invalide.")
    stock = StockBouteille.objects.select_for_update().get(pk=stock.pk)
    StockBouteille.objects.filter(pk=stock.pk).update(
        quantite=F("quantite") + quantite, modifie_le=timezone.now()
    )
    stock.refresh_from_db(fields=["quantite"])
    mouvement = MouvementStock.objects.create(
        stock=stock, type=TypeMouvement.ENTREE, delta=quantite,
        quantite_apres=stock.quantite, par=par, motif=motif or "Réassort",
    )
    journaliser(acteur=par, action=Action.GAZ_STOCK_MOUVEMENT, objet=stock,
                apres={"type": TypeMouvement.ENTREE, "delta": quantite,
                       "quantite_apres": stock.quantite})
    return mouvement


@transaction.atomic
def ajuster_inventaire(*, stock, nouvelle_quantite: int, par=None, motif: str = ""):
    """Correction d'inventaire : fixe le stock à `nouvelle_quantite` et trace le delta."""
    if nouvelle_quantite < 0:
        raise ErreurValidation("Quantité d'inventaire invalide.")
    stock = StockBouteille.objects.select_for_update().get(pk=stock.pk)
    delta = nouvelle_quantite - stock.quantite
    StockBouteille.objects.filter(pk=stock.pk).update(
        quantite=nouvelle_quantite, modifie_le=timezone.now()
    )
    mouvement = MouvementStock.objects.create(
        stock=stock, type=TypeMouvement.INVENTAIRE, delta=delta,
        quantite_apres=nouvelle_quantite, par=par, motif=motif or "Inventaire",
    )
    journaliser(acteur=par, action=Action.GAZ_STOCK_MOUVEMENT, objet=stock,
                apres={"type": TypeMouvement.INVENTAIRE, "delta": delta,
                       "quantite_apres": nouvelle_quantite})
    return mouvement
