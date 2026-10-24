"""Serializers de l'API terrain.

Règle (§2) : **aucun montant** n'apparaît dans les réponses destinées au collecteur —
les champs sensibles n'existent tout simplement pas dans ces serializers.
"""

from rest_framework import serializers

from apps.collectes.models import MethodePassage, StatutPassage


class ArretSerializer(serializers.Serializer):
    """Un arrêt de la tournée vu par le collecteur (sans tarif)."""

    collecte_id = serializers.UUIDField(source="id")
    ordre = serializers.IntegerField()
    statut = serializers.CharField()
    date_effective = serializers.DateField()
    client = serializers.CharField(source="domicile.client.nom")
    repere = serializers.CharField(source="domicile.repere")
    volume = serializers.CharField(source="domicile.volume")
    lat = serializers.SerializerMethodField()
    lng = serializers.SerializerMethodField()

    def get_lat(self, obj):
        return obj.domicile.position.y

    def get_lng(self, obj):
        return obj.domicile.position.x


class TourneeSerializer(serializers.Serializer):
    tournee_id = serializers.UUIDField(source="id")
    zone = serializers.CharField(source="zone.code")
    date = serializers.DateField()
    statut = serializers.CharField()
    arrets = ArretSerializer(source="collectes_ordonnees", many=True)


class ValiderPassageIn(serializers.Serializer):
    jeton = serializers.CharField(required=False, allow_blank=True)
    collecte = serializers.UUIDField(required=False)
    identifiant = serializers.CharField()
    horodatage = serializers.DateTimeField()
    lat = serializers.FloatField()
    lng = serializers.FloatField()
    precision = serializers.FloatField(required=False)
    methode = serializers.ChoiceField(choices=MethodePassage.choices, default=MethodePassage.QR)
    photo = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, data):
        if not data.get("jeton") and not data.get("collecte"):
            raise serializers.ValidationError("Fournir « jeton » (scan QR) ou « collecte » (id).")
        return data


class IncidentIn(serializers.Serializer):
    collecte = serializers.UUIDField()
    identifiant = serializers.CharField()
    horodatage = serializers.DateTimeField()
    lat = serializers.FloatField()
    lng = serializers.FloatField()
    precision = serializers.FloatField(required=False)
    statut = serializers.ChoiceField(choices=[(s.value, s.label) for s in StatutPassage if s != StatutPassage.COLLECTE])
    photo = serializers.CharField()


class PriseServiceIn(serializers.Serializer):
    tournee = serializers.UUIDField()
    km_depart = serializers.IntegerField(min_value=0)
    checklist = serializers.DictField(child=serializers.JSONField(), required=False, default=dict)
    photo_jauge = serializers.CharField(required=False, allow_blank=True, default="")


class CloturerIn(serializers.Serializer):
    prise = serializers.UUIDField()
    km_arrivee = serializers.IntegerField(min_value=0)


class DeciderIn(serializers.Serializer):
    choix = serializers.ChoiceField(choices=["effectuee", "rattrapage"])
    commentaire = serializers.CharField(required=False, allow_blank=True, default="")
