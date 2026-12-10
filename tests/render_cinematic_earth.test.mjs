import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import {
  buildChromeArgs,
  closeSession,
  computeConfigSignature,
  envInt,
  loadPriorCheckpointTraces,
  main,
  parseCliArgs,
  parseFrameIndices,
  resolveBrowserExecutable,
  safeFile,
  splitContiguousShards,
  writeCheckpointFile,
} from '../scripts/render_cinematic_earth.mjs';

test('splitContiguousShards preserves frame order and skips tiny multi-worker overhead',()=>{
  const small=Array.from({length:30},(_,i)=>i);
  assert.deepEqual(splitContiguousShards(small,4,24),[small]);

  const medium=Array.from({length:100},(_,i)=>i);
  const shards=splitContiguousShards(medium,3,24);
  assert.equal(shards.length,3);
  assert.deepEqual(shards.map(s=>s.length),[34,33,33]);
  assert.deepEqual(shards.flat(),medium);
  for(const shard of shards){
    for(let i=1;i<shard.length;i+=1)assert.equal(shard[i],shard[i-1]+1);
  }

  assert.deepEqual(splitContiguousShards([],3,24),[]);
});

test('buildChromeArgs targets hardware ANGLE D3D11 on Windows and Vulkan+shm on Linux',()=>{
  const winArgs=buildChromeArgs('win32',{});
  assert.ok(winArgs.includes('--use-angle=d3d11'));
  assert.ok(winArgs.includes('--force_high_performance_gpu'));
  assert.ok(!winArgs.includes('--no-sandbox'));

  const linuxArgs=buildChromeArgs('linux',{VEBAY_CHROMIUM_NO_SANDBOX:'1'});
  assert.ok(linuxArgs.includes('--enable-features=Vulkan'));
  assert.ok(linuxArgs.includes('--disable-dev-shm-usage'));
  assert.ok(linuxArgs.includes('--no-sandbox'));
});

test('envInt, parseCliArgs, and safeFile enforce bounds and block directory escape',()=>{
  assert.equal(envInt('X',90000,5000,600000,{X:'bad'}),90000);
  assert.equal(envInt('X',90000,5000,600000,{X:'9999999'}),600000);
  assert.equal(envInt('X',90000,5000,600000,{X:'10'}),5000);

  const parsed=parseCliArgs(['--config','a.json','--frames','out']);
  assert.deepEqual(parsed,{config:'a.json',frames:'out'});

  const base=path.resolve('/tmp/vebay_tiles');
  assert.equal(safeFile(base,'../../secret.txt'),null);
  assert.equal(safeFile(base,'5/10/12.jpg'),path.join(base,'5','10','12.jpg'));

  // Symlink / junction escape inside an existing root directory must be blocked by realpath checks.
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'vebay_safefile_'));
  try{
    const rootDir=path.join(tmp,'root');
    const outsideDir=path.join(tmp,'outside');
    const linkDir=path.join(rootDir,'linked');
    fs.mkdirSync(rootDir,{recursive:true});
    fs.mkdirSync(outsideDir,{recursive:true});
    fs.writeFileSync(path.join(outsideDir,'secret.txt'),'secret');
    fs.symlinkSync(outsideDir,linkDir,process.platform==='win32'?'junction':'dir');
    assert.equal(safeFile(rootDir,'linked/secret.txt'),null);
    assert.equal(safeFile(rootDir,'linked/nonexistent.txt'),null);
  }finally{
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});

test('parseFrameIndices sorts unique tokens and rejects duplicates or out-of-range indices',()=>{
  assert.deepEqual(parseFrameIndices('5, 1, 3',6),[1,3,5]);
  assert.deepEqual(parseFrameIndices(undefined,4),[0,1,2,3]);
  assert.throws(()=>parseFrameIndices('1,2,2',5),/duplicate frame index: 2/);
  assert.throws(()=>parseFrameIndices('-1',5),/invalid --frame-indices token/);
  assert.throws(()=>parseFrameIndices('10',5),/out-of-range frame index: 10/);
  assert.throws(()=>parseFrameIndices('1,,2',5),/invalid --frame-indices token/);
  assert.throws(()=>parseFrameIndices('abc',5),/invalid --frame-indices token/);
});

