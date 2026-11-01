"""Exports des rapports (plan Étape 8) : Excel (openpyxl) et PDF (fpdf2).

Note d'implémentation : le plan cite WeasyPrint pour le PDF ; on utilise **fpdf2**
(pur Python, sans dépendances système lourdes : pango/cairo), mieux adapté à l'image
slim et au proxy de cette machine. Les fonctions renvoient des **octets** ; une tâche
Celery les enregistre et envoie le lien.
"""

from __future__ import annotations

import io

from fpdf import FPDF
from openpyxl import Workbook

from apps.rapports.models import FaitZoneMois

_ENTETES = ["Zone", "Nom", "Effectuées", "Manquées", "Revenu (FCFA)", "Coût (FCFA)", "Marge (FCFA)"]


def _lignes_zones_mois(annee: int, mois: int):
    return (
        FaitZoneMois.objects.filter(annee=annee, mois=mois)
        .select_related("zone")
        .order_by("zone__code")
    )


def export_zones_mois_excel(annee: int, mois: int) -> bytes:
    """Classeur Excel de la rentabilité par zone pour un mois."""
    wb = Workbook()
    ws = wb.active
    ws.title = f"Zones {mois:02d}-{annee}"
    ws.append(_ENTETES)
    for f in _lignes_zones_mois(annee, mois):
        ws.append([
            f.zone.code, f.zone.nom, f.n_effectuees, f.n_manquees,
            f.revenu, f.cout_total, f.marge,
        ])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def export_zones_mois_pdf(annee: int, mois: int) -> bytes:
    """Rapport PDF de la rentabilité par zone pour un mois."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(0, 10, f"EcoCity - Rentabilite par zone {mois:02d}/{annee}",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    for f in _lignes_zones_mois(annee, mois):
        ligne = (
            f"{f.zone.code} {f.zone.nom} : effectuees {f.n_effectuees}, "
            f"revenu {f.revenu}, cout {f.cout_total}, marge {f.marge} FCFA"
        )
        pdf.cell(0, 7, ligne, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
