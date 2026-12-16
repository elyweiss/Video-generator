#!/usr/bin/env python3
"""
Genere la voix off scene par scene avec Kokoro.

Usage :
    python scripts/generate_audio.py content/script.json public/audio

Produit dans le dossier de sortie :
    scene_01.wav, scene_02.wav, ...
    durations.json   <- lu par Remotion pour caler chaque scene sur sa voix

Ne jamais afficher le texte des scenes : les journaux GitHub sont publics.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

# --- Reglages -----------------------------------------------------------
FPS = 30               # doit correspondre au fps de la composition Remotion
SAMPLE_RATE = 24000    # Kokoro sort en 24 kHz
SPEED = 0.9            # 0.9 = un peu plus lent, sonne plus naturel
SILENCE_APRES = 0.35   # respiration ajoutee a la fin de chaque scene (secondes)
# ------------------------------------------------------------------------


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: generate_audio.py <script.json> <dossier_sortie>", file=sys.stderr)
        return 2

    script_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(script_path.read_text(encoding="utf-8"))
    lang_code = data.get("lang_code", "f")      # "f" = francais, "a" = anglais US
    voix = data.get("voice", "ff_siwis")        # voix francaise de Kokoro

    pipeline = KPipeline(lang_code=lang_code)

    scenes = []
    for index, scene in enumerate(data["scenes"], start=1):
        nom_fichier = f"scene_{index:02d}.wav"

        # Kokoro renvoie l'audio par morceaux : on les recolle
        morceaux = [
            audio for _, _, audio in pipeline(scene["text"], voice=voix, speed=SPEED)
        ]
        if not morceaux:
            print(f"scene {index}: aucun audio produit", file=sys.stderr)
            return 1

        audio = np.concatenate(morceaux)
        silence = np.zeros(int(SAMPLE_RATE * SILENCE_APRES), dtype=audio.dtype)
        audio = np.concatenate([audio, silence])

        sf.write(out_dir / nom_fichier, audio, SAMPLE_RATE)

        secondes = len(audio) / SAMPLE_RATE
        images = math.ceil(secondes * FPS)

        scenes.append({
            "index": index,
            "titre": scene.get("titre", f"Scene {index}"),
            "audio": nom_fichier,
            "seconds": round(secondes, 3),
            "durationInFrames": images,
        })

        # Journal volontairement sans le texte de la scene
        print(f"scene {index:02d} -> {nom_fichier}  {secondes:.2f}s", file=sys.stderr)

    total_images = sum(s["durationInFrames"] for s in scenes)

    (out_dir / "durations.json").write_text(
        json.dumps({"fps": FPS, "scenes": scenes, "totalFrames": total_images},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"total : {len(scenes)} scenes, {total_images / FPS:.1f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
