import {makeProject} from '@motion-canvas/core';
import sequence from './scenes/odeonsplatz_sequence_v41?scene';
import {productionAudio} from './production_context';

export default makeProject({
  scenes: [sequence],
  audio: productionAudio,
});

