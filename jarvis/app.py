"""Lancement de Jarvis avec son interface HUD (mode « Iron Man »).

Usage :
    python -m jarvis.app                  # démarre le serveur + ouvre le navigateur
    python -m jarvis.app --port 9000      # autre port
    python -m jarvis.app --sans-navigateur
    python -m jarvis.app --debug

C'est aussi le point d'entrée de l'exécutable portable (voir lanceur.py).
"""

from __future__ import annotations

import argparse
import logging
import threading
import webbrowser

from . import config


def _ouvrir_navigateur(url: str) -> None:
    """Ouvre le HUD dans le navigateur par défaut, une fois le serveur prêt."""
    # Petit délai : uvicorn met ~1 s à écouter sur le port.
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()


def main() -> int:
    """Analyse les options puis démarre le serveur web local."""
    parseur = argparse.ArgumentParser(description="Jarvis — HUD local type Iron Man.")
    parseur.add_argument(
        "--port", type=int, default=config.UI_PORT,
        help=f"Port d'écoute local (défaut : {config.UI_PORT}).",
    )
    parseur.add_argument(
        "--sans-navigateur", action="store_true",
        help="Ne pas ouvrir automatiquement le navigateur.",
    )
    parseur.add_argument(
        "--debug", action="store_true",
        help="Logs détaillés (gestion VRAM, requêtes…).",
    )
    args = parseur.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )

    try:
        import uvicorn
    except ImportError:
        print("❌ uvicorn/fastapi manquants. Exécutez : pip install -r requirements.txt")
        return 1

    # Import ici pour que « --help » reste instantané.
    from .server import app as application

    url = f"http://{config.UI_HOTE}:{args.port}"
    print(f"\n🔵 J.A.R.V.I.S. en ligne : {url}  (Ctrl+C pour arrêter)\n")
    if not args.sans_navigateur:
        _ouvrir_navigateur(url)

    try:
        uvicorn.run(
            application,
            host=config.UI_HOTE,  # 127.0.0.1 uniquement : jamais exposé au réseau
            port=args.port,
            log_level="debug" if args.debug else "warning",
        )
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        print(f"❌ Impossible d'écouter sur le port {args.port} : {exc}")
        print("   Un autre Jarvis tourne peut-être déjà ? Essayez --port 9000.")
        return 1

    print("\nJ.A.R.V.I.S. hors ligne. À bientôt ! 👋")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
