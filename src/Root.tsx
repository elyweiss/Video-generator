// src/Root.tsx
// La duree vient de durations.json : la voix off decide, pas un reglage a la main.

import { Composition } from "remotion";
import { MaComposition } from "./Video";
import { FPS, HAUTEUR, LARGEUR } from "./theme";
import durations from "../public/audio/durations.json";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="MaComposition"
    component={MaComposition}
    durationInFrames={Math.max(durations.totalFrames, 1)}
    fps={durations.fps ?? FPS}
    width={LARGEUR}
    height={HAUTEUR}
    defaultProps={{ scenes: durations.scenes as never }}
  />
);
