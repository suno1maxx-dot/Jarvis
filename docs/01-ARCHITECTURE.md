# Étape 1 — Architecture de Jarvis Local

> Cible matérielle : Acer Nitro 5 — i5-10300H, RTX 3060 Laptop **6 Go VRAM**, **12 Go RAM**, SSD 512 Go, Windows 10/11.
> Règle d'or : **un seul gros modèle sur le GPU à la fois.**

## 1. Vue d'ensemble des composants

```mermaid
flowchart TD
    subgraph ENTREES["Entrées utilisateur"]
        TXT["Texte (clavier)"]
        MIC["Micro"]
    end

    subgraph CPU_ZONE["CPU uniquement (jamais sur le GPU)"]
        WHISPER["Whisper small (faster-whisper, int8)<br/>~500 Mo RAM"]
        PIPER["Piper TTS fr_FR-siwis<br/>~100 Mo RAM"]
        MEM["Historique SQLite<br/>jarvis.db"]
    end

    subgraph ORCH["Orchestrateur (router.py)"]
        ROUTER["Analyse d'intention via<br/>tool-calling Ollama"]
        VRAM["Gestionnaire VRAM<br/>charge / décharge"]
    end

    subgraph GPU_ZONE["GPU 6 Go — EXCLUSIF (un seul à la fois)"]
        LLM["Ollama<br/>Qwen 2.5 7B Q4 (~4,7 Go)"]
        SD["ComfyUI + SD 1.5<br/>(~3,5 Go en génération)"]
        MUSIC["MusicGen small fp16<br/>(~1,5 Go)"]
    end

    subgraph SORTIES["Sorties"]
        REP["Réponse texte / code"]
        IMG["sorties/images/*.png"]
        WAV["sorties/musique/*.wav"]
        VOIX["Audio haut-parleurs"]
    end

    EXT["Point d'extension : vidéo / 3D<br/>(cloud Colab/Kaggle — futur)"]

    TXT --> ROUTER
    MIC --> WHISPER --> ROUTER
    ROUTER <--> MEM
    ROUTER <--> VRAM
    VRAM <--> LLM
    VRAM <--> SD
    VRAM <--> MUSIC
    LLM --> REP
    SD --> IMG
    MUSIC --> WAV
    REP --> PIPER --> VOIX
    ROUTER -.futur.-> EXT
```

## 2. Répartition CPU / GPU (décision structurante)

| Composant | Périphérique | Empreinte | Justification |
|---|---|---|---|
| LLM 7-8B Q4 (Ollama) | GPU | ~4,7 Go VRAM | Le cerveau ; doit être rapide |
| SD 1.5 (ComfyUI) | GPU | ~3,5 Go VRAM en pic | Impossible sur CPU en temps raisonnable |
| MusicGen small fp16 | GPU | ~1,5 Go VRAM | Rapide sur GPU, chargé à la demande |
| Whisper small int8 | **CPU** | ~0,5 Go RAM | Libère le GPU pour le LLM ; temps réel suffisant sur 8 threads |
| Piper | **CPU** | ~0,1 Go RAM | Conçu pour le CPU (Raspberry Pi) |
| Open WebUI | **CPU** | ~1 Go RAM | Simple serveur web |

Le LLM (4,7 Go) + SD en génération (3,5 Go) = **8,2 Go > 6 Go** → cohabitation impossible.
D'où le cycle de vie ci-dessous.

## 3. Cycle de vie VRAM (le cœur du système)

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant R as router.py
    participant O as Ollama (GPU)
    participant C as ComfyUI (GPU)

    U->>R: "Dessine-moi un chat astronaute"
    R->>O: chat(messages, tools) — keep_alive=5m
    O-->>R: tool_call: generer_image(prompt_en="astronaut cat…")
    Note over R,O: Outil GPU détecté →
    R->>O: décharge (keep_alive=0)
    Note over O: VRAM libérée (~4,7 Go)
    R->>C: POST /prompt (workflow SD 1.5)
    C-->>R: image générée (PNG)
    R->>C: POST /free (unload_models=true)
    Note over C: VRAM libérée (~3,5 Go)
    R->>O: chat(résultat outil) — Ollama recharge le LLM (~5-8 s)
    O-->>R: "Voilà ton chat astronaute ! 🐱🚀"
    R-->>U: texte + sorties/images/jarvis_xxx.png
