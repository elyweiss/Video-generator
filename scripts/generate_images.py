#!/usr/bin/env python3
"""Genere les images manquantes avec une IA generative, via API gratuite.

Usage :
    python scripts/generate_images.py content/prompts/keurig.json k1 out/images

Fournisseurs, essayes dans cet ordre :

 1. Cloudflare Workers AI  -> FLUX.1 schnell
    Gratuit : 10 000 "neurons" par jour, soit environ 200 images en 512x512.
    Modele sous licence Apache 2.0 : usage commercial sans condition de revenus.
    Secrets : CF_ACCOUNT_ID, CF_API_TOKEN

 2. Pollinations            -> FLUX
    Repli, sans compte Cloudflare. Plus lent, une image toutes les 15s environ.
    Secret optionnel : POLLINATIONS_TOKEN

Les images sortent en 1080x1920, prêtes pour Remotion.
Une image deja presente dans le dossier de sortie n'est PAS regeneree.
"""

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CF_MODELE = "@cf/black-forest-labs/flux-1-schnell"
CF_URL = "https://api.cloudflare.com/client/v4/accounts/{compte}/ai/run/" + CF_MODELE
POLLI_URL = "https://image.pollinations.ai/prompt/{prompt}"
LARGEUR, HAUTEUR = 1080, 1920


def log(m):
    print(m, file=sys.stderr, flush=True)


def cloudflare(prompt, compte, jeton):
    corps = json.dumps({"prompt": prompt[:2000], "steps": 4}).encode("utf-8")
    req = urllib.request.Request(
        CF_URL.format(compte=compte), data=corps, method="POST",
        headers={"Authorization": f"Bearer {jeton}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        rep = json.loads(r.read().decode("utf-8"))
    if not rep.get("success", True):
        raise RuntimeError(str(rep.get("errors"))[:160])
    img = (rep.get("result") or {}).get("image")
    if not img:
        raise RuntimeError("reponse sans image")
    return base64.b64decode(img)


def pollinations(prompt, jeton):
    params = {"width": 768, "height": 1365, "model": "flux", "nologo": "true"}
    url = POLLI_URL.format(prompt=urllib.parse.quote(prompt[:1500])) + "?" + \
        urllib.parse.urlencode(params)
    entetes = {"User-Agent": "video-workflow/1.0"}
    if jeton:
        entetes["Authorization"] = f"Bearer {jeton}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=entetes),
                                timeout=240) as r:
        return r.read()


def cadrer(brut, dest):
    """Amene l'image en 1080x1920. Le sujet est au centre : on recadre."""
    tmp = dest.with_suffix(".brut")
    tmp.write_bytes(brut)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(tmp),
         "-vf", (f"scale={LARGEUR}:{HAUTEUR}:force_original_aspect_ratio=increase,"
                 f"crop={LARGEUR}:{HAUTEUR}"),
         "-q:v", "3", str(dest)],
        check=True, timeout=180)
    tmp.unlink(missing_ok=True)


def main():
    if len(sys.argv) != 4:
        log("usage: generate_images.py <prompts.json> <id_video> <dossier_sortie>")
        return 2

    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    vid = sys.argv[2]
    dest = Path(sys.argv[3])
    dest.mkdir(parents=True, exist_ok=True)

    prompts = (data.get("videos") or {}).get(vid) or {}
    if not prompts:
        log(f"images   : aucun prompt pour {vid}")
        return 0

    compte = os.environ.get("CF_ACCOUNT_ID", "").strip()
    jeton_cf = os.environ.get("CF_API_TOKEN", "").strip()
    jeton_po = os.environ.get("POLLINATIONS_TOKEN", "").strip()

    if compte and jeton_cf:
        log(f"images   : Cloudflare Workers AI, FLUX.1 schnell")
    else:
        log("images   : pas de compte Cloudflare, repli sur Pollinations")

    faits = sautes = rates = 0
    for nom, prompt in prompts.items():
        cible = dest / nom
        if cible.exists() and cible.stat().st_size > 10000:
            log(f"  {nom} : deja la, on garde")
            sautes += 1
            continue

        brut = None
        for essai in (1, 2, 3):
            try:
                if compte and jeton_cf:
                    brut = cloudflare(prompt, compte, jeton_cf)
                else:
                    brut = pollinations(prompt, jeton_po)
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:120].replace("\n", " ")
                log(f"  {nom} : HTTP {e.code} {detail}")
                if e.code in (429, 500, 502, 503) and essai < 3:
                    time.sleep(12 * essai)
                    continue
                break
            except Exception as e:
                log(f"  {nom} : {type(e).__name__} {e}")
                if essai < 3:
                    time.sleep(6)
                    continue
                break

        if not brut:
            rates += 1
            continue

        try:
            cadrer(brut, cible)
            log(f"  {nom} : OK ({cible.stat().st_size / 1000:.0f} ko)")
            faits += 1
        except Exception as e:
            log(f"  {nom} : cadrage impossible ({type(e).__name__})")
            rates += 1

        time.sleep(1.5)   # on reste poli avec l'API

    log(f"images   : {faits} generee(s), {sautes} conservee(s), {rates} echec(s)")
    return 0 if rates == 0 else 0   # un echec ne doit pas bloquer la suite


if __name__ == "__main__":
    sys.exit(main())
