import React from 'react';
import {Composition} from 'remotion';
import {KhruChang, TOTAL} from './Video';

export const RemotionRoot: React.FC = () => (
  <Composition id="KhruChang" component={KhruChang} durationInFrames={TOTAL} fps={30} width={1920} height={1080} />
);