```

Mécanismes concrets :

1. **Ollama → décharger** : requête `POST /api/chat` avec `"keep_alive": 0` (l'orchestrateur envoie une requête vide avec `keep_alive: 0` pour forcer le déchargement immédiat).
2. **ComfyUI → décharger** : `POST /free` avec `{"unload_models": true, "free_memory": true}` après chaque génération.
3. **MusicGen → décharger** : `del model` + `gc.collect()` + `torch.cuda.empty_cache()` après chaque génération (le modèle est rechargé depuis le SSD à chaque demande, ~10-15 s — acceptable vu la rareté des demandes musicales).
4. **Rechargement du LLM** : automatique par Ollama au prochain appel `/api/chat` (~5-8 s depuis le SSD NVMe).

Coût du va-et-vient : ~10-20 s de latence par génération d'image/musique. C'est le prix des 6 Go de VRAM ; le SSD NVMe le rend supportable.

## 4. Flux de données d'une requête

1. **Entrée** : texte tapé, ou audio micro → Whisper (CPU) → texte français.
2. **Contexte** : `memory.py` injecte les N derniers échanges depuis SQLite.
3. **Décision** : le LLM reçoit un prompt système + la liste des outils (`generer_image`, `generer_musique`, `action_systeme`). Il répond soit en texte direct (réponse/code), soit par un `tool_call` — c'est **lui** qui rédige le prompt Stable Diffusion en anglais.
4. **Exécution** : le routeur décharge le LLM si l'outil est GPU, exécute l'outil, décharge l'outil, renvoie le résultat au LLM.
5. **Sortie** : réponse finale en français + chemin du fichier généré, sauvegarde en SQLite, et lecture Piper si mode vocal.

## 5. Arborescence du projet

```
Jarvis/
├── jarvis/
│   ├── config.py      # Chemins, URLs, noms de modèles, timeouts
│   ├── router.py      # Orchestrateur : tool-calling + gestion VRAM
│   ├── llm.py         # Client Ollama (chat, décharge)
│   ├── image.py       # Client ComfyUI (SD 1.5, décharge)
│   ├── voice.py       # Whisper (entrée) + Piper (sortie), CPU
│   ├── music.py       # MusicGen small (charge/génère/décharge)
│   ├── memory.py      # Historique SQLite
│   └── main.py        # Boucle CLI, mode --voix
├── sorties/           # images/, musique/, voix/ (créés au lancement)
├── docs/              # Cette documentation
└── requirements.txt
```

## 6. Point d'extension vidéo / 3D (contrainte n° 3)

La génération vidéo/3D est **hors de portée des 6 Go de VRAM**. L'architecture le prévoit :
le routeur dispatche via un dictionnaire `nom_outil → fonction`. Ajouter une capacité cloud plus tard =
ajouter un module `video_cloud.py` exposant la même signature (`generer(params) → chemin_fichier`) et
déclarer l'outil dans `router.py`. Aucune autre modification. Détail dans `docs/04-ROADMAP.md`.

## 7. Garde-fous RAM (12 Go)

- Whisper **small** (pas medium) par défaut : medium (~1,5 Go RAM en int8) reste possible via `config.py`.
- Open WebUI installé via `pip` et **non via Docker** : Docker Desktop + WSL2 consommerait 2-4 Go de RAM à lui seul.
- Modèle 14B Q4 (~9 Go) : possible via l'offload automatique d'Ollama (une partie des couches en RAM), mais **lent** (~2-4 tokens/s) et laisse peu de marge → déconseillé en usage courant, option documentée dans `config.py`.
- MusicGen limité à 30 s de musique par génération pour borner la mémoire.
