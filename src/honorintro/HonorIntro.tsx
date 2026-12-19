import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, Easing } from "remotion";

// Intro épica de «La voz de Teo» (canal Honor de Soldado), va entre la escena 01 y la 02.
// Todo hecho con código: letras 3D flotantes, brasas, barrido de luz, cartel de suscribirse.
export const HONOR_INTRO_FRAMES = 288; // 12 s a 24 fps

const GOLD = "linear-gradient(180deg,#fff6d8 0%,#f3d27a 28%,#b98a2e 55%,#f7e2a1 72%,#8a6420 100%)";
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

const rnd = (i: number, s: number) => {
  const x = Math.sin(i * 127.1 + s * 311.7) * 43758.5453;
  return x - Math.floor(x);
};

const Embers: React.FC<{ frame: number }> = ({ frame }) => {
  const items = Array.from({ length: 70 }, (_, i) => i);
  return (
    <AbsoluteFill>
      {items.map((i) => {
        const speed = 0.6 + rnd(i, 1) * 1.6;
        const x = rnd(i, 2) * 1280 + Math.sin((frame + i * 13) / 22) * 18;
        const y = 760 - ((frame * speed + rnd(i, 3) * 900) % 900);
        const size = 2 + rnd(i, 4) * 5;
        const blur = rnd(i, 5) > 0.7 ? 3 : 0;
        const op = 0.35 + 0.65 * Math.abs(Math.sin((frame + i * 7) / 9));
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y, width: size, height: size, borderRadius: "50%",
            background: "#ffb347", boxShadow: "0 0 10px 3px rgba(255,140,40,0.8)", opacity: op * 0.8, filter: `blur(${blur}px)` }} />
        );
      })}
    </AbsoluteFill>
  );
};

// Una palabra con letras que llegan desde el fondo en 3D y quedan flotando.
const Word3D: React.FC<{ text: string; start: number; size: number; spacing: number; stagger: number; sweepAt?: number }> = ({ text, start, size, spacing, stagger, sweepAt }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const letters = text.split("");
  return (
    <div style={{ display: "flex", justifyContent: "center", transformStyle: "preserve-3d" }}>
      {letters.map((ch, i) => {
        const f = frame - start - i * stagger;
        const s = spring({ frame: f, fps, config: { damping: 14, stiffness: 70, mass: 1.1 } });
        const z = interpolate(s, [0, 1], [-1800, 0]);
        const ry = interpolate(s, [0, 1], [i % 2 ? 95 : -95, 0]);
        const rx = interpolate(s, [0, 1], [40, 0]);
        const op = interpolate(f, [0, 6], [0, 1], clamp);
        const floatY = Math.sin((frame + i * 11) / 14) * 6 * s;
        const floatR = Math.sin((frame + i * 17) / 19) * 4 * s;
        const sweep = sweepAt === undefined ? -1 : interpolate(frame, [sweepAt + i * 2, sweepAt + 14 + i * 2], [0, 1], clamp);
        const glow = sweep > 0 && sweep < 1 ? Math.sin(sweep * Math.PI) : 0;
        return (
          <span key={i} style={{
            display: "inline-block", width: ch === " " ? size * 0.35 : undefined, margin: `0 ${spacing}px`,
            fontFamily: "'Cinzel', 'Trajan Pro', 'Times New Roman', serif", fontWeight: 900, fontSize: size, lineHeight: 1,
            background: GOLD, WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent",
            transform: `translateZ(${z}px) translateY(${floatY}px) rotateY(${ry + floatR}deg) rotateX(${rx}deg)`,
            opacity: op,
            textShadow: "none", filter: `drop-shadow(0 0 ${8 + glow * 40}px rgba(255,210,120,${0.25 + glow * 0.7}))`,
          }}>{ch === " " ? "\u00a0" : ch}</span>
        );
      })}
    </div>
  );
};