test('loadPriorCheckpointTraces and writeCheckpointFile reject WARN, errors, and hash mismatches',()=>{
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'vebay_ckpt_'));
  try{
    const ckptPath=path.join(tmp,'cinematic_earth_browser.checkpoint.json');
    const warnPath=path.join(tmp,'warn_report.json');
    const passErrPath=path.join(tmp,'pass_err.json');
    const passTilesPath=path.join(tmp,'pass_tiles.json');
    const wrongHashPath=path.join(tmp,'wrong_hash.json');
    const cleanPassPath=path.join(tmp,'clean_pass.json');
    const cfgHash='abc123';

    fs.writeFileSync(warnPath,JSON.stringify({
      status:'WARN',config_sha256:cfgHash,errors:[],missing_tile_requests:[],
      camera_trace:[{frame:0,tilesLoaded:true}],
    }));
    fs.writeFileSync(passErrPath,JSON.stringify({
      status:'PASS',config_sha256:cfgHash,errors:['webgl warning'],missing_tile_requests:[],
      camera_trace:[{frame:0,tilesLoaded:true}],
    }));
    fs.writeFileSync(passTilesPath,JSON.stringify({
      status:'PASS',config_sha256:cfgHash,errors:[],missing_tile_requests:['/tiles/1.jpg'],
      camera_trace:[{frame:0,tilesLoaded:true}],
    }));
    fs.writeFileSync(wrongHashPath,JSON.stringify({
      status:'PASS',config_sha256:'other',errors:[],missing_tile_requests:[],
      camera_trace:[{frame:0,tilesLoaded:true}],
    }));
    assert.equal(loadPriorCheckpointTraces([warnPath,passErrPath,passTilesPath,wrongHashPath],cfgHash).traces.size,0);

    const traceMap=new Map([[2,{frame:2,tilesLoaded:true}],[0,{frame:0,tilesLoaded:true}]]);
    writeCheckpointFile(ckptPath,cfgHash,{renderer:'RTX'},traceMap,[0,2]);
    assert.ok(fs.existsSync(ckptPath));
    assert.ok(!fs.existsSync(`${ckptPath}.tmp`));
    const loadedCkpt=loadPriorCheckpointTraces([ckptPath],cfgHash);
    assert.deepEqual([...loadedCkpt.traces.keys()],[0,2]);

    fs.writeFileSync(cleanPassPath,JSON.stringify({
      status:'PASS',config_sha256:cfgHash,errors:[],missing_tile_requests:[],info:{ok:true},
      camera_trace:[{frame:1,tilesLoaded:true}],
    }));
    assert.deepEqual([...loadPriorCheckpointTraces([cleanPassPath],cfgHash).traces.keys()],[1]);
  }finally{
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});

