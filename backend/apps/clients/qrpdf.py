"""Rendu des QR codes : image PNG et fiches PDF (individuelle + planche de zone).

Le QR encode le **jeton** du `QrCode` du domicile — le même jeton sert au collecteur
(confirmer la collecte, géorepérage) et au client (réabonnement). On ne met donc PAS
d'URL ni de donnée personnelle dans le QR : juste le jeton non devinable.

PNG via **segno** (pur Python), PDF via **fpdf2** (déjà utilisé par les rapports).
"""

from __future__ import annotations

import functools
import io
import re
from pathlib import Path

import segno
from django.conf import settings
from fpdf import FPDF
from PIL import Image

from apps.clients.models import Domicile, QrCode
from apps.clients.services import assurer_qr

#: Emblème EcoCity incrusté au centre des QR.
_LOGO = Path(settings.BASE_DIR) / "static" / "assets" / "emblem.png"


def qr_du_domicile(domicile: Domicile) -> QrCode:
    """QR attribué actif du domicile ; en attribue un si besoin (pour que le scan marche)."""
    return assurer_qr(domicile)


@functools.lru_cache(maxsize=1)
def _logo_rgba() -> Image.Image | None:
    """Charge l'emblème une fois (RGBA), ou None s'il est absent."""
    if not _LOGO.exists():
        return None
    return Image.open(_LOGO).convert("RGBA")


def qr_png(jeton: str, *, scale: int = 10, border: int = 2, logo: bool = True) -> bytes:
    """PNG du QR encodant `jeton`, avec l'emblème EcoCity incrusté au centre.

    Correction d'erreur **H** (30%) : le QR reste lisible malgré le logo central.
    """
    tampon = io.BytesIO()
    segno.make(jeton, error="h").save(tampon, kind="png", scale=scale, border=border)
    tampon.seek(0)

    emblem = _logo_rgba() if logo else None
    if emblem is None:
        return tampon.getvalue()

    qr_img = Image.open(tampon).convert("RGBA")
    larg, haut = qr_img.size
    # Logo ~ 24% du QR, sur une pastille blanche arrondie (lisibilité du scan).
    cible = int(larg * 0.24)
    ratio = cible / max(emblem.size)
    logo_img = emblem.resize((int(emblem.size[0] * ratio), int(emblem.size[1] * ratio)), Image.LANCZOS)
    lw, lh = logo_img.size

    marge = int(cible * 0.18)
    pad_w, pad_h = lw + 2 * marge, lh + 2 * marge
    pastille = Image.new("RGBA", (pad_w, pad_h), (255, 255, 255, 255))
    pastille.paste(logo_img, (marge, marge), logo_img)

    px, py = (larg - pad_w) // 2, (haut - pad_h) // 2
    qr_img.alpha_composite(pastille, (px, py))

    sortie = io.BytesIO()
    qr_img.convert("RGB").save(sortie, format="PNG")
    return sortie.getvalue()


#: Translittération des ponctuations Unicode courantes vers l'ASCII (police PDF de base).
_TRANSLIT = {
    "—": "-", "–": "-", "…": "...",
    "’": "'", "‘": "'", "“": '"', "”": '"', " ": " ",
}


#: Retire toute mention « démo » (parenthèses, tirets) des libellés affichés.
_DEMO = re.compile(r"\s*[\(\-–—]?\s*d[ée]mo\s*\)?", re.IGNORECASE)


def _safe(texte: str) -> str:
    """Nettoie « démo », translittère et supprime les caractères hors latin-1 (police PDF)."""
    texte = _DEMO.sub("", texte or "").strip()
    for uni, ascii_ in _TRANSLIT.items():
        texte = texte.replace(uni, ascii_)
    return texte.encode("latin-1", "replace").decode("latin-1")


def _infos(domicile: Domicile) -> dict:
    """Libellés affichés sous le QR (identité du domicile, sans montant)."""
    client = domicile.client
    return {
        "nom": _safe(client.nom),
        "telephone": _safe(client.telephone),
        "repere": _safe(domicile.repere or "-"),
        "zone": _safe(domicile.zone.nom if domicile.zone_id else "Hors zone"),
    }


# --- PDF individuel -----------------------------------------------------------