const Subscribe: React.FC<{ start: number }> = ({ start }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const f = frame - start;
  const inS = spring({ frame: f, fps, config: { damping: 12, stiffness: 90 } });
  const clicked = f > 34;
  const press = interpolate(f, [30, 34, 38], [1, 0.9, 1], clamp);
  const bell = clicked ? Math.sin((f - 34) / 2) * interpolate(f, [34, 60], [22, 0], clamp) : 0;
  const out = interpolate(f, [62, 72], [1, 0], clamp);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 70, display: "flex", justifyContent: "center",
      transform: `translateY(${interpolate(inS, [0, 1], [180, 0])}px)`, opacity: Math.min(inS, out) }}>
      <div style={{ position: "relative", display: "flex", alignItems: "center", gap: 18, padding: "14px 18px 14px 14px",
        background: "rgba(10,10,12,0.82)", border: "1px solid rgba(243,210,122,0.5)", borderRadius: 18,
        boxShadow: "0 18px 50px rgba(0,0,0,0.7)" }}>
        <div style={{ width: 58, height: 58, borderRadius: "50%", background: GOLD, display: "flex", alignItems: "center", justifyContent: "center",
          fontFamily: "'Cinzel', serif", fontWeight: 900, fontSize: 22, color: "#2a1c06" }}>HS</div>
        <div style={{ fontFamily: "Arial, Helvetica, sans-serif", color: "#fff" }}>
          <div style={{ fontWeight: 800, fontSize: 24 }}>Honor de Soldado</div>
          <div style={{ fontSize: 16, color: "#cfcfcf" }}>Películas completas, cada semana</div>
        </div>
        <div style={{ transform: `scale(${press})`, padding: "14px 26px", borderRadius: 30, fontFamily: "Arial, Helvetica, sans-serif",
          fontWeight: 800, fontSize: 22, letterSpacing: 1, color: clicked ? "#e6e6e6" : "#fff",
          background: clicked ? "#3a3a3a" : "#e10600", boxShadow: clicked ? "none" : "0 0 24px rgba(225,6,0,0.6)" }}>
          {clicked ? "SUSCRITO" : "SUSCRÍBETE"}
        </div>
        <div style={{ fontSize: 34, transform: `rotate(${bell}deg)`, transformOrigin: "50% 10%", filter: clicked ? "drop-shadow(0 0 8px #ffd36b)" : "none" }}>
          <svg width="34" height="38" viewBox="0 0 24 26"><path d="M12 2a1.6 1.6 0 0 1 1.6 1.6v.6A7 7 0 0 1 19 11v5l2 3H3l2-3v-5a7 7 0 0 1 5.4-6.8v-.6A1.6 1.6 0 0 1 12 2z" fill={clicked ? "#ffd36b" : "#fff"} /><circle cx="12" cy="22.5" r="2.4" fill={clicked ? "#ffd36b" : "#fff"} /></svg>
        </div>
      </div>
    </div>
  );
};

