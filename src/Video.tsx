// src/Video.tsx
//
// Chaque scene dure exactement le temps de sa voix off.
// Format vertical 1080x1920 (TikTok, Shorts, Reels).

import {
  AbsoluteFill,
  Audio,
  Series,
  staticFile,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

type Scene = {
  index: number;
  titre: string;
  audio: string;
  seconds: number;
  durationInFrames: number;
};

const COULEUR_FOND = "#0f1115";
const COULEUR_TEXTE = "#f5f5f0";
const COULEUR_ACCENT = "#ffb703";

const Diapo: React.FC<{ scene: Scene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entree : le texte monte et apparait
  const entree = spring({ frame, fps, config: { damping: 200 } });
  const y = interpolate(entree, [0, 1], [40, 0]);

  // Sortie : fondu sur les 8 dernieres images
  const sortie = interpolate(
    frame,
    [scene.durationInFrames - 8, scene.durationInFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill
      style={{
        backgroundColor: COULEUR_FOND,
        justifyContent: "center",
        alignItems: "center",
        padding: 120,
      }}
    >
      {/* La voix off de cette scene */}
      <Audio src={staticFile(`audio/${scene.audio}`)} />

      <div
        style={{
          opacity: entree * sortie,
          transform: `translateY(${y}px)`,
          textAlign: "center",
        }}
      >
        <div
          style={{
            color: COULEUR_ACCENT,
            fontSize: 40,
            fontWeight: 700,
            letterSpacing: 4,
            textTransform: "uppercase",
            marginBottom: 40,
          }}
        >
          {scene.titre}
        </div>

        <div
          style={{
            color: COULEUR_TEXTE,
            fontSize: 86,
            fontWeight: 800,
            lineHeight: 1.2,
          }}
        >
          {String(scene.index).padStart(2, "0")}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const MaComposition: React.FC<{ scenes: Scene[] }> = ({ scenes }) => {
  return (
    <AbsoluteFill style={{ backgroundColor: COULEUR_FOND }}>
      <Series>
        {scenes.map((scene) => (
          <Series.Sequence
            key={scene.index}
            durationInFrames={scene.durationInFrames}
          >
            <Diapo scene={scene} />
          </Series.Sequence>
        ))}
      </Series>
    </AbsoluteFill>
  );
};
