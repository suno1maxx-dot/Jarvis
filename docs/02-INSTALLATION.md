# Étape 2 — Guide d'installation complet (Windows 10/11)

Suivre l'ordre exactement. Toutes les commandes se lancent dans **PowerShell** (menu Démarrer → « PowerShell »).
Budget disque total : **~18 Go** (SSD 512 Go : OK).

## 0. Prérequis système

### 0.1 Pilote NVIDIA à jour

Télécharger le dernier pilote GeForce Game Ready : <https://www.nvidia.com/fr-fr/drivers/>
Puis vérifier que le GPU est visible :

```powershell
nvidia-smi
```

Vous devez voir `NVIDIA GeForce RTX 3060 Laptop GPU` et `6144MiB`. **Gardez cette commande sous la main** : c'est votre jauge VRAM pendant tous les tests.

### 0.2 Python 3.11 (précisément)

Open WebUI exige Python 3.11 ; c'est aussi la version la plus sûre pour PyTorch/faster-whisper.

```powershell
winget install Python.Python.3.11
```

Fermer puis rouvrir PowerShell, et vérifier :

```powershell
python --version   # doit afficher Python 3.11.x
```

### 0.3 Git

```powershell
winget install Git.Git
```

## 1. Ollama + modèles LLM (~5 Go)

```powershell
winget install Ollama.Ollama
```

