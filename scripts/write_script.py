#!/usr/bin/env python3
"""
Transforme un brief en script de video, avec Gemini.

Usage :
    python scripts/write_script.py content/briefs/keurig.json k1 out/script.json

Produit un script.json contenant :
    meta    : id, titre, cta
    qwen    : reglages de la voix (repris du brief, ou valeurs par defaut)
    scenes  : [{ "titre", "text", "ecran", "query" }, ...]
              text  = ce que la voix dit
              ecran = le texte affiche a l'ecran (court, en majuscules)
              query = la recherche Pexels pour l'image de fond

Si GEMINI_API_KEY est absente ou que l'appel echoue, le script bascule sur une
conversion simple du brief. La chaine continue donc toujours.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# Cascade de modeles Gemini : on descend la liste jusqu'a ce que l'un reponde.
# Un modele surcharge (503) ou inconnu (404) fait simplement passer au suivant.
# Surchargeable avec la variable GEMINI_MODELS (noms separes par des virgules).
MODELES_DEFAUT = [
    "gemini-4-hydrogen",     # le plus recent, mais souvent sature
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-4-argon",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]
URL = "https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent"

VOIX_DEFAUT = {
    "model": "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    "language": "English",
    "instruct": ("A man in his forties. Deep, warm, resonant male voice. Calm, "
                 "measured and confident delivery, documentary narrator tone. "
                 "Clear articulation, native English accent, no exaggeration."),
}

CONSIGNE = """You write short vertical video scripts for TikTok, Reels and Shorts.

Turn the brief below into 5 to 7 scenes. Return ONLY valid JSON, no markdown fence.

Shape:
{"scenes":[{"titre":"...","text":"...","ecran":"...","query":"..."}]}

Rules:
- "text" is what the narrator says out loud. Plain spoken English, short sentences.
  Write every number as words the way a person says it (twenty-one cents, not 21c).
  No emoji, no markdown, no stage directions, no quotation marks.
- Scene 1 MUST be the hook, kept close to the brief's hook. It has to work in 1.5 seconds.
- The last scene MUST be the call to action from the brief.
- "titre" is a 1-3 word internal label.
- "ecran" is the on-screen text: at most 5 words, UPPERCASE, no final period.
- "query" is an English stock-footage search phrase, 2 to 5 words, something that
  can actually be filmed. Never a brand name, never text on screen, never a logo.
- Total spoken text across all scenes: 110 to 150 words. This is a 45 to 60 second video.
- Keep every factual number from the brief exactly as it is. Invent no new facts.