test('main fails before opening server when browser is missing and closes server/sessions cleanly on worker failure',async ()=>{
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'vebay_main_'));
  try{
    const epDir=path.join(tmp,'ep');
    const reportDir=path.join(epDir,'reports');
    const framesDir=path.join(epDir,'renders','frames');
    const boundaryFile=path.join(epDir,'boundary.geojson');
    const imageryFile=path.join(epDir,'earth.jpg');
    fs.mkdirSync(reportDir,{recursive:true});
    fs.writeFileSync(boundaryFile,'{"type":"FeatureCollection","features":[]}');
    fs.writeFileSync(imageryFile,'fake-jpg');

    const cfgPath=path.join(reportDir,'cinematic_earth_runtime.json');
    fs.writeFileSync(cfgPath,JSON.stringify({
      width:540,
      height:960,
      total_frames:60,
      episode_root:epDir,
      imagery:{path:imageryFile},
      boundary:{path:boundaryFile},
      tiles:{enabled:false},
    }));

    assert.equal(resolveBrowserExecutable({PATH:'',CHROME_EXECUTABLE:''},()=>false),undefined);
    await assert.rejects(
      ()=>main(
        ['--config',cfgPath,'--frames',framesDir],
        {PATH:'',PROGRAMFILES:'',ProgramW6432:'','PROGRAMFILES(X86)':'',LOCALAPPDATA:'',USERPROFILE:''},
        async ()=>{throw new Error('should not launch browser when missing');},
      ),
      /requires local Chrome, Chromium, or Edge/,
    );

    const fakeBrowserPath=path.join(tmp,'fake-chrome.exe');
    fs.writeFileSync(fakeBrowserPath,'bin');
    const seenPorts=[];
    const closedSessions=[];
    let activePort=null;

    const fakeLaunch=async (_exec,_args,port,_w,_h,_errors)=>{
      activePort=port;
      seenPorts.push(port);
      let currentFrame=0;
      const session={
        info:{gpu:'FakeRTX'},
        closed:false,
        browserServer:{
          close:async ()=>{},
          kill:async ()=>{},
          process:()=>null,
        },
        browser:{
          close:async ()=>{
            session.closed=true;
            closedSessions.push(session);
          },
        },
        page:{
          evaluate:async (_fn,index)=>{
            currentFrame=index;
            if(index>=30)throw new Error('simulated worker crash at frame 30');
            return {tilesLoaded:true,lon:10,lat:20};
          },
          screenshot:async ({path:outPath})=>{
            fs.writeFileSync(outPath,Buffer.alloc(256,currentFrame+1));
          },
        },
      };
      return session;
    };

    await assert.rejects(
      ()=>main(
        ['--config',cfgPath,'--frames',framesDir],
        {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'2',VEBAY_EARTH_FRAME_TIMEOUT_MS:'5000'},
        fakeLaunch,
      ),
      /simulated worker crash at frame 30/,
    );

    const ckptPath=path.join(reportDir,'cinematic_earth_browser.checkpoint.json');
    assert.ok(fs.existsSync(ckptPath));
    assert.ok(!fs.existsSync(`${ckptPath}.tmp`));
    const ckpt=JSON.parse(fs.readFileSync(ckptPath,'utf8'));
    assert.equal(ckpt.checkpoint,true);
    assert.equal(ckpt.status,'CHECKPOINT');
    assert.ok(ckpt.camera_trace.length>=1);
    assert.ok(ckpt.camera_trace.every(item=>item.frame<30));
    assert.equal(closedSessions.length,seenPorts.length);
    assert.ok(activePort>0);

    await assert.rejects(
      ()=>new Promise((resolve,reject)=>{
        const sock=net.createConnection({host:'127.0.0.1',port:activePort},()=>{
          sock.destroy();
          resolve('connected');
        });
        sock.on('error',reject);
      }),
      /ECONNREFUSED|ECONNRESET/,
    );
  }finally{
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});

