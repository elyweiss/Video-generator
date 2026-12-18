#!/usr/bin/env python3
"""Extrait une video du fichier de briefs. Aucune reecriture : texte mot pour mot.

Usage :
    python scripts/prepare.py content/briefs/keurig.json k1 out/script.json
"""
import json
import sys
from pathlib import Path


def log(m):
    print(m, file=sys.stderr, flush=True)


def main():
    if len(sys.argv) != 4:
        log("usage: prepare.py <briefs.json> <id_video> <sortie.json>")
        return 2

    briefs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    vid = sys.argv[2]
    sortie = Path(sys.argv[3])
    sortie.parent.mkdir(parents=True, exist_ok=True)

    video = next((v for v in briefs["videos"] if v["id"] == vid), None)
    if video is None:
        log(f"ERREUR : video '{vid}' introuvable. Disponibles : "
            + ", ".join(v["id"] for v in briefs["videos"]))
        return 1

    scenes = []
    for i, s in enumerate(video["scenes"], 1):
        texte = (s.get("text") or "").strip()
        if not texte:
            log(f"ERREUR : scene {i} sans texte")
            return 1
        beats = s.get("beats") or [{"kind": "statement", "text": s.get("titre", "")}]
        scenes.append({"titre": s.get("titre", f"Scene {i}"), "text": texte, "beats": beats})

    data = {
        "meta": {"id": vid, "serie": briefs.get("serie", ""),
                 "titre": video.get("titre", "")},
        "qwen": briefs.get("qwen", {}),
        "scenes": scenes,
    }
    sortie.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    mots = sum(len(s["text"].split()) for s in scenes)
    beats = sum(len(s["beats"]) for s in scenes)
    # pas de titre dans le journal : les journaux d'un depot public sont lisibles
    log(f"video    : {vid}")
    log(f"script   : {len(scenes)} scenes, {beats} beats, {mots} mots "
        f"(~{mots / 2.6:.0f}s de voix)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
