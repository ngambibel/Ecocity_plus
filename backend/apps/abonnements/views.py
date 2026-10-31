"""Écrans back-office des abonnements : suivi des relances / reconquête (§7.6)."""

from __future__ import annotations

from django.shortcuts import render

from apps.abonnements.selectors import suivi_relance


def relances_liste(request):
    suivi = suivi_relance()
    return render(
        request,
        "abonnements/relances.html",
        {
            "a_relancer": suivi["a_relancer"],
            "a_reconquerir": suivi["a_reconquerir"],
            "n_relancer": len(suivi["a_relancer"]),
            "n_reconquerir": len(suivi["a_reconquerir"]),
        },
    )