def pdf_qr_domicile(domicile: Domicile) -> bytes:
    """Fiche A4 d'un domicile : gros QR centré + informations client dessous."""
    qr = qr_du_domicile(domicile)
    infos = _infos(domicile)
    png = qr_png(qr.jeton, scale=12)

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    pdf.set_font("Helvetica", style="B", size=22)
    pdf.cell(0, 16, "EcoCity - Mon QR de collecte", align="C", new_x="LMARGIN", new_y="NEXT")

    # QR centré (90 mm).
    taille = 90
    x = (210 - taille) / 2
    with io.BytesIO(png) as img:
        pdf.image(img, x=x, y=40, w=taille, h=taille)

    pdf.set_y(40 + taille + 8)
    pdf.set_font("Helvetica", style="B", size=16)
    pdf.cell(0, 9, infos["nom"], align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 8, f"Tel : {infos['telephone']}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, f"Zone : {infos['zone']}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, f"Repere : {infos['repere']}", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(-26)
    pdf.set_font("Helvetica", style="I", size=9)
    pdf.multi_cell(
        0, 5,
        "Presentez ce QR au collecteur pour confirmer la collecte, "
        "ou scannez-le dans l'app EcoCity pour renouveler votre abonnement.",
        align="C",
    )
    return bytes(pdf.output())


# --- Planche de zone (9 QR par page) ------------------------------------------

#: Grille 3x3 sur A4 portrait.
_COLS, _ROWS = 3, 3
_MARGE = 8          # mm, marge page
_QR_MM = 42         # mm, côté du QR dans la case


def _carte_qr(pdf: FPDF, domicile: Domicile, x: float, y: float, larg: float, haut: float) -> None:
    """Dessine une case : cadre, QR centré, infos client centrées dessous."""
    infos = _infos(domicile)
    qr = qr_du_domicile(domicile)
    png = qr_png(qr.jeton, scale=8)

    pdf.set_draw_color(210, 210, 210)
    pdf.rect(x, y, larg, haut)

    qx = x + (larg - _QR_MM) / 2
    with io.BytesIO(png) as img:
        pdf.image(img, x=qx, y=y + 4, w=_QR_MM, h=_QR_MM)

    pdf.set_xy(x + 2, y + _QR_MM + 6)
    pdf.set_font("Helvetica", style="B", size=10)
    pdf.cell(larg - 4, 5, _tronquer(infos["nom"], 26), align="C", new_x="LEFT", new_y="NEXT")
    pdf.set_x(x + 2)
    pdf.set_font("Helvetica", size=8)
    pdf.cell(larg - 4, 4, infos["telephone"], align="C", new_x="LEFT", new_y="NEXT")
    pdf.set_x(x + 2)
    pdf.cell(larg - 4, 4, _tronquer(infos["repere"], 30), align="C", new_x="LEFT", new_y="NEXT")
    pdf.set_x(x + 2)
    pdf.set_font("Helvetica", style="I", size=7)
    pdf.cell(larg - 4, 4, _tronquer(infos["zone"], 30), align="C", new_x="LEFT", new_y="NEXT")


def _tronquer(texte: str, n: int) -> str:
    return texte if len(texte) <= n else texte[: n - 1] + "."


def pdf_qr_zone(zone, domiciles) -> bytes:
    """Planche A4 : 9 QR par page (3x3), centrés, infos client sous chaque QR."""
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=False)

    larg_case = (210 - 2 * _MARGE) / _COLS
    haut_case = (297 - 2 * _MARGE - 10) / _ROWS  # -10 : bandeau titre

    liste = list(domiciles)
    par_page = _COLS * _ROWS
    for debut in range(0, max(len(liste), 1), par_page):
        pdf.add_page()
        pdf.set_font("Helvetica", style="B", size=13)
        titre = f"EcoCity - QR codes - Zone {_safe(zone.nom)}" if zone else "EcoCity - QR codes"
        pdf.cell(0, 10, titre, align="C", new_x="LMARGIN", new_y="NEXT")

        lot = liste[debut : debut + par_page]
        for i, domicile in enumerate(lot):
            col, row = i % _COLS, i // _COLS
            x = _MARGE + col * larg_case
            y = _MARGE + 10 + row * haut_case
            _carte_qr(pdf, domicile, x, y, larg_case, haut_case)

    return bytes(pdf.output())
