// remotion.config.ts
//
// A la racine du depot public, a cote de package.json.
// Reglages du rendu. La concurrence n'est PAS fixee ici :
// elle est passee au moment du rendu, selon le nombre de coeurs disponibles.

import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.overrideWebpackConfig((config) => config);
