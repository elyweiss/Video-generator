#!/usr/bin/env python3
"""
Genere la voix off scene par scene avec Qwen3-TTS, sur processeur (sans carte graphique).

Remplace scripts/generate_audio.py. Meme usage, meme resultat :
    python scripts/generate_audio_qwen.py content/script.json public/audio

Produit dans le dossier de sortie :
    scene_01.wav, scene_02.wav, ...
    durations.json   <- lu par Remotion, exactement comme avec Kokoro

Deux modes, choisis automatiquement d'apres le nom du modele :
  - modele "...CustomVoice"  -> voix prefabriquee (pas d'extrait a fournir)
  - modele "...Base"         -> clonage de voix depuis votre extrait

Reglages lus dans script.json, dans un bloc "qwen" (tout est optionnel) :
    "qwen": {
      "model":     "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
      "language":  "French",
      "ref_audio": "medias/ma-voix.wav",      <- chemin DANS le depot prive
      "ref_text":  "transcription exacte de l'extrait",
      "speaker":   null,                       <- seulement pour CustomVoice
      "instruct":  null                        <- seulement pour CustomVoice
    }

Ne jamais afficher le texte des scenes : les journaux GitHub sont publics.
"""

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

# --- Reglages identiques a la version Kokoro ----------------------------
FPS = 30               # doit correspondre au fps de la composition Remotion
SILENCE_APRES = 0.35   # respiration ajoutee a la fin de chaque scene (secondes)
MODELE_DEFAUT = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
LANGUE_DEFAUT = "French"
# ------------------------------------------------------------------------


def log(msg: str) -> None:
    """Journal technique uniquement : jamais le texte des scenes."""
    print(msg, file=sys.stderr, flush=True)


def main() -> int:
    if len(sys.argv) != 3:
        log("usage: generate_audio_qwen.py <script.json> <dossier_sortie>")
        return 2

    script_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(script_path.read_text(encoding="utf-8"))
    cfg = data.get("qwen", {})

    nom_modele = cfg.get("model", MODELE_DEFAUT)
    langue = cfg.get("language", LANGUE_DEFAUT)
    mode_clonage = "CustomVoice" not in nom_modele

    # Les chemins de l'extrait sont relatifs au dossier du script (= le depot prive)
    racine_contenu = script_path.parent

    # Qwen3-TTS attend un nombre de threads raisonnable ; on prend tous les coeurs
    torch.set_num_threads(os.cpu_count() or 2)

    log(f"modele      : {nom_modele}")
    log(f"mode        : {'clonage de voix' if mode_clonage else 'voix prefabriquee'}")
    log(f"langue      : {langue}")
    log(f"processeur  : {os.cpu_count()} coeurs, float32")

    from qwen_tts import Qwen3TTSModel  # importe ici : le chargement est long

    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(
        nom_modele,
        device_map="cpu",
        dtype=torch.float32,          # bfloat16 n'est pas fiable sur processeur
        attn_implementation="eager",  # pas de FlashAttention sans carte graphique
    )
    log(f"modele charge en {time.time() - t0:.0f}s")

    # --- Preparation de la voix -----------------------------------------
    voice_prompt = None
    speaker = cfg.get("speaker")

    if mode_clonage:
        ref_audio = cfg.get("ref_audio")
        if not ref_audio:
            log("ERREUR : il manque 'ref_audio' dans le bloc qwen de script.json")
            log("         (ou utilisez un modele CustomVoice, sans extrait)")
            return 1

        chemin_ref = racine_contenu / ref_audio
        if not chemin_ref.exists():
            log(f"ERREUR : extrait de voix introuvable : {chemin_ref}")
            return 1

        ref_text = cfg.get("ref_text")
        t0 = time.time()
        # Construit la voix UNE SEULE FOIS, puis la reutilise pour chaque scene
        voice_prompt = model.create_voice_clone_prompt(
            ref_audio=str(chemin_ref),
            ref_text=ref_text,
            x_vector_only_mode=not bool(ref_text),
        )
        log(f"voix clonee preparee en {time.time() - t0:.0f}s")
        if not ref_text:
            log("note : pas de 'ref_text' fourni, la ressemblance sera moins bonne")
    else:
        if not speaker:
            dispo = model.get_supported_speakers() or []
            if not dispo:
                log("ERREUR : aucun locuteur disponible pour ce modele")
                return 1
            speaker = dispo[0]
            log(f"aucun 'speaker' indique, on prend : {speaker}")
        log(f"locuteur    : {speaker}")

    # --- Generation scene par scene --------------------------------------
    scenes = []
    debut_total = time.time()

    for index, scene in enumerate(data["scenes"], start=1):
        nom_fichier = f"scene_{index:02d}.wav"
        t0 = time.time()

        if mode_clonage:
            wavs, sr = model.generate_voice_clone(
                text=scene["text"],
                language=langue,
                voice_clone_prompt=voice_prompt,
            )
        else:
            wavs, sr = model.generate_custom_voice(
                text=scene["text"],
                speaker=speaker,
                language=langue,
                instruct=cfg.get("instruct"),
            )

        audio = np.asarray(wavs[0], dtype=np.float32)
        if audio.size == 0:
            log(f"scene {index}: aucun audio produit")
            return 1

        silence = np.zeros(int(sr * SILENCE_APRES), dtype=np.float32)
        audio = np.concatenate([audio, silence])
        sf.write(out_dir / nom_fichier, audio, sr)

        secondes = len(audio) / sr
        images = math.ceil(secondes * FPS)
        calcul = time.time() - t0

        scenes.append({
            "index": index,
            "titre": scene.get("titre", f"Scene {index}"),
            "audio": nom_fichier,
            "seconds": round(secondes, 3),
            "durationInFrames": images,
        })

        # Journal volontairement sans le texte de la scene
        log(f"scene {index:02d} -> {nom_fichier}  {secondes:.2f}s audio "
            f"en {calcul:.0f}s de calcul (x{calcul / max(secondes, 0.01):.1f})")

    total_images = sum(s["durationInFrames"] for s in scenes)
    duree_audio = total_images / FPS
    duree_calcul = time.time() - debut_total

    (out_dir / "durations.json").write_text(
        json.dumps({"fps": FPS, "scenes": scenes, "totalFrames": total_images},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    log(f"total : {len(scenes)} scenes, {duree_audio:.1f}s d'audio "
        f"en {duree_calcul / 60:.1f} min de calcul")
    return 0


if __name__ == "__main__":
    sys.exit(main())
