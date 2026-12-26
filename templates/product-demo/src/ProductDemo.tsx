import { AbsoluteFill, Series, Audio, staticFile, Sequence, getStaticFiles } from 'remotion';
import { ThemeProvider, defaultTheme } from './config/theme';
import { demoConfig, videoConfig, calculateTotalFrames } from './config/demo-config';
import { AnimatedBackground, Vignette, LogoWatermark, NarratorPiP } from './components/core';
import { Captions, captionsFor } from '../../../lib/components';
import {
  TitleSlide,
  ProblemSlide,
  SolutionSlide,
  DemoSlide,
  StatsSlide,
  CTASlide,
} from './components/slides';
import type {
  TitleContent,
  ProblemContent,
  SolutionContent,
  DemoContent,
  StatsContent,
  CTAContent,
} from './config/types';

export const ProductDemo: React.FC = () => {
  const { fps } = videoConfig;
  const totalFrames = calculateTotalFrames(demoConfig, fps);
  const { enabled: captionsEnabled = true, ...captionStyle } = demoConfig.captions ?? {};

  // Narration a scene at a time: a scene's audioFile plays inside its own sequence, so the words stay with the
  // picture when a line is voiced again. With any of those present, the single voiceoverFile is not played.
  const staticFiles = getStaticFiles();
  const audioExists = (path: string | undefined) => Boolean(path) && staticFiles.some((f) => f.name === `audio/${path}`);
  const hasPerSceneAudio = demoConfig.scenes.some((scene) => audioExists(scene.audioFile));
  const sceneLead = demoConfig.audio?.sceneLeadFrames ?? 12;
  // A file the config names but public/ does not hold is left out, so a fresh copy of the template renders
  // (silent) before any audio is made instead of failing on a 404.
  const inPublic = (path: string | undefined) => Boolean(path) && staticFiles.some((f) => f.name === path);
  const playVoiceover = inPublic(demoConfig.audio?.voiceoverFile) && !hasPerSceneAudio;
  const playMusic = inPublic(demoConfig.audio?.backgroundMusicFile);

  // Calculate scene frame offsets for narrator timing
  let currentFrame = 0;
  const sceneOffsets = demoConfig.scenes.map((scene) => {
    const offset = currentFrame;
    currentFrame += Math.round(scene.durationSeconds * fps);
    return offset;
  });

  return (
    <ThemeProvider theme={defaultTheme}>
      <AbsoluteFill
        style={{
          backgroundColor: defaultTheme.colors.bgLight,
          fontFamily: defaultTheme.fonts.primary,
        }}
      >
        <AnimatedBackground />

        {/* Background Music */}
        {playMusic && demoConfig.audio?.backgroundMusicFile && (
          <Audio
            src={staticFile(demoConfig.audio.backgroundMusicFile)}
            volume={demoConfig.audio.backgroundMusicVolume || 0.12}
            startFrom={0}
          />
        )}

        {/* Voiceover */}
        {playVoiceover && demoConfig.audio?.voiceoverFile && (
          <Sequence from={demoConfig.audio.voiceoverStartFrame || 0}>
            <Audio
              src={staticFile(demoConfig.audio.voiceoverFile)}
              volume={1}
            />
          </Sequence>
        )}

        {/* Narrator PiP */}
        {demoConfig.narrator?.enabled && (
          <Sequence from={demoConfig.narrator.startFrame || demoConfig.audio?.voiceoverStartFrame || 0}>
            <NarratorPiP
              config={demoConfig.narrator}
              totalFrames={totalFrames - (demoConfig.narrator.startFrame || 0)}
            />
          </Sequence>
        )}

        {/* Professional overlays */}
        <Vignette />
        {demoConfig.product.logo && (
          <LogoWatermark
            logoSrc={demoConfig.product.logo}
            label={demoConfig.product.name}
            fadeInFrame={demoConfig.scenes[0].durationSeconds * fps}
          />
        )}

        {/* Scenes */}
        <Series>
          {demoConfig.scenes.map((scene, i) => {
            const durationInFrames = Math.round(scene.durationSeconds * fps);

            return (
              <Series.Sequence key={i} durationInFrames={durationInFrames}>
                {scene.type === 'title' && (
                  <TitleSlide content={scene.content as TitleContent} />
                )}
                {scene.type === 'problem' && (
                  <ProblemSlide content={scene.content as ProblemContent} />
                )}
                {scene.type === 'solution' && (
                  <SolutionSlide content={scene.content as SolutionContent} />
                )}
                {scene.type === 'demo' && (
                  <DemoSlide content={scene.content as DemoContent} />
                )}
                {scene.type === 'stats' && (
                  <StatsSlide content={scene.content as StatsContent} />
                )}
                {scene.type === 'cta' && (
                  <CTASlide
                    content={scene.content as CTAContent}
                    logoSrc={demoConfig.product.logo}
                  />
                )}
                {/* The scene's own narration, and its captions over the slide */}
                {audioExists(scene.audioFile) && (
                  <Sequence from={sceneLead}>
                    <Audio src={staticFile(`audio/${scene.audioFile}`)} />
                    {captionsEnabled && (
                      <Captions
                        src={captionsFor(`audio/${scene.audioFile}`)}
                        fontFamily={defaultTheme.fonts.primary}
                        highlightColor={defaultTheme.colors.primary}
                        {...captionStyle}
                      />
                    )}
                  </Sequence>
                )}
              </Series.Sequence>
            );
          })}
        </Series>

        {/* Burned captions for the voiceover (renders nothing until its .captions.json exists) */}
        {captionsEnabled && playVoiceover && demoConfig.audio?.voiceoverFile && (
          <Sequence from={demoConfig.audio.voiceoverStartFrame || 0}>
            <Captions
              src={captionsFor(demoConfig.audio.voiceoverFile)}
              fontFamily={defaultTheme.fonts.primary}
              highlightColor={defaultTheme.colors.primary}
              {...captionStyle}
            />
          </Sequence>
        )}
      </AbsoluteFill>
    </ThemeProvider>
  );
};
