import {mkdirSync, readFileSync, renameSync, rmSync, writeFileSync} from 'node:fs';
import path from 'node:path';
import {Resvg} from '@resvg/resvg-js';

const [source, target] = process.argv.slice(2);
if (!source || !target) throw new Error('usage: rasterize_flag.mjs input.svg output.png');
const png = new Resvg(readFileSync(source), {fitTo: {mode: 'width', value: 1024}}).render().asPng();
mkdirSync(path.dirname(target), {recursive: true});
const tmp = `${target}.${process.pid}.${Date.now()}.tmp`;
try {
  writeFileSync(tmp, png);
  renameSync(tmp, target);
} catch (err) {
  rmSync(tmp, {force: true});
  throw err;
}
