# Étape 4 — Plan de test : 5 requêtes de validation

Avant de commencer : ouvrez un second PowerShell avec la jauge VRAM en continu :

```powershell
nvidia-smi -l 2   # rafraîchit toutes les 2 secondes
```

Lancez Jarvis en mode debug pour voir les chargements/déchargements :

```powershell
python -m jarvis.main --debug
```

## Test 1 — Réponse texte directe (LLM seul)

> **Vous :** Explique-moi en trois phrases la différence entre RAM et VRAM.

Attendu : réponse en français en 5-15 s, **aucun** outil appelé.
VRAM : ~4,7 Go occupés par Ollama pendant la réponse.

## Test 2 — Génération de code (LLM seul)

> **Vous :** Écris-moi une fonction Python qui trie une liste de dictionnaires par une clé donnée, avec gestion d'erreurs.

Attendu : bloc de code markdown commenté + courte explication. Toujours aucun outil : le code est une réponse texte.

## Test 3 — Génération d'image (cycle VRAM complet) 🔑

Prérequis : ComfyUI lancé (`run_nvidia_gpu.bat`).

> **Vous :** Dessine-moi un chat astronaute flottant dans l'espace, style peinture à l'huile.

Attendu, dans l'ordre (visible avec `--debug` et `nvidia-smi`) :
1. le LLM répond par un `tool_call generer_image` avec un prompt **anglais** qu'il a rédigé lui-même ;
2. log « déchargement du LLM » → la VRAM retombe vers ~0,5 Go ;
3. ComfyUI monte à ~3,5 Go pendant ~15-30 s ;
4. log « VRAM de ComfyUI libérée » → VRAM retombe ;
5. le LLM se recharge (~4,7 Go) et répond en français ;
6. `📁 Fichier généré : sorties\images\jarvis_xxx.png` — ouvrez-le et vérifiez le chat 🐱.

**C'est LE test critique : si la VRAM ne redescend pas entre les étapes 2-4, la gestion 6 Go est cassée.**

## Test 4 — Génération musicale

> **Vous :** Compose-moi 10 secondes de musique lo-fi relaxante avec du piano.

Attendu : `tool_call generer_musique` (description en anglais, duree_s≈10), déchargement du LLM, chargement MusicGen (~1,5 Go VRAM, premier lancement plus long : téléchargement de ~2,3 Go), génération ~30-60 s, libération VRAM, réponse + `sorties\musique\jarvis_xxx.wav` lisible.

## Test 5 — Action système + mémoire + mode vocal

> **Vous :** Ouvre le dossier de mes fichiers générés.

Attendu : `tool_call action_systeme(ouvrir_sorties)` → l'Explorateur Windows s'ouvre sur `sorties/`. Pas de déchargement LLM (outil CPU).

Puis vérifiez la **mémoire** : quittez (`/quitter`), relancez, demandez « De quoi a-t-on parlé juste avant ? » → Jarvis doit citer les échanges précédents (lus depuis `jarvis.db`).

Enfin le **mode vocal** :

```powershell
python -m jarvis.main --voix
```

Dictez « Quelle heure est-il ? », Entrée pour arrêter l'enregistrement → transcription Whisper affichée, réponse écrite **et** lue par Piper.

## En cas d'échec

| Symptôme | Cause probable | Correctif |
|---|---|---|
| « Ollama est injoignable » | service arrêté | lancer Ollama, vérifier `http://127.0.0.1:11434` |
| « ComfyUI est injoignable » | serveur non lancé | `run_nvidia_gpu.bat`, attendre « To see the GUI go to… » |
| Image : timeout / OOM | VRAM pas libérée | vérifier avec `nvidia-smi` que le LLM est bien déchargé ; réduire `IMAGE_ETAPES` |
| Le LLM n'appelle jamais les outils | modèle faible en function calling | utiliser `qwen2.5:7b-instruct-q4_K_M` (recommandé) |
| Musique très lente | PyTorch CPU installé | réinstaller torch avec `--index-url https://download.pytorch.org/whl/cu121` |
| Piper muet | chemins incorrects | vérifier `PIPER_EXE` / `PIPER_VOIX` dans `config.py` |
