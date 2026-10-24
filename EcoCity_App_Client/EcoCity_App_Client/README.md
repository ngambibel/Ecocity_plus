# EcoCity — App client · Design « Ember Grid »

Ce dossier contient les maquettes des 13 écrans de l'application client EcoCity (Capacitor : iOS, Android et web) et une planche d'inventaire. L'identité visuelle est la même que celle du back-office. Tous les écrans sont responsive : téléphone, tablette et ordinateur.

## Contenu

| Dossier | Contenu |
|---|---|
| `1_pages_html/` | Les écrans en HTML autonome, utilisables hors ligne. Ouvrez `index.html`, puis naviguez avec la barre d'onglets. |
| `2_sources_canevas/` | Les fichiers source `.dc.html` du canevas de design, avec `canvas.json`. |
| `3_design_system/` | `client.css` (structure de l'app, barre d'onglets, composants client), `eco.source.css` (jetons et composants communs), l'emblème, le QR de démonstration et les polices. |
| `4_captures/` | 42 captures : `1_mobile` (390 px), `2_tablette` (820 px) et `3_ordinateur` (1440 px), toutes en ×2. |
| `5_motion/` | 4 vidéos MP4 : accueil, paiement en cours, paiement confirmé et scanner. |

## Les 13 écrans

| N° | Écran | Fichier | Rôle |
|---|---|---|---|
| 01 | Lien de paiement (SMS) | LienPaiement.html | Page web ouverte depuis le SMS d'inscription, sans l'app |
| 02 | Connexion | Connexion.html | Téléphone et mot de passe, ou lien de connexion par e-mail |
| 03 | Accueil | Accueil.html | Prochaine collecte, collecte du jour, domiciles et échéances |
| 04 | Programme | Programme.html | Calendrier par domicile et prochains passages |
| 05 | Activité | Activite.html | Notifications : collectes, incidents, rappels, jours fériés |
| 06 | Renouveler | Renouveler.html | Domicile, durée (1, 3 ou 6 mois avec remise), opérateur, récapitulatif |
| 07 | Scanner | Scanner.html | Scan du QR du portail, qui mène à l'écran de paiement |
| 08 | Paiement en cours | PaiementAttente.html | Attente de la validation par code secret (15 min au plus) |
| 09 | Paiement confirmé | PaiementConfirme.html | Reçu et nouvelles dates de collecte |
| 10 | Paiements & reçus | Paiements.html | Historique, avoir, moyen de paiement préféré |
| 11 | Détail d'un passage | Passage.html | Preuve du passage et contestation sous 24 h |
| 12 | Signaler | Signaler.html | Absence prévue, collecte manquée, QR abîmé, déménagement |
| 13 | Profil | Profil.html | Domiciles, parrainage, notifications, compte |

## Responsive

- **Moins de 768 px :** une barre d'onglets flottante en bas, avec le bouton Scanner en relief au centre.
- **De 768 à 1179 px :** un rail d'icônes à gauche ; le contenu passe sur deux colonnes à partir de 900 px.
- **1180 px et plus :** un rail avec les libellés et le bouton « Scanner » en tête ; le contenu est centré sur 1120 px.

## Points du scénario encore à trancher

- **Connexion :** les maquettes proposent mot de passe et lien par e-mail. Pas de code SMS, pour garder la liste blanche des SMS.
- **« Un proche paie pour ce domicile » :** l'option n'est pas affichée. Pour l'instant, un QR qui n'appartient pas au client connecté est refusé avec le même message, quel que soit le cas.

Les données affichées sont des exemples fictifs. Elles reprennent les mêmes clients que le back-office (Aïcha Moussa avec deux domiciles, Franck Ngando en prospect).
