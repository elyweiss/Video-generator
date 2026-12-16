// src/Root.tsx
//
// La duree de la video n'est pas fixee a la main : elle est lue dans
// durations.json, produit juste avant par Kokoro. Si le texte change,
// la video se recale toute seule.
//
// Necessite "resolveJsonModule": true dans tsconfig.json.

import { Composition } from "remotion";
import { MaComposition } from "./Video";
import durations from "../public/audio/durations.json";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MaComposition"
      component={MaComposition}
      durationInFrames={Math.max(durations.totalFrames, 1)}
      fps={durations.fps}
      width={1080}
      height={1920}
      defaultProps={{ scenes: durations.scenes }}
    />
  );
};
