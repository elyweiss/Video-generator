// src/index.ts
//
// Point d'entree de Remotion. C'est ce fichier qui dit a Remotion
// ou trouver vos compositions. Sans lui, rien ne se lance.

import { registerRoot } from "remotion";
import { RemotionRoot } from "./Root";

registerRoot(RemotionRoot);
