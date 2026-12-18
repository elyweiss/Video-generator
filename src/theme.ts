// src/theme.ts — identite visuelle, un seul endroit a modifier.

export const COULEURS = {
  fond: "#0B0C0F",
  encre: "#F6F1E7",        // blanc chaud
  accent: "#E9A23B",       // ambre, utilise avec parcimonie
  sourdine: "#8A8F98",
  rouge: "#D9603B",
  vert: "#5FA96B",
};

export const POLICE =
  'Anton, "Archivo Black", "DejaVu Sans", Impact, sans-serif';

// Zones laissees libres pour l'interface de TikTok :
// en haut la barre, en bas la legende, a droite les boutons.
export const SAFE = {
  haut: 300,
  bas: 430,
  cote: 88,
  droite: 200,   // colonne des boutons (coeur, partage...)
};

export const LARGEUR = 1080;
export const HAUTEUR = 1920;
export const FPS = 30;
