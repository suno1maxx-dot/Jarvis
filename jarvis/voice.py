"""Mode vocal de Jarvis : Whisper en entrée, Piper en sortie — tout sur CPU.

Choix délibéré : la voix ne touche JAMAIS au GPU, dont les 6 Go sont réservés
au LLM / SD / MusicGen. Whisper small en int8 sur les 8 threads du i5-10300H
transcrit quelques secondes de parole en 2-4 s : largement acceptable.

Les imports lourds (faster-whisper, sounddevice) sont faits paresseusement
pour que le mode texte fonctionne même sans les dépendances audio.
"""

from __future__ import annotations

import logging
import subprocess
import threading
import time

from . import config

log = logging.getLogger(__name__)

# Modèle Whisper mis en cache après le premier chargement (léger : reste en RAM).
_modele_whisper = None


class ErreurVoix(RuntimeError):
    """Erreur levée quand l'enregistrement, la transcription ou la synthèse échoue."""


# ---------------------------------------------------------------------------
# Entrée : micro → texte (Whisper sur CPU)
# ---------------------------------------------------------------------------

def _obtenir_whisper():
    """Charge le modèle Whisper une seule fois (CPU, int8) et le met en cache."""
    global _modele_whisper
    if _modele_whisper is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ErreurVoix(
                "faster-whisper manquant. Exécutez : pip install -r requirements.txt"
            ) from exc
        log.info("Chargement de Whisper %s (CPU, int8)…", config.WHISPER_MODELE)
        _modele_whisper = WhisperModel(
            config.WHISPER_MODELE,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE,
        )
    return _modele_whisper


def ecouter() -> str:
    """Enregistre le micro jusqu'à un appui sur Entrée, puis transcrit en français.

    Returns:
        Le texte transcrit (chaîne vide si rien n'a été compris).

    Raises:
        ErreurVoix: micro indisponible ou dépendance manquante.
    """
    try:
        import numpy as np
        import sounddevice as sd
    except ImportError as exc:
        raise ErreurVoix(
            "sounddevice/numpy manquants. Exécutez : pip install -r requirements.txt"
        ) from exc

    morceaux: list = []

    def _rappel(indata, frames, temps, statut) -> None:
        # Appelé par le pilote audio : on accumule simplement les échantillons.
        if statut:
            log.warning("Statut audio : %s", statut)
        morceaux.append(indata.copy())

    print("🎙️  Parlez… (appuyez sur Entrée pour terminer)")
    try:
        with sd.InputStream(
            samplerate=config.MICRO_FREQUENCE,
            channels=1,
            dtype="float32",
            callback=_rappel,
        ):
            input()  # Bloque jusqu'à l'appui sur Entrée pendant que le rappel enregistre.
    except sd.PortAudioError as exc:
        raise ErreurVoix(f"Micro indisponible : {exc}") from exc

    if not morceaux:
        return ""
    audio = np.concatenate(morceaux)[:, 0]

    debut = time.monotonic()
    segments, _infos = _obtenir_whisper().transcribe(audio, language="fr")
    texte = " ".join(seg.text.strip() for seg in segments).strip()
    log.info("Transcription en %.1f s : « %s »", time.monotonic() - debut, texte)
    return texte


# ---------------------------------------------------------------------------
# Sortie : texte → haut-parleurs (Piper sur CPU)
# ---------------------------------------------------------------------------

def parler(texte: str) -> None:
    """Synthétise le texte avec Piper puis le joue sur les haut-parleurs.

    Ne lève pas d'exception : la voix est un confort, un échec ne doit pas
    faire perdre la réponse texte (déjà affichée). Les erreurs sont logguées.
    """
    if not texte.strip():
        return
    if not config.PIPER_EXE.exists():
        log.error(
            "Piper introuvable (%s). Vérifiez PIPER_EXE dans config.py.",
            config.PIPER_EXE,
        )
        return
    if not config.PIPER_VOIX.exists():
        log.error(
            "Voix Piper introuvable (%s). Vérifiez PIPER_VOIX dans config.py.",
            config.PIPER_VOIX,
        )
        return

    chemin_wav = config.DOSSIER_VOIX / f"reponse_{int(time.time())}.wav"
    try:
        # Piper lit le texte sur stdin et écrit un WAV sur disque.
        subprocess.run(
            [
                str(config.PIPER_EXE),
                "--model", str(config.PIPER_VOIX),
                "--output_file", str(chemin_wav),
            ],
            input=texte.encode("utf-8"),
            capture_output=True,
            timeout=config.TIMEOUT_PIPER,
            check=True,
        )
    except subprocess.TimeoutExpired:
        log.error("Piper n'a pas terminé en %d s.", config.TIMEOUT_PIPER)
        return
    except subprocess.CalledProcessError as exc:
        log.error("Piper a échoué : %s", exc.stderr.decode(errors="replace")[:300])
        return

    _jouer_wav(chemin_wav)


def _jouer_wav(chemin) -> None:
    """Joue un fichier WAV sur la sortie audio par défaut (bloquant)."""
    try:
        import sounddevice as sd
        import soundfile as sf

        donnees, frequence = sf.read(str(chemin), dtype="float32")
        sd.play(donnees, frequence)
        sd.wait()
    except Exception as exc:  # noqa: BLE001 — la lecture audio ne doit jamais planter Jarvis
        log.error("Lecture audio impossible : %s", exc)
