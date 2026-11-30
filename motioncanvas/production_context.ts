type JsonModule = {default?: unknown};

const episodeId = import.meta.env.VITE_VEBAY_EPISODE_ID;
if (!episodeId) {
  throw new Error('VITE_VEBAY_EPISODE_ID is required for a production render');
}

const packageModules = import.meta.glob('../episodes/*/motioncanvas_package.json', {eager: true}) as Record<string, JsonModule>;
const audioModules = import.meta.glob('../episodes/*/audio/final_mix.wav', {
  eager: true,
  query: '?url',
  import: 'default',
}) as Record<string, string>;
const backgroundModules = import.meta.glob('../episodes/*/renders/blender_master.mp4', {
  eager: true,
  query: '?url',
  import: 'default',
}) as Record<string, string>;

function select<T>(items: Record<string, T>, suffix: string): T {
  const marker = `/episodes/${episodeId}/${suffix}`.replaceAll('\\', '/');
  const match = Object.entries(items).find(([path]) => path.replaceAll('\\', '/').endsWith(marker));
  if (!match) throw new Error(`missing production asset: episodes/${episodeId}/${suffix}`);
  return match[1];
}

const module = select(packageModules, 'motioncanvas_package.json');
export const productionPackage = (module.default ?? module) as any;
export const productionAudio = select(audioModules, 'audio/final_mix.wav');
export const productionBackground = select(backgroundModules, 'renders/blender_master.mp4');