test('main re-captures unverified existing PNGs and invalidates cache when dependency bytes change',async ()=>{
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'vebay_sig_'));
  try{
    const epDir=path.join(tmp,'ep');
    const reportDir=path.join(epDir,'reports');
    const framesDir=path.join(epDir,'renders','frames');
    const tilesDir=path.join(epDir,'tiles');
    const assetsDir=path.join(epDir,'assets');
    const boundaryFile=path.join(epDir,'boundary.geojson');
    const imageryFile=path.join(epDir,'earth.jpg');
    const flagFile=path.join(assetsDir,'flag.png');
    const tileFile=path.join(tilesDir,'tile_0.jpg');
    fs.mkdirSync(reportDir,{recursive:true});
    fs.mkdirSync(framesDir,{recursive:true});
    fs.mkdirSync(tilesDir,{recursive:true});
    fs.mkdirSync(assetsDir,{recursive:true});
    fs.writeFileSync(boundaryFile,'{"type":"FeatureCollection","features":[]}');
    fs.writeFileSync(imageryFile,'earth-v1');
    fs.writeFileSync(flagFile,'flag-v1');
    fs.writeFileSync(tileFile,'tile-v1');

    const cfgObj={
      width:540,
      height:960,
      total_frames:2,
      episode_root:epDir,
      imagery:{path:imageryFile},
      boundary:{path:boundaryFile},
      tiles:{enabled:true,root:tilesDir},
      map:{countries:[{id:'C1',flag_path:'assets/flag.png'}]},
    };
    const cfgPath=path.join(reportDir,'cinematic_earth_runtime.json');
    fs.writeFileSync(cfgPath,JSON.stringify(cfgObj));

    const fakeBrowserPath=path.join(tmp,'fake-chrome.exe');
    fs.writeFileSync(fakeBrowserPath,'bin');

    // Place stale >100 byte PNGs on disk WITHOUT any prior checkpoint/report.
    const stalePng=Buffer.alloc(256,0xAA);
    fs.writeFileSync(path.join(framesDir,'frame_0000.png'),stalePng);
    fs.writeFileSync(path.join(framesDir,'frame_0001.png'),stalePng);

    let screenshotCalls=0;
    const makeLaunch=()=>async ()=>{
      let currentFrame=0;
      return {
        info:{gpu:'FakeRTX'},
        browserServer:{close:async ()=>{},kill:async ()=>{},process:()=>null},
        browser:{close:async ()=>{}},
        page:{
          evaluate:async (_fn,index)=>{
            currentFrame=index;
            return {tilesLoaded:true,lon:10,lat:20};
          },
          screenshot:async ({path:outPath})=>{
            screenshotCalls+=1;
            fs.writeFileSync(outPath,Buffer.alloc(256,0x10+currentFrame));
          },
        },
      };
    };

    await main(
      ['--config',cfgPath,'--frames',framesDir],
      {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
      makeLaunch(),
    );
    assert.equal(screenshotCalls,2,'must NOT reuse pre-existing PNGs lacking verified trace');
    assert.equal(fs.readFileSync(path.join(framesDir,'frame_0000.png'))[0],0x10);
    assert.equal(fs.readFileSync(path.join(framesDir,'frame_0001.png'))[0],0x11);

    const browserReportPath=path.join(reportDir,'cinematic_earth_browser.json');
    const hash1=JSON.parse(fs.readFileSync(browserReportPath,'utf8')).config_sha256;

    // Without dependency changes, verified PASS report allows resuming without new screenshots.
    screenshotCalls=0;
    await main(
      ['--config',cfgPath,'--frames',framesDir],
      {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
      makeLaunch(),
    );
    assert.equal(screenshotCalls,0,'verified PASS report + matching signature resumes cleanly');

    // Verify EVERY served dependency (Cesium workers, web runtime, fonts, sprites, flags, tiles, boundary, imagery) invalidates config_sha256.
    const isoCesium=path.join(tmp,'iso_cesium');
    const isoCesiumWorkers=path.join(isoCesium,'Workers');
    const isoWeb=path.join(tmp,'iso_web');
    const isoFonts=path.join(tmp,'iso_fonts');
    const spriteFile=path.join(assetsDir,'ship.png');
    fs.mkdirSync(isoCesiumWorkers,{recursive:true});
    fs.mkdirSync(isoWeb,{recursive:true});
    fs.mkdirSync(isoFonts,{recursive:true});
    fs.writeFileSync(path.join(isoCesium,'Cesium.js'),'cesium-v1');
    fs.writeFileSync(path.join(isoCesiumWorkers,'terrain.js'),'worker-v1');
    fs.writeFileSync(path.join(isoWeb,'runtime.js'),'runtime-v1');
    fs.writeFileSync(path.join(isoFonts,'bold.ttf'),'font-v1');
    fs.writeFileSync(spriteFile,'sprite-v1');

    const isoCfg={
      ...cfgObj,
      map:{
        countries:[{id:'C1',flag_path:'assets/flag.png'}],
        military_assets:[{id:'S1',sprite_path:'assets/ship.png'}],
      },
    };
    const computeIso=()=>computeConfigSignature(Buffer.from(JSON.stringify(isoCfg)),{
      boundaryPath:boundaryFile,
      nasaPath:imageryFile,
      webRoot:isoWeb,
      cesiumRoot:isoCesium,
      fontRoot:isoFonts,
      episodeRoot:epDir,
      tileRoot:tilesDir,
      config:isoCfg,
    });
    let prevSig=computeIso();
    for(const [label,targetFile,nextBytes] of [
      ['cesium worker',path.join(isoCesiumWorkers,'terrain.js'),'worker-v2'],
      ['web runtime',path.join(isoWeb,'runtime.js'),'runtime-v2'],
      ['font',path.join(isoFonts,'bold.ttf'),'font-v2'],
      ['sprite',spriteFile,'sprite-v2'],
      ['flag',flagFile,'flag-v2'],
      ['tile',tileFile,'tile-v2'],
      ['boundary',boundaryFile,'{"type":"FeatureCollection","features":[{}]}'],
      ['imagery',imageryFile,'earth-v2'],
    ]){
      fs.writeFileSync(targetFile,nextBytes);
      const nextSig=computeIso();
      assert.notEqual(nextSig,prevSig,`${label} content change must alter config_sha256`);
      prevSig=nextSig;
    }

    screenshotCalls=0;
    await main(
      ['--config',cfgPath,'--frames',framesDir],
      {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
      makeLaunch(),
    );
    assert.equal(screenshotCalls,2,'changing boundary/imagery/tile content MUST invalidate prior report and re-capture');
    const hash2=JSON.parse(fs.readFileSync(browserReportPath,'utf8')).config_sha256;
    assert.notEqual(hash2,hash1);

    // Corrupt ONLY frame_0000.png keeping size >100 bytes (same 256 bytes) -> per-frame SHA-256 mismatch re-captures frame 0 only.
    fs.writeFileSync(path.join(framesDir,'frame_0000.png'),Buffer.alloc(256,0xFE));
    screenshotCalls=0;
    await main(
      ['--config',cfgPath,'--frames',framesDir],
      {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
      makeLaunch(),
    );
    assert.equal(screenshotCalls,1,'corrupted PNG with mismatched frame_sha256 must be recaptured');
    assert.equal(fs.readFileSync(path.join(framesDir,'frame_0000.png'))[0],0x10);

    // Non-empty browser errorList during capture must fail main() loudly instead of exiting 0 with WARN.
    fs.unlinkSync(path.join(framesDir,'frame_0001.png'));
    await assert.rejects(
      ()=>main(
        ['--config',cfgPath,'--frames',framesDir],
        {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
        async (_exec,_args,_port,_w,_h,errorList)=>{
          errorList.push('WebGL context lost');
          const inner=await makeLaunch()(_exec,_args,_port,_w,_h,errorList);
          return inner;
        },
      ),
      /WebGL context lost/,
    );
    const errReport=JSON.parse(fs.readFileSync(browserReportPath,'utf8'));
    assert.equal(errReport.status,'WARN');
    assert.deepEqual(errReport.errors,['WebGL context lost']);

    // tilesLoaded=false must fail main() loudly and record WARN with unloaded_frame_count > 0.
    try{fs.unlinkSync(path.join(framesDir,'frame_0001.png'));}catch{}
    const unloadedLaunch=async ()=>{
      let currentFrame=0;
      return {
        info:{gpu:'FakeRTX'},
        browserServer:{close:async ()=>{},kill:async ()=>{},process:()=>null},
        browser:{close:async ()=>{}},
        page:{
          evaluate:async (_fn,index)=>{
            currentFrame=index;
            return {tilesLoaded:index===0,lon:10,lat:20};
          },
          screenshot:async ({path:outPath})=>{
            const buf=Buffer.alloc(256,0x20+currentFrame);
            fs.writeFileSync(outPath,buf);
            return buf;
          },
        },
      };
    };
    await assert.rejects(
      ()=>main(
        ['--config',cfgPath,'--frames',framesDir],
        {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
        unloadedLaunch,
      ),
      /unloaded tiles/,
    );
    const unloadedReport=JSON.parse(fs.readFileSync(browserReportPath,'utf8'));
    assert.equal(unloadedReport.status,'WARN');
    assert.equal(unloadedReport.unloaded_frame_count,1);
    assert.equal(unloadedReport.tiles_loaded_ratio,0.5);

    // Dimensions validation must reject 0, negatives, excessive resolution, and huge total_frames before launching server/browser.
    const badCfgPath=path.join(reportDir,'bad_dims.json');
    for(const [bw,bh,bf] of [[0,960,2],[540,-10,2],[10000,10000,2],[7680,7680,2],[540,960,1000000]]){
      fs.writeFileSync(badCfgPath,JSON.stringify({...cfgObj,width:bw,height:bh,total_frames:bf}));
      await assert.rejects(
        ()=>main(['--config',badCfgPath,'--frames',framesDir],{CHROME_EXECUTABLE:fakeBrowserPath},async ()=>{throw new Error('must not launch browser');}),
        /invalid cinematic earth render dimensions/,
      );
    }

    // Hung browser.close() must force-kill the BrowserServer child process cleanly via closeSession.
    const child=spawn(process.execPath,['-e','setTimeout(()=>{}, 30000)'],{stdio:'ignore'});
    assert.equal(child.exitCode,null);
    let serverKillCalled=false;
    await closeSession({
      browser:{close:()=>new Promise(()=>{})},
      browserServer:{
        close:()=>new Promise(()=>{}),
        kill:async ()=>{serverKillCalled=true;},
        process:()=>child,
      },
    },25);
    assert.equal(serverKillCalled,true);
    assert.ok(child.exitCode!==null||child.signalCode==='SIGKILL');

    // Repeated updates to a cached static asset must subtract previous bytes from staticCacheBytes.
    const cacheEpDir=path.join(tmp,'cache_ep');
    const cacheReports=path.join(cacheEpDir,'reports');
    const cacheAssets=path.join(cacheEpDir,'assets');
    fs.mkdirSync(cacheReports,{recursive:true});
    fs.mkdirSync(cacheAssets,{recursive:true});
    const cacheImg=path.join(cacheEpDir,'earth.jpg');
    const cacheBnd=path.join(cacheEpDir,'boundary.geojson');
    const cacheBig=path.join(cacheAssets,'big.bin');
    const cacheOther=path.join(cacheAssets,'other.bin');
    fs.writeFileSync(cacheImg,'earth');
    fs.writeFileSync(cacheBnd,'{"type":"FeatureCollection","features":[]}');
    fs.writeFileSync(cacheBig,Buffer.alloc(2*1024*1024,0x01));
    fs.writeFileSync(cacheOther,Buffer.alloc(2*1024*1024,0x63));
    const cacheCfg=path.join(cacheReports,'cache_runtime.json');
    fs.writeFileSync(cacheCfg,JSON.stringify({
      width:540,height:960,total_frames:1,episode_root:cacheEpDir,
      imagery:{path:cacheImg},boundary:{path:cacheBnd},tiles:{enabled:false},
    }));
    let sawFreshBytes=false;
    const cacheLaunch=async (_exec,_args,port)=>{
      for(let k=2;k<=18;k+=1){
        fs.writeFileSync(cacheBig,Buffer.alloc(2*1024*1024,k));
        const res=await fetch(`http://127.0.0.1:${port}/episode/assets/big.bin`);
        assert.equal(res.status,200);
      }
      const rOther=await fetch(`http://127.0.0.1:${port}/episode/assets/other.bin`);
      assert.equal(rOther.status,200);
      const bigCheck=await (await fetch(`http://127.0.0.1:${port}/episode/assets/big.bin`)).arrayBuffer();
      sawFreshBytes=Buffer.from(bigCheck)[0]===18;
      return {
        info:{gpu:'CacheProbe'},
        browserServer:{close:async ()=>{},kill:async ()=>{},process:()=>null},
        browser:{close:async ()=>{}},
        page:{
          evaluate:async ()=>({tilesLoaded:true}),
          screenshot:async ({path:outPath})=>{
            const b=Buffer.alloc(256,0x77);
            fs.writeFileSync(outPath,b);
            return b;
          },
        },
      };
    };
    await main(
      ['--config',cacheCfg,'--frames',path.join(cacheEpDir,'frames')],
      {CHROME_EXECUTABLE:fakeBrowserPath,VEBAY_EARTH_WORKERS:'1'},
      cacheLaunch,
    );
    assert.equal(sawFreshBytes,true);
  }finally{
    fs.rmSync(tmp,{recursive:true,force:true});
  }
});
