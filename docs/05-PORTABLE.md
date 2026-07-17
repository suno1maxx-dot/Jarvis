# Étape 6 — Interface HUD « Iron Man » et exécutable portable

## 1. L'interface HUD

Une interface web locale type J.A.R.V.I.S. d'Iron Man : arc reactor animé qui
s'emballe pendant la réflexion, HUD cyan holographique, horloge, voyants des
sous-systèmes (LLM / IMAGE / LIAISON), séquence de démarrage, effet de frappe
sur les réponses, bips discrets, images et musiques affichées dans la
conversation, bouton micro (Whisper) et bouton haut-parleur (Piper).

100 % hors ligne : aucune police ni bibliothèque externe, un seul fichier
`jarvis/ui/index.html` servi sur `http://127.0.0.1:8765` (jamais exposé au réseau).

### Lancement (mode développement)

```powershell
cd C:\IA\Jarvis
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt      # ajoute fastapi + uvicorn si besoin
python -m jarvis.app                 # démarre le serveur + ouvre le navigateur
```

Options : `--port 9000`, `--sans-navigateur`, `--debug` (logs VRAM).
L'ancien mode console (`python -m jarvis.main`) reste disponible.

### Utilisation

- **Champ texte + Entrée** : demande classique (texte, code, image, musique…).
- **Bouton micro** : enregistrement mains libres — parlez, l'enregistrement
  s'arrête tout seul après ~1,2 s de silence (Whisper transcrit sur CPU).
- **Bouton haut-parleur** : active/coupe la lecture vocale des réponses (Piper).
- Les images générées s'affichent dans la conversation (clic = plein écran),
  les musiques ont un lecteur audio intégré.

## 2. L'exécutable portable `Jarvis.exe`

### Ce que « portable » veut dire ici — important

L'exe embarque **Python + l'orchestrateur + l'interface** : plus besoin de
venv ni de `pip install` sur la machine cible. En revanche, les gros moteurs
restent des programmes séparés (c'est l'architecture même du projet) :

| Composant | Embarqué dans l'exe ? |
|---|---|
| Orchestrateur + HUD + mémoire SQLite | ✅ oui |
| Whisper (faster-whisper) + lecture audio | ✅ oui (build léger inclus) |
| MusicGen (torch + transformers) | ⚠️ seulement en build « complet » (~4-5 Go) |
| **Ollama** + modèles LLM | ❌ à installer sur la machine (~5 Go) |
| **ComfyUI** + SD 1.5 | ❌ à installer sur la machine (~6 Go) |
| **Piper** (binaire + voix) | ❌ dossier à copier (`C:\IA\piper`, ~100 Mo) |

> Embarquer Ollama et ComfyUI dans un exe n'aurait pas de sens : ce sont des
> serveurs avec leurs propres gigaoctets de modèles. Le trio
> `Jarvis.exe` + installeur Ollama + dossier ComfyUI portable tient sur une
> clé USB de 32 Go si vous voulez déployer sur une autre machine (équipée
> d'un GPU NVIDIA).

### Construire l'exe

Depuis le venv du projet :

```powershell
cd C:\IA\Jarvis
.\venv\Scripts\Activate.ps1
.\build.bat              # build LÉGER  : ~150-300 Mo, tout sauf MusicGen
.\build.bat complet      # build COMPLET : ~4-5 Go, avec MusicGen
```

Résultat : le dossier **`dist\Jarvis\`** est autonome — copiez-le où vous
voulez (clé USB, autre disque) et lancez **`Jarvis.exe`** : le serveur démarre
et le HUD s'ouvre dans le navigateur.

En build léger, demander une musique affiche un message expliquant que cette
capacité nécessite le build complet (ou la version Python) — tout le reste
fonctionne à l'identique.

### Détails techniques

- La mémoire (`jarvis.db`) et les fichiers générés (`sorties/`) sont créés
  **à côté de `Jarvis.exe`** : la clé USB emporte aussi votre historique.
- La fenêtre console qui s'ouvre avec l'exe affiche les logs (déchargements
  VRAM…) ; pour la masquer, mettre `console=False` dans `jarvis.spec`.
- Windows SmartScreen peut avertir au premier lancement (exe non signé) :
  « Informations complémentaires » → « Exécuter quand même ».
- Certains antivirus sont méfiants envers PyInstaller : ajouter une exclusion
  pour le dossier `dist\Jarvis\` si nécessaire.
