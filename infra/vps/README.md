# Configuration du VPS de production (copie de référence, sans secret)

Source réelle : `/opt/ecocity/deploy` et `/etc`. Toute modification doit être reportée aux deux endroits.
Les fichiers `*.example` remplacent les fichiers contenant des secrets. Ne jamais committer les vrais.
`bin/` et `docker-compose.yml` supposent `/opt/ecocity/app` et `/opt/ecocity/deploy`.
Lire d'abord `CAHIER_DE_BORD.md`.
