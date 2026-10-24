# EcoCity — Back-office web · Design « Ember Grid »

Maquettes des 22 pages web d'EcoCity, pour l'administrateur et le superviseur, plus une planche d'inventaire. L'identité visuelle est dérivée du logo. Toutes les pages sont responsive : ordinateur, tablette et mobile.

## Contenu du dossier

| Dossier | Contenu |
|---|---|
| `1_pages_html/` | Les pages en HTML autonome, utilisables hors ligne. Ouvrir `index.html` dans un navigateur, puis naviguer avec le menu. Les polices, le logo et la carte sont inclus dans `assets/`. |
| `2_sources_canevas/` | Les fichiers source `.dc.html` du canevas de design, avec `canvas.json` qui donne la disposition des artboards. |
| `3_design_system/` | `eco.source.css` (jetons, composants, animations, règles responsive), les 61 icônes SVG, l'emblème et le logo détourés, la carte de ville, le QR de démonstration et les polices. |
| `4_captures/` | 69 captures PNG : `1_ordinateur` (1440 px ×2), `2_tablette` (820 px ×2) et `3_mobile` (390 px ×2). |
| `5_motion/` | Les vidéos MP4 des animations (tableau de bord et planche d'inventaire). |

## Les 22 pages

| N° | Page | Fichier | Route Django | Rôles |
|---|---|---|---|---|
| 01 | Connexion + 2FA | Connexion.html | /connexion | tous |
| 02 | Tableau de bord du jour | TableauDeBord.html | / | adm, sup |
| 03 | Rentabilité & indicateurs | Rentabilite.html | /rentabilite | adm |
| 04 | Tournées & planning | Tournees.html | /tournees | sup |
| 05 | Tournée en direct | TourneeLive.html | /tournees/&lt;id&gt; | sup |
| 06 | File de décisions | Decisions.html | /decisions | sup |
| 07 | Réclamations | Reclamations.html | /reclamations | sup |
| 08 | Clients | Clients.html | /clients | adm, sup |
| 09 | Fiche client & domiciles | ClientFiche.html | /clients/&lt;id&gt; | adm, sup |
| 10 | Absences | Absences.html | /absences | adm, sup |
| 11 | Relances & reconquête | Relances.html | /relances | sup |
| 12 | Zones | Zones.html | /zones | adm |
| 13 | Jours fériés | JoursFeries.html | /jours-feries | adm |
| 14 | Tarification | Tarification.html | /tarification | adm |
| 15 | QR codes | QrCodes.html | /qr-codes | adm |
| 16 | Paiements | Paiements.html | /paiements | adm, sup |
| 17 | Flotte | Flotte.html | /flotte | adm, sup |
| 18 | Utilisateurs | Utilisateurs.html | /utilisateurs | adm |
| 19 | Notifications | Notifications.html | /notifications | adm |
| 20 | Rapports & exports | Rapports.html | /rapports | adm |
| 21 | Journal d'audit | Audit.html | /audit | adm |
| 22 | Paramètres | Parametres.html | /parametres | adm |

`Connexion_panneau_visuel.html` contient le panneau illustré que vous avez retiré de la page Connexion pour le placer dans un artboard séparé sur le canevas.

## Identité

- **Couleurs du logo**
  - Braise `#C2410C`
  - Orange `#F26A1B`
  - Flamme `#FF8A3D`
  - Ambre `#FFB547`
  - Fond encre `#0B090C`
- **Couleurs fonctionnelles**
  - Cyan live `#38D6FF`
  - Menthe succès `#34E0A1`
  - Rose alerte `#FF5C7A`
  - Violet absences `#A98BFF`
- **Polices**
  - Sora pour les titres
  - Inter pour l'interface
  - JetBrains Mono pour les références et les montants
- **Points de rupture**
  - Au-delà de 1100 px : menu latéral complet.
  - De 641 à 1100 px : barre d'icônes de 76 px.
  - Jusqu'à 640 px : barre de navigation horizontale, fixée en haut de l'écran.
- **Animations** : elles sont désactivées automatiquement si l'utilisateur a activé « réduire les animations ».

## Intégration Django + HTMX

Le fichier `assets/eco.css` peut être repris tel quel dans les templates Django. Les icônes y sont intégrées en masques CSS, sous la forme `<i class="ic i-route"></i>`.

Toutes les données affichées sont des exemples fictifs, cohérents avec le scénario (9 zones à Douala, 3 tricycles et une réserve). Elles sont à remplacer par les vraies données servies par les vues.
