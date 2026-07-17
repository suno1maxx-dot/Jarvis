# -*- mode: python ; coding: utf-8 -*-
"""Recette PyInstaller de Jarvis.exe — deux modes de build.

    build.bat            → build « léger »  (~150-300 Mo) : texte, code, image,
                           voix, actions système. La musique (MusicGen) est
                           exclue car torch+transformers pèsent plusieurs Go.
    build.bat complet    → build « complet » (~4-5 Go) : tout, y compris MusicGen.

Le mode est passé par la variable d'environnement JARVIS_BUILD (leger|complet),
positionnée par build.bat.
"""

import os

MODE = os.environ.get("JARVIS_BUILD", "leger")

# En build léger, on exclut les mastodontes : les imports de music.py étant
# paresseux (faits dans la fonction), leur absence ne casse que l'outil musique,
# qui renverra un message d'erreur clair à l'utilisateur.
exclusions = []
if MODE == "leger":
    exclusions = [
        "torch", "torchaudio", "torchvision",
        "transformers", "tokenizers", "safetensors", "accelerate",
    ]

a = Analysis(
    ["lanceur.py"],
    pathex=[],
    binaries=[],
    # L'interface HUD est embarquée telle quelle dans le dossier de l'exe.
    datas=[("jarvis/ui", "jarvis/ui")],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=exclusions,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Jarvis",
    debug=False,
    strip=False,
    upx=False,
    # console=True : la fenêtre noire affiche les logs (déchargements VRAM…).
    # Passer à False pour une expérience « app » pure, au prix de logs invisibles.
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Jarvis",
)
