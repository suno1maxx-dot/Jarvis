"""Client Ollama : dialogue avec le LLM central et gestion de sa présence en VRAM.

Deux responsabilités :
  1. chat()      — envoyer une conversation (avec ou sans outils) et récupérer la réponse ;
  2. decharger() — forcer la libération immédiate de la VRAM (keep_alive=0),
                   indispensable avant de lancer ComfyUI ou MusicGen sur 6 Go.
"""

from __future__ import annotations

import logging

import requests

from . import config

log = logging.getLogger(__name__)


class ErreurLLM(RuntimeError):
    """Erreur levée quand Ollama est injoignable ou renvoie une réponse invalide."""


def chat(
    messages: list[dict],
    outils: list[dict] | None = None,
    modele: str = config.MODELE_LLM,
    keep_alive: str | int = config.LLM_KEEP_ALIVE,
) -> dict:
    """Envoie la conversation à Ollama et renvoie le message de réponse.

    Args:
        messages: liste de dicts {"role": ..., "content": ...} (+ "tool_calls" éventuels).
        outils: définitions d'outils au format function-calling d'Ollama, ou None.
        modele: nom du modèle Ollama à utiliser.
        keep_alive: durée de maintien en VRAM après la réponse ("5m", 0, ...).

    Returns:
        Le dict "message" de la réponse (contient "content" et éventuellement "tool_calls").

    Raises:
        ErreurLLM: serveur injoignable, timeout, ou réponse malformée.
    """
    corps = {
        "model": modele,
        "messages": messages,
        "stream": False,
        "keep_alive": keep_alive,
    }
    if outils:
        corps["tools"] = outils

    try:
        reponse = requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json=corps,
            timeout=config.TIMEOUT_LLM,
        )
        reponse.raise_for_status()
    except requests.ConnectionError as exc:
        raise ErreurLLM(
            "Ollama est injoignable. Vérifiez qu'il tourne (icône dans la barre "
            "des tâches, ou lancez « ollama serve »)."
        ) from exc
    except requests.Timeout as exc:
        raise ErreurLLM(
            f"Ollama n'a pas répondu en {config.TIMEOUT_LLM} s. Modèle trop gros "
            "pour la machine ? Essayez un 7B Q4 dans config.py."
        ) from exc
    except requests.HTTPError as exc:
        raise ErreurLLM(f"Erreur HTTP Ollama : {exc} — {reponse.text[:300]}") from exc

    donnees = reponse.json()
    if "message" not in donnees:
        raise ErreurLLM(f"Réponse Ollama inattendue : {donnees}")
    return donnees["message"]


def decharger(modele: str = config.MODELE_LLM) -> None:
    """Force le déchargement immédiat du modèle de la VRAM (keep_alive=0).

    À appeler systématiquement AVANT toute génération d'image ou de musique :
    LLM (4,7 Go) + SD 1.5 (3,5 Go) ne tiennent pas ensemble dans 6 Go.
    Ne lève jamais d'exception : un échec de déchargement est loggué mais ne
    doit pas bloquer la suite (Ollama libérera de lui-même en cas de pression).
    """
    try:
        requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json={"model": modele, "messages": [], "keep_alive": 0},
            timeout=30,
        )
        log.info("Modèle %s déchargé de la VRAM.", modele)
    except requests.RequestException as exc:
        log.warning("Échec du déchargement du LLM (non bloquant) : %s", exc)


def verifier_disponible() -> bool:
    """Renvoie True si le serveur Ollama répond, False sinon."""
    try:
        return requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5).ok
    except requests.RequestException:
        return False