export const HonorIntro: React.FC = () => {
  const frame = useCurrentFrame();
  // transición de entrada: destello cálido que se apaga en negro
  const flash = interpolate(frame, [0, 3, 14], [0, 0.7, 0], clamp);
  // cámara: deriva lenta en 3D de toda la escena
  const camRY = interpolate(frame, [0, 288], [-8, 6]);
  const camRX = interpolate(frame, [0, 288], [6, -3]);
  const camZ = interpolate(frame, [0, 288], [-120, 60]);
  // bloques de texto
  const presOut = interpolate(frame, [104, 118], [1, 0], clamp);
  const titleIn = frame >= 112;
  const ribbon = interpolate(frame, [150, 176], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const tagOp = interpolate(frame, [168, 186], [0, 1], clamp) * interpolate(frame, [262, 278], [1, 0], clamp);
  const titleOut = interpolate(frame, [266, 284], [1, 0], clamp);
  const endBlack = interpolate(frame, [276, 288], [0, 1], clamp);
  const fogShift = (frame * 0.8) % 1280;
  return (
    <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 55%, #1c140b 0%, #070604 60%, #000 100%)", overflow: "hidden" }}>
      {/* niebla */}
      <AbsoluteFill style={{ opacity: 0.35, background: `radial-gradient(ellipse 60% 25% at ${30 + Math.sin(frame / 40) * 10}% 70%, rgba(180,140,90,0.35), transparent 70%)`, transform: `translateX(${-fogShift * 0.05}px)` }} />
      <Embers frame={frame} />
      <AbsoluteFill style={{ perspective: 1100, perspectiveOrigin: "50% 45%" }}>
        <AbsoluteFill style={{ transformStyle: "preserve-3d", transform: `translateZ(${camZ}px) rotateY(${camRY}deg) rotateX(${camRX}deg)`,
          display: "flex", alignItems: "center", justifyContent: "center", flexDirection: "column" }}>
          {/* «Honor de Soldado presenta» */}
          {frame < 120 && (
            <div style={{ opacity: presOut, transformStyle: "preserve-3d", display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
              <Word3D text="HONOR DE SOLDADO" start={14} size={64} spacing={3} stagger={3} sweepAt={70} />
              <div style={{ opacity: interpolate(frame, [62, 78], [0, 1], clamp), fontFamily: "'Cinzel', 'Times New Roman', serif", letterSpacing: 18,
                fontSize: 22, color: "#d9c08a", textShadow: "0 0 12px rgba(255,200,120,0.5)" }}>PRESENTA</div>
            </div>
          )}
          {/* título de la película */}
          {titleIn && (
            <div style={{ opacity: titleOut, transformStyle: "preserve-3d", display: "flex", flexDirection: "column", alignItems: "center", gap: 10, marginTop: -120 }}>
              <div style={{ opacity: interpolate(frame, [116, 130], [0, 1], clamp), fontFamily: "'Cinzel', 'Times New Roman', serif", letterSpacing: 12,
                fontSize: 26, color: "#e9d6a6" }}>UNA PELÍCULA ORIGINAL</div>
              <Word3D text="LA VOZ" start={120} size={150} spacing={6} stagger={4} sweepAt={196} />
              <Word3D text="DE TEO" start={134} size={150} spacing={6} stagger={4} sweepAt={206} />
              {/* listón tricolor como el de la medalla */}
              <div style={{ display: "flex", width: 620 * ribbon, height: 8, marginTop: 14, boxShadow: "0 0 18px rgba(255,220,150,0.4)" }}>
                <div style={{ flex: 1, background: "#0b6b3a" }} /><div style={{ flex: 1, background: "#f4f1e8" }} /><div style={{ flex: 1, background: "#b3121f" }} />
              </div>
              <div style={{ opacity: tagOp, marginTop: 14, fontFamily: "Georgia, 'Times New Roman', serif", fontStyle: "italic", fontSize: 30, color: "#f1e4c2",
                textShadow: "0 3px 10px #000" }}>Un niño que no hablaba. Una sola palabra lo cambió todo.</div>
            </div>
          )}
        </AbsoluteFill>
      </AbsoluteFill>
      <Subscribe start={196} />
      {/* viñeta y franjas de cine */}
      <AbsoluteFill style={{ boxShadow: "inset 0 0 220px 60px #000", pointerEvents: "none" }} />
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 56, background: "#000" }} />
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 56, background: "#000" }} />
      <AbsoluteFill style={{ background: "#c98a2e", opacity: flash }} />
      <AbsoluteFill style={{ background: "#000", opacity: endBlack }} />
      {/* sonido */}
      <Audio src={staticFile("sfx/cp_whoosh.wav")} volume={0.9} />
      <Audio src={staticFile("sfx/cp_music.wav")} volume={(f) => interpolate(f, [0, 24, 250, 288], [0, 0.55, 0.55, 0], clamp)} />
      <Sfx at={20} src="sfx/cp_riser.wav" vol={0.7} />
      <Sfx at={118} src="sfx/cp_boom.wav" vol={1} />
      <Sfx at={134} src="sfx/deep-cinematic-impact-1.mp3" vol={0.9} />
      <Sfx at={196} src="sfx/whoosh.mp3" vol={0.6} />
      <Sfx at={230} src="sfx/floraphonic-casual-click-pop-ui-2-262119.mp3" vol={0.8} />
      <Sfx at={272} src="sfx/cp_whoosh.wav" vol={0.7} />
    </AbsoluteFill>
  );
};

const Sfx: React.FC<{ at: number; src: string; vol: number }> = ({ at, src, vol }) => (
  <Sequence from={at} layout="none"><Audio src={staticFile(src)} volume={vol} /></Sequence>
);
