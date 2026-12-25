# Carnet de musculation

Application web personnelle pour suivre ses séances de musculation, dans l'esprit de Hevy :

- séance en cartes : une carte par exercice, qui défile de gauche à droite, avec une bande de vignettes pour aller directement à l'un d'eux ;
- séries avec la performance précédente en face de chaque série ;
- minuteur de repos lancé en cochant une série, avec l'exercice suivant du bloc (A1 → A2 → A3) ; toucher la barre du minuteur amène à cet exercice ;
- proposition automatique de la séance suivante (double progression selon la difficulté ressentie de 1 à 5) ;
- records (1RM estimé, charge max, volume) et graphique de progression par exercice ;
- programmes et exercices modifiables ; séries d'échauffement calculées d'après la charge du jour et les disques disponibles ;
- récupération estimée par muscle, d'après les séances et les sorties d'escalade notées (« J'ai grimpé ») ;
- note épinglée par exercice, affichée à chaque séance ;
- calculateur de disques et tableau de pourcentages du 1RM ;
- fiches d'exercice en trois onglets : technique (animation 3D, muscles principaux en rouge et secondaires en orangé, consignes), résumé (courbe, records par nombre de reps) et historique ;
- bilan de la semaine en tête de l'accueil (séances, séries, équilibre poussée/tirage et haut/jambes) et calendrier des séances ;
- thème sombre (par défaut), clair ou celui du téléphone, au choix dans Réglages ;
- reps en réserve par série, supersets regroupés, détection de stagnation et séance de décharge ;
- exercices au temps (gainage) et en intervalles (poutre) avec chrono d'effort ;
- volume hebdomadaire par muscle sur la carte du corps ;
- poids de corps lu automatiquement dans le dépôt privé `Carnet-nutrition-data` (moyenne 7 jours) ;
- dans l'appli Android, notification permanente de la séance avec un bouton « Série faite » ;
- fonctionne hors ligne ; existe en version web et en appli Android (APK).

Les données ne sont pas dans ce dépôt public : elles sont enregistrées dans le dépôt privé
`Carnet-de-musculation-data` (`seances.json`, `programmes.json` et `escalade.json`, ce dernier créé à la première sortie d'escalade) grâce à un jeton GitHub saisi dans l'appli.

## Mise en ligne

Settings → Pages → Source : « Deploy from a branch », branche `main`, dossier `/ (root)`.
L'appli est ensuite disponible sur `https://hiluluk-elerias.github.io/Carnet-de-musculation/`.

## Appli Android (APK)

Le dossier `apk/` contient une coque Android (Capacitor) qui ouvre la version en ligne de l'appli
et lui donne accès aux notifications d'Android : la fin du repos sonne et vibre même écran verrouillé.

L'APK est compilé par GitHub Actions (`.github/workflows/apk.yml`) à chaque modification du dossier `apk/`,
ou à la main depuis l'onglet Actions → « Appli Android (APK) » → Run workflow.
Il est publié dans la release **android** du dépôt (fichier `carnet-musculation.apk`).

Signature : secrets `KEYSTORE_BASE64` et `KEYSTORE_PASSWORD` (alias `carnet`). Sans eux, une clé temporaire est utilisée
et chaque nouvelle version demande de désinstaller la précédente.

Les changements de `index.html`, `app.js` ou `style.css` arrivent dans l'appli Android sans réinstaller l'APK.

## Jeton GitHub

GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token :

- Repository access : *Only select repositories* → `Carnet-de-musculation-data` ;
- Permissions → Repository permissions → **Contents : Read and write** ;
- choisir une date d'expiration, puis coller le jeton dans l'onglet Réglages de l'appli.

Le jeton reste dans le stockage local du téléphone.

## Fichiers

- `index.html`, `style.css`, `app.js` : l'application (sans dépendance ni compilation) ;
- `sw.js`, `manifest.webmanifest`, `icons/` : installation et fonctionnement hors ligne ;
- `demarrage.json` : exercices et programme proposés au premier lancement, sans jeton.

## Fiches d'exercice

Les animations (`fiches/anim/<id>-2.webp`, vignette `<id>-2-v.webp`) sont originales : un écorché 3D posé avec Blender en Python,
puis dessiné (fibres, ombres, contours) par les scripts de `outils/animations/`. Le champ `anim` de `fiches.json` les active ; sans lui, la fiche montre le dessin `fiches/plat/`.
Elles sont gardées sur le téléphone d'une version à l'autre : pour en remplacer une, change aussi son nom de fichier.

1. `pip install bpy numpy pillow scipy numba opencv-python-headless` (Python 3.13), récupérer le paquet `anny` 0.6.2 (dossier `anny/data/mpfb2`)
   et le paquet npm `@dagno/anatomy-model` 0.1.2 (muscles BodyParts3D) ;
2. `boucles.py` et `seances.py` contiennent les poses des exercices ;
3. dans `ecorche/` : `corps2.py` (corps), `ajuste.py` (muscles posés sur le corps), `cuit.py` puis `fibres.py` (muscles et sens des fibres sur la peau) ;
4. `cam.py` (angles et cadrages) puis `tout.py` (12 images par exercice, `rendb.py` et `style.py`) ;
5. `monte.py <racine de l'appli>` assemble les WebP, les vignettes et met à jour `fiches.json`.

Les dessins des fiches (`fiches/plat/*.svg`) sont originaux, en style simple (mannequin gris, muscles travaillés en couleur),
générés par `STYLE_FICHE=plat python3 outils/fiches/planches.py`.

Les dessins des fiches (`fiches/svg/`) sont originaux : ils sont générés par `outils/fiches/planches.py`
(personnage articulé de profil, muscles tendus entre des points d'ancrage sur les os ; `moteur.py` pour le dessin,
`vues.py` pour les vues de face, de dos et de la main). Les textes sont dans `fiches/fiches.json`.
Pour ajouter un exercice : une fonction de pose dans `planches.py`, une entrée dans `fiches.json`, puis
`python3 outils/fiches/planches.py <id>`.

## Crédits des illustrations

- Mannequin des animations : corps [MakeHuman](http://www.makehumancommunity.org/), licence CC0.
- Muscles des animations : [BodyParts3D](https://lifesciencedb.jp/bp3d/), © The Database Center for Life Science, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Formes adaptées au mannequin, regroupées et redessinées.
- Dessins d'exercices (`img/dessins/`, `catalogue-dessins.json`) : [Everkinetic](https://github.com/everkinetic/data), licence CC BY-SA 4.0.
- Photos d'exercices (`img/exos/`, `catalogue.json`) : [Free Exercise DB](https://github.com/yuhonas/free-exercise-db), domaine public (Unlicense).
- Cartes musculaires (`img/muscles/`) : projet [wger](https://github.com/wger-project/wger), d'après les planches « Muscular system » de Wikimedia Commons ; silhouettes converties en WebP.
