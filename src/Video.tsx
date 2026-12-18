// src/Video.tsx — assemblage : scenes, beats, voix off, barre d'avancement.
// Format vertical 1080x1920, 30 images par seconde.

import React from "react";
import {
  AbsoluteFill,
  Audio,
  Series,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";
import { COULEURS, POLICE, SAFE } from "./theme";
import { Beat, ContenuBeat, Fond } from "./Beats";

export type Scene = {
  index: number;
  titre: string;
  audio: string;
  seconds: number;
  durationInFrames: number;
  beats: Beat[];
};

/** Barre segmentee en haut : une case par scene, comme une story. */
const Avancement: React.FC<{ scenes: Scene[]; total: number }> = ({ scenes, total }) => {
  const frame = useCurrentFrame();
  let debut = 0;
  const bornes = scenes.map((s) => {
    const b = { debut, fin: debut + s.durationInFrames };
    debut = b.fin;
    return b;
  });
  return (
    <AbsoluteFill style={{ padding: "74px 60px", pointerEvents: "none" }}>
      <div style={{ display: "flex", gap: 10, height: 7 }}>
        {bornes.map((b, i) => {
          const p = interpolate(frame, [b.debut, b.fin], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          return (
            <div
              key={i}
              style={{ flex: 1, background: "rgba(246,241,231,.2)", borderRadius: 4 }}
            >
              <div
                style={{
                  width: `${p * 100}%`,
                  height: "100%",
                  background: COULEURS.encre,
                  borderRadius: 4,
                }}
              />
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** Titre de la scene, discret, sous la barre. */
const TitreScene: React.FC<{ titre: string }> = ({ titre }) => {
  const frame = useCurrentFrame();
  const o = interpolate(frame, [0, 10, 26], [0, 1, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ padding: "116px 60px", pointerEvents: "none" }}>
      <div
        style={{
          opacity: o * 0.55,
          color: COULEURS.encre,
          fontFamily: POLICE,
          fontSize: 26,
          letterSpacing: 6,
          textTransform: "uppercase",
        }}
      >
        {titre}
      </div>
    </AbsoluteFill>
  );
};

const Scene: React.FC<{ scene: Scene; depart: number }> = ({ scene, depart }) => (
  <AbsoluteFill>
    {/* La voix off de la scene, posee une seule fois pour toute la scene */}
    <Audio src={staticFile(`audio/${scene.audio}`)} />

    <Series>
      {scene.beats.map((beat, i) => (
        <Series.Sequence key={i} durationInFrames={beat.durationInFrames}>
          <AbsoluteFill style={{ backgroundColor: COULEURS.fond }}>
            <Fond beat={beat} index={depart + i} />
            <ContenuBeat beat={beat} />
          </AbsoluteFill>
        </Series.Sequence>
      ))}
    </Series>

    <TitreScene titre={scene.titre} />
  </AbsoluteFill>
);

export const MaComposition: React.FC<{ scenes: Scene[] }> = ({ scenes }) => {
  const total = scenes.reduce((s, x) => s + x.durationInFrames, 0);
  let compteur = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: COULEURS.fond }}>
      <Series>
        {scenes.map((scene) => {
          const depart = compteur;
          compteur += scene.beats.length;
          return (
            <Series.Sequence key={scene.index} durationInFrames={scene.durationInFrames}>
              <Scene scene={scene} depart={depart} />
            </Series.Sequence>
          );
        })}
      </Series>
      <Avancement scenes={scenes} total={total} />
    </AbsoluteFill>
  );
};
