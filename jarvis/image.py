"""Génération d'images via l'API HTTP de ComfyUI (Stable Diffusion 1.5).

Cycle complet, pensé pour 6 Go de VRAM :
  1. le routeur a déjà déchargé le LLM avant de nous appeler ;
  2. on soumet un workflow txt2img SD 1.5 à ComfyUI ;
  3. on attend le résultat (polling sur /history) ;
  4. on rapatrie le PNG dans sorties/images/ ;
  5. on demande à ComfyUI de LIBÉRER la VRAM (POST /free) pour que le LLM
     puisse se recharger ensuite.
"""

from __future__ import annotations

import json
import logging
import random
import time
import uuid
from pathlib import Path

import requests

from . import config

log = logging.getLogger(__name__)

# Prompt négatif standard : évite les défauts classiques de SD 1.5.
PROMPT_NEGATIF = (
    "ugly, blurry, low quality, deformed, disfigured, bad anatomy, "
    "watermark, text, signature, extra limbs"
)


class ErreurImage(RuntimeError):
    """Erreur levée quand ComfyUI est injoignable ou que la génération échoue."""


def _construire_workflow(prompt_en: str, graine: int) -> dict:
    """Construit le graphe txt2img minimal de ComfyUI (format API).

    Structure identique au workflow par défaut de ComfyUI :
    checkpoint → encodage des prompts → latent vide → KSampler → VAE → sauvegarde.
    """
    return {
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": config.CHECKPOINT_SD},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt_en, "clip": ["4", 1]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": PROMPT_NEGATIF, "clip": ["4", 1]},
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "width": config.IMAGE_LARGEUR,
                "height": config.IMAGE_HAUTEUR,
                "batch_size": 1,
            },
        },
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
                "seed": graine,
                "steps": config.IMAGE_ETAPES,
                "cfg": 7.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "denoise": 1.0,
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"images": ["8", 0], "filename_prefix": "jarvis"},
        },
    }


def generer(prompt_en: str) -> Path:
    """Génère une image depuis un prompt anglais et renvoie le chemin du PNG.

    Args:
        prompt_en: description de l'image EN ANGLAIS (rédigée par le LLM).

    Raises:
        ErreurImage: ComfyUI absent, timeout, ou génération sans image.
    """
    graine = random.randint(0, 2**32 - 1)
    id_client = str(uuid.uuid4())
    workflow = _construire_workflow(prompt_en, graine)

    # --- 1. Soumission du travail -----------------------------------------
    try:
        reponse = requests.post(
            f"{config.COMFYUI_URL}/prompt",
            json={"prompt": workflow, "client_id": id_client},
            timeout=30,
        )
        reponse.raise_for_status()
    except requests.ConnectionError as exc:
        raise ErreurImage(
            "ComfyUI est injoignable. Lancez C:\\IA\\ComfyUI\\run_nvidia_gpu.bat "
            "puis réessayez."
        ) from exc
    except requests.RequestException as exc:
        raise ErreurImage(f"Échec de la soumission à ComfyUI : {exc}") from exc

    id_travail = reponse.json().get("prompt_id")
    if not id_travail:
        raise ErreurImage(f"ComfyUI n'a pas renvoyé de prompt_id : {reponse.text[:300]}")
    log.info("Image en cours de génération (prompt_id=%s, seed=%s)…", id_travail, graine)

    # --- 2. Attente du résultat (polling toutes les 2 s) -------------------
    debut = time.monotonic()
    infos_image = None
    while time.monotonic() - debut < config.TIMEOUT_IMAGE:
        time.sleep(2)
        try:
            historique = requests.get(
                f"{config.COMFYUI_URL}/history/{id_travail}", timeout=30
            ).json()
        except requests.RequestException as exc:
            log.warning("Polling ComfyUI en échec (nouvelle tentative) : %s", exc)
            continue
        if id_travail in historique:
            sorties = historique[id_travail].get("outputs", {})
            images = sorties.get("9", {}).get("images", [])
            if images:
                infos_image = images[0]
            break
    else:
        raise ErreurImage(
            f"Génération non terminée après {config.TIMEOUT_IMAGE} s. "
            "VRAM saturée ? Vérifiez la console ComfyUI."
        )

    if infos_image is None:
        raise ErreurImage("ComfyUI a terminé sans produire d'image (voir sa console).")

    # --- 3. Rapatriement du PNG --------------------------------------------
    try:
        contenu = requests.get(
            f"{config.COMFYUI_URL}/view",
            params={
                "filename": infos_image["filename"],
                "subfolder": infos_image.get("subfolder", ""),
                "type": infos_image.get("type", "output"),
            },
            timeout=60,
        ).content
    except requests.RequestException as exc:
        raise ErreurImage(f"Impossible de récupérer l'image générée : {exc}") from exc

    chemin = config.DOSSIER_IMAGES / f"jarvis_{int(time.time())}_{graine}.png"
    chemin.write_bytes(contenu)
    log.info("Image sauvegardée : %s", chemin)

    # --- 4. Libération de la VRAM de ComfyUI (CRITIQUE sur 6 Go) -----------
    liberer_vram()
    return chemin


def liberer_vram() -> None:
    """Demande à ComfyUI de décharger ses modèles et libérer la VRAM.

    Non bloquant : un échec est loggué mais n'empêche pas de rendre l'image.
    """
    try:
        requests.post(
            f"{config.COMFYUI_URL}/free",
            json={"unload_models": True, "free_memory": True},
            timeout=30,
        )
        log.info("VRAM de ComfyUI libérée.")
    except requests.RequestException as exc:
        log.warning("Échec de la libération VRAM ComfyUI (non bloquant) : %s", exc)


def verifier_disponible() -> bool:
    """Renvoie True si le serveur ComfyUI répond, False sinon."""
    try:
        return requests.get(f"{config.COMFYUI_URL}/system_stats", timeout=5).ok
    except requests.RequestException:
        return False
