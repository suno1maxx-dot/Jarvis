# Étape 5 — Feuille de route des améliorations futures

Classées par rapport effort/bénéfice, en respectant toujours la contrainte des 6 Go de VRAM.

## Phase 1 — Confort immédiat (quelques soirées)

- **Détection de silence** : arrêter l'enregistrement micro automatiquement (via `webrtcvad`) au lieu de la touche Entrée — conversation vocale mains libres.
- **Mot d'activation** (« Jarvis ! ») avec `openwakeword` (CPU, léger).
- **Streaming des réponses** : passer `stream: true` dans `llm.py` pour afficher la réponse mot à mot.
- **SDXL en basse VRAM** : ajouter un second workflow ComfyUI avec un checkpoint SDXL (~6,9 Go) lancé avec `--lowvram` — qualité d'image nettement supérieure, ~60-90 s par image.

## Phase 2 — Mémoire long terme (RAG local)

Objectif : que Jarvis se souvienne de faits sur vous au-delà de la fenêtre de contexte.

- Embeddings locaux : `ollama pull nomic-embed-text` (~270 Mo, quasi rien en VRAM).
- Base vectorielle : **ChromaDB** (pip, 100 % local, fichier sur disque).
- Pipeline : à chaque échange, indexer le résumé dans Chroma ; à chaque demande, récupérer les 3-5 souvenirs les plus proches et les injecter dans le prompt système.
- Le schéma SQLite actuel (`memory.py`) est déjà prêt à servir de source pour cette indexation.

## Phase 3 — Domotique

- **Home Assistant** sur un Raspberry Pi (ou en VM légère) ; Jarvis dialogue avec son API REST locale.
- Nouvel outil `domotique(action, appareil)` dans `router.py` : allumer les lumières, lire la température… Aucune charge GPU : c'est du HTTP.

## Phase 4 — Agents et actions avancées

- **Recherche web** : outil `recherche_web` via SearXNG auto-hébergé (méta-moteur open source) — Jarvis cite ses sources.
- **Exécution de code sandboxée** : le LLM propose du Python, exécuté dans un sous-processus avec timeout et dossier isolé, résultat renvoyé au LLM (boucle d'auto-correction).
- **Agents multi-étapes** : planifier → exécuter → vérifier, en réutilisant la boucle d'outils de `router.py` (augmenter `MAX_TOURS_OUTILS`).

## Phase 5 — Vidéo / 3D via cloud (le point d'extension prévu)

La VRAM locale ne suffira jamais pour la vidéo (AnimateDiff : 10-12 Go ; modèles récents : 16 Go+). Deux voies :

1. **Cloud gratuit** : notebook Colab/Kaggle exposé via un tunnel (cloudflared) ; un module `video_cloud.py` avec la même interface que `image.py` (`generer(prompt) → chemin`), déclaré comme outil `generer_video` dans `router.py`. L'architecture actuelle l'accueille sans aucune autre modification.
2. **Upgrade matériel** : un PC fixe avec GPU 16 Go+ (ex. RTX 4060 Ti 16 Go d'occasion) débloque la vidéo locale, SDXL confortable et les LLM 14B rapides — le code actuel en profite sans changement (il suffira d'augmenter les tailles de modèles dans `config.py`).

## Phase 6 — Qualité de vie

- Interface web dédiée (FastAPI + une page HTML) au lieu de la console.
- Lancement automatique au démarrage de Windows (Planificateur de tâches).
- Passage à **Qwen 2.5 14B Q4** pour les tâches complexes uniquement (outil « réfléchir_fort » qui accepte la lenteur de l'offload RAM).
