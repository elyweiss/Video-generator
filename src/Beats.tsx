// src/Beats.tsx — les quatre facons de montrer une idee a l'ecran.

import React from "react";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { COULEURS, POLICE, SAFE } from "./theme";
import { compter, entree, sortie } from "./anim";

export type Beat = {
  kind: "statement" | "number" | "compare" | "list";
  durationInFrames: number;
  text?: string;
  label?: string;
  note?: string;
  from?: string;
  to?: string;
  value?: string;
  items?: string[];
  media?: string;
  mediaType?: "video" | "photo";
  /** cover (defaut) = plein cadre, l'image est recadree.
   *  contain = l'image entiere est posee au centre sur un fond flou. */
  fit?: "cover" | "contain";
};

/* ------------------------------------------------------------------ */
/* Fond : votre media, assombri, avec une lente derive. Sinon, graphique. */

const Vignette: React.FC = () => (
  <AbsoluteFill
    style={{
      background:
        "radial-gradient(130% 85% at 50% 38%, rgba(0,0,0,0) 0%," +
        " rgba(0,0,0,.45) 58%, rgba(0,0,0,.88) 100%)",
    }}
  />
);

const FondGraphique: React.FC<{ index: number }> = ({ index }) => {
  const frame = useCurrentFrame();
  // Une seule teinte pour toute la video : un fond qui change a chaque beat
  // clignote et fait bon marche. Ici il derive lentement, sans jamais sauter.
  const derive = interpolate(frame, [0, 260], [0, 1], { extrapolateRight: "clamp" });
  const x = 50 + Math.sin((index + derive) * 0.8) * 7;
  const y = 34 + Math.cos((index + derive) * 0.6) * 5;
  return (
    <AbsoluteFill
      style={{
        background:
          `radial-gradient(86% 58% at ${x}% ${y}%, #2B3340 0%, #171B22 46%, #0B0C0F 78%)`,
      }}
    />
  );
};

export const Fond: React.FC<{ beat: Beat; index: number }> = ({ beat, index }) => {
  const frame = useCurrentFrame();
  const d = beat.durationInFrames;

  if (!beat.media) {
    return (
      <>
        <FondGraphique index={index} />
        <Vignette />
      </>
    );
  }

  // Derive lente : l'image ne doit jamais sembler figee.
  const zoom = interpolate(frame, [0, d], [1.06, 1.17], { extrapolateRight: "clamp" });
  const glisse = interpolate(frame, [0, d], [0, -18], { extrapolateRight: "clamp" });
  const contain = beat.fit === "contain";
  const src = staticFile(`medias/${beat.media}`);
  const commun: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: contain ? "contain" : "cover",
    transform: contain ? undefined : `scale(${zoom}) translateY(${glisse}px)`,
  };

  return (
    <>
      {/* En mode contain : la meme image, floutee et agrandie, remplit le cadre */}
      {contain ? (
        <AbsoluteFill style={{ overflow: "hidden" }}>
          {beat.mediaType === "video" ? (
            <OffthreadVideo
              src={src}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover",
                       filter: "blur(38px) brightness(.55)", transform: "scale(1.2)" }}
            />
          ) : (
            <Img
              src={src}
              style={{ width: "100%", height: "100%", objectFit: "cover",
                       filter: "blur(38px) brightness(.55)", transform: "scale(1.2)" }}
            />
          )}
        </AbsoluteFill>
      ) : null}

      <AbsoluteFill style={{ overflow: "hidden", filter: "saturate(.9) contrast(1.05)" }}>
        {beat.mediaType === "video" ? (
          <OffthreadVideo src={src} muted style={commun} />
        ) : (
          <Img src={src} style={commun} />
        )}
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "rgba(8,9,12,.46)" }} />
      <Vignette />
    </>
  );
};

/* ------------------------------------------------------------------ */
/* Briques de texte */

