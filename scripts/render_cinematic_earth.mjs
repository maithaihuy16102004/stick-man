import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const MIME_TYPES=new Map([
  ['.html','text/html; charset=utf-8'],
  ['.js','text/javascript; charset=utf-8'],
  ['.css','text/css; charset=utf-8'],
  ['.json','application/json'],
  ['.png','image/png'],
  ['.jpg','image/jpeg'],
  ['.jpeg','image/jpeg'],
  ['.svg','image/svg+xml'],
  ['.ttf','font/ttf'],
  ['.wasm','application/wasm'],
  ['.ktx2','image/ktx2'],
]);

export function parseCliArgs(argv){
  const out={};
  for(let i=0;i<argv.length;i+=1){
    const value=argv[i];
    if(value&&value.startsWith('--'))out[value.slice(2)]=argv[i+1];
  }
  return out;
}

export function envInt(name,fallback,minVal,maxVal,env=process.env){
  const raw=env[name];
  if(raw===undefined||raw==='')return fallback;
  const parsed=Number(raw);
  if(!Number.isFinite(parsed))return fallback;
  return Math.max(minVal,Math.min(maxVal,Math.floor(parsed)));
}

export function buildChromeArgs(platform=process.platform,env=process.env){
  const args=[
    '--ignore-gpu-blocklist',
    '--enable-webgl',
    '--enable-gpu-rasterization',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
  ];
  if(platform==='win32'){
    args.push('--use-angle=d3d11','--force_high_performance_gpu');
  }else if(platform==='linux'){
    args.push('--enable-features=Vulkan','--disable-dev-shm-usage');
  }else if(platform==='darwin'){
    args.push('--force_high_performance_gpu');
  }
  if(env.VEBAY_CHROMIUM_NO_SANDBOX==='1'){
    args.push('--no-sandbox','--disable-setuid-sandbox');
  }
  return args;
}

export function splitContiguousShards(items,maxWorkers,minShardSize=24){
  if(!Array.isArray(items)||items.length===0)return [];
  const cap=Math.max(1,Math.floor(Number(maxWorkers)||1));
  const minSize=Math.max(1,Math.floor(Number(minShardSize)||1));
  if(items.length<minSize*1.5||cap<=1)return [items.slice()];
  const count=Math.min(cap,Math.max(1,Math.floor(items.length/minSize)),items.length);
  const shards=[];
  const base=Math.floor(items.length/count);
  const rem=items.length%count;
  let offset=0;
  for(let idx=0;idx<count;idx+=1){
    const size=base+(idx<rem?1:0);
    shards.push(items.slice(offset,offset+size));
    offset+=size;
  }
  return shards;
}

export function safeFile(base,relative){
  const baseResolved=path.resolve(base);
  const cleaned=String(relative||'').replace(/^[/\\]+/,'');
  const resolved=path.resolve(baseResolved,cleaned);
  if(!resolved.startsWith(baseResolved+path.sep))return null;
  if(!fs.existsSync(baseResolved))return resolved;
  try{
    const realBase=fs.realpathSync(baseResolved);
    const basePrefix=realBase.endsWith(path.sep)?realBase:realBase+path.sep;
    let probePath=resolved;
    while(!fs.existsSync(probePath)){
      const parent=path.dirname(probePath);
      if(parent===probePath)return null;
      probePath=parent;
    }
    const realTarget=fs.realpathSync(probePath);
    if(realTarget!==realBase&&!realTarget.startsWith(basePrefix))return null;
    return probePath===resolved?realTarget:resolved;
  }catch{
    return null;
  }
}

