import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, spring, useVideoConfig } from "remotion";

type Props = { title: string; subtitle: string };

export const InkPuppetComposition: React.FC<Props> = ({ title, subtitle }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const opacity = interpolate(frame, [0, 30], [0, 1], { extrapolateRight: "clamp" });
  const scale = spring({ frame, fps, config: { damping: 200 } });
  const y = interpolate(frame, [0, 40], [40, 0], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b1020", color: "#fff6dc", justifyContent: "center", alignItems: "center", fontFamily: "Arial" }}>
      <div style={{ opacity, transform: `scale(${scale}) translateY(${y}px)`, textAlign: "center", padding: 80 }}>
        <div style={{ fontSize: 88, fontWeight: 700, marginBottom: 24 }}>{title}</div>
        <div style={{ fontSize: 42, color: "#f2c14e" }}>{subtitle}</div>
      </div>
    </AbsoluteFill>
  );
};
