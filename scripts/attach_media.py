#!/usr/bin/env python3
"""Attache VOS medias aux beats. Aucune API, aucun telechargement.

Usage :
    python scripts/attach_media.py out/script.json public/audio/durations.json \
           content/medias public/medias

Regle : chaque video lit son propre dossier, content/medias/<id>/.
Les fichiers y sont pris dans l'ordre alphabetique, un par beat.
Nommez-les 01.jpg, 02.mp4, 03.jpg... pour maitriser l'ordre.
Un beat peut aussi nommer son fichier lui-meme, avec "media": "02.jpg".

S'il y a moins de fichiers que de beats, les fichiers sont reutilises en boucle.
S'il n'y en a aucun, les beats passent sur fond graphique : rien ne casse.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

IMAGES = {".jpg", ".jpeg", ".png", ".webp"}
VIDEOS = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
LARGEUR, HAUTEUR = 1080, 1920


def log(m):
    print(m, file=sys.stderr, flush=True)


def preparer_video(src, dest, duree, fps, contain=False):
    """Cale la duree du beat et remplit le cadre 1080x1920.
    contain=True : l'image entiere est gardee, posee sur un fond flou."""
    vertical = not contain
    try:
        sortie = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0", str(src)],
            capture_output=True, text=True, timeout=60).stdout.strip()
        w, h = (int(x) for x in sortie.split(",")[:2])
        vertical = h >= w
    except Exception:
        pass

    if vertical:
        vf = (f"scale={LARGEUR}:{HAUTEUR}:force_original_aspect_ratio=increase,"
              f"crop={LARGEUR}:{HAUTEUR},fps={fps}")
        args = ["-vf", vf]
    else:
        # Paysage : fond flou plein cadre, image nette au centre
        fc = (f"[0:v]scale={LARGEUR}:{HAUTEUR}:force_original_aspect_ratio=increase,"
              f"crop={LARGEUR}:{HAUTEUR},boxblur=40:3,eq=brightness=-0.1[bg];"
              f"[0:v]scale={LARGEUR}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={fps}")
        args = ["-filter_complex", fc]

    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", str(src),
         "-t", f"{duree:.3f}", "-an"] + args +
        ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)],
        check=True, timeout=900)


def main():
    if len(sys.argv) != 5:
        log("usage: attach_media.py <script.json> <durations.json> <src_medias> <dest_medias>")
        return 2

    script = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    chemin_durees = Path(sys.argv[2])
    src_racine = Path(sys.argv[3])
    dest = Path(sys.argv[4])
    dest.mkdir(parents=True, exist_ok=True)

    durees = json.loads(chemin_durees.read_text(encoding="utf-8"))
    fps = durees.get("fps", 30)
    vid = script["meta"]["id"]

    dossier = src_racine / vid
    if not dossier.is_dir():
        log(f"medias   : dossier {dossier} absent.")
        log(f"           -> verifiez 'source des medias' dans Run workflow (mega ?)")
        log(f"           -> et que medias/{vid}/ existe bien sur MEGA")
        log(f"           fonds graphiques pour toute la video")
        return 0

    fichiers = sorted(p for p in dossier.iterdir()
                      if p.is_file() and p.suffix.lower() in IMAGES | VIDEOS)
    if not fichiers:
        log(f"medias   : {dossier} est vide, fonds graphiques pour toute la video")
        return 0

    total_beats = sum(len(s["beats"]) for s in durees["scenes"])
    log(f"medias   : {len(fichiers)} fichier(s) dans {dossier} pour {total_beats} beat(s)")
    if len(fichiers) < total_beats:
        log(f"           moins de fichiers que de beats : ils seront reutilises en boucle")

    par_nom = {p.name: p for p in fichiers}
    n = 0
    for scene in durees["scenes"]:
        for beat in scene["beats"]:
            # 1. le beat nomme son fichier ? sinon on prend le suivant dans l'ordre
            voulu = beat.get("media")
            src = par_nom.get(voulu) if voulu else fichiers[n % len(fichiers)]
            if voulu and src is None:
                log(f"  beat {n + 1:02d} : '{voulu}' introuvable, on prend le suivant")
                src = fichiers[n % len(fichiers)]
            n += 1

            duree = beat["durationInFrames"] / fps
            contain = beat.get("fit") == "contain"
            if src.suffix.lower() in VIDEOS:
                nom = f"beat_{n:02d}.mp4"
                try:
                    preparer_video(src, dest / nom, duree, fps, contain)
                    beat["media"], beat["mediaType"] = nom, "video"
                except Exception as e:
                    log(f"  beat {n:02d} : video inutilisable ({type(e).__name__})")
                    continue
            else:
                nom = f"beat_{n:02d}{src.suffix.lower()}"
                shutil.copy2(src, dest / nom)
                beat["media"], beat["mediaType"] = nom, "photo"
            log(f"  beat {n:02d} : {src.name} -> {nom}")

    chemin_durees.write_text(json.dumps(durees, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    log(f"medias   : {n} beat(s) habille(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