export function resolveBrowserExecutable(env=process.env,existsFn=fs.existsSync){
  const envCandidates=[
    env.CHROME_EXECUTABLE,
    env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    env.PUPPETEER_EXECUTABLE_PATH,
  ].filter(Boolean);
  const pathDirs=(env.PATH||'').split(path.delimiter).filter(Boolean);
  const pathNames=[
    'google-chrome','google-chrome-stable','chromium','chromium-browser',
    'microsoft-edge','msedge','chrome','chrome.exe','msedge.exe',
  ];
  const pathCandidates=[];
  for(const dir of pathDirs){
    for(const name of pathNames)pathCandidates.push(path.join(dir,name));
  }
  const winCandidates=[
    env.PROGRAMFILES&&path.join(env.PROGRAMFILES,'Google/Chrome/Application/chrome.exe'),
    env.ProgramW6432&&path.join(env.ProgramW6432,'Google/Chrome/Application/chrome.exe'),
    env.PROGRAMFILES&&path.join(env.PROGRAMFILES,'Microsoft/Edge/Application/msedge.exe'),
    env['PROGRAMFILES(X86)']&&path.join(env['PROGRAMFILES(X86)'],'Google/Chrome/Application/chrome.exe'),
    env['PROGRAMFILES(X86)']&&path.join(env['PROGRAMFILES(X86)'],'Microsoft/Edge/Application/msedge.exe'),
    env.LOCALAPPDATA&&path.join(env.LOCALAPPDATA,'Google/Chrome/Application/chrome.exe'),
    env.LOCALAPPDATA&&path.join(env.LOCALAPPDATA,'Microsoft/Edge/Application/msedge.exe'),
    env.USERPROFILE&&path.join(env.USERPROFILE,'AppData/Local/Google/Chrome/Application/chrome.exe'),
  ].filter(Boolean);
  const unixCandidates=[
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/snap/bin/chromium',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
  ];
  return [...envCandidates,...pathCandidates,...winCandidates,...unixCandidates].find(candidate=>existsFn(candidate));
}

function withTimeout(promise,ms,label){
  let timer;
  const timeout=new Promise((_,reject)=>{
    timer=setTimeout(()=>reject(new Error(`${label} timed out after ${ms}ms`)),ms);
  });
  return Promise.race([promise,timeout]).finally(()=>clearTimeout(timer));
}

async function launchSession(execPath,chromeArgs,serverPort,viewWidth,viewHeight,errorList){
  const browserServer=await chromium.launchServer({headless:true,executablePath:execPath,args:chromeArgs});
  let browser=null;
  try{
    browser=await chromium.connect(browserServer.wsEndpoint());
    const page=await browser.newPage({viewport:{width:viewWidth,height:viewHeight},deviceScaleFactor:1});
    page.on('console',message=>{if(message.type()==='error')errorList.push(message.text());});
    page.on('pageerror',error=>errorList.push(String(error)));
    page.on('crash',()=>errorList.push('Chromium page crashed'));
    await page.goto(`http://127.0.0.1:${serverPort}/`,{waitUntil:'load',timeout:60000});
    await page.waitForFunction(()=>window.__cinematicEarthReady||window.__cinematicEarthError,null,{timeout:90000});
    const bootError=await page.evaluate(()=>window.__cinematicEarthError||null);
    if(bootError)throw new Error(bootError);
    const info=await page.evaluate(()=>window.__cinematicEarthInfo);
    return {browserServer,browser,page,info};
  }catch(error){
    await closeSession({browserServer,browser});
    throw error;
  }
}

export async function closeSession(session,closeTimeoutMs=5000){
  if(!session)return;
  const {browserServer,browser}=session;
  const proc=browserServer&&typeof browserServer.process==='function'?browserServer.process():null;
  const isProcRunning=p=>Boolean(p&&p.exitCode===null&&p.signalCode===null);
  try{
    if(browser)await withTimeout(browser.close(),closeTimeoutMs,'browser close');
    if(browserServer)await withTimeout(browserServer.close(),closeTimeoutMs,'browser server close');
  }catch{
    try{if(browserServer&&typeof browserServer.kill==='function')await withTimeout(browserServer.kill(),1500,'browser server kill');}catch{}
    try{if(isProcRunning(proc))proc.kill('SIGKILL');}catch{}
  }finally{
    try{
      if(isProcRunning(proc))proc.kill('SIGKILL');
      if(isProcRunning(proc)){
        await withTimeout(new Promise(resolve=>proc.once('exit',resolve)),1500,'browser proc exit').catch(()=>{});
      }
    }catch{}
  }
}

