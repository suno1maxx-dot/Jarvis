"""Point d'entrée de l'exécutable portable Jarvis.exe (PyInstaller).

Ne pas lancer directement en développement : utiliser « python -m jarvis.app ».
"""

import multiprocessing

if __name__ == "__main__":
    # Indispensable sous Windows avec PyInstaller : sans cette ligne, les
    # bibliothèques utilisant multiprocessing relanceraient l'application
    # en boucle à l'infini.
    multiprocessing.freeze_support()

    from jarvis.app import main

    raise SystemExit(main())