Brief:
"""


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def appeler_gemini(brief, cle, modele):
    corps = json.dumps({
        "contents": [{"parts": [{"text": CONSIGNE + json.dumps(brief, ensure_ascii=False, indent=2)}]}],
        "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"},
    }).encode("utf-8")

    req = urllib.request.Request(
        URL.format(modele=modele),
        data=corps,
        headers={"Content-Type": "application/json", "x-goog-api-key": cle},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        rep = json.loads(r.read().decode("utf-8"))

    texte = rep["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(texte)


def repli(brief):
    """Conversion directe du brief, sans IA. Toujours disponible."""
    mots = brief.get("mots_cles") or ["coffee cup close up"]
    ecran = [p.strip() for p in brief.get("texte_ecran", "").split("/") if p.strip()]
    scenes = [{"titre": "Hook", "text": brief["hook"],
               "ecran": (ecran[0] if ecran else "").upper(), "query": mots[0]}]
    for i, ligne in enumerate(brief.get("lignes", [])):
        scenes.append({
            "titre": f"Point {i + 1}",
            "text": ligne,
            "ecran": (ecran[(i + 1) % len(ecran)] if ecran else "").upper(),
            "query": mots[(i + 1) % len(mots)],
        })
    scenes.append({"titre": "CTA", "text": brief["cta"], "ecran": "LINK IN BIO",
                   "query": mots[-1]})
    return {"scenes": scenes}


def valider(obj, brief):
    scenes = obj.get("scenes")
    if not isinstance(scenes, list) or not (3 <= len(scenes) <= 9):
        raise ValueError(f"nombre de scenes invalide : {len(scenes) if scenes else 0}")
    mots = brief.get("mots_cles") or ["coffee cup close up"]
    propres = []
    for i, s in enumerate(scenes):
        texte = (s.get("text") or "").strip()
        if not texte:
            raise ValueError(f"scene {i + 1} sans texte")
        propres.append({
            "titre": (s.get("titre") or f"Scene {i + 1}").strip()[:40],
            "text": texte,
            "ecran": (s.get("ecran") or "").strip().upper()[:40],
            "query": (s.get("query") or mots[i % len(mots)]).strip()[:60],
        })
    return propres


def main():
    if len(sys.argv) != 4:
        log("usage: write_script.py <briefs.json> <id_video> <sortie.json>")
        return 2

    briefs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    video_id = sys.argv[2]
    sortie = Path(sys.argv[3])
    sortie.parent.mkdir(parents=True, exist_ok=True)

    brief = next((v for v in briefs["videos"] if v["id"] == video_id), None)
    if brief is None:
        dispo = ", ".join(v["id"] for v in briefs["videos"])
        log(f"ERREUR : video '{video_id}' introuvable. Disponibles : {dispo}")
        return 1

    log(f"video    : {video_id}")   # pas le titre : les journaux sont publics

    cle = os.environ.get("GEMINI_API_KEY", "").strip()
    perso = [m.strip() for m in os.environ.get("GEMINI_MODELS", "").split(",") if m.strip()]
    modeles = perso or MODELES_DEFAUT
    scenes = None

    if not cle:
        log("Gemini   : pas de cle GEMINI_API_KEY")
    else:
        log(f"Gemini   : {len(modeles)} modeles a essayer")
        # Deux passages sur la liste. Un modele sature (503) ou plein (429) ne
        # fait pas perdre de temps : on passe tout de suite au suivant, et on ne
        # revient sur lui qu'au second passage, apres une pause.
        for passage in (1, 2):
            if scenes is not None:
                break
            if passage == 2:
                log("Gemini   : second passage dans 15s")
                time.sleep(15)

            for rang, modele in enumerate(modeles, 1):
                etiquette = f"  [{passage}.{rang}] {modele}"
                try:
                    scenes = valider(appeler_gemini(brief, cle, modele), brief)
                    log(f"Gemini   : OK avec {modele} ({len(scenes)} scenes)")
                    break
                except urllib.error.HTTPError as e:
                    corps = e.read().decode("utf-8", "replace")[:120].replace("\n", " ")
                    raison = {400: "requete refusee", 403: "cle refusee",
                              404: "modele inconnu", 429: "quota atteint",
                              500: "erreur serveur", 503: "modele sature"}.get(e.code, "")
                    log(f"{etiquette} : HTTP {e.code} {raison}")
                    if e.code == 403:
                        log(f"            {corps}")
                        modeles = modeles[:rang]
                        break
                except Exception as e:
                    log(f"{etiquette} : {type(e).__name__}")

        if scenes is None:
            log(f"Gemini   : aucun des {len(modeles)} modeles n'a repondu")

    if scenes is None:
        log("repli    : script construit directement depuis le brief")
        scenes = valider(repli(brief), brief)

    voix = dict(VOIX_DEFAUT)
    voix.update(briefs.get("qwen", {}))
    voix["language"] = briefs.get("langue", voix["language"])

    mots_total = sum(len(s["text"].split()) for s in scenes)
    data = {
        "meta": {"id": video_id, "titre": brief["titre"], "cta": brief["cta"],
                 "serie": briefs.get("serie", "")},
        "qwen": voix,
        "scenes": scenes,
    }
    sortie.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"script   : {len(scenes)} scenes, {mots_total} mots "
        f"(environ {mots_total / 2.5:.0f}s de voix)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