Rouvrir PowerShell, puis télécharger le modèle principal — **Qwen 2.5 7B** est recommandé : le meilleur des trois en *function calling* (indispensable pour l'orchestrateur) et très bon en français :

```powershell
ollama pull qwen2.5:7b-instruct-q4_K_M        # ~4,7 Go — modèle principal
```

Optionnels (à ne télécharger que si vous voulez comparer) :

```powershell
ollama pull llama3.1:8b-instruct-q4_K_M       # ~4,9 Go — alternative
ollama pull qwen2.5:14b-instruct-q4_K_M       # ~9,0 Go — LENT (offload RAM), déconseillé au quotidien
```

Test :

```powershell
ollama run qwen2.5:7b-instruct-q4_K_M "Dis bonjour en une phrase."
```

Pendant que le modèle répond, ouvrez un second PowerShell et lancez `nvidia-smi` : vous devez voir ~4,7 Go de VRAM occupés par `ollama`.

## 2. Open WebUI (interface graphique, optionnelle au quotidien)

⚠️ **Pas de Docker** sur cette machine (12 Go de RAM) : installation via pip dans un environnement dédié.

```powershell
mkdir C:\IA
cd C:\IA
python -m venv venv-webui
.\venv-webui\Scripts\Activate.ps1
pip install open-webui
```

Lancement (quand vous voulez une interface de chat classique avec Ollama) :

```powershell
C:\IA\venv-webui\Scripts\open-webui.exe serve
```

Puis ouvrir <http://localhost:8080>. **Ne pas le laisser tourner en permanence** pendant les générations d'images/musique : il consomme ~1 Go de RAM.

## 3. ComfyUI + Stable Diffusion 1.5 (~4,5 Go)

### 3.1 ComfyUI version portable Windows (embarque son propre Python + CUDA)

Télécharger `ComfyUI_windows_portable_nvidia.7z` depuis la page des releases : <https://github.com/comfyanonymous/ComfyUI/releases/latest>
Extraire avec 7-Zip (`winget install 7zip.7zip`) vers `C:\IA\ComfyUI`.

### 3.2 Le modèle SD 1.5

Télécharger `v1-5-pruned-emaonly-fp16.safetensors` (**~2,1 Go**, version fp16 suffisante) :
<https://huggingface.co/Comfy-Org/stable-diffusion-v1-5-archive/tree/main>
et le placer dans :

```
C:\IA\ComfyUI\ComfyUI\models\checkpoints\
```

### 3.3 Lancement en mode basse VRAM

Créer un raccourci ou lancer :

```powershell
cd C:\IA\ComfyUI
.\run_nvidia_gpu.bat
```

> Si vous voyez des erreurs « out of memory » plus tard avec SDXL, éditez le `.bat` pour ajouter `--lowvram` à la ligne de commande. Pour SD 1.5, la gestion automatique suffit.

Test : ouvrir <http://127.0.0.1:8188>, cliquer **Queue Prompt** avec le workflow par défaut → une image de bouteille galaxie apparaît en ~10-20 s.

## 4. Whisper — reconnaissance vocale (CPU, ~500 Mo)

Installé via `faster-whisper` (4× plus rapide que openai-whisper sur CPU) dans l'environnement du projet à l'étape 7. Le modèle `small` (~500 Mo) se télécharge automatiquement au premier usage dans `%USERPROFILE%\.cache\huggingface`.

## 5. Piper — synthèse vocale (CPU, ~100 Mo)

### 5.1 Binaire Windows

Télécharger `piper_windows_amd64.zip` : <https://github.com/rhasspy/piper/releases/latest>
Extraire vers `C:\IA\piper`.

### 5.2 Voix française

Télécharger les **deux** fichiers de la voix `fr_FR-siwis-medium` (~60 Mo) :
<https://huggingface.co/rhasspy/piper-voices/tree/main/fr/fr_FR/siwis/medium>

- `fr_FR-siwis-medium.onnx`
- `fr_FR-siwis-medium.onnx.json`

Les placer dans `C:\IA\piper\voix\`.

Test :

```powershell
echo "Bonjour, je suis Jarvis." | C:\IA\piper\piper.exe --model C:\IA\piper\voix\fr_FR-siwis-medium.onnx --output_file test.wav
start test.wav
```

## 6. MusicGen small (~2,3 Go, téléchargé au premier usage)

Rien à installer manuellement : le module `music.py` utilise la bibliothèque `transformers`, qui télécharge `facebook/musicgen-small` automatiquement au premier appel (dans le cache Hugging Face). Prévoir simplement les ~2,3 Go de disque et quelques minutes au premier lancement.

## 7. Le projet Jarvis lui-même

```powershell
cd C:\IA
git clone https://github.com/suno1maxx-dot/Jarvis.git
cd Jarvis
python -m venv venv
.\venv\Scripts\Activate.ps1
```

PyTorch avec CUDA d'abord (**~2,5 Go**, obligatoire pour MusicGen sur GPU) :

```powershell
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

Puis le reste :

```powershell
pip install -r requirements.txt
```

Adapter si besoin les chemins dans `jarvis/config.py` (par défaut ils pointent vers `C:\IA\piper`).

## 8. Ordre de démarrage quotidien

1. **Ollama** : démarre tout seul en service au boot de Windows (icône dans la barre des tâches).
2. **ComfyUI** : `C:\IA\ComfyUI\run_nvidia_gpu.bat` (seulement si vous comptez générer des images ; ~1 Go de RAM au repos, 0 Mo de VRAM tant qu'il ne génère pas).
3. **Jarvis** :

```powershell
cd C:\IA\Jarvis
.\venv\Scripts\Activate.ps1
python -m jarvis.main            # mode texte
python -m jarvis.main --voix     # mode vocal (Whisper + Piper)
```

## Récapitulatif disque

| Élément | Taille |
|---|---|
| Qwen 2.5 7B Q4_K_M | 4,7 Go |
| SD 1.5 fp16 | 2,1 Go |
| ComfyUI portable (avec Python/CUDA embarqués) | ~3,5 Go |
| PyTorch CUDA (venv Jarvis) | ~2,5 Go |
| MusicGen small | ~2,3 Go |
| Whisper small | ~0,5 Go |
| Piper + voix | ~0,1 Go |
| Open WebUI (venv) | ~1,5 Go |
| **Total** | **~17,2 Go** |
