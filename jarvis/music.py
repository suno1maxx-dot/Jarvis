"""Génération musicale locale avec MusicGen small (Meta), via transformers.

Stratégie VRAM (6 Go) :
  - le modèle N'EST PAS gardé en mémoire : chargé depuis le cache disque à la
    demande (~10-15 s), utilisé, puis détruit avec vidage du cache CUDA ;
  - fp16 sur GPU (~1,5 Go de VRAM) si CUDA est disponible, sinon repli CPU
    (plus lent mais fonctionnel) ;
  - durée plafonnée à MUSIQUE_DUREE_MAX pour borner mémoire et temps de calcul.

Les imports lourds (torch, transformers) sont faits DANS la fonction pour que
le reste de Jarvis démarre vite même si ces bibliothèques manquent.
"""

from __future__ import annotations

import gc
import logging
import time
from pathlib import Path

from . import config

log = logging.getLogger(__name__)


class ErreurMusique(RuntimeError):
    """Erreur levée quand la génération musicale échoue."""


def generer(description_en: str, duree_s: int = 15) -> Path:
    """Génère un extrait musical et renvoie le chemin du fichier WAV.

    Args:
        description_en: description du morceau EN ANGLAIS (rédigée par le LLM),
            ex. "lo-fi hip hop beat with soft piano, relaxing".
        duree_s: durée souhaitée en secondes (bornée à MUSIQUE_DUREE_MAX).

    Raises:
        ErreurMusique: dépendances manquantes ou échec de génération.
    """
    duree_s = max(1, min(int(duree_s), config.MUSIQUE_DUREE_MAX))

    try:
        import torch
        from transformers import AutoProcessor, MusicgenForConditionalGeneration
    except ImportError as exc:
        raise ErreurMusique(
            "torch/transformers manquants. Exécutez : pip install -r requirements.txt"
        ) from exc

    sur_gpu = torch.cuda.is_available()
    modele = None
    try:
        # --- 1. Chargement à la demande (le LLM a déjà été déchargé) -------
        log.info("Chargement de MusicGen small (%s)…", "GPU fp16" if sur_gpu else "CPU")
        processeur = AutoProcessor.from_pretrained(config.MUSICGEN_MODELE)
        modele = MusicgenForConditionalGeneration.from_pretrained(
            config.MUSICGEN_MODELE,
            torch_dtype=torch.float16 if sur_gpu else torch.float32,
        )
        if sur_gpu:
            modele = modele.to("cuda")

        # --- 2. Génération (~50 tokens audio par seconde de musique) -------
        entrees = processeur(text=[description_en], return_tensors="pt")
        if sur_gpu:
            entrees = {k: v.to("cuda") for k, v in entrees.items()}
        log.info("Génération de %d s de musique : « %s »…", duree_s, description_en)
        with torch.no_grad():
            audio = modele.generate(
                **entrees,
                max_new_tokens=duree_s * 50,
                do_sample=True,
                guidance_scale=3.0,
            )

        # --- 3. Sauvegarde en WAV -------------------------------------------
        frequence = modele.config.audio_encoder.sampling_rate
        donnees = audio[0, 0].cpu().float().numpy()
        chemin = config.DOSSIER_MUSIQUE / f"jarvis_{int(time.time())}.wav"
        _ecrire_wav(chemin, frequence, donnees)
        log.info("Musique sauvegardée : %s", chemin)
        return chemin

    except ErreurMusique:
        raise
    except Exception as exc:  # noqa: BLE001 — on veut un message clair quoi qu'il arrive
        raise ErreurMusique(f"Échec de la génération musicale : {exc}") from exc
    finally:
        # --- 4. Libération SYSTÉMATIQUE de la VRAM (critique sur 6 Go) -----
        if modele is not None:
            del modele
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                log.info("VRAM de MusicGen libérée.")
        except ImportError:
            pass


def _ecrire_wav(chemin: Path, frequence: int, donnees) -> None:
    """Écrit un tableau numpy float (-1..1) en WAV 16 bits."""
    import numpy as np
    from scipy.io import wavfile

    # Normalisation défensive puis conversion en entiers 16 bits.
    donnees = np.clip(donnees, -1.0, 1.0)
    wavfile.write(chemin, frequence, (donnees * 32767).astype(np.int16))
