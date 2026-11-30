import {Node, Rect, Txt, Video, makeScene2D} from '@motion-canvas/2d';
import {createSignal, linear} from '@motion-canvas/core';
import {productionBackground, productionPackage as pkg} from '../production_context';
import { ProductionScenePackageV41 } from '../contract/ProductionScenePackage';

const scenePackage = pkg as unknown as ProductionScenePackageV41;

/**
 * Final compositor only. Blender Master owns characters, acting, world, camera,
 * lighting, depth and occlusion. Motion Canvas owns restrained graphics, audio,
 * transitions and final export; it must not re-create screen-space actors.
 */
export default makeScene2D(function* (view) {
  const timeSignal = createSignal(0);
  view.add(<Video src={productionBackground} width={1920} height={1080} play />);

  // Restrained, package-driven location card. Full narration stays in audio;
  // production releases do not burn long dialogue subtitles into the image.
  view.add(
    <Node
      x={-690}
      y={-410}
      opacity={() => {
        const t = timeSignal();
        if (t < .35) return t / .35;
        if (t < 2.9) return 1;
        if (t < 3.4) return 1 - (t - 2.9) / .5;
        return 0;
      }}
    >
      <Rect
        width={460}
        height={116}
        fill={'rgba(16, 15, 14, 0.72)'}
        radius={4}
        stroke={'#B89A68'}
        lineWidth={2}
      />
      <Txt
        text={scenePackage.scene_world.canonical_name.toUpperCase()}
        y={-20}
        fontFamily={'Segoe UI, sans-serif'}
        fontSize={30}
        fontWeight={700}
        fill={'#F7F3EA'}
      />
      <Txt
        text={scenePackage.scene_world.historical_era}
        y={25}
        fontFamily={'Segoe UI, sans-serif'}
        fontSize={21}
        fontWeight={500}
        letterSpacing={3}
        fill={'#D8C49F'}
      />
    </Node>
  );

  // Execute any episode package as contiguous declared shot ranges.
  for (const shot of scenePackage.shots) {
    const duration = shot.time_range[1] - shot.time_range[0];
    yield* timeSignal(shot.time_range[1], duration, linear);
  }
});