export function loadPriorCheckpointTraces(paths,configHash){
  const traces=new Map();
  let priorInfo=null;
  for(const p of paths){
    if(!fs.existsSync(p))continue;
    try{
      const parsed=JSON.parse(fs.readFileSync(p,'utf8'));
      const cleanReport=parsed&&parsed.status==='PASS';
      const cleanCheckpoint=parsed&&parsed.checkpoint===true&&parsed.status==='CHECKPOINT';
      const noErrors=Array.isArray(parsed?.errors)&&parsed.errors.length===0;
      const noMissingTiles=Array.isArray(parsed?.missing_tile_requests)&&parsed.missing_tile_requests.length===0;
      if(!parsed||parsed.config_sha256!==configHash||(!cleanReport&&!cleanCheckpoint)||!noErrors||!noMissingTiles){
        continue;
      }
      if(!priorInfo&&parsed.info)priorInfo=parsed.info;
      for(const item of parsed.camera_trace||[]){
        if(item&&Number.isInteger(item.frame)&&item.tilesLoaded===true&&!traces.has(item.frame)){
          traces.set(item.frame,item);
        }
      }
    }catch{}
  }
  return {traces,priorInfo};
}

export function writeCheckpointFile(checkpointPath,configHash,info,traceByFrame,indicesToRender,errors=[],missingTileRequests=[]){
  const ordered=[];
  for(const idx of indicesToRender){
    const item=traceByFrame.get(idx);
    if(item)ordered.push(item);
  }
  const errorList=[...errors];
  const missingTiles=[...missingTileRequests].sort();
  const status=(errorList.length||missingTiles.length)?'WARN':'CHECKPOINT';
  const tmp=`${checkpointPath}.tmp`;
  try{
    fs.writeFileSync(tmp,JSON.stringify({
      checkpoint:true,
      status,
      config_sha256:configHash,
      errors:errorList,
      missing_tile_requests:missingTiles,
      info,
      camera_trace:ordered,
    }));
    fs.renameSync(tmp,checkpointPath);
  }catch{
    try{if(fs.existsSync(tmp))fs.unlinkSync(tmp);}catch{}
  }
}

export function parseFrameIndices(raw,frameCount){
  if(raw===undefined||raw===null||String(raw).trim()===''){
    return Array.from({length:frameCount},(_,i)=>i);
  }
  const seen=new Set();
  for(const part of String(raw).split(',')){
    const token=part.trim();
    if(!token||!/^\d+$/.test(token)){
      throw new Error(`invalid --frame-indices token: ${token}`);
    }
    const n=Number(token);
    if(!Number.isInteger(n)||n<0||n>=frameCount){
      throw new Error(`out-of-range frame index: ${n}`);
    }
    if(seen.has(n)){
      throw new Error(`duplicate frame index: ${n}`);
    }
    seen.add(n);
  }
  return [...seen].sort((a,b)=>a-b);
}

const SHARED_HASH_BUF=Buffer.allocUnsafe(65536);

function hashFileSync(hasher,filePath){
  if(!filePath||!fs.existsSync(filePath))return false;
  const st=fs.statSync(filePath);
  if(!st.isFile())return false;
  hasher.update(`${st.size}:`);
  const fd=fs.openSync(filePath,'r');
  try{
    let bytesRead=0;
    while((bytesRead=fs.readSync(fd,SHARED_HASH_BUF,0,SHARED_HASH_BUF.length,null))>0){
      hasher.update(bytesRead===SHARED_HASH_BUF.length?SHARED_HASH_BUF:SHARED_HASH_BUF.subarray(0,bytesRead));
    }
  }finally{
    fs.closeSync(fd);
  }
  return true;
}

export function sha256FileHex(filePath){
  if(!filePath||!fs.existsSync(filePath))return null;
  const st=fs.statSync(filePath);
  if(!st.isFile())return null;
  const hasher=crypto.createHash('sha256');
  const fd=fs.openSync(filePath,'r');
  try{
    let bytesRead=0;
    while((bytesRead=fs.readSync(fd,SHARED_HASH_BUF,0,SHARED_HASH_BUF.length,null))>0){
      hasher.update(bytesRead===SHARED_HASH_BUF.length?SHARED_HASH_BUF:SHARED_HASH_BUF.subarray(0,bytesRead));
    }
  }finally{
    fs.closeSync(fd);
  }
  return hasher.digest('hex');
}

export function classifyBrowserError(message){
  const text=String(message||'').trim();
  if(!text)return 'fatal';
  return 'fatal';
}

function listSortedFiles(dirPath,prefix=''){
  if(!dirPath||!fs.existsSync(dirPath))return [];
  const entries=fs.readdirSync(dirPath,{withFileTypes:true}).sort((a,b)=>a.name.localeCompare(b.name,'en'));
  const files=[];
  for(const entry of entries){
    const rel=prefix?`${prefix}/${entry.name}`:entry.name;
    const full=path.join(dirPath,entry.name);
    if(entry.isDirectory())files.push(...listSortedFiles(full,rel));
    else if(entry.isFile())files.push([rel,full]);
  }
  return files;
}

