import React from "react";
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import data from "./data.json";

type Shot = {
  id: number; t0: number; t1: number; scene: string; camera?: string; speaker?: string; text?: string; line_id?: string;
};

const sceneBg: Record<string, [string, string]> = {
  street_night: ["#0b1630", "#1a2a52"],
  office_wide: ["#1a1a24", "#3a2f28"],
  hotel_suite_interior: ["#20161d", "#4a2f2f"],
  hotel_suite_closeup: ["#251818", "#5a3530"],
  top_down_table: ["#1e1b16", "#4a3a28"],
  map_dotted_route: ["#0b1a33", "#163a5a"],
  black_chapter_card: ["#000000", "#111111"],
  polaroid_ending: ["#141018", "#2b2430"],
};

const camScale = (camera: string | undefined, p: number) => {
  switch (camera) {
    case "push_in": return 1 + 0.06 * p;
    case "pull_back": return 1.08 - 0.08 * p;
    case "zoom_punch": return 1 + 0.12 * Math.sin(p * Math.PI);
    case "orbit": return 1 + 0.05 * p;
    default: return 1 + 0.03 * p;
  }
};

const ShotView: React.FC<{ shot: Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame;
  const dur = Math.max(1, (shot.t1 - shot.t0) * fps);
  const p = Math.min(1, Math.max(0, local / dur));
  const [c1, c2] = sceneBg[shot.scene] || ["#111", "#333"];
  const scale = camScale(shot.camera, p);
  const tx = shot.camera === "pan_right" ? -30 * p : shot.camera === "pan_left" ? 30 * p : 0;
  const ty = 0;
  const opacity = interpolate(local, [0, 10, dur - 10, dur], [0, 1, 1, 0.9], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const isCard = shot.scene === "black_chapter_card";
  const isPolaroid = shot.scene === "polaroid_ending";

  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, ${c1}, ${c2})`, color: "#fff6dc", fontFamily: "Arial" }}>
      <AbsoluteFill style={{ transform: `scale(${scale}) translate(${tx}px, ${ty}px)`, opacity }}>
        {shot.scene === "map_dotted_route" && (
          <AbsoluteFill>
            <div style={{ position: "absolute", inset: 0, opacity: 0.25, backgroundImage: "linear-gradient(#6fa 1px, transparent 1px), linear-gradient(90deg,#6fa 1px, transparent 1px)", backgroundSize: "120px 120px" }} />
            <div style={{ position: "absolute", left: 220, top: 320, width: 520, height: 300, background: "#2e5a3a", borderRadius: "45% 55% 50% 50%", opacity: 0.9 }} />
            <div style={{ position: "absolute", left: 760, top: 360, width: 640, height: 360, background: "#315f3d", borderRadius: "50%", opacity: 0.9 }} />
            <div style={{ position: "absolute", left: 420, top: 520, width: 1080, height: 8, background: "#ffcc70", boxShadow: "0 0 20px #ffcc70" }} />
          </AbsoluteFill>
        )}

        <div style={{ position: "absolute", inset: 0, display: "flex", justifyContent: "center", alignItems: isCard ? "center" : "flex-end", padding: isCard ? 100 : 90 }}>
          <div style={{ maxWidth: 1400, textAlign: "center", background: isCard ? "transparent" : "rgba(0,0,0,0.25)", padding: isCard ? 0 : "22px 30px", borderRadius: 16 }}>
            <div style={{ fontSize: isCard ? 96 : isPolaroid ? 58 : 52, fontWeight: 700, lineHeight: 1.25, letterSpacing: isCard ? 2 : 0 }}>
              {shot.text}
            </div>
            {!isCard && shot.speaker && shot.speaker !== "NARRATOR" && (
              <div style={{ marginTop: 18, fontSize: 30, color: "#f2c14e" }}>{shot.speaker}</div>
            )}
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const StoryforgeComposition: React.FC = () => {
  const { fps } = useVideoConfig();
  const shots = data.shots as Shot[];
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      {shots.map((shot) => {
        const from = Math.round(shot.t0 * fps);
        const durationInFrames = Math.max(1, Math.round((shot.t1 - shot.t0) * fps));
        return (
          <Sequence key={shot.id} from={from} durationInFrames={durationInFrames}>
            <ShotView shot={shot} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
