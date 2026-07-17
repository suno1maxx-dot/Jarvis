"""Point d'entrée de Jarvis : boucle de conversation en console.

Usage :
    python -m jarvis.main            # mode texte
    python -m jarvis.main --voix     # mode vocal (Whisper + Piper)
    python -m jarvis.main --debug    # logs détaillés (gestion VRAM visible)
"""

from __future__ import annotations

import argparse
import logging
import sys

from . import config, llm
from .router import Routeur

BANNIERE = """
╔══════════════════════════════════════════════════════╗
║  JARVIS — assistant local (texte, code, image, son)  ║
║  Commandes : /quitter pour sortir                    ║
╚══════════════════════════════════════════════════════╝
"""


def _analyser_arguments() -> argparse.Namespace:
    """Déclare et analyse les options de la ligne de commande."""
    parseur = argparse.ArgumentParser(description="Jarvis, assistant IA 100 % local.")
    parseur.add_argument(
        "--voix", action="store_true",
        help="Mode vocal : dictée au micro (Whisper) et réponse parlée (Piper).",
    )
    parseur.add_argument(
        "--debug", action="store_true",
        help="Affiche les logs détaillés (chargements/déchargements VRAM…).",
    )
    return parseur.parse_args()


def main() -> int:
    """Boucle principale : lit une demande, la route, affiche/joue la réponse."""
    args = _analyser_arguments()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )

    # Vérification de l'essentiel avant de démarrer : Ollama est obligatoire.
    if not llm.verifier_disponible():
        print(
            "❌ Ollama est injoignable sur "
            f"{config.OLLAMA_URL}.\n   Lancez-le (icône Ollama ou « ollama serve ») "
            "puis relancez Jarvis."
        )
        return 1

    # Import paresseux du module vocal : inutile d'exiger les libs audio en mode texte.
    module_voix = None
    if args.voix:
        from . import voice as module_voix  # noqa: PLC0415

    print(BANNIERE)
    print(f"Modèle : {config.MODELE_LLM} — Mode : {'vocal' if args.voix else 'texte'}\n")

    routeur = Routeur()
    try:
        while True:
            # ----- 1. Lecture de la demande (clavier ou micro) -------------
            try:
                if module_voix:
                    demande = module_voix.ecouter()
                    if demande:
                        print(f"Vous (dicté) : {demande}")
                else:
                    demande = input("Vous : ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            except Exception as exc:  # noqa: BLE001 — la boucle ne doit pas mourir
                print(f"⚠️ Problème d'entrée : {exc}")
                continue

            if not demande:
                continue
            if demande.lower() in {"/quitter", "/quit", "/exit"}:
                break

            # ----- 2. Orchestration ----------------------------------------
            print("… Jarvis réfléchit …")
            resultat = routeur.traiter(demande)

            # ----- 3. Restitution -------------------------------------------
            print(f"\nJarvis : {resultat.texte}\n")
            for fichier in resultat.fichiers:
                print(f"  📁 Fichier généré : {fichier}")
            if resultat.fichiers:
                print()
            if module_voix:
                module_voix.parler(resultat.texte)
    finally:
        routeur.memoire.fermer()

    print("\nÀ bientôt ! 👋")
    return 0


if __name__ == "__main__":
    sys.exit(main())
