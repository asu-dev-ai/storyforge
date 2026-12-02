import { Composition } from "remotion";
import { StoryforgeComposition } from "./Composition";
import data from "./data.json";

export const RemotionRoot: React.FC = () => {
  const fps = data.fps || 30;
  const last = data.shots[data.shots.length - 1];
  const durationInFrames = Math.max(30, Math.ceil((last?.t1 || 10) * fps));
  return (
    <>
      <Composition
        id="Storyforge"
        component={StoryforgeComposition}
        durationInFrames={durationInFrames}
        fps={fps}
        width={data.width || 1920}
        height={data.height || 1080}
        defaultProps={{}}
      />
    </>
  );
};
