// src/Root.tsx
//
// La duree de la video n'est pas fixee a la main : elle vient de durations.json,
// produit par Qwen (duree de chaque voix off) puis complete par Pexels (fonds).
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
      defaultProps={{ scenes: durations.scenes as never }}
    />
  );
};
