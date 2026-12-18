#!/usr/bin/env python3
"""
Genere la voix off scene par scene avec Qwen3-TTS, sur processeur (sans carte graphique).

Usage :
    python scripts/generate_audio_qwen.py content/script.json public/audio

Produit dans le dossier de sortie :
    scene_01.wav, scene_02.wav, ...
    durations.json   <- lu par Remotion, exactement comme avec Kokoro

TROIS modes, choisis automatiquement d'apres le nom du modele :

  1. "...VoiceDesign"  -> vous DECRIVEZ la voix avec des mots (champ "instruct")
                          ex: "homme, la quarantaine, voix grave, posee et
                              chaleureuse, ton de documentaire, debit lent"
                          Modele : Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign

  2. "...CustomVoice"  -> voix prefabriquee, choisie dans "speaker"
                          "instruct" peut affiner le ton.
                          Les voix disponibles sont listees dans le journal.

  3. "...Base"         -> clonage depuis votre extrait ("ref_audio" + "ref_text")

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

FPS = 30               # doit correspondre au fps de la composition Remotion
SILENCE_APRES = 0.35   # respiration ajoutee a la fin de chaque scene (secondes)
MODELE_DEFAUT = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
LANGUE_DEFAUT = "French"


def log(msg: str) -> None:
    """Journal technique uniquement : jamais le texte des scenes."""
    print(msg, file=sys.stderr, flush=True)


def poids_beat(b):
    """Un beat riche merite plus de temps a l'ecran qu'une simple phrase."""
    k = b.get("kind", "statement")
    if k == "compare":
        return 1.5
    if k == "list":
        return 1.3 + 0.12 * max(0, len(b.get("items") or []) - 2)
    if k == "number":
        return 1.2
    return 1.0


def racines(racine_contenu):
    """Dossiers ou chercher l'extrait de voix, du plus probable au moins probable.

    script.json peut etre a cote du contenu (content/script.json) ou fabrique
    produit ailleurs (out/script.json). On ne devine pas : on regarde partout.
    """
    return [racine_contenu, Path("content"), Path("public"), Path(".")]


def trouver_extrait(ref_audio, racine_contenu):
    """Renvoie le chemin de l'extrait, ou None. Tolere medias / media."""
    noms = [ref_audio]
    if ref_audio.startswith("medias/"):
        noms.append("media/" + ref_audio[len("medias/"):])
    elif ref_audio.startswith("media/"):
        noms.append("medias/" + ref_audio[len("media/"):])
    noms.append(Path(ref_audio).name)          # dernier recours : le seul nom du fichier

    for racine in racines(racine_contenu):
        for nom in noms:
            chemin = racine / nom
            if chemin.is_file():
                return chemin
    return None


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
    instruct = cfg.get("instruct") or None

    if "VoiceDesign" in nom_modele:
        mode = "design"
    elif "CustomVoice" in nom_modele:
        mode = "preset"
    else:
        mode = "clone"

    racine_contenu = script_path.parent
    torch.set_num_threads(os.cpu_count() or 2)

    libelle = {"design": "voix decrite par du texte",
               "preset": "voix prefabriquee",
               "clone": "clonage de voix"}[mode]

    log(f"modele      : {nom_modele}")
    log(f"mode        : {libelle}")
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

    if mode == "design":
        if not instruct:
            log("ERREUR : le mode VoiceDesign exige un champ 'instruct' dans script.json")
            log("         ex: \"homme, voix grave, posee et chaleureuse, ton documentaire\"")
            return 1
        log(f"description : {instruct}")

    elif mode == "preset":
        dispo = model.get_supported_speakers() or []
        log(f"voix disponibles : {', '.join(sorted(dispo)) if dispo else '(aucune listee)'}")
        if not speaker:
            if not dispo:
                log("ERREUR : aucune voix disponible pour ce modele")
                return 1
            speaker = sorted(dispo)[0]
            log(f"aucun 'speaker' indique, on prend : {speaker}")
        log(f"voix choisie : {speaker}")
        if instruct:
            log(f"consigne de ton : {instruct}")

    else:  # clone
        ref_audio = cfg.get("ref_audio")
        if not ref_audio:
            log("ERREUR : il manque 'ref_audio' dans le bloc qwen de script.json")
            return 1
        chemin_ref = trouver_extrait(ref_audio, racine_contenu)
        if chemin_ref is None:
            log(f"ERREUR : extrait de voix introuvable : {ref_audio}")
            log("         cherche depuis : " + ", ".join(str(r) for r in racines(racine_contenu)))
            log("         verifiez le nom du dossier : medias (au pluriel) et non media")
            return 1
        log(f"extrait     : {chemin_ref}")
        ref_text = (cfg.get("ref_text") or "").strip()
        # Garde-fou : si la ligne n'a pas ete remplie, mieux vaut l'ignorer.
        # Un ref_text qui ne correspond PAS a l'audio degrade fortement le clone.
        if ref_text.upper().startswith("REMPLACEZ") or ref_text.lower().startswith("ecrivez ici"):
            log("ATTENTION : ref_text n'a pas ete rempli, il est ignore.")
            log("            Le clone marchera, mais en moins fidele.")
            ref_text = ""
        t0 = time.time()
        voice_prompt = model.create_voice_clone_prompt(
            ref_audio=str(chemin_ref),
            ref_text=ref_text,
            x_vector_only_mode=not bool(ref_text),
        )
        log(f"voix clonee preparee en {time.time() - t0:.0f}s")
        if not ref_text:
            log("note : pas de 'ref_text' fourni, la ressemblance sera moins bonne")

    # --- Generation scene par scene --------------------------------------
    scenes = []
    debut_total = time.time()

    for index, scene in enumerate(data["scenes"], start=1):
        nom_fichier = f"scene_{index:02d}.wav"
        t0 = time.time()

        if mode == "design":
            wavs, sr = model.generate_voice_design(
                text=scene["text"], instruct=instruct, language=langue)
        elif mode == "preset":
            wavs, sr = model.generate_custom_voice(
                text=scene["text"], speaker=speaker, language=langue, instruct=instruct)
        else:
            wavs, sr = model.generate_voice_clone(
                text=scene["text"], language=langue, voice_clone_prompt=voice_prompt)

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

        # Repartition de la scene entre ses beats : chaque beat recoit une part
        # egale du temps de parole, et le dernier absorbe l'arrondi.
        beats_src = scene.get("beats") or [{"kind": "statement", "text": ""}]
        w = [poids_beat(b) for b in beats_src]
        total_w = sum(w) or 1.0
        beats, utilise = [], 0
        for j, b in enumerate(beats_src):
            d = (images - utilise if j == len(beats_src) - 1
                 else max(int(images * w[j] / total_w), 1))
            utilise += d
            beat = dict(b)
            beat["durationInFrames"] = max(d, 1)
            beats.append(beat)

        scenes.append({
            "index": index,
            "titre": scene.get("titre", f"Scene {index}"),
            "audio": nom_fichier,
            "seconds": round(secondes, 3),
            "durationInFrames": images,
            "beats": beats,
        })

        log(f"scene {index:02d} -> {nom_fichier}  {secondes:.1f}s audio, "
            f"{len(beats)} beat(s), calcul {calcul:.0f}s (x{calcul / max(secondes, 0.01):.1f})")

    total_images = sum(s["durationInFrames"] for s in scenes)
    duree_audio = total_images / FPS
    duree_calcul = time.time() - debut_total

    (out_dir / "durations.json").write_text(
        json.dumps({"fps": FPS, "scenes": scenes, "totalFrames": total_images},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    log("")
    log("================ RESULTAT ================")
    log(f"audio produit   : {duree_audio:.1f}s")
    log(f"temps de calcul : {duree_calcul / 60:.1f} min")
    log(f"rapport         : x{duree_calcul / max(duree_audio, 0.01):.1f}")
    log(f"=> une video d'1 min prendrait environ "
        f"{duree_calcul / max(duree_audio, 0.01) * 60 / 60:.0f} min de voix")
    log("==========================================")
    return 0


if __name__ == "__main__":
    sys.exit(main())
