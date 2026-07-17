"""Historique de conversation persistant, en SQLite local (jarvis.db).

Une ligne par message (user / assistant). Au lancement, les N derniers
messages sont réinjectés dans le contexte du LLM pour assurer la continuité
entre les sessions. SQLite plutôt que JSON : écriture atomique (pas de fichier
corrompu si coupure) et requêtes simples pour la future mémoire long terme.
"""

from __future__ import annotations

import logging
import sqlite3
import time

from . import config

log = logging.getLogger(__name__)


class Memoire:
    """Accès à l'historique de conversation stocké dans jarvis.db."""

    def __init__(self, chemin=config.FICHIER_MEMOIRE) -> None:
        # check_same_thread=False : usage mono-processus simple, sans risque ici.
        self._conn = sqlite3.connect(str(chemin), check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                horodatage REAL NOT NULL,
                role      TEXT NOT NULL,      -- 'user' ou 'assistant'
                contenu   TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def ajouter(self, role: str, contenu: str) -> None:
        """Enregistre un message. Les échecs sont logués mais non bloquants."""
        try:
            self._conn.execute(
                "INSERT INTO messages (horodatage, role, contenu) VALUES (?, ?, ?)",
                (time.time(), role, contenu),
            )
            self._conn.commit()
        except sqlite3.Error as exc:
            log.warning("Écriture mémoire impossible (non bloquant) : %s", exc)

    def recents(self, nombre: int = config.MEMOIRE_NB_MESSAGES) -> list[dict]:
        """Renvoie les N derniers messages, du plus ancien au plus récent,
        au format attendu par l'API chat d'Ollama."""
        try:
            lignes = self._conn.execute(
                "SELECT role, contenu FROM messages ORDER BY id DESC LIMIT ?",
                (nombre,),
            ).fetchall()
        except sqlite3.Error as exc:
            log.warning("Lecture mémoire impossible : %s", exc)
            return []
        return [{"role": r, "content": c} for r, c in reversed(lignes)]

    def fermer(self) -> None:
        """Ferme proprement la connexion SQLite."""
        self._conn.close()
