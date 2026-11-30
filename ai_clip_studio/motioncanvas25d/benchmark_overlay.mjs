export function drawOverlay(ctx, time, width, height, amplitude = 0) {
  const cubic = x => x < .5 ? 4*x*x*x : 1-Math.pow(-2*x+2,3)/2;
  const back = x => 1+2.70158*Math.pow(x-1,3)+1.70158*Math.pow(x-1,2);
  const phase = time % 3.5;
  const shot = Math.floor(time / 3.5);
  const progress = Math.min(1, phase / 3.5);
  const portrait = height > width;
  const scale = portrait ? 1.42 : 1;
  const x = width*(portrait ? .37 + shot*.055 : .31 + shot*.105) + 55*cubic(Math.min(1,Math.max(0,(phase-1.6)/.7)));
  const y = height*(portrait ? .76 : .71) - 12*Math.sin(time*4)*amplitude;
  const squash = phase > 1.5 && phase < 2.1 ? 1-.11*Math.sin((phase-1.5)/.6*Math.PI) : 1;
  ctx.save();
  ctx.translate(x,y); ctx.scale(scale/squash,scale*squash);
  ctx.fillStyle='rgba(0,0,0,.32)'; ctx.beginPath(); ctx.ellipse(0,8,48,10,0,0,Math.PI*2); ctx.fill();
  ctx.strokeStyle='#111a24'; ctx.lineWidth=9; ctx.lineCap='round';
  const lean = phase < .8 ? -9*cubic(phase/.8) : phase > 2.4 ? 12*cubic((phase-2.4)/1.1) : 0;
  ctx.beginPath(); ctx.moveTo(lean,-95); ctx.lineTo(0,-48); ctx.moveTo(0,-48); ctx.lineTo(-31,0); ctx.moveTo(0,-48); ctx.lineTo(30,0);
  ctx.moveTo(lean,-89); ctx.lineTo(-48,-58); ctx.moveTo(lean,-89); ctx.lineTo(52,-113+22*Math.sin(phase*2)); ctx.stroke();
  ctx.fillStyle='#f8f4e9'; ctx.beginPath(); ctx.ellipse(lean,-156,49,51,0,0,Math.PI*2); ctx.fill(); ctx.stroke();
  ctx.fillStyle='#111a24'; ctx.beginPath(); ctx.arc(lean-14,-161,4,0,7); ctx.arc(lean+16,-161,4,0,7); ctx.fill();
  ctx.beginPath(); ctx.arc(lean,-147,8,0,Math.PI); ctx.stroke();
  ctx.restore();
  const itemX=width*(portrait ? .72 : .7), itemY=height*(portrait ? .58 : .54);
  const draw = cubic(Math.min(1,Math.max(0,(phase-.7)/.75)));
  ctx.strokeStyle='#ffe16d'; ctx.lineWidth=7; ctx.shadowColor='#ffcc37'; ctx.shadowBlur=20;
  ctx.beginPath(); ctx.moveTo(x+55,y-140); ctx.lineTo(x+55+(itemX-x-65)*draw,y-140+(itemY-y+140)*draw); ctx.stroke();
  ctx.shadowBlur=0;
  if(draw>.92){ctx.beginPath();ctx.arc(itemX,itemY,38+8*Math.sin(time*5),0,Math.PI*2);ctx.stroke();}
  if(phase>2.05){const cardScale=back(Math.min(1,(phase-2.05)/.5));ctx.save();ctx.translate(portrait?width*.5:itemX,itemY-(portrait?220:95));ctx.scale(cardScale,cardScale);ctx.fillStyle='#f9e7aa';ctx.fillRect(-135,-40,270,80);ctx.fillStyle='#172033';ctx.font='bold 32px sans-serif';ctx.textAlign='center';ctx.fillText(['NOTICE','PREPARE','CONTACT','REACTION'][shot%4],0,11);ctx.restore();}
  ctx.fillStyle='#f8f4e9';ctx.font='bold 30px sans-serif';ctx.fillText(`${Math.floor(progress*4)+1}/4`,width*.07,height*.12);
}
