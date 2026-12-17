// src/Video.tsx
//
// Format vertical 1080x1920 (TikTok, Reels, Shorts).
// Chaque scene dure exactement le temps de sa voix off.
//
// Fond : la video ou la photo rapportee de Pexels, recadree plein cadre.
// Si une scene n'a pas de fond, un degrade prend le relais.

import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Series,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

type Scene = {
  index: number;
  titre: string;
  audio: string;
  seconds: number;
  ecran?: string;
  durationInFrames: number;
  media?: string;
  mediaType?: "video" | "photo";
};

const POLICE = 'Anton, "Archivo Black", "DejaVu Sans", Impact, sans-serif';
const ACCENT = "#ffc107";
const FOND = "#0b0d10";

/** Degrade de secours, different a chaque scene, quand Pexels n'a rien donne. */
const Degrade: React.FC<{ index: number }> = ({ index }) => {
  const teintes = [
    ["#2f4661", "#10141c"],
    ["#5a2f2f", "#1b0f0f"],
    ["#1f4a3f", "#0c1915"],
    ["#43305a", "#160f1d"],
    ["#5c4a22", "#1c160a"],
  ];
  const [a, b] = teintes[index % teintes.length];
  return (
    <AbsoluteFill
      style={{ background: `radial-gradient(circle at 50% 35%, ${a} 0%, ${b} 70%)` }}
    />
  );
};

/** Fond plein cadre : video Pexels, photo avec lent zoom, ou degrade. */
const Fond: React.FC<{ scene: Scene }> = ({ scene }) => {
  const frame = useCurrentFrame();

  if (!scene.media) return <Degrade index={scene.index} />;

  if (scene.mediaType === "video") {
    return (
      <AbsoluteFill>
        <OffthreadVideo
          src={staticFile(`medias/${scene.media}`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
    );
  }

  // Photo : leger zoom avant, pour que l'image ne soit jamais figee
  const zoom = interpolate(frame, [0, scene.durationInFrames], [1.04, 1.16], {
    extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img
        src={staticFile(`medias/${scene.media}`)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${zoom})`,
        }}
      />
    </AbsoluteFill>
  );
};

const Diapo: React.FC<{ scene: Scene; total: number }> = ({ scene, total }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fin = scene.durationInFrames;

  const entree = spring({ frame, fps, config: { damping: 200, mass: 0.6 } });
  const sortie = interpolate(frame, [fin - 7, fin], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacite = entree * sortie;
  const y = interpolate(entree, [0, 1], [50, 0]);

  return (
    <AbsoluteFill style={{ backgroundColor: FOND }}>
      <Fond scene={scene} />

      {/* Voile sombre : le texte doit rester lisible sur n'importe quelle image */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,.55) 0%, rgba(0,0,0,.15) 38%," +
            " rgba(0,0,0,.55) 72%, rgba(0,0,0,.88) 100%)",
        }}
      />

      <Audio src={staticFile(`audio/${scene.audio}`)} />

      {/* Texte a l'ecran, dans le tiers bas */}
      <AbsoluteFill
        style={{
          justifyContent: "flex-end",
          alignItems: "center",
          padding: "0 90px 320px",
        }}
      >
        {scene.titre ? (
          <div
            style={{
              opacity: opacite * 0.85,
              transform: `translateY(${y}px)`,
              color: ACCENT,
              fontFamily: POLICE,
              fontSize: 34,
              letterSpacing: 8,
              textTransform: "uppercase",
              marginBottom: 26,
            }}
          >
            {scene.titre}
          </div>
        ) : null}

        <div
          style={{
            opacity: opacite,
            transform: `translateY(${y}px)`,
            color: "#ffffff",
            fontFamily: POLICE,
            fontSize: 104,
            lineHeight: 1.04,
            textAlign: "center",
            textTransform: "uppercase",
            textShadow: "0 8px 34px rgba(0,0,0,.85)",
            WebkitTextStroke: "2px rgba(0,0,0,.35)",
          }}
        >
          {scene.ecran ?? ""}
        </div>
      </AbsoluteFill>

      {/* Barre d'avancement de la scene, en bas */}
      <AbsoluteFill style={{ justifyContent: "flex-end" }}>
        <div style={{ height: 10, background: "rgba(255,255,255,.14)" }}>
          <div
            style={{
              height: "100%",
              width: `${(frame / Math.max(fin, 1)) * 100}%`,
              background: ACCENT,
            }}
          />
        </div>
      </AbsoluteFill>

      {/* Compteur discret */}
      <AbsoluteFill style={{ alignItems: "flex-end", padding: "70px 60px" }}>
        <div
          style={{
            color: "rgba(255,255,255,.55)",
            fontFamily: POLICE,
            fontSize: 30,
            letterSpacing: 3,
          }}
        >
          {scene.index}/{total}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const MaComposition: React.FC<{ scenes: Scene[] }> = ({ scenes }) => (
  <AbsoluteFill style={{ backgroundColor: FOND }}>
    <Series>
      {scenes.map((scene) => (
        <Series.Sequence key={scene.index} durationInFrames={scene.durationInFrames}>
          <Diapo scene={scene} total={scenes.length} />
        </Series.Sequence>
      ))}
    </Series>
  </AbsoluteFill>
);
