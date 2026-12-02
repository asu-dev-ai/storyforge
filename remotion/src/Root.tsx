import { Composition } from "remotion";
import { InkPuppetComposition } from "./Composition";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="InkPuppet"
        component={InkPuppetComposition}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{
          title: "Eighteen Men, One World",
          subtitle: "A scripted Remotion template"
        }}
      />
    </>
  );
};
