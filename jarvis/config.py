"""Configuration centrale de Jarvis.

Tous les chemins, URLs, noms de modèles et timeouts sont regroupés ici.
Adapter cette section à votre machine si vos chemins diffèrent.
"""

import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Dossiers du projet
# ---------------------------------------------------------------------------
# En mode exécutable PyInstaller (« gelé »), les fichiers générés et la mémoire
# doivent vivre À CÔTÉ de Jarvis.exe (portabilité), pas dans l'archive interne.
if getattr(sys, "frozen", False):
    RACINE = Path(sys.executable).resolve().parent
else:
    RACINE = Path(__file__).resolve().parent.parent
DOSSIER_SORTIES = RACINE / "sorties"
DOSSIER_IMAGES = DOSSIER_SORTIES / "images"
DOSSIER_MUSIQUE = DOSSIER_SORTIES / "musique"
DOSSIER_VOIX = DOSSIER_SORTIES / "voix"
FICHIER_MEMOIRE = RACINE / "jarvis.db"  # Historique de conversation (SQLite)

# Création automatique des dossiers de sortie au premier import.
for _d in (DOSSIER_IMAGES, DOSSIER_MUSIQUE, DOSSIER_VOIX):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Ollama (LLM central)
# ---------------------------------------------------------------------------
OLLAMA_URL = "http://127.0.0.1:11434"
# Qwen 2.5 7B : le meilleur compromis function-calling / français sur 6 Go.
# Alternative : "llama3.1:8b-instruct-q4_K_M".
# 14B possible ("qwen2.5:14b-instruct-q4_K_M") mais LENT : offload partiel en RAM.
MODELE_LLM = "qwen2.5:7b-instruct-q4_K_M"
# Durée pendant laquelle Ollama garde le modèle en VRAM entre deux questions.
# Le routeur force keep_alive=0 (déchargement) avant tout outil GPU.
LLM_KEEP_ALIVE = "5m"
TIMEOUT_LLM = 300  # secondes — large pour laisser sa chance à un 14B

# ---------------------------------------------------------------------------
# ComfyUI (génération d'images)
# ---------------------------------------------------------------------------
COMFYUI_URL = "http://127.0.0.1:8188"
# Nom EXACT du fichier présent dans ComfyUI/models/checkpoints/
CHECKPOINT_SD = "v1-5-pruned-emaonly-fp16.safetensors"
IMAGE_LARGEUR = 512   # SD 1.5 est entraîné en 512x512 : ne pas dépasser 768
IMAGE_HAUTEUR = 512
IMAGE_ETAPES = 25     # Nombre d'étapes de diffusion (20-30 : bon compromis)
TIMEOUT_IMAGE = 600   # secondes

# ---------------------------------------------------------------------------
# Whisper (reconnaissance vocale) — SUR CPU pour ne pas toucher à la VRAM
# ---------------------------------------------------------------------------
WHISPER_MODELE = "small"      # "medium" possible : +1 Go de RAM, plus précis, plus lent
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE = "int8"      # Quantification int8 : rapide et léger sur CPU
MICRO_FREQUENCE = 16000       # Hz — fréquence native de Whisper
# Paramètres du mode « mains libres » (bouton micro de l'interface web) :
MICRO_DUREE_MAX = 12.0        # s — durée maximale d'un enregistrement
MICRO_SEUIL_VOIX = 0.01       # niveau RMS au-dessus duquel on considère qu'on parle
MICRO_SILENCE_FIN = 1.2       # s de silence après la parole → fin d'enregistrement

# ---------------------------------------------------------------------------
# Interface web (HUD type Iron Man) — servie en local uniquement
# ---------------------------------------------------------------------------
UI_HOTE = "127.0.0.1"  # Ne JAMAIS exposer sur 0.0.0.0 : Jarvis est personnel
UI_PORT = 8765

# ---------------------------------------------------------------------------
# Piper (synthèse vocale) — SUR CPU
# ---------------------------------------------------------------------------
PIPER_EXE = Path(r"C:\IA\piper\piper.exe")
PIPER_VOIX = Path(r"C:\IA\piper\voix\fr_FR-siwis-medium.onnx")
TIMEOUT_PIPER = 60  # secondes

# ---------------------------------------------------------------------------
# MusicGen (génération musicale)
# ---------------------------------------------------------------------------
MUSICGEN_MODELE = "facebook/musicgen-small"
MUSIQUE_DUREE_MAX = 30   # secondes — borne dure pour protéger VRAM et RAM
TIMEOUT_MUSIQUE = 600    # secondes

# ---------------------------------------------------------------------------
# Mémoire conversationnelle
# ---------------------------------------------------------------------------
MEMOIRE_NB_MESSAGES = 20  # Nombre de messages récents réinjectés dans le contexte
