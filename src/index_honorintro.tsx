import React from "react";
import { registerRoot, Composition } from "remotion";
import { HonorIntro, HONOR_INTRO_FRAMES } from "./honorintro/HonorIntro";

const RootHonorIntro: React.FC = () => (
  <Composition id="HonorIntro" component={HonorIntro} durationInFrames={HONOR_INTRO_FRAMES} fps={24} width={1280} height={720} />
);
registerRoot(RootHonorIntro);