function lonToTileX(lonDeg,z){
  const n=1<<z;
  return Math.max(0,Math.min(n-1,Math.floor(((lonDeg+180)/360)*n)));
}

function latToTileY(latDeg,z){
  const clamped=Math.max(-85.05112878,Math.min(85.05112878,latDeg));
  const rad=(clamped*Math.PI)/180;
  const n=1<<z;
  const val=(1-Math.log(Math.tan(rad)+1/Math.cos(rad))/Math.PI)*0.5*n;
  return Math.max(0,Math.min(n-1,Math.floor(val)));
}

function listServedTileFiles(tileRoot,tilesCfg){
  if(!tileRoot||!fs.existsSync(tileRoot))return [];
  const combinedRects=[
    ...(Array.isArray(tilesCfg?.rectangles)?tilesCfg.rectangles:[]),
    ...(Array.isArray(tilesCfg?.hd_detail_rectangles)?tilesCfg.hd_detail_rectangles:[]),
  ];
  const hasBounds=tilesCfg&&(combinedRects.length>0||tilesCfg.rectangle);
  if(!hasBounds)return listSortedFiles(tileRoot);

  const seen=new Map();
  if(tilesCfg.full_world_low_zoom){
    for(let z=0;z<=4;z+=1){
      for(const [rel,full] of listSortedFiles(path.join(tileRoot,String(z)),String(z))){
        seen.set(rel,full);
      }
    }
  }
  const ext=String(tilesCfg.extension||'jpeg');
  const rectList=combinedRects.length>0?combinedRects:[tilesCfg.rectangle];
  const wrapLon=v=>((((v+180)%360)+360)%360)-180;
  for(const bounds of rectList){
    if(!bounds)continue;
    const maxLvl=Math.min(18,Number(bounds?.max_level??tilesCfg.maximum_level??8));
    const minLvl=Math.max(tilesCfg.full_world_low_zoom?5:0,Number(bounds?.min_level??tilesCfg.minimum_level??5));
    if(maxLvl<minLvl)continue;
    const bWest=Number(bounds.west??-180);
    const bEast=Number(bounds.east??180);
    const bSouth=Math.max(-85.05112878,Number(bounds.south??-85.05112878));
    const bNorth=Math.min(85.05112878,Number(bounds.north??85.05112878));
    let pieces;
    if((bEast-bWest)>=359.5){
      pieces=[[-180,180]];
    }else{
      const wN=wrapLon(bWest),eN=wrapLon(bEast);
      pieces=wN<=eN?[[wN,eN]]:[[wN,180],[-180,eN]];
    }
    for(let z=minLvl;z<=maxLvl;z+=1){
      const n=1<<z;
      const yMin=Math.max(0,latToTileY(bNorth,z)-1);
      const yMax=Math.min(n-1,latToTileY(bSouth,z)+1);
      for(const [west,east] of pieces){
        const xMin=Math.max(0,lonToTileX(west,z)-1);
        const xMax=Math.min(n-1,lonToTileX(east,z)+1);
        for(let x=xMin;x<=xMax;x+=1){
          for(let y=yMin;y<=yMax;y+=1){
            const rel=`${z}/${x}/${y}.${ext}`;
            if(seen.has(rel))continue;
            const full=path.join(tileRoot,String(z),String(x),`${y}.${ext}`);
            if(fs.existsSync(full))seen.set(rel,full);
          }
        }
      }
    }
  }
  return [...seen.entries()].sort((a,b)=>a[0].localeCompare(b[0],'en'));
}

