#!/usr/bin/env python3
"""
Telecharge un fond par scene depuis Pixabay, et le prepare pour Remotion.

Usage :
    python scripts/fetch_media.py out/script.json public/audio/durations.json public/medias

Pixabay ne sait pas filtrer les VIDEOS par orientation : presque tout y est en
format paysage. On procede donc dans cet ordre, du meilleur au moins bon :

  1. video verticale    -> recadree plein cadre en 1080x1920
  2. photo verticale    -> Pixabay sait filtrer les photos (orientation=vertical),
                           Remotion lui ajoute un lent zoom
  3. video paysage      -> fond flou plein cadre + video nette centree
  4. rien              -> degrade, gere par Remotion

Chaque video est calee a la duree exacte de sa scene (bouclee si trop courte),
donc Remotion n'a plus qu'a l'afficher.

Sans PIXABAY_API_KEY, le script ne bloque pas : la chaine continue avec des degrades.
"""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_PHOTOS = "https://pixabay.com/api/"
API_VIDEOS = "https://pixabay.com/api/videos/"
LARGEUR = 1080
HAUTEUR = 1920


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def get_json(url, params):
    """Appel Pixabay, avec patience si la limite de debit est atteinte."""
    adresse = url + "?" + urllib.parse.urlencode(params)
    for essai in (1, 2, 3):
        try:
            req = urllib.request.Request(adresse, headers={"User-Agent": "video-workflow/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and essai < 3:      # 100 appels / 60 s
                log("    limite Pixabay atteinte, pause de 20s")
                time.sleep(20)
                continue
            raise
    return {}


def telecharger(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "video-workflow/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        while True:
            bloc = r.read(1 << 16)
            if not bloc:
                break
            f.write(bloc)
    return dest.stat().st_size


def ffmpeg(args):
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + args, check=True, timeout=900)


def preparer_video(source, dest, duree, fps, vertical):
    """Cale la duree sur la scene et remplit le cadre 1080x1920."""
    if vertical:
        filtre = (f"scale={LARGEUR}:{HAUTEUR}:force_original_aspect_ratio=increase,"
                  f"crop={LARGEUR}:{HAUTEUR},fps={fps}")
    else:
        # Paysage : fond flou plein cadre, video nette posee au centre.
        # Bien plus propre qu'un recadrage brutal qui couperait l'essentiel.
        filtre = (
            f"[0:v]scale={LARGEUR}:{HAUTEUR}:force_original_aspect_ratio=increase,"
            f"crop={LARGEUR}:{HAUTEUR},boxblur=40:3,eq=brightness=-0.08[bg];"
            f"[0:v]scale={LARGEUR}:-2[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={fps}"
        )
    args = ["-stream_loop", "-1", "-i", str(source), "-t", f"{duree:.3f}", "-an"]
    args += (["-filter_complex", filtre] if not vertical else ["-vf", filtre])
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)]
    ffmpeg(args)
    return dest.stat().st_size


def chercher_video(query, cle, duree_min):
    """Renvoie (url, vertical, auteur, page) ou None. Les verticales d'abord."""
    rep = get_json(API_VIDEOS, {"key": cle, "q": query[:100], "per_page": 50,
                                "safesearch": "true", "video_type": "film"})
    verticales, paysages = [], []
    for hit in rep.get("hits", []):
        fichiers = hit.get("videos") or {}
        # medium (1920x1080) suffit largement, large (4K) est inutile et lourd
        for taille in ("medium", "small", "large", "tiny"):
            f = fichiers.get(taille) or {}
            url, w, h = f.get("url"), f.get("width") or 0, f.get("height") or 0
            if not url or not w or not h:
                continue
            assez_long = hit.get("duration", 0) >= duree_min
            entree = (not assez_long, -hit.get("duration", 0), url,
                      hit.get("user", "?"), hit.get("pageURL", ""))
            (verticales if h > w else paysages).append(entree)
            break
    for lot, vertical in ((verticales, True), (paysages, False)):
        if lot:
            lot.sort(key=lambda e: (e[0], e[1]))
            _, _, url, auteur, page = lot[0]
            return url, vertical, auteur, page
    return None


def chercher_photo(query, cle):
    """Pixabay sait filtrer les photos en vertical : on en profite."""
    rep = get_json(API_PHOTOS, {"key": cle, "q": query[:100], "image_type": "photo",
                                "orientation": "vertical", "per_page": 20,
                                "safesearch": "true", "min_height": "1200"})
    for hit in rep.get("hits", []):
        url = hit.get("largeImageURL") or hit.get("webformatURL")
        if url:
            return url, hit.get("user", "?"), hit.get("pageURL", "")
    return None


def main():
    if len(sys.argv) != 4:
        log("usage: fetch_media.py <script.json> <durations.json> <dossier_medias>")
        return 2

    script = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    chemin_durees = Path(sys.argv[2])
    dossier = Path(sys.argv[3])
    dossier.mkdir(parents=True, exist_ok=True)

    durees = json.loads(chemin_durees.read_text(encoding="utf-8"))
    fps = durees.get("fps", 30)

    cle = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not cle:
        log("Pixabay  : pas de cle PIXABAY_API_KEY, fonds laisses vides")
        return 0

    credits, trouves = [], 0

    for sd in durees["scenes"]:
        i = sd["index"]
        scene = script["scenes"][i - 1] if i - 1 < len(script["scenes"]) else {}
        query = scene.get("query") or "coffee"
        duree = sd["durationInFrames"] / fps
        log(f"  scene {i:02d} : \"{query}\"")

        genre = auteur = page = None
        nom = None

        # --- 1 et 3 : video -------------------------------------------------
        try:
            res = chercher_video(query, cle, duree)
        except Exception as e:
            log(f"    videos : {type(e).__name__}")
            res = None

        if res:
            url, vertical, auteur, page = res
            brut = dossier / f"_brut_{i:02d}.mp4"
            nom = f"scene_{i:02d}.mp4"
            try:
                telecharger(url, brut)
                poids = preparer_video(brut, dossier / nom, duree, fps, vertical)
                genre = "video"
                log(f"    -> {nom} ({'verticale' if vertical else 'paysage + flou'}, "
                    f"{poids / 1e6:.1f} Mo, {auteur})")
            except Exception as e:
                log(f"    video inutilisable ({type(e).__name__}), on tente une photo")
                nom = genre = None
            finally:
                brut.unlink(missing_ok=True)

        # --- 2 : photo verticale --------------------------------------------
        if not genre:
            try:
                res = chercher_photo(query, cle)
            except Exception as e:
                log(f"    photos : {type(e).__name__}")
                res = None
            if res:
                url, auteur, page = res
                nom = f"scene_{i:02d}.jpg"
                try:
                    poids = telecharger(url, dossier / nom)
                    genre = "photo"
                    log(f"    -> {nom} (photo, {poids / 1e6:.1f} Mo, {auteur})")
                except Exception as e:
                    log(f"    photo inutilisable ({type(e).__name__})")
                    nom = genre = None

        # --- 4 : rien --------------------------------------------------------
        if not genre:
            log("    -> rien trouve, degrade")
            continue

        sd["media"] = nom
        sd["mediaType"] = genre
        credits.append(f"scene {i:02d} - {genre} de {auteur} sur Pixabay - {page}")
        trouves += 1

    chemin_durees.write_text(json.dumps(durees, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    (dossier / "credits.txt").write_text(
        "Medias : Pixabay (https://pixabay.com)\n\n" + "\n".join(credits) + "\n",
        encoding="utf-8")
    log(f"Pixabay  : {trouves}/{len(durees['scenes'])} fonds recuperes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
