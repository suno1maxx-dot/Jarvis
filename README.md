# Jarvis — Assistant IA personnel 100 % local

Assistant type « Jarvis » tournant entièrement en local sur un laptop modeste
(**RTX 3060 Laptop 6 Go de VRAM, 12 Go de RAM**) : texte, code, images, musique
et voix, orchestrés par un LLM central qui route chaque demande vers le bon
outil — sans jamais charger deux gros modèles sur le GPU en même temps.

## Capacités

| Demande | Outil | Où |
|---|---|---|
| Questions, discussions, code | Ollama (Qwen 2.5 7B Q4) | GPU |
| « Dessine-moi… » | ComfyUI + Stable Diffusion 1.5 | GPU (après déchargement du LLM) |
| « Compose-moi… » | MusicGen small | GPU (après déchargement du LLM) |
| Dictée vocale | Whisper small (faster-whisper) | CPU |
| Réponse parlée | Piper (voix fr_FR-siwis) | CPU |
| Historique | SQLite (`jarvis.db`) | disque |

## Documentation (dans l'ordre)

1. [Architecture et gestion VRAM](docs/01-ARCHITECTURE.md)
2. [Guide d'installation Windows complet](docs/02-INSTALLATION.md)
3. Le code : [`jarvis/`](jarvis/) — `router.py` (orchestrateur), `llm.py`, `image.py`, `voice.py`, `music.py`, `memory.py`, `server.py` (HUD)
4. [Plan de test — 5 requêtes de validation](docs/03-PLAN-DE-TEST.md)
5. [Feuille de route (RAG, domotique, agents, vidéo cloud)](docs/04-ROADMAP.md)
6. [Interface HUD « Iron Man » et exécutable portable](docs/05-PORTABLE.md)

## Démarrage rapide (après installation)

```powershell
cd C:\IA\Jarvis
.\venv\Scripts\Activate.ps1
python -m jarvis.app             # interface HUD type Iron Man (recommandé)
python -m jarvis.main            # mode console texte
python -m jarvis.main --voix     # mode console vocal
```

L'interface HUD s'ouvre sur `http://127.0.0.1:8765` : arc reactor animé,
voyants des sous-systèmes, micro mains libres (Whisper), réponses vocales
(Piper), images et musiques affichées dans la conversation.

## Version portable (`Jarvis.exe`)

```powershell
.\build.bat              # exe léger (~150-300 Mo, sans MusicGen)
.\build.bat complet      # exe complet (~4-5 Go, avec MusicGen)
```

Le dossier `dist\Jarvis\` se copie tel quel (clé USB…) — voir
[docs/05-PORTABLE.md](docs/05-PORTABLE.md) pour ce qui reste à installer à côté
(Ollama, ComfyUI, Piper).

Exemples :

```
Vous : Dessine-moi un chat astronaute, style peinture à l'huile.
Vous : Compose 10 secondes de lo-fi avec du piano.
Vous : Écris une fonction Python qui trie une liste de dictionnaires.
Vous : Ouvre le dossier de mes fichiers générés.
```

Tout est gratuit et open source. Aucune donnée ne quitte la machine.