export function computeConfigSignature(configBuffer,{boundaryPath,nasaPath,webRoot,cesiumRoot,fontRoot,episodeRoot,tileRoot,config}){
  const hasher=crypto.createHash('sha256');
  hasher.update('config:');
  hasher.update(configBuffer);
  const singleInputs=[
    ['boundary',boundaryPath],
    ['imagery',nasaPath],
  ];
  for(const [label,filePath] of singleInputs){
    hasher.update(`\n${label}:`);
    if(!hashFileSync(hasher,filePath))hasher.update('MISSING');
  }
  const dirInputs=[
    ['cesium',cesiumRoot],
    ['web',webRoot],
    ['fonts',fontRoot],
  ];
  for(const [label,dirPath] of dirInputs){
    hasher.update(`\ndir:${label}:`);
    for(const [rel,full] of listSortedFiles(dirPath)){
      hasher.update(`${rel}=`);
      hashFileSync(hasher,full);
      hasher.update(';');
    }
  }
  hasher.update('\ndir:tiles:');
  for(const [rel,full] of listServedTileFiles(tileRoot,config?.tiles)){
    hasher.update(`${rel}=`);
    hashFileSync(hasher,full);
    hasher.update(';');
  }
  if(episodeRoot&&config&&config.map){
    const mapRefs=[];
    for(const item of config.map.countries||[]){
      if(item&&item.flag_path)mapRefs.push(String(item.flag_path));
    }
    for(const item of config.map.military_assets||[]){
      if(item&&item.sprite_path)mapRefs.push(String(item.sprite_path));
    }
    for(const rel of [...new Set(mapRefs)].sort()){
      const resolved=safeFile(episodeRoot,rel);
      hasher.update(`\nep:${rel}=`);
      if(!hashFileSync(hasher,resolved))hasher.update('MISSING');
    }
  }
  return hasher.digest('hex');
}

