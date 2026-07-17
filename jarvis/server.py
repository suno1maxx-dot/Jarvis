"""Serveur web local de Jarvis : sert le HUD (type Iron Man) et fait le pont
avec l'orchestrateur via WebSocket.

Protocole WebSocket (JSON) :
  Client → serveur :
    {"type": "demande", "texte": "...", "voix": bool}   — question tapée
    {"type": "micro", "voix": bool}                      — enregistrer le micro
  Serveur → client :
    {"type": "transcription", "texte": "..."}            — ce que Whisper a compris
    {"type": "debut"}                                    — Jarvis réfléchit
    {"type": "etat", "texte": "..."}                     — étape en cours (HUD)
    {"type": "reponse", "texte": "...", "fichiers": [...]}
    {"type": "erreur", "texte": "..."}

Sécurité : le serveur n'écoute que sur 127.0.0.1 (config.UI_HOTE) — Jarvis
n'est jamais exposé au réseau.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from . import image as mod_image
from . import llm
from .router import Routeur

log = logging.getLogger(__name__)

app = FastAPI(title="Jarvis", docs_url=None, redoc_url=None)

# Dossier de l'interface (embarqué dans l'exe par PyInstaller via datas).
DOSSIER_UI = Path(__file__).resolve().parent / "ui"

# Les fichiers générés (images, musiques) sont servis sous /sorties/…
app.mount("/sorties", StaticFiles(directory=config.DOSSIER_SORTIES), name="sorties")

# Un seul routeur partagé : les demandes sont traitées une à la fois (GPU unique).
_routeur = Routeur()
# Verrou : deux onglets ne doivent pas déclencher deux générations GPU en parallèle.
_verrou = asyncio.Lock()


@app.get("/")
async def accueil() -> FileResponse:
    """Sert la page unique du HUD."""
    return FileResponse(DOSSIER_UI / "index.html")


@app.get("/statut")
async def statut() -> dict:
    """État des sous-systèmes, affiché par les voyants du HUD."""
    ollama_ok, comfyui_ok = await asyncio.gather(
        asyncio.to_thread(llm.verifier_disponible),
        asyncio.to_thread(mod_image.verifier_disponible),
    )
    return {"ollama": ollama_ok, "comfyui": comfyui_ok, "modele": config.MODELE_LLM}


def _fichier_vers_json(chemin: Path) -> dict:
    """Convertit un chemin de fichier généré en descripteur pour l'UI."""
    try:
        url = "/sorties/" + chemin.relative_to(config.DOSSIER_SORTIES).as_posix()
    except ValueError:
        url = ""  # Fichier hors du dossier des sorties : non servi.
    genre = "image" if chemin.suffix.lower() in {".png", ".jpg", ".webp"} else (
        "audio" if chemin.suffix.lower() in {".wav", ".mp3", ".ogg"} else "fichier"
    )
    return {"nom": chemin.name, "url": url, "genre": genre}


async def _traiter_et_repondre(ws: WebSocket, demande: str, voix: bool) -> None:
    """Fait traiter la demande par l'orchestrateur et renvoie le résultat."""
    await ws.send_json({"type": "debut"})
    async with _verrou:  # Une seule demande GPU à la fois.
        resultat = await asyncio.to_thread(_routeur.traiter, demande)
    await ws.send_json(
        {
            "type": "reponse",
            "texte": resultat.texte,
            "fichiers": [_fichier_vers_json(f) for f in resultat.fichiers],
        }
    )
    if voix:
        # Synthèse Piper jouée sur les haut-parleurs de la machine (CPU).
        await ws.send_json({"type": "etat", "texte": "SYNTHÈSE VOCALE"})
        from . import voice  # Import paresseux : optionnel en build léger.

        await asyncio.to_thread(voice.parler, resultat.texte)
        await ws.send_json({"type": "etat", "texte": ""})


@app.websocket("/ws")
async def canal(ws: WebSocket) -> None:
    """Canal principal entre le HUD et l'orchestrateur."""
    await ws.accept()
    log.info("HUD connecté.")
    try:
        while True:
            donnees = await ws.receive_json()
            genre = donnees.get("type")
            voix = bool(donnees.get("voix"))

            try:
                if genre == "micro":
                    # Enregistrement mains libres + transcription Whisper (CPU).
                    await ws.send_json({"type": "etat", "texte": "ÉCOUTE MICRO"})
                    from . import voice  # Import paresseux (dépendances audio).

                    texte = await asyncio.to_thread(voice.ecouter_auto)
                    await ws.send_json({"type": "transcription", "texte": texte})
                    if texte:
                        await _traiter_et_repondre(ws, texte, voix)
                elif genre == "demande":
                    texte = (donnees.get("texte") or "").strip()
                    if texte:
                        await _traiter_et_repondre(ws, texte, voix)
            except WebSocketDisconnect:
                raise
            except Exception as exc:  # noqa: BLE001 — l'UI doit recevoir l'erreur
                log.exception("Erreur pendant le traitement d'une demande")
                await ws.send_json({"type": "erreur", "texte": str(exc)})
    except WebSocketDisconnect:
        log.info("HUD déconnecté.")
