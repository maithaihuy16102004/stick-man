import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const context={globalThis:{}};
vm.runInNewContext(readFileSync(new URL('../engine/cinematic_earth_web/route_motion.js',import.meta.url),'utf8'),context);
const {sample,sampleAngle}=context.globalThis.VebayRouteMotion;
const points=[{x:0},{x:10},{x:20}];
const lerp=(a,b,t)=>({x:a.x+(b.x-a.x)*t});

test('route head and visible line interpolate between samples',()=>{
  const halfway=sample(points,.25,lerp);
  assert.equal(halfway.head.x,5);
  assert.deepEqual(Array.from(halfway.visible,p=>p.x),[0,5]);
  assert.equal(sample(points,.75,lerp).head.x,15);
});

test('route endpoints remain exact',()=>{
  assert.equal(sample(points,0,lerp).head.x,0);
  assert.deepEqual(Array.from(sample(points,1,lerp).visible,p=>p.x),[0,10,20]);
});

test('vehicle heading turns smoothly across the angle seam',()=>{
  const angles=[Math.PI-.1,-Math.PI+.1];
  assert.ok(Math.abs(Math.abs(sampleAngle(angles,.5))-Math.PI)<.01);
});
