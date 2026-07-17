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
3. Le code : [`jarvis/`](jarvis/) — `router.py` (orchestrateur), `llm.py`, `image.py`, `voice.py`, `music.py`, `memory.py`
4. [Plan de test — 5 requêtes de validation](docs/03-PLAN-DE-TEST.md)
5. [Feuille de route (RAG, domotique, agents, vidéo cloud)](docs/04-ROADMAP.md)

## Démarrage rapide (après installation)

```powershell
cd C:\IA\Jarvis
.\venv\Scripts\Activate.ps1
python -m jarvis.main            # mode texte
python -m jarvis.main --voix     # mode vocal
python -m jarvis.main --debug    # avec logs VRAM
```

Exemples :

```
Vous : Dessine-moi un chat astronaute, style peinture à l'huile.
Vous : Compose 10 secondes de lo-fi avec du piano.
Vous : Écris une fonction Python qui trie une liste de dictionnaires.
Vous : Ouvre le dossier de mes fichiers générés.
```

Tout est gratuit et open source. Aucune donnée ne quitte la machine.
