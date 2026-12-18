// src/anim.ts — briques d'animation partagees par tous les beats.

import { interpolate, spring } from "remotion";

/** Entree ressort, avec retard eventuel. Renvoie 0 -> 1. */
export const entree = (frame: number, fps: number, retard = 0) =>
  spring({
    frame: frame - retard,
    fps,
    config: { damping: 200, mass: 0.55, stiffness: 120 },
  });

/** Sortie : fondu sur les dernieres images du beat. */
export const sortie = (frame: number, duree: number, images = 8) =>
  interpolate(frame, [duree - images, duree], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

/** Decoupe un montant ("$39.99", "6x", "12 OZ") en prefixe / nombre / suffixe. */
export const decouperValeur = (v: string) => {
  const m = /^([^\d]*)([\d][\d.,]*)(.*)$/.exec(v.trim());
  if (!m) return null;
  const nombre = Number(m[2].replace(/,/g, ""));
  if (!Number.isFinite(nombre)) return null;
  const decimales = (m[2].split(".")[1] || "").length;
  return { prefixe: m[1], nombre, suffixe: m[3], decimales };
};

/** Fait defiler un montant de 0 jusqu'a sa valeur. Texte libre : renvoie tel quel. */
export const compter = (valeur: string, avance: number) => {
  const d = decouperValeur(valeur);
  if (!d) return valeur;
  const n = d.nombre * avance;
  const affiche =
    d.decimales > 0
      ? n.toFixed(d.decimales)
      : Math.round(n).toLocaleString("en-US");
  return `${d.prefixe}${affiche}${d.suffixe}`;
};