const Etiquette: React.FC<{ children: React.ReactNode; retard?: number }> = ({
  children,
  retard = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const e = entree(frame, fps, retard);
  return (
    <div
      style={{
        opacity: e,
        transform: `translateY(${interpolate(e, [0, 1], [14, 0])}px)`,
        color: COULEURS.accent,
        fontFamily: POLICE,
        fontSize: 30,
        letterSpacing: 7,
        textTransform: "uppercase",
        marginBottom: 26,
      }}
    >
      {children}
    </div>
  );
};

/** Texte revele ligne par ligne, chaque ligne montant derriere un masque. */
const Lignes: React.FC<{ texte: string; taille: number; retard?: number }> = ({
  texte,
  taille,
  retard = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <div style={{ textAlign: "center" }}>
      {texte.split("\n").map((ligne, i) => {
        const e = entree(frame, fps, retard + i * 5);
        return (
          <div key={i} style={{ overflow: "hidden", padding: "0 2px" }}>
            <div
              style={{
                transform: `translateY(${interpolate(e, [0, 1], [taille * 0.95, 0])}px)`,
                opacity: interpolate(e, [0, 0.35, 1], [0, 1, 1]),
                color: COULEURS.encre,
                fontFamily: POLICE,
                fontSize: taille,
                lineHeight: 1.03,
                textTransform: "uppercase",
                textShadow: "0 10px 40px rgba(0,0,0,.9)",
              }}
            >
              {ligne}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* 1. Phrase */

export const BeatStatement: React.FC<{ beat: Beat }> = ({ beat }) => {
  const texte = beat.text || "";
  const longueur = Math.max(...texte.split("\n").map((l) => l.length), 1);
  const taille = longueur > 22 ? 78 : longueur > 15 ? 94 : 112;
  return (
    <>
      {beat.label ? <Etiquette>{beat.label}</Etiquette> : null}
      <Lignes texte={texte} taille={taille} />
    </>
  );
};

/* ------------------------------------------------------------------ */
/* 2. Chiffre : il compte, ou il se transforme (12 OZ -> 6 OZ) */

export const BeatNumber: React.FC<{ beat: Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const d = beat.durationInFrames;
  const cible = beat.to || beat.value || "";
  const bascule = Math.round(d * 0.42);
  const transforme = Boolean(beat.from);

  const avance = interpolate(frame, [6, Math.round(d * 0.46)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const e = entree(frame, fps, 2);

  // Mode transformation : l'ancienne valeur monte et sort, la nouvelle arrive.
  const t = interpolate(frame, [bascule, bascule + 11], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const styleChiffre: React.CSSProperties = {
    color: COULEURS.encre,
    fontFamily: POLICE,
    fontSize: 184,
    lineHeight: 1,
    width: "100%",
    textAlign: "center",
    textShadow: "0 14px 50px rgba(0,0,0,.9)",
    fontVariantNumeric: "tabular-nums",
  };

  return (
    <>
      {beat.label ? <Etiquette>{beat.label}</Etiquette> : null}

      {transforme ? (
        <div style={{ height: 196, position: "relative", width: "100%", marginTop: 6 }}>
          <div
            style={{
              position: "absolute",
              inset: 0,
              opacity: 1 - t,
              transform: `translateY(${-t * 90}px)`,
              ...styleChiffre,
              color: COULEURS.sourdine,
            }}
          >
            {beat.from}
          </div>
          <div
            style={{
              position: "absolute",
              inset: 0,
              opacity: t,
              transform: `translateY(${(1 - t) * 90}px)`,
              ...styleChiffre,
              color: COULEURS.accent,
            }}
          >
            {cible}
          </div>
        </div>
      ) : (
        <div style={{ ...styleChiffre, opacity: e, color: COULEURS.accent }}>
          {compter(cible, avance)}
        </div>
      )}

      {beat.note ? (
        <div
          style={{
            marginTop: 30,
            opacity: interpolate(frame, [bascule + 6, bascule + 20], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
            color: COULEURS.encre,
            fontFamily: POLICE,
            fontSize: 56,
            letterSpacing: 2,
            textTransform: "uppercase",
            textAlign: "center",
            textShadow: "0 8px 30px rgba(0,0,0,.9)",
          }}
        >
          {beat.note}
        </div>
      ) : null}
    </>
  );
};

/* ------------------------------------------------------------------ */
/* 3. Comparaison : deux colonnes, un trait entre elles */

const Colonne: React.FC<{
  titre: string;
  valeur: string;
  retard: number;
  accent?: boolean;
}> = ({ titre, valeur, retard, accent }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const e = entree(frame, fps, retard);
  const long = valeur.length > 7;
  return (
    <div style={{ flex: 1, textAlign: "center" }}>
      <div
        style={{
          opacity: e,
          color: COULEURS.sourdine,
          fontFamily: POLICE,
          fontSize: 28,
          letterSpacing: 5,
          textTransform: "uppercase",
          marginBottom: 20,
        }}
      >
        {titre}
      </div>
      <div
        style={{
          opacity: e,
          transform: `translateY(${interpolate(e, [0, 1], [28, 0])}px)`,
          color: accent ? COULEURS.accent : COULEURS.encre,
          fontFamily: POLICE,
          fontSize: long ? 70 : 104,
          lineHeight: 1,
          textTransform: "uppercase",
          textShadow: "0 10px 36px rgba(0,0,0,.9)",
        }}
      >
        {valeur}
      </div>
    </div>
  );
};

export const BeatCompare: React.FC<{ beat: Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const g = (beat as any).left || {};
  const d = (beat as any).right || {};
  const trait = entree(frame, fps, 8);
  return (
    <>
      {beat.label ? <Etiquette>{beat.label}</Etiquette> : null}
      <div style={{ display: "flex", alignItems: "center", width: "100%", gap: 20 }}>
        <Colonne titre={g.label || ""} valeur={g.value || ""} retard={4} />
        <div
          style={{
            width: 3,
            height: 190,
            background: `linear-gradient(180deg, transparent, ${COULEURS.accent}, transparent)`,
            transform: `scaleY(${trait})`,
            opacity: 0.85,
          }}
        />
        <Colonne titre={d.label || ""} valeur={d.value || ""} retard={14} accent />
      </div>
    </>
  );
};

/* ------------------------------------------------------------------ */
/* 4. Liste : les elements arrivent un par un */

export const BeatList: React.FC<{ beat: Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = beat.items || [];
  const pas = Math.max(Math.round(beat.durationInFrames / (items.length + 3)), 9);
  return (
    <>
      {beat.label ? <Etiquette>{beat.label}</Etiquette> : null}
      <div style={{ width: "100%" }}>
        {items.map((it, i) => {
          const e = entree(frame, fps, 6 + i * pas);
          return (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 26,
                opacity: e,
                transform: `translateX(${interpolate(e, [0, 1], [-50, 0])}px)`,
                padding: "20px 0",
                borderBottom:
                  i < items.length - 1 ? "2px solid rgba(246,241,231,.14)" : "none",
              }}
            >
              <div
                style={{
                  color: COULEURS.accent,
                  fontFamily: POLICE,
                  fontSize: 34,
                  width: 60,
                  opacity: 0.9,
                }}
              >
                {String(i + 1).padStart(2, "0")}
              </div>
              <div
                style={{
                  color: COULEURS.encre,
                  fontFamily: POLICE,
                  fontSize: 66,
                  lineHeight: 1.05,
                  textTransform: "uppercase",
                  textShadow: "0 8px 30px rgba(0,0,0,.9)",
                }}
              >
                {it}
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
};

/* ------------------------------------------------------------------ */

export const ContenuBeat: React.FC<{ beat: Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const o = sortie(frame, beat.durationInFrames);
  const corps =
    beat.kind === "number" ? <BeatNumber beat={beat} />
    : beat.kind === "compare" ? <BeatCompare beat={beat} />
    : beat.kind === "list" ? <BeatList beat={beat} />
    : <BeatStatement beat={beat} />;

  return (
    <AbsoluteFill
      style={{
        opacity: o,
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "column",
        paddingTop: SAFE.haut,
        paddingBottom: SAFE.bas,
        paddingLeft: SAFE.cote,
        paddingRight: SAFE.cote,
      }}
    >
      {corps}
    </AbsoluteFill>
  );
};
