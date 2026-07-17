"""Orchestrateur de Jarvis : analyse d'intention par tool-calling et gestion VRAM.

Principe :
  1. la demande utilisateur (+ historique) part au LLM avec la liste des outils ;
  2. le LLM répond soit en texte direct (réponse, code…), soit par un tool_call
     — c'est lui qui rédige les prompts image/musique en anglais ;
  3. avant tout outil GPU, le routeur DÉCHARGE le LLM (6 Go de VRAM oblige) ;
  4. le résultat de l'outil est renvoyé au LLM (rechargé automatiquement par
     Ollama) qui formule la réponse finale en français.

Pour ajouter une capacité (ex. vidéo via cloud) : écrire un module exposant
une fonction, ajouter sa définition dans OUTILS et son entrée dans _DISPATCH.
"""

from __future__ import annotations

import json
import logging
import os
import platform
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import config, image, llm, memory, music

log = logging.getLogger(__name__)

# Nombre maximal d'allers-retours LLM ↔ outils pour une même demande
# (évite les boucles infinies si le modèle s'obstine à rappeler un outil).
MAX_TOURS_OUTILS = 3

PROMPT_SYSTEME = """Tu es Jarvis, un assistant personnel francophone tournant \
entièrement en local sur la machine de l'utilisateur. Tu réponds toujours en \
français, de façon concise et utile. Tu sais aussi écrire du code (dans des \
blocs markdown, avec explications).

Tu disposes d'outils. Règles d'utilisation :
- N'appelle un outil QUE si la demande le nécessite vraiment (image, musique, \
action système). Pour tout le reste (questions, code, discussions), réponds \
directement en texte.
- generer_image : rédige toi-même le paramètre prompt_en EN ANGLAIS, détaillé \
et descriptif (sujet, style, éclairage, qualité). Exemple : "a majestic red \
dragon flying over snowy mountains, epic fantasy art, detailed, golden hour \
lighting".
- generer_musique : rédige description_en EN ANGLAIS (genre, instruments, \
ambiance, tempo). Durée max : 30 secondes.
- Après un résultat d'outil, réponds à l'utilisateur en français en mentionnant \
le fichier généré."""

# ---------------------------------------------------------------------------
# Définition des outils exposés au LLM (format function-calling d'Ollama)
# ---------------------------------------------------------------------------
OUTILS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "generer_image",
            "description": (
                "Génère une image avec Stable Diffusion à partir d'une "
                "description EN ANGLAIS. À utiliser quand l'utilisateur demande "
                "un dessin, une image, une illustration, un logo…"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt_en": {
                        "type": "string",
                        "description": (
                            "Description détaillée de l'image, en anglais "
                            "(sujet, style, éclairage, qualité)."
                        ),
                    }
                },
                "required": ["prompt_en"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generer_musique",
            "description": (
                "Génère un court extrait musical (max 30 s) à partir d'une "
                "description EN ANGLAIS. À utiliser quand l'utilisateur demande "
                "une musique, une mélodie, un jingle…"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description_en": {
                        "type": "string",
                        "description": (
                            "Description du morceau en anglais (genre, "
                            "instruments, ambiance, tempo)."
                        ),
                    },
                    "duree_s": {
                        "type": "integer",
                        "description": "Durée en secondes (1 à 30, défaut 15).",
                    },
                },
                "required": ["description_en"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "action_systeme",
            "description": (
                "Exécute une action système locale SANS danger. Actions "
                "possibles : 'ouvrir_sorties' (ouvre le dossier des fichiers "
                "générés), 'infos' (date, heure, machine, dossiers de sortie)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["ouvrir_sorties", "infos"],
                        "description": "Nom de l'action à exécuter.",
                    }
                },
                "required": ["action"],
            },
        },
    },
]

# Outils qui occupent le GPU : le LLM doit être déchargé AVANT leur exécution.
OUTILS_GPU = {"generer_image", "generer_musique"}


@dataclass
class Resultat:
    """Résultat d'un tour de conversation : texte final + fichiers produits."""

    texte: str
    fichiers: list[Path] = field(default_factory=list)


