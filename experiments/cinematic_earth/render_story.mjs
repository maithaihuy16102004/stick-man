import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';

const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(here,'..','..');
const cesiumRoot=path.join(root,'node_modules','cesium','Build','Cesium');
const nasaSource=path.join(here,'assets','nasa_svs_3615_earth_clouds_8192.jpg');
const worldSource=path.join(root,'library','maps','natural_earth','ne_10m_admin_0_countries.geojson');
const configPath=path.join(here,'story_config.json');
const config=JSON.parse(fs.readFileSync(configPath,'utf8'));
const world=JSON.parse(fs.readFileSync(worldSource,'utf8'));
const feature=world.features.find(item=>{const p=item.properties||{};return p.ADM0_A3===config.target.iso_a3||p.ADMIN===config.target.natural_earth_admin;});
if(!feature)throw new Error(`Natural Earth country not found: ${config.target.iso_a3}`);
const country=JSON.stringify({type:'FeatureCollection',name:config.target.name,features:[feature]});
const output=path.join(here,'output');
const frames=path.join(output,'story_frames');
const fps=60,seconds=8,frameCount=fps*seconds,width=720,height=1280;
fs.mkdirSync(frames,{recursive:true});
for(const name of fs.readdirSync(frames))if(name.endsWith('.png'))fs.rmSync(path.join(frames,name));
const mime=new Map([['.html','text/html; charset=utf-8'],['.js','text/javascript; charset=utf-8'],['.css','text/css; charset=utf-8'],['.json','application/json'],['.png','image/png'],['.jpg','image/jpeg'],['.jpeg','image/jpeg'],['.svg','image/svg+xml'],['.wasm','application/wasm'],['.ktx2','image/ktx2']]);
function safeFile(base,relative){const candidate=path.resolve(base,relative.replace(/^[/\\]+/,''));return candidate.startsWith(path.resolve(base)+path.sep)?candidate:null;}
const server=http.createServer((request,response)=>{
  const url=new URL(request.url,'http://127.0.0.1');
  if(url.pathname==='/story/config.json'){response.writeHead(200,{'Content-Type':'application/json'});response.end(JSON.stringify(config));return;}
  if(url.pathname==='/story/country.geojson'){response.writeHead(200,{'Content-Type':'application/geo+json'});response.end(country);return;}
  let file;
  if(url.pathname==='/nasa/earth.jpg')file=nasaSource;
  else if(url.pathname.startsWith('/cesium/'))file=safeFile(cesiumRoot,url.pathname.slice(8));
  else file=safeFile(here,url.pathname==='/'?'story.html':url.pathname);
  if(!file||!fs.existsSync(file)||fs.statSync(file).isDirectory()){response.writeHead(404);response.end('not found');return;}
  response.writeHead(200,{'Content-Type':mime.get(path.extname(file).toLowerCase())||'application/octet-stream','Cache-Control':'public,max-age=3600'});
  fs.createReadStream(file).pipe(response);
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const port=server.address().port;
const executablePath=['C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(fs.existsSync);
if(!executablePath)throw new Error('Chrome or Edge is required');
const started=Date.now();
const browser=await chromium.launch({headless:true,executablePath,args:['--ignore-gpu-blocklist','--enable-webgl','--enable-features=Vulkan','--disable-background-timer-throttling','--disable-renderer-backgrounding']});
let info;
try{
  const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1});
  const errors=[];page.on('console',message=>{if(message.type()==='error')errors.push(message.text());});page.on('pageerror',error=>errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/story.html`,{waitUntil:'load',timeout:60000});
  await page.waitForFunction(()=>window.__storyReady||window.__storyError,null,{timeout:60000});
  const bootError=await page.evaluate(()=>window.__storyError||null);if(bootError)throw new Error(bootError);
  info=await page.evaluate(()=>window.__storyInfo);
  for(let frame=0;frame<frameCount;frame+=1){
    await page.evaluate(([index,total])=>window.renderStoryFrame(index,total),[frame,frameCount]);
    await page.screenshot({path:path.join(frames,`frame_${String(frame).padStart(4,'0')}.png`)});
    if(frame===0||(frame+1)%48===0)process.stdout.write(`STORY_FRAME ${frame+1}/${frameCount}\n`);
  }
  if(errors.length)fs.writeFileSync(path.join(output,'story_browser_errors.json'),JSON.stringify(errors,null,2));
}finally{await browser.close();server.close();}
const video=path.join(output,'test_bc_globe_flyto_route_8s.mp4');
const encode=spawnSync('ffmpeg',['-y','-loglevel','error','-framerate',String(fps),'-i',path.join(frames,'frame_%04d.png'),'-c:v','libx264','-preset','medium','-crf','15','-pix_fmt','yuv420p','-r',String(fps),'-movflags','+faststart',video],{encoding:'utf8'});
if(encode.status!==0)throw new Error(`ffmpeg failed: ${encode.stderr}`);
const contact=path.join(output,'test_bc_globe_flyto_route_contact.jpg');
const sheet=spawnSync('ffmpeg',['-y','-loglevel','error','-i',video,'-vf','fps=1,scale=180:320,tile=8x1','-frames:v','1',contact],{encoding:'utf8'});
if(sheet.status!==0)throw new Error(`contact sheet failed: ${sheet.stderr}`);
const report={schema:'vebay.cinematic-earth-story-report.v1',status:'TECHNICAL_PASS_ART_REVIEW_REQUIRED',resolution:[width,height],fps,duration_seconds:seconds,frame_count:frameCount,
  sequence:['earth_rotation','geographic_fly_to','country_border_trace_once','country_fill_hold','flag_card','location_pins','route_trim_path','vehicle_path_follow'],config,
  geometry:{provider:'Natural Earth',path:path.relative(root,worldSource).replaceAll('\\','/'),iso_a3:config.target.iso_a3},browser:info,
  render_seconds:Number(((Date.now()-started)/1000).toFixed(2)),outputs:{video:path.relative(root,video).replaceAll('\\','/'),contact_sheet:path.relative(root,contact).replaceAll('\\','/')},
  policy:{episode_hardcoding:false,route_disclosure:config.route.fact_status,camera_reset_count:0,travel_animator_dependency:false}};
fs.writeFileSync(path.join(output,'test_bc_globe_flyto_route_report.json'),JSON.stringify(report,null,2));
process.stdout.write(`${video}\n`);