export async function main(argv=process.argv.slice(2),env=process.env,launchFn=launchSession){
  const args=parseCliArgs(argv);
  for(const key of ['config','frames'])if(!args[key])throw new Error(`missing --${key}`);
  const configPath=path.resolve(args.config);
  const frames=path.resolve(args.frames);
  const rawConfig=fs.readFileSync(configPath,'utf8');
  const config=JSON.parse(rawConfig);
  const width=Number(config.width),height=Number(config.height),frameCount=Number(config.total_frames);
  const MIN_DIM=64,MAX_DIM=7680,MAX_PIXELS=33177600,MAX_FRAMES=250000;
  if(!Number.isInteger(width)||!Number.isInteger(height)||!Number.isInteger(frameCount)
     ||width<MIN_DIM||height<MIN_DIM||width>MAX_DIM||height>MAX_DIM
     ||(width*height)>MAX_PIXELS||frameCount<1||frameCount>MAX_FRAMES){
    throw new Error('invalid cinematic earth render dimensions');
  }
  const indicesToRender=parseFrameIndices(args['frame-indices'],frameCount);
  const executablePath=resolveBrowserExecutable(env);
  if(!executablePath)throw new Error('Cinematic Earth requires local Chrome, Chromium, or Edge (set CHROME_EXECUTABLE if custom)');
  const webRoot=path.join(root,'engine','cinematic_earth_web');
  const cesiumRoot=path.join(root,'node_modules','cesium','Build','Cesium');
  const fontRoot=path.join(root,'assets','fonts','be_vietnam_pro');
  const nasaPath=path.resolve(config.imagery.path);
  const boundaryPath=path.resolve(config.boundary.path);
  const episodeRoot=path.resolve(config.episode_root);
  const tileRoot=config.tiles&&config.tiles.enabled?path.resolve(config.tiles.root):null;
  const missingTileRequests=new Set();
  for(const [label,file] of [['Cesium runtime',path.join(cesiumRoot,'Cesium.js')],['NASA imagery',nasaPath],['boundary data',boundaryPath]]){
    if(!fs.existsSync(file))throw new Error(`${label} missing: ${file}`);
  }
  fs.mkdirSync(frames,{recursive:true});

  const configBuffer=Buffer.from(JSON.stringify(config));
  const boundaryBuffer=fs.readFileSync(boundaryPath);
  const configHash=computeConfigSignature(configBuffer,{boundaryPath,nasaPath,webRoot,cesiumRoot,fontRoot,episodeRoot,tileRoot,config});

  const MAX_STATIC_CACHE_ENTRY_BYTES=2*1024*1024;
  const MAX_STATIC_CACHE_TOTAL_BYTES=32*1024*1024;
  const staticCache=new Map();
  let staticCacheBytes=0;

  const server=http.createServer(async (request,response)=>{
    try{
      const url=new URL(request.url,'http://127.0.0.1');
      if(url.pathname==='/runtime/config.json'){
        response.writeHead(200,{'Content-Type':'application/json','Content-Length':configBuffer.length,'Cache-Control':'public,max-age=3600'});
        response.end(configBuffer);
        return;
      }
      if(url.pathname==='/runtime/boundaries.geojson'){
        response.writeHead(200,{'Content-Type':'application/json','Content-Length':boundaryBuffer.length,'Cache-Control':'public,max-age=3600'});
        response.end(boundaryBuffer);
        return;
      }
      let file;
      if(url.pathname==='/nasa/earth.jpg')file=nasaPath;
      else if(url.pathname.startsWith('/tiles/')&&tileRoot)file=safeFile(tileRoot,url.pathname.slice(7));
      else if(url.pathname.startsWith('/fonts/'))file=safeFile(fontRoot,url.pathname.slice(7));
      else if(url.pathname.startsWith('/episode/'))file=safeFile(episodeRoot,url.pathname.slice(9));
      else if(url.pathname.startsWith('/cesium/'))file=safeFile(cesiumRoot,url.pathname.slice(8));
      else file=safeFile(webRoot,url.pathname==='/'?'index.html':url.pathname);
      const st=file?await fs.promises.stat(file).catch(()=>null):null;
      if(!st||!st.isFile()){
        if(url.pathname.startsWith('/tiles/'))missingTileRequests.add(url.pathname);
        response.writeHead(404);response.end('not found');return;
      }
      const mime=MIME_TYPES.get(path.extname(file).toLowerCase())||'application/octet-stream';
      if(!url.pathname.startsWith('/tiles/')&&st.size<=MAX_STATIC_CACHE_ENTRY_BYTES){
        const cached=staticCache.get(file);
        if(cached&&cached.size===st.size&&cached.mtimeMs===st.mtimeMs){
          response.writeHead(200,{
            'Content-Type':cached.mime,
            'Content-Length':cached.buf.length,
            'Cache-Control':'public,max-age=3600',
          });
          response.end(cached.buf);
          return;
        }
        if(cached){
          staticCache.delete(file);
          staticCacheBytes=Math.max(0,staticCacheBytes-cached.buf.length);
        }
        const buf=await fs.promises.readFile(file);
        const existing=staticCache.get(file);
        if(existing){
          staticCache.delete(file);
          staticCacheBytes=Math.max(0,staticCacheBytes-existing.buf.length);
        }
        while(staticCache.size>0&&staticCacheBytes+buf.length>MAX_STATIC_CACHE_TOTAL_BYTES){
          const oldestKey=staticCache.keys().next().value;
          const oldestVal=staticCache.get(oldestKey);
          staticCache.delete(oldestKey);
          staticCacheBytes=Math.max(0,staticCacheBytes-(oldestVal?oldestVal.buf.length:0));
        }
        if(buf.length<=MAX_STATIC_CACHE_TOTAL_BYTES){
          staticCache.set(file,{size:st.size,mtimeMs:st.mtimeMs,mime,buf});
          staticCacheBytes+=buf.length;
        }
        response.writeHead(200,{
          'Content-Type':mime,
          'Content-Length':buf.length,
          'Cache-Control':'public,max-age=3600',
        });
        response.end(buf);
        return;
      }
      response.writeHead(200,{
        'Content-Type':mime,
        'Content-Length':st.size,
        'Cache-Control':'public,max-age=3600',
      });
      const stream=fs.createReadStream(file);
      stream.on('error',()=>{if(!response.headersSent)response.writeHead(500);response.destroy();});
      response.on('close',()=>{if(!stream.destroyed)stream.destroy();});
      stream.pipe(response);
    }catch{
      if(!response.headersSent)response.writeHead(500);
      response.end('internal error');
    }
  });
  server.keepAliveTimeout=60000;
  await new Promise((resolve,reject)=>{
    server.once('error',reject);
    server.listen(0,'127.0.0.1',resolve);
  });

  const activeSessions=[];
  try{
    const port=server.address().port;
    const MAX_CAPTURES_PER_BROWSER=envInt('VEBAY_EARTH_RECYCLE_FRAMES',360,50,10000,env);
    const FRAME_TIMEOUT_MS=(env&&env!==process.env&&env.VEBAY_EARTH_FRAME_TIMEOUT_MS!==undefined)
      ?envInt('VEBAY_EARTH_FRAME_TIMEOUT_MS',90000,5000,600000,env)
      :envInt('VEBAY_EARTH_FRAME_TIMEOUT_MS',90000,5000,600000);
    const MAX_FRAME_RETRIES=3;
    const defaultWorkers=Math.min(process.platform==='win32'?2:4,Math.max(1,Math.floor(os.cpus().length/3)));
    const configuredWorkers=envInt('VEBAY_EARTH_WORKERS',defaultWorkers,1,8,env);
    const chromeArgs=buildChromeArgs(process.platform,env);

    const reportDir=path.dirname(configPath);
    const browserReportPath=path.join(reportDir,'cinematic_earth_browser.json');
    const checkpointPath=path.join(reportDir,'cinematic_earth_browser.checkpoint.json');

    const {traces:checkpointTraces,priorInfo}=loadPriorCheckpointTraces([checkpointPath,browserReportPath],configHash);
    const traceByFrame=new Map();
    const pendingFrames=[];
    let fastReused=0;
    for(const frame of indicesToRender){
      const target=path.join(frames,`frame_${String(frame).padStart(4,'0')}.png`);
      const trace=checkpointTraces.get(frame);
      const pngExists=fs.existsSync(target)&&fs.statSync(target).size>100;
      const expectedSha=trace&&typeof trace.frame_sha256==='string'&&/^[0-9a-f]{64}$/i.test(trace.frame_sha256)
        ?trace.frame_sha256.toLowerCase()
        :null;
      if(pngExists&&trace&&trace.tilesLoaded===true&&expectedSha&&sha256FileHex(target)===expectedSha){
        traceByFrame.set(frame,trace);
        fastReused+=1;
      }else{
        pendingFrames.push(frame);
      }
    }

    const errors=[];
    let firstInfo=priorInfo;
    let completedCount=fastReused;
    let lastCheckpointCount=fastReused;
    const totalTarget=indicesToRender.length;
    if(fastReused>0){
      process.stdout.write(`EARTH_RESUMED_FRAMES ${fastReused}/${frameCount}\n`);
      process.stdout.write(`EARTH_FRAME ${fastReused}/${frameCount}\n`);
    }

    const shards=splitContiguousShards(pendingFrames,configuredWorkers,24);
    activeSessions.length=shards.length;
    activeSessions.fill(null);
    let abortedError=null;

    if(shards.length>0){
      const runWorker=async (workerId,shard)=>{
        let session=null;
        let sessionErrors=[];
        let capturesSinceLaunch=0;
        const flushSessionErrors=()=>{
          if(sessionErrors.length){
            errors.push(...sessionErrors);
            sessionErrors=[];
          }
        };
        const ensureSession=async ()=>{
          if(!session){
            session=await launchFn(executablePath,chromeArgs,port,width,height,sessionErrors);
            activeSessions[workerId]=session;
            if(!firstInfo&&session.info)firstInfo=session.info;
          }
          return session;
        };
        try{
          await ensureSession();
          for(const frame of shard){
            if(abortedError)break;
            const target=path.join(frames,`frame_${String(frame).padStart(4,'0')}.png`);
            if(capturesSinceLaunch>=MAX_CAPTURES_PER_BROWSER){
              flushSessionErrors();
              await closeSession(session);
              session=null;activeSessions[workerId]=null;
              await ensureSession();
              capturesSinceLaunch=0;
              process.stdout.write(`EARTH_BROWSER_RECYCLE ${completedCount+1}/${frameCount}\n`);
            }
            let state;
            let frameSha=null;
            const tmpTarget=target.replace(/\.png$/,`.w${workerId}.tmp.png`);
            for(let attempt=1;attempt<=MAX_FRAME_RETRIES;attempt+=1){
              if(abortedError)break;
              try{
                const active=await ensureSession();
                state=await withTimeout(active.page.evaluate(index=>window.renderCinematicEarthFrame(index),frame),FRAME_TIMEOUT_MS,`EARTH_EVAL frame ${frame}`);
                for(let tilePoll=0;tilePoll<12&&state&&state.tilesLoaded!==true;tilePoll+=1){
                  await new Promise(resolve=>setTimeout(resolve,120));
                  state=await withTimeout(active.page.evaluate(index=>window.renderCinematicEarthFrame(index),frame),FRAME_TIMEOUT_MS,`EARTH_EVAL_POLL frame ${frame}`);
                }
                if(state&&state.tilesLoaded!==true&&attempt<MAX_FRAME_RETRIES){
                  throw new Error(`tilesLoaded=false after poll on frame ${frame}`);
                }
                const shotBuf=await withTimeout(active.page.screenshot({path:tmpTarget,timeout:FRAME_TIMEOUT_MS}),FRAME_TIMEOUT_MS+2000,`EARTH_SHOT frame ${frame}`);
                frameSha=Buffer.isBuffer(shotBuf)?crypto.createHash('sha256').update(shotBuf).digest('hex'):sha256FileHex(tmpTarget);
                fs.renameSync(tmpTarget,target);
                capturesSinceLaunch+=1;
                break;
              }catch(error){
                try{if(fs.existsSync(tmpTarget))fs.unlinkSync(tmpTarget);}catch{}
                process.stdout.write(`EARTH_FRAME_RETRY ${frame+1}/${frameCount} worker=${workerId} attempt=${attempt}/${MAX_FRAME_RETRIES}: ${error?.message||error}\n`);
                if(attempt>=MAX_FRAME_RETRIES){
                  flushSessionErrors();
                  throw error;
                }
                sessionErrors=[];
                await closeSession(session);
                session=null;activeSessions[workerId]=null;
                await ensureSession();
                capturesSinceLaunch=0;
              }
            }
            if(abortedError)break;
            traceByFrame.set(frame,{frame,...(state||{}),frame_sha256:frameSha});
            completedCount+=1;
            if(completedCount===1||completedCount===totalTarget||completedCount%8===0){
              process.stdout.write(`EARTH_FRAME ${completedCount}/${frameCount}\n`);
            }
            if(completedCount-lastCheckpointCount>=120){
              lastCheckpointCount=completedCount;
              writeCheckpointFile(checkpointPath,configHash,firstInfo,traceByFrame,indicesToRender,[...errors,...sessionErrors],[...missingTileRequests]);
            }
          }
        }catch(err){
          flushSessionErrors();
          if(!abortedError)abortedError=err;
          throw err;
        }finally{
          flushSessionErrors();
          activeSessions[workerId]=null;
          await closeSession(session);
        }
      };

      const results=await Promise.allSettled(shards.map((shard,idx)=>runWorker(idx,shard)));
      const firstRejected=results.find(r=>r.status==='rejected');
      if(firstRejected){
        writeCheckpointFile(checkpointPath,configHash,firstInfo,traceByFrame,indicesToRender,errors,[...missingTileRequests]);
        throw firstRejected.reason;
      }
    }

    const cameraTrace=indicesToRender.map(f=>traceByFrame.get(f)).filter(Boolean);
    const unloadedFrameCount=cameraTrace.filter(item=>item?.tilesLoaded!==true).length;
    const tilesLoadedRatio=cameraTrace.length?Number(((cameraTrace.length-unloadedFrameCount)/cameraTrace.length).toFixed(4)):1;
    const fatalErrors=errors.filter(err=>classifyBrowserError(err)==='fatal');
    fs.writeFileSync(
      browserReportPath,
      JSON.stringify({
        status:(fatalErrors.length||missingTileRequests.size||unloadedFrameCount)?'WARN':'PASS',
        config_sha256:configHash,
        workers:shards.length,
        errors,
        missing_tile_requests:[...missingTileRequests].sort(),
        unloaded_frame_count:unloadedFrameCount,
        tiles_loaded_ratio:tilesLoadedRatio,
        info:firstInfo,
        camera_trace:cameraTrace,
      },null,2),
    );
    try{if(fs.existsSync(checkpointPath))fs.unlinkSync(checkpointPath);}catch{}
    if(missingTileRequests.size)throw new Error(`Cinematic Earth missing preflighted NASA tiles: ${[...missingTileRequests].slice(0,8).join(', ')}`);
    if(fatalErrors.length)throw new Error(`Cinematic Earth browser errors: ${fatalErrors.slice(0,5).join('; ')}`);
    if(unloadedFrameCount)throw new Error(`Cinematic Earth unloaded tiles on ${unloadedFrameCount}/${cameraTrace.length} frames`);
  }finally{
    await Promise.allSettled(activeSessions.filter(Boolean).map(s=>closeSession(s)));
    await new Promise(resolve=>{
      server.close(()=>resolve());
      if(typeof server.closeAllConnections==='function')server.closeAllConnections();
    });
  }
}

const isMain=Boolean(process.argv[1])&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(isMain){
  main().catch(error=>{
    console.error(error);
    process.exitCode=1;
  });
}