class Routeur:
    """Boucle d'orchestration : LLM central + dispatch des outils + VRAM."""

    def __init__(self) -> None:
        self.memoire = memory.Memoire()

    # ------------------------------------------------------------------ #
    # Exécution des outils
    # ------------------------------------------------------------------ #
    def _executer_outil(self, nom: str, arguments: dict, fichiers: list[Path]) -> str:
        """Exécute l'outil demandé et renvoie un résumé texte pour le LLM."""
        try:
            if nom == "generer_image":
                chemin = image.generer(str(arguments["prompt_en"]))
                fichiers.append(chemin)
                return f"Image générée avec succès : {chemin}"

            if nom == "generer_musique":
                chemin = music.generer(
                    str(arguments["description_en"]),
                    int(arguments.get("duree_s", 15)),
                )
                fichiers.append(chemin)
                return f"Musique générée avec succès : {chemin}"

            if nom == "action_systeme":
                return self._action_systeme(str(arguments.get("action", "")))

            return f"Erreur : outil inconnu « {nom} »."
        except (image.ErreurImage, music.ErreurMusique) as exc:
            # L'erreur repart vers le LLM, qui l'expliquera en français.
            log.error("Outil %s en échec : %s", nom, exc)
            return f"Échec de l'outil {nom} : {exc}"
        except (KeyError, TypeError, ValueError) as exc:
            return f"Arguments invalides pour {nom} : {exc}"

    @staticmethod
    def _action_systeme(action: str) -> str:
        """Petit jeu d'actions système volontairement limité et sans danger."""
        if action == "ouvrir_sorties":
            if platform.system() == "Windows":
                os.startfile(config.DOSSIER_SORTIES)  # noqa: S606 — dossier contrôlé
                return f"Dossier ouvert : {config.DOSSIER_SORTIES}"
            return f"Dossier des sorties : {config.DOSSIER_SORTIES}"
        if action == "infos":
            return (
                f"Date/heure : {datetime.now():%d/%m/%Y %H:%M} — "
                f"Machine : {platform.node()} ({platform.system()}) — "
                f"Python : {sys.version.split()[0]} — "
                f"Sorties : {config.DOSSIER_SORTIES}"
            )
        return f"Action inconnue : {action}"

    # ------------------------------------------------------------------ #
    # Boucle principale
    # ------------------------------------------------------------------ #
    def traiter(self, demande: str) -> Resultat:
        """Traite une demande utilisateur de bout en bout.

        Returns:
            Resultat(texte, fichiers) — la réponse finale et les fichiers créés.
        """
        self.memoire.ajouter("user", demande)
        messages: list[dict] = [
            {"role": "system", "content": PROMPT_SYSTEME},
            *self.memoire.recents(),
        ]
        fichiers: list[Path] = []

        try:
            reponse = llm.chat(messages, outils=OUTILS)
        except llm.ErreurLLM as exc:
            return Resultat(f"⚠️ {exc}")

        # Boucle outils : tant que le LLM demande des outils (borné).
        for _tour in range(MAX_TOURS_OUTILS):
            appels = reponse.get("tool_calls") or []
            if not appels:
                break  # Réponse texte directe : terminé.

            messages.append(reponse)  # Trace de la demande d'outil du LLM.

            # Décharge le LLM si au moins un outil GPU va tourner (règle des 6 Go).
            noms = [a.get("function", {}).get("name", "") for a in appels]
            if OUTILS_GPU.intersection(noms):
                log.info("Outil GPU demandé (%s) → déchargement du LLM.", noms)
                llm.decharger()

            for appel in appels:
                fonction = appel.get("function", {})
                nom = fonction.get("name", "")
                arguments = fonction.get("arguments") or {}
                # Selon les modèles, Ollama renvoie les arguments en dict ou en JSON.
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except json.JSONDecodeError:
                        arguments = {}
                log.info("Appel d'outil : %s(%s)", nom, arguments)
                resultat = self._executer_outil(nom, arguments, fichiers)
                messages.append({"role": "tool", "content": resultat})

            # Le LLM (rechargé automatiquement par Ollama) formule la suite.
            try:
                reponse = llm.chat(messages, outils=OUTILS)
            except llm.ErreurLLM as exc:
                # Les fichiers déjà générés restent livrés malgré l'erreur.
                return Resultat(f"⚠️ {exc}", fichiers)

        texte = (reponse.get("content") or "").strip()
        if not texte:
            texte = (
                "Travail terminé."
                if fichiers
                else "Je n'ai pas réussi à formuler de réponse, reformule ta demande ?"
            )
        self.memoire.ajouter("assistant", texte)
        return Resultat(texte, fichiers)
