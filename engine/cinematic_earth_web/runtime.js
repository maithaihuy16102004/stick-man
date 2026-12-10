/* global Cesium */
(() => {
  const clamp01 = value => Math.max(0, Math.min(1, value));
  const smooth = value => { const t=clamp01(value); return t*t*t*(t*(t*6-15)+10); };
  // Quintic camera easing with zero velocity and acceleration at both ends.
  // Match easing across target, distance and orientation.  The previous
  // seventh-order curve spent too long near the endpoints, then rushed the
  // middle of a short fly-in.
  const cameraSmooth = value => { const t=clamp01(value); return t*t*t*(10+t*(-15+6*t)); };
  const mix = (a,b,t) => a+(b-a)*t;
  const mixLon = (a,b,t) => { let delta=((b-a+540)%360)-180; return a+delta*t; };
  const logMix = (a,b,t) => Math.exp(mix(Math.log(Math.max(1,a)),Math.log(Math.max(1,b)),t));
  const pathSample=(points,progress)=>VebayRouteMotion.sample(points,progress,
    (a,b,t)=>Cesium.Cartesian3.lerp(a,b,t,new Cesium.Cartesian3()));
  const color = (value, fallback) => {
    const source=Array.isArray(value)?value:fallback;
    return Cesium.Color.fromBytes(source[0],source[1],source[2],source.length>3?source[3]:255);
  };
  const colorWithAlpha = (value, alpha, fallback) => {
    const source=Array.isArray(value)?value:fallback;
    const resolved=Number(alpha??(source.length>3?source[3]:255));
    return Cesium.Color.fromBytes(source[0],source[1],source[2],Math.max(0,Math.min(255,resolved)));
  };
  const shotVisible = (item, shotId) => !Array.isArray(item.visible_shots) || item.visible_shots.includes(shotId);
  const outerRings = geometry => {
    if (!geometry) return [];
    if (geometry.type==='Polygon') return geometry.coordinates.length?[geometry.coordinates[0]]:[];
    if (geometry.type==='MultiPolygon') return geometry.coordinates.map(p=>p[0]).filter(Boolean);
    return [];
  };
  const flagOverlayBatches = polygons => {
    if (!polygons.length) return [];
    const polyBbox = poly => {
      let minLon = 180, maxLon = -180, minLat = 90, maxLat = -90, count = 0;
      for (const ring of poly) for (const [lon, lat] of ring) {
        minLon = Math.min(minLon, lon); maxLon = Math.max(maxLon, lon);
        minLat = Math.min(minLat, lat); maxLat = Math.max(maxLat, lat);
        count += 1;
      }
      return { poly, minLon, maxLon, minLat, maxLat, centerLon: (minLon + maxLon) * 0.5, centerLat: (minLat + maxLat) * 0.5, count };
    };
    const infos = polygons.map(polyBbox).filter(item => item.count > 0);
    if (!infos.length) return [];
    const main = infos.reduce((best, cur) => (cur.count > best.count ? cur : best), infos[0]);
    const circDist = (a, b) => Math.abs((((a - b) + 540) % 360) - 180);
    const localInfos = infos.filter(item => circDist(item.centerLon, main.centerLon) <= 32);
    const farIslands = infos.filter(item => {
      const d = circDist(item.centerLon, main.centerLon);
      return d > 32 && d <= 135 && item.count >= 6;
    });
    const activeInfos = localInfos.length ? localInfos : infos;
    const batches = [];
    const pushCluster = cluster => {
      if (!cluster.length) return;
      const minL = Math.min(...cluster.map(i => i.minLon));
      const maxL = Math.max(...cluster.map(i => i.maxLon));
      if (maxL - minL < 180) {
        batches.push(cluster.map(i => i.poly));
      } else {
        const west = cluster.filter(i => i.centerLon < 0).map(i => i.poly);
        const east = cluster.filter(i => i.centerLon >= 0).map(i => i.poly);
        if (west.length) batches.push(west);
        if (east.length) batches.push(east);
      }
    };
    pushCluster(activeInfos);
    pushCluster(farIslands);
    return batches.length ? batches : [[main.poly]];
  };
  const flagOverlay = async (viewer,url,geometry) => {
    const polygons=geometry.type==='Polygon'?[geometry.coordinates]:geometry.type==='MultiPolygon'?geometry.coordinates:[];
    if(!polygons.length)throw new Error(`flag boundary geometry missing: ${url}`);
    const batches = flagOverlayBatches(polygons);
    const source=new Image();source.src=url;await source.decode();
    const probe=document.createElement('canvas');probe.width=64;probe.height=48;
    const probeContext=probe.getContext('2d',{willReadFrequently:true});
    probeContext.drawImage(source,0,0,64,48);
    const pixel=(px,py)=>[...probeContext.getImageData(px,py,1,1).data].slice(0,3);
    const field=pixel(1,1);
    const difference=(a,b)=>a.reduce((sum,value,index)=>sum+Math.abs(value-b[index]),0);
    const edgePoints=[[32,1],[62,1],[62,24],[62,46],[32,46],[1,46],[1,24]];
    const centeredEmblem=edgePoints.every(([px,py])=>difference(pixel(px,py),field)<45)
      &&difference(pixel(32,24),field)>70;
    const layers = [];
    for (const batch of batches) {
      const positions=batch.flat(2).map(([lon,lat])=>Cesium.Cartographic.fromDegrees(lon,lat));
      const rectangle=Cesium.Rectangle.fromCartographicArray(positions);
      const span=Cesium.Rectangle.computeWidth(rectangle);
      const height=rectangle.north-rectangle.south;
      if(span<=0||height<=0) continue;
      const maxTex=Number(viewer?.scene?.context?.maximumTextureSize||2048);
      const maxDim = batches.length > 1 ? Math.min(1536, maxTex) : Math.min(2048, maxTex);
      const widthPixels=Math.max(384,Math.min(maxDim,Math.ceil(maxDim*span/Math.max(span,height))));
      const heightPixels=Math.max(384,Math.min(maxDim,Math.ceil(maxDim*height/Math.max(span,height))));
      const canvas=document.createElement('canvas');canvas.width=widthPixels;canvas.height=heightPixels;
      const context=canvas.getContext('2d');
      const midRad=rectangle.west+span*0.5;
      const x=lon=>{
        let d=Cesium.Math.toRadians(lon)-midRad;
        while(d>Math.PI)d-=Math.PI*2;
        while(d<-Math.PI)d+=Math.PI*2;
        return (d+span*0.5)/span*widthPixels;
      };
      const y=lat=>(rectangle.north-Cesium.Math.toRadians(lat))/height*heightPixels;
      context.beginPath();
      for(const polygon of batch)for(const ring of polygon){
        ring.forEach(([lon,lat],index)=>index?context.lineTo(x(lon),y(lat)):context.moveTo(x(lon),y(lat)));
        context.closePath();
      }
      context.clip('evenodd');
      if(centeredEmblem){
        context.fillStyle=`rgb(${field.join(',')})`;
        context.fillRect(0,0,widthPixels,heightPixels);
        const bestRing=batch.reduce((best,p)=>{
          const r=Array.isArray(p)&&Array.isArray(p[0])?p[0]:[];
          return r.length>(best?.length||0)?r:best;
        },[]);
        let cxEmblem=widthPixels*0.5, cyEmblem=heightPixels*0.5, bestSpan=Math.min(widthPixels,heightPixels)*0.32;
        if(bestRing.length>=3){
          const polyPts=bestRing.map(([lon,lat])=>[x(lon),y(lat)]);
          let pMinY=Infinity,pMaxY=-Infinity;
          for(const [,py] of polyPts){if(py<pMinY)pMinY=py;if(py>pMaxY)pMaxY=py;}
          let bestW=0, bestMidX=cxEmblem, bestY=cyEmblem;
          for(const frac of [0.24,0.28,0.34,0.42,0.50,0.58,0.66,0.74,0.80]){
            const sy=pMinY+(pMaxY-pMinY)*frac;
            const xs=[];
            for(let k=0;k<polyPts.length-1;k+=1){
              const [x0,y0]=polyPts[k], [x1,y1]=polyPts[k+1];
              if((y0<=sy&&y1>sy)||(y1<=sy&&y0>sy)){
                xs.push(x0+((sy-y0)/(y1-y0))*(x1-x0));
              }
            }
            xs.sort((a,b)=>a-b);
            for(let k=0;k+1<xs.length;k+=2){
              const spanW=xs[k+1]-xs[k];
              if(spanW>bestW){bestW=spanW;bestMidX=(xs[k]+xs[k+1])*0.5;bestY=sy;}
            }
          }
          if(bestW>8){cxEmblem=bestMidX;cyEmblem=bestY;bestSpan=bestW;}
        }
        const emblemWidth=Math.max(76,Math.min(bestSpan*1.38,Math.min(widthPixels,heightPixels)*0.55));
        const emblemHeight=emblemWidth*source.naturalHeight/source.naturalWidth;
        context.drawImage(source,cxEmblem-emblemWidth*0.5,cyEmblem-emblemHeight*0.5,
          emblemWidth,emblemHeight);
      }else{
        context.drawImage(source,0,0,widthPixels,heightPixels);
      }
      const raster=context.getImageData(0,0,widthPixels,heightPixels);
      const alphaSnapshot=new Uint8ClampedArray(widthPixels*heightPixels);
      for(let p=0;p<alphaSnapshot.length;p+=1)alphaSnapshot[p]=raster.data[p*4+3];
      const radOuter=Math.max(8,Math.round(Math.min(widthPixels,heightPixels)*0.025));
      const radInner=Math.max(16,Math.round(Math.min(widthPixels,heightPixels)*0.055));
      const diagOuter=Math.round(radOuter*0.7);
      const diagInner=Math.round(radInner*0.7);
      const hasGapAt=(px,py,r,d)=>{
        for(const [dx,dy] of [[-r,0],[r,0],[0,-r],[0,r],[-d,-d],[d,d],[-d,d],[d,-d]]){
          const nx=px+dx, ny=py+dy;
          if(nx<0||nx>=widthPixels||ny<0||ny>=heightPixels||alphaSnapshot[ny*widthPixels+nx]<64)return true;
        }
        return false;
      };
      for(let py=0;py<heightPixels;py+=1){
        for(let px=0;px<widthPixels;px+=1){
          const a0=alphaSnapshot[py*widthPixels+px];
          if(!a0)continue;
          const mul=hasGapAt(px,py,radOuter,diagOuter)?1.0:(hasGapAt(px,py,radInner,diagInner)?0.72:0.42);
          raster.data[(py*widthPixels+px)*4+3]=Math.round(a0*mul);
        }
      }
      context.putImageData(raster,0,0);
      const provider=await Cesium.SingleTileImageryProvider.fromUrl(canvas.toDataURL('image/png'),{rectangle});
      const layer=viewer.imageryLayers.addImageryProvider(provider);layer.alpha=0;layer.show=false;
      layers.push(layer);
    }
    return layers;
  };
  const simplify = (ring, threshold=.08) => {
    if(ring.length<4)return ring;
    const out=[ring[0]]; let previous=ring[0];
    for(let i=1;i<ring.length-1;i+=1){const point=ring[i];if(Math.hypot(point[0]-previous[0],point[1]-previous[1])>=threshold){out.push(point);previous=point;}}
    out.push(out[0]); return out;
  };
  const routeSamples = (source,height=42000,smoothPath=false,arcCurve=0) => {
    const input=source||[]; if(input.length<2)return {points:[],rotations:[]};
    // Keep the supplied waypoints as the geographic authority. Unwrap the
    // dateline and remove duplicate nodes before rounding only local corners.
    let anchors=[];
    for(const raw of input){
      const lat=Number(raw[1]),lon=Number(raw[0]);
      if(!Number.isFinite(lat)||!Number.isFinite(lon))continue;
      const previous=anchors.at(-1);
      const unwrapped=previous?previous[0]+((lon-previous[0]+540)%360)-180:lon;
      if(!previous||Math.hypot(unwrapped-previous[0],lat-previous[1])>1e-5)anchors.push([unwrapped,lat]);
    }
    if(anchors.length<2)return {points:[],rotations:[]};
    if(smoothPath&&anchors.length>2){
      // Preserve exact endpoints while turning sparse river/maritime waypoints into
      // natural organic splines via 3 passes of 0.25/0.75 Chaikin rounding.
      for(let pass=0;pass<3;pass+=1){
        const rounded=[anchors[0]];
        for(let i=0;i<anchors.length-1;i+=1){
          const a=anchors[i],b=anchors[i+1];
          rounded.push([mix(a[0],b[0],.25),mix(a[1],b[1],.25)]);
          rounded.push([mix(a[0],b[0],.75),mix(a[1],b[1],.75)]);
        }
        rounded.push(anchors.at(-1));
        anchors=rounded;
      }
    }
    const geo=[];
    const alts=[];
    let totalKm=0;
    if(arcCurve>0&&anchors.length===2){
      const [lon0,lat0]=anchors[0], [lon1,lat1]=anchors[1];
      const meanLat=(lat0+lat1)*Math.PI/360;
      const dLon=lon1-lon0, dLat=lat1-lat0;
      const chordDeg=Math.hypot(dLon*Math.cos(meanLat),dLat)||1;
      totalKm=111.2*chordDeg;
      const steps=Math.max(24,Math.ceil(totalKm/35));
      // Perpendicular bow in local degree space so long N-S or E-W connectors curve gracefully.
      let nx=-dLat, ny=dLon*Math.cos(meanLat);
      const nLen=Math.hypot(nx,ny)||1; nx/=nLen; ny/=nLen;
      if(nx<0){nx=-nx; ny=-ny;}
      const midLon=(lon0+lon1)*.5+(nx*chordDeg*arcCurve)/Math.max(.35,Math.cos(meanLat));
      const midLat=Math.max(-84,Math.min(84,(lat0+lat1)*.5+ny*chordDeg*arcCurve));
      const archH=Math.min(260000,totalKm*90);
      for(let step=0;step<=steps;step+=1){
        const t=step/steps, u=1-t;
        const qlon=u*u*lon0+2*u*t*midLon+t*t*lon1;
        const qlat=u*u*lat0+2*u*t*midLat+t*t*lat1;
        geo.push([qlon,qlat]);
        alts.push(height+Math.sin(Math.PI*t)*archH);
      }
    }else{
      for(let segment=0;segment<anchors.length-1;segment+=1){
        const [lon0,lat0]=anchors[segment], [lon1,lat1]=anchors[segment+1];
        const meanLat=(lat0+lat1)*Math.PI/360;
        const km=111.2*Math.hypot((lon1-lon0)*Math.cos(meanLat),lat1-lat0);
        const steps=Math.max(1,Math.ceil(km/35));
        for(let step=segment?1:0;step<=steps;step+=1){const t=step/steps;geo.push([mix(lon0,lon1,t),mix(lat0,lat1,t)]);alts.push(height);}
      }
    }
    const points=geo.map(([lon,lat],idx)=>Cesium.Cartesian3.fromDegrees(lon,lat,alts[idx]??height));
    const rotations=geo.map((point,index)=>{const next=geo[Math.min(geo.length-1,index+1)],prev=geo[Math.max(0,index-1)];const dLon=(next[0]-prev[0])*Math.cos(point[1]*Math.PI/180);const dLat=next[1]-prev[1];return -Math.atan2(dLat,dLon);});
    return {points,rotations,geo};
  };
  const routePositions = points => routeSamples(points).points;
  const routeMarkerSvg = kind => {
    const paths={
      aircraft:'<ellipse cx="11" cy="14" rx="11" ry="8" fill="#030a14" opacity="0.45"/><path d="M-7 9.2L4 12M-7 14.8L4 12" stroke="#dbeafe" stroke-width="1.3" stroke-linecap="round" opacity="0.72"/><path d="M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z" fill="#f8fafc" stroke="#04101c" stroke-width="1.2" transform="rotate(90 12 12)"/>',
      boat:'<ellipse cx="11" cy="14" rx="18" ry="8" fill="#112941" opacity="0.28"/><path d="M-2 10.6L-15 6.0M-2 15.4L-15 20.0M-4 13H-17" stroke="#FFFDF5" stroke-width="1.7" stroke-linecap="round" opacity="0.90"/><path d="M-3 8.0L17.5 8.0Q28.5 8.6 31.5 13.0Q28.5 17.4 17.5 18.0L-3 18.0Q-6.5 13 -3 8.0Z" fill="#203B53" stroke="#FFFDF5" stroke-width="1.35"/><path d="M-1.2 9.4L17.2 9.4Q25.4 9.8 28.4 13.0Q25.4 16.2 17.2 16.6L-1.2 16.6Z" fill="#FF796B"/><rect x="3.0" y="9.2" width="11.2" height="7.6" rx="2.4" fill="#FFFDF5" stroke="#203B53" stroke-width="0.9"/><rect x="5.8" y="10.2" width="6.4" height="5.6" rx="1.6" fill="#FFCB45" stroke="#203B53" stroke-width="0.8"/><circle cx="19.8" cy="13.0" r="2.2" fill="#35C9A5" stroke="#FFFDF5" stroke-width="0.8"/><circle cx="-0.4" cy="13.0" r="2.0" fill="none" stroke="#FFCB45" stroke-width="1.2"/>',
      ship:'<ellipse cx="8" cy="13" rx="20" ry="9" fill="#020812" opacity="0.30"/><path d="M-4 10.6L-18 5.2M-4 15.4L-18 20.8M-6 13H-20" stroke="#e6fbff" stroke-width="1.55" stroke-linecap="round" opacity="0.90"/><path d="M-5 8.2L23.5 8.2L32.8 13L23.5 17.8L-5 17.8Q-8.2 13 -5 8.2Z" fill="#203B53" stroke="#FFFDF5" stroke-width="1.25"/><path d="M-2.2 9.4L22.2 9.4L29.6 13L22.2 16.6L-2.2 16.6Z" fill="#FF796B" opacity="0.95"/><rect x="0.2" y="10.0" width="3.8" height="6.0" rx="0.6" fill="#FFCB45" stroke="#203B53" stroke-width="0.65"/><rect x="4.6" y="10.0" width="4.0" height="6.0" rx="0.6" fill="#35B8E5" stroke="#203B53" stroke-width="0.65"/><rect x="9.2" y="10.0" width="4.0" height="6.0" rx="0.6" fill="#35C9A5" stroke="#203B53" stroke-width="0.65"/><rect x="13.8" y="10.0" width="3.8" height="6.0" rx="0.6" fill="#FFCB45" stroke="#203B53" stroke-width="0.65"/><rect x="-3.4" y="9.1" width="3.2" height="7.8" rx="0.6" fill="#FFFDF5" stroke="#203B53" stroke-width="0.7"/><circle cx="29.6" cy="13.0" r="1.5" fill="#FFCB45"/>',
      satellite:'<ellipse cx="12" cy="13" rx="18" ry="10" fill="#020812" opacity="0.30"/><line x1="-10" y1="13" x2="34" y2="13" stroke="#f8fafc" stroke-width="2.4"/><rect x="-9" y="1.5" width="5.2" height="23" rx="0.9" fill="#FFCB45" stroke="#203B53" stroke-width="0.8"/><rect x="-2.4" y="2.4" width="4.8" height="21.2" rx="0.8" fill="#35B8E5" stroke="#203B53" stroke-width="0.8"/><rect x="21.6" y="2.4" width="4.8" height="21.2" rx="0.8" fill="#35B8E5" stroke="#203B53" stroke-width="0.8"/><rect x="27.8" y="1.5" width="5.2" height="23" rx="0.9" fill="#FFCB45" stroke="#203B53" stroke-width="0.8"/><line x1="-9" y1="13" x2="33" y2="13" stroke="#203B53" stroke-width="0.7" opacity="0.65"/><rect x="6.5" y="9.5" width="11" height="7.0" rx="1.6" fill="#FFFDF5" stroke="#203B53" stroke-width="0.9"/><rect x="9.6" y="6.8" width="4.8" height="12.4" rx="1.2" fill="#FFFDF5" stroke="#35C9A5" stroke-width="1.0"/><circle cx="12" cy="13" r="1.6" fill="#FF796B"/>',
      train:'<ellipse cx="12" cy="13" rx="12" ry="6.5" fill="#020812" opacity="0.40"/><rect x="1" y="7.5" width="10" height="9" rx="1.5" fill="#d8eef8"/><path d="M11 7.5h6.5c2.8 0 4.8 1.9 5.5 4.5.3 1.1-.4 4.5-2.2 4.5H11V7.5z" fill="#ffffff"/><rect x="13" y="9.8" width="6.2" height="2.6" rx="1" fill="#0d2236"/><rect x="3.5" y="9.8" width="5.5" height="2.4" rx="0.6" fill="#1d4466"/><line x1="2" y1="15.0" x2="21.5" y2="15.0" stroke="#22c7e8" stroke-width="1.5"/>',
      logistics:'<path d="M3 7h12v9H3z"/><path d="M15 10h4l3 4v2h-7z"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
      unit:'<path d="M3 9h14l4 4v4H3z"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="18" r="2"/><path d="M8 6h7v3H8z"/>',
    };
    const body=paths[kind]||paths.aircraft;
    return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="-22 -2 62 30"><g fill="#fff8df" stroke="#07131e" stroke-width="1.05" stroke-linejoin="round">${body}</g></svg>`);
  };
  const routeFocusSvg='data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><defs><radialGradient id="g"><stop offset="0" stop-color="white" stop-opacity=".14"/><stop offset=".55" stop-color="white" stop-opacity=".04"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient></defs><circle cx="64" cy="64" r="64" fill="url(#g)"/></svg>');
  const endpointLabelOffset = (scene, anchor, neighbor, label, fontSize, width, height) =>
    new Cesium.CallbackProperty(() => {
      const a=scene.cartesianToCanvasCoordinates(anchor);
      const b=scene.cartesianToCanvasCoordinates(neighbor);
      if(!a||!b)return new Cesium.Cartesian2(0,28);
      const dx=b.x-a.x,dy=b.y-a.y,length=Math.hypot(dx,dy)||1;
      const distance=Math.max(64,width*.115),side=22;
      const halfLabel=Math.min(width*.26,label.length*fontSize*.30+12);
      const x=Math.max(halfLabel+width*.045,Math.min(width-halfLabel-width*.045,
        a.x+dx/length*distance-dy/length*side));
      const y=Math.max(height*.12,Math.min(height*.82,
        a.y+dy/length*distance+dx/length*side));
      return new Cesium.Cartesian2(x-a.x,y-a.y);
    },false);
  const ringCenter = ring => {
    if(!ring||!ring.length)return null;
    let west=180,east=-180,south=90,north=-90;
    for(const [lon,lat] of ring){west=Math.min(west,lon);east=Math.max(east,lon);south=Math.min(south,lat);north=Math.max(north,lat);}
    return [(west+east)/2,(south+north)/2];
  };

  async function boot(){
    await Promise.all([
      document.fonts.load('700 21px BeVietnamPro'),
      document.fonts.load('800 24px Baloo2').catch(()=>{}),
    ]);
    const config=await fetch('/runtime/config.json').then(r=>r.json());
    const artProfile=String(config.art_direction_profile||'').toLowerCase();
    const isCuriousEarth=artProfile==='curious_earth'||artProfile==='animated_editorial_earth_v23'
      ||String(config.map_visuals?.cinematic_grade||'').toLowerCase()==='curious_earth';
    if(document.body)document.body.classList.toggle('curious-earth',isCuriousEarth);
    const ci=Object.assign({
      show_round_flag_badge:true,
      show_territory_fill:false,
      show_polygon_flag_texture:true,
      flag_render_mode:'territory_texture',
      flag_territory_alpha:0.54,
      show_boundary:true,
      show_country_label:true,
      badge_diameter_px:72,
      badge_border_color:'#FFFDF5',
      badge_border_px:4.5,
      badge_shadow_color:'rgba(17, 41, 65, 0.34)',
      pill_bg_color:'#FFFDF5',
      pill_text_color:'#203B53',
      persist_across_shots:true,
      backface_occlusion:true,
    },config.country_identity||{});
    const imageryGrade={
      brightness:isCuriousEarth?Number(config.map_visuals?.cesium_brightness??1.08):1.11,
      contrast:isCuriousEarth?Number(config.map_visuals?.cesium_contrast??1.05):1.16,
      saturation:isCuriousEarth?Number(config.map_visuals?.cesium_saturation??1.14):1.12,
      gamma:isCuriousEarth?Number(config.map_visuals?.cesium_gamma??1.04):1.0,
    };
    const softPopScale=p=>{
      const t=clamp01(p);
      if(t<=0.45){
        const u=t/0.45;
        return 0.15+(1.12-0.15)*(1-Math.pow(1-u,3));
      }
      if(t<=0.78){
        const u=(t-0.45)/0.33;
        return 1.12+(0.96-1.12)*(0.5-0.5*Math.cos(Math.PI*u));
      }
      const u=(t-0.78)/0.22;
      return 0.96+(1.0-0.96)*(0.5-0.5*Math.cos(Math.PI*u));
    };
    const buildRoundFlagGroupCanvas=async (flagUrl,labelText,offset,canvasScale,showLabel=true)=>{
      const img=new Image();img.src=flagUrl;await img.decode();
      const badgeD=Math.max(30,Math.round(Number(ci.badge_diameter_px||56)*canvasScale));
      const borderPx=Math.max(2,Math.round(Number(ci.badge_border_px||4)*canvasScale));
      const r=badgeD*0.5;
      const label=showLabel?String(labelText||'').trim():'';
      const fontPx=Math.max(12,Math.round(18*canvasScale));
      const measureCtx=document.createElement('canvas').getContext('2d');
      const fontSpec=`800 ${fontPx}px ${isCuriousEarth?'Baloo2, BeVietnamPro':'BeVietnamPro'}, sans-serif`;
      measureCtx.font=fontSpec;
      const textW=label?Math.ceil(measureCtx.measureText(label).width):0;
      const pillPadX=Math.max(8,Math.round(12*canvasScale));
      const pillH=Math.max(24,Math.round(32*canvasScale));
      const pillOverlap=label?Math.round(badgeD*0.22):0;
      const pillW=label?Math.max(44,textW+pillPadX*2+pillOverlap*0.45):0;
      const ox=Number(offset?.[0]??0)*canvasScale;
      const oy=Number(offset?.[1]??-34)*canvasScale;
      const margin=Math.max(18,Math.round(18*canvasScale));
      const leftRel=label?(ox<-10?-(r+borderPx+(pillW-pillOverlap)):-(r+borderPx)):-(r+borderPx);
      const rightRel=label?(ox<-10?(r+borderPx):(r+borderPx+(pillW-pillOverlap))):(r+borderPx);
      const minX=Math.min(0,ox+leftRel)-margin;
      const maxX=Math.max(0,ox+rightRel)+margin;
      const minY=Math.min(0,oy-Math.max(r+borderPx,pillH*0.5))-margin;
      const maxY=Math.max(0,oy+Math.max(r+borderPx,pillH*0.5))+margin;
      const W=Math.max(64,Math.ceil(maxX-minX));
      const H=Math.max(64,Math.ceil(maxY-minY));
      const dotX=-minX, dotY=-minY;
      const badgeCx=dotX+ox, badgeCy=dotY+oy;
      const cv=document.createElement('canvas');cv.width=W;cv.height=H;
      const ctx=cv.getContext('2d');
      const dist=Math.hypot(ox,oy);
      if(dist>r*0.65){
        const midX=dotX+ox*0.5;
        const midY=dotY+oy*0.5-Math.sign(ox||1)*Math.min(18,dist*0.16);
        ctx.save();ctx.lineCap='round';ctx.beginPath();ctx.moveTo(dotX,dotY);
        ctx.quadraticCurveTo(midX,midY,badgeCx,badgeCy);
        ctx.strokeStyle='rgba(32, 59, 83, 0.52)';ctx.lineWidth=Math.max(3,Math.round(4.4*canvasScale));ctx.stroke();
        ctx.strokeStyle=String(ci.badge_border_color||'#FFFDF5');ctx.lineWidth=Math.max(1.8,Math.round(2.4*canvasScale));ctx.stroke();
        ctx.restore();
      }
      ctx.save();ctx.beginPath();ctx.arc(dotX,dotY,Math.max(4,Math.round(5.2*canvasScale)),0,Math.PI*2);
      ctx.fillStyle='#FFCB45';ctx.fill();ctx.lineWidth=Math.max(2,Math.round(2.2*canvasScale));ctx.strokeStyle='#FFFDF5';ctx.stroke();ctx.restore();
      if(label){
        const onLeft=ox<-10;
        const px=onLeft?(badgeCx-r+pillOverlap-pillW):(badgeCx+r-pillOverlap);
        const py=badgeCy-pillH*0.5;
        ctx.save();ctx.shadowColor=String(ci.badge_shadow_color||'rgba(17, 41, 65, 0.34)');
        ctx.shadowBlur=Math.round(10*canvasScale);ctx.shadowOffsetY=Math.round(4*canvasScale);
        ctx.beginPath();ctx.roundRect(px,py,pillW,pillH,pillH*0.5);
        ctx.fillStyle=String(ci.pill_bg_color||'#FFFDF5');ctx.fill();ctx.restore();
        ctx.save();ctx.beginPath();ctx.roundRect(px,py,pillW,pillH,pillH*0.5);
        ctx.lineWidth=Math.max(1.5,Math.round(2.2*canvasScale));
        ctx.strokeStyle=isCuriousEarth?'#8DE6EE':'rgba(242, 201, 107, 0.72)';ctx.stroke();
        ctx.font=fontSpec;ctx.textAlign='center';ctx.textBaseline='middle';
        ctx.fillStyle=String(ci.pill_text_color||'#203B53');
        const textCenterX=onLeft?(px+(pillW-pillOverlap*0.45)*0.5):(px+pillOverlap*0.45+(pillW-pillOverlap*0.45)*0.5);
        ctx.fillText(label,textCenterX,badgeCy+Math.round(1*canvasScale));ctx.restore();
      }
      ctx.save();ctx.shadowColor=String(ci.badge_shadow_color||'rgba(17, 41, 65, 0.34)');
      ctx.shadowBlur=Math.round(12*canvasScale);ctx.shadowOffsetY=Math.round(4*canvasScale);
      ctx.beginPath();ctx.arc(badgeCx,badgeCy,r+borderPx*0.5,0,Math.PI*2);
      ctx.fillStyle=String(ci.badge_border_color||'#FFFDF5');ctx.fill();ctx.restore();
      ctx.save();ctx.beginPath();ctx.arc(badgeCx,badgeCy,r,0,Math.PI*2);ctx.closePath();ctx.clip();
      const iw=img.naturalWidth||img.width||64, ih=img.naturalHeight||img.height||48;
      const coverScale=Math.max(badgeD/iw,badgeD/ih);
      const drawW=iw*coverScale, drawH=ih*coverScale;
      ctx.drawImage(img,badgeCx-drawW*0.5,badgeCy-drawH*0.5,drawW,drawH);
      ctx.restore();
      ctx.save();ctx.beginPath();ctx.arc(badgeCx,badgeCy,r,0,Math.PI*2);
      ctx.lineWidth=borderPx;ctx.strokeStyle=String(ci.badge_border_color||'#FFFDF5');ctx.stroke();
      ctx.beginPath();ctx.arc(badgeCx,badgeCy,Math.max(2,r-borderPx*0.55),-Math.PI*0.82,-Math.PI*0.18);
      ctx.lineWidth=Math.max(1,borderPx*0.45);ctx.strokeStyle='rgba(255,255,255,0.55)';ctx.stroke();ctx.restore();
      return {image:cv,width:W,height:H,dotX,dotY};
    };
    const boundaries=await fetch('/runtime/boundaries.geojson').then(r=>r.json());
    const imagery=await Cesium.SingleTileImageryProvider.fromUrl('/nasa/earth.jpg',{
      rectangle:Cesium.Rectangle.MAX_VALUE,tileWidth:config.imagery.width,tileHeight:config.imagery.height,
    });
    const viewer=new Cesium.Viewer('earth',{
      animation:false,baseLayer:false,baseLayerPicker:false,fullscreenButton:false,geocoder:false,
      homeButton:false,infoBox:false,navigationHelpButton:false,sceneModePicker:false,
      selectionIndicator:false,timeline:false,useDefaultRenderLoop:false,
      useBrowserRecommendedResolution:false,contextOptions:{webgl:{alpha:false,antialias:true,preserveDrawingBuffer:true}},
    });
    const base=viewer.imageryLayers.addImageryProvider(imagery);
    base.brightness=imageryGrade.brightness;base.contrast=imageryGrade.contrast;base.saturation=imageryGrade.saturation;base.gamma=imageryGrade.gamma;
    const regionalLayers=[];let globalTileLayer=null;
    if(config.tiles&&config.tiles.enabled){
      try{
        const tileBounds=config.tiles.rectangle;
        if(config.tiles.full_world_low_zoom){
          const globalTiles=new Cesium.UrlTemplateImageryProvider({
            url:'/tiles/{z}/{x}/{y}.'+config.tiles.extension,
            minimumLevel:0,maximumLevel:4,rectangle:Cesium.Rectangle.MAX_VALUE,
            credit:'NASA EOSDIS GIBS',tileWidth:256,tileHeight:256,
          });
          globalTileLayer=viewer.imageryLayers.addImageryProvider(globalTiles);
          globalTileLayer.alpha=1;globalTileLayer.show=true;
          globalTileLayer.brightness=imageryGrade.brightness;globalTileLayer.contrast=imageryGrade.contrast;globalTileLayer.saturation=imageryGrade.saturation;globalTileLayer.gamma=imageryGrade.gamma;
        }
        if(config.tiles.maximum_level>=5){
        const combinedRects=[
          ...(Array.isArray(config.tiles.rectangles)?config.tiles.rectangles:[]),
          ...(Array.isArray(config.tiles.hd_detail_rectangles)?config.tiles.hd_detail_rectangles:[]),
        ];
        const rawRectList=combinedRects.length?combinedRects:(tileBounds?[tileBounds]:[null]);
        const rectArea=b=>b?Math.abs((Number(b.east??180)-Number(b.west??-180))*(Number(b.north??85)-Number(b.south??-85))):99999;
        const rectList=[...rawRectList].sort((a,b)=>Number(a?.max_level??config.tiles.maximum_level)-Number(b?.max_level??config.tiles.maximum_level)||rectArea(b)-rectArea(a));
        const addedPieces=[];
        for(const bounds of rectList){
          const maxLvl=Number(bounds?.max_level??config.tiles.maximum_level);
          const minLvl=Math.max(5,Number(bounds?.min_level??(config.tiles.full_world_low_zoom?5:config.tiles.minimum_level)));
          if(maxLvl<5||maxLvl<minLvl)continue;
          const bWest=bounds?Number(bounds.west):-180;
          const bEast=bounds?Number(bounds.east):180;
          const bSouth=bounds?Math.max(-85.05112878,Number(bounds.south)):-85.05112878;
          const bNorth=bounds?Math.min(85.05112878,Number(bounds.north)):85.05112878;
          let pieces;
          if(!bounds||(bEast-bWest)>=359.5){
            pieces=[[-180,180]];
          }else{
            const wrap=v=>((((v+180)%360)+360)%360)-180;
            const wN=wrap(bWest), eN=wrap(bEast);
            pieces=wN<eN?[[wN,eN]]:[[wN,180],[-180,eN]];
          }
          for(const [west,east] of pieces){
            if(east<=west)continue;
            const dup=addedPieces.some(p=>p.minLvl<=minLvl&&p.maxLvl>=maxLvl&&p.west<=west&&p.east>=east&&p.south<=bSouth&&p.north>=bNorth);
            if(dup)continue;
            addedPieces.push({west,east,south:bSouth,north:bNorth,minLvl,maxLvl});
            const regional=new Cesium.UrlTemplateImageryProvider({
              url:'/tiles/{z}/{x}/{y}.'+config.tiles.extension,
              minimumLevel:minLvl,maximumLevel:maxLvl,
              rectangle:bounds?Cesium.Rectangle.fromDegrees(west,bSouth,east,bNorth):Cesium.Rectangle.MAX_VALUE,
              credit:'NASA EOSDIS GIBS',tileWidth:256,tileHeight:256,
            });
            const layer=viewer.imageryLayers.addImageryProvider(regional);
            layer.alpha=0;layer.show=false;layer.brightness=imageryGrade.brightness;layer.contrast=imageryGrade.contrast;layer.saturation=imageryGrade.saturation;layer.gamma=imageryGrade.gamma;
            regionalLayers.push(layer);
          }
        }
        }
      }catch(error){console.warn('regional NASA layer unavailable',String(error));}
    }
    const scene=viewer.scene;
    scene.highDynamicRange=true;
    scene.msaaSamples=scene.context.webgl2?Math.min(4,Number(scene.context.maximumSamples||4)):1;
    scene.fxaa=scene.msaaSamples<=1;
    // Keep directional globe lighting off for V22 default; V23 3D lighting_atmosphere enables terrain depth + directional rig when enabled.
    scene.globe.enableLighting=false;scene.globe.showGroundAtmosphere=true;
    scene.globe.baseColor=Cesium.Color.fromCssColorString(isCuriousEarth?'#1769AA':'#020610');
    scene.skyBox.show=false;scene.sun.show=false;scene.moon.show=false;
    scene.backgroundColor=Cesium.Color.fromCssColorString(String(config.map_visuals?.sky_background||(isCuriousEarth?'#0E2A47':'#000000')));
    scene.globe.maximumScreenSpaceError=0.45;scene.globe.tileCacheSize=1024;
    scene.globe.preloadAncestors=true;scene.globe.preloadSiblings=false;scene.globe.loadingDescendantLimit=24;
    scene.skyAtmosphere.show=true;
    scene.skyAtmosphere.saturationShift=isCuriousEarth?.08:-.11;
    scene.skyAtmosphere.brightnessShift=isCuriousEarth?.05:-.14;
    scene.atmosphere.dynamicLighting=Cesium.DynamicAtmosphereLightingType.SCENE_LIGHT;
    scene.atmosphere.lightIntensity=isCuriousEarth?4.4:4.0;scene.atmosphere.mieAnisotropy=.82;
    const keyLight=new Cesium.DirectionalLight({direction:new Cesium.Cartesian3(-.8,.3,.4),color:Cesium.Color.fromCssColorString(isCuriousEarth?'#fff9e8':'#fff3dc'),intensity:isCuriousEarth?1.48:1.42});
    scene.light=keyLight;scene.postProcessStages.bloom.enabled=false;
    try{
      const useCasSharpen=(config.map_visuals?.cas_sharpen!==undefined)?Boolean(config.map_visuals.cas_sharpen):(Number(config.width||1080)>=720);
      if(Cesium.PostProcessStage&&scene.postProcessStages&&useCasSharpen){
        scene.postProcessStages.add(new Cesium.PostProcessStage({
          name:'vebay_cas_sharpen',
          fragmentShader:`
            uniform sampler2D colorTexture;
            uniform vec2 colorTextureDimensions;
            uniform float u_strength;
            in vec2 v_textureCoordinates;
            void main(){
              vec2 texel=1.0/max(colorTextureDimensions,vec2(1.0));
              vec4 c=texture(colorTexture,v_textureCoordinates);
              vec3 n=texture(colorTexture,v_textureCoordinates+vec2(0.0,texel.y)).rgb;
              vec3 s=texture(colorTexture,v_textureCoordinates-vec2(0.0,texel.y)).rgb;
              vec3 e=texture(colorTexture,v_textureCoordinates+vec2(texel.x,0.0)).rgb;
              vec3 w=texture(colorTexture,v_textureCoordinates-vec2(texel.x,0.0)).rgb;
              vec3 mn=min(c.rgb,min(min(n,s),min(e,w)));
              vec3 mx=max(c.rgb,max(max(n,s),max(e,w)));
              vec3 blur=(n+s+e+w)*0.25;
              vec3 hi=c.rgb-blur;
              float localRange=length(mx-mn);
              float wSharp=clamp(u_strength*(1.0-smoothstep(0.18,0.65,localRange)),0.0,0.45);
              vec3 sharp=clamp(c.rgb+hi*wSharp,mn,mx);
              out_FragColor=vec4(sharp,c.a);
            }
          `,
          uniforms:{u_strength:0.16}
        }));
      }
    }catch(_casErr){}
    viewer.camera.frustum.fov=Cesium.Math.toRadians(44);
    const lighting3d=globalThis.VebayLightingAtmosphere?globalThis.VebayLightingAtmosphere.init(viewer,config):null;
    const activeKeyLight=lighting3d?scene.light:keyLight;
    const entity3d=(config.enable_3d_entities&&globalThis.VebayEntity3DRuntime)
      ?await globalThis.VebayEntity3DRuntime.init(viewer,config)
      :null;

    const boundaryByName=new Map();
    const boundaryByIso=new Map();
    for(const feature of boundaries.features||[]){const p=feature.properties||{};if(p.ADMIN)boundaryByName.set(String(p.ADMIN).toLowerCase(),feature);if(p.ADM0_A3)boundaryByIso.set(String(p.ADM0_A3).toUpperCase(),feature);}
    const endpointLabels=new Set();
    const countries=[];
    const badgeCanvasScale=Math.max(.64,(Number(config.width)||1080)/1080);
    const hasCameraPlan=Boolean(config.camera_plan||config.entity3d?.camera_plan||config.entity3d_plan?.camera_plan);
    const use3dCameraMode=Boolean(config.enable_3d_entities||hasCameraPlan);
    const fitBadgeInSafeZone=(pt,item)=>{
      const W=Number(config.width||540),H=Number(config.height||960);
      if(!pt||!Number.isFinite(pt.x)||!Number.isFinite(pt.y))return {ok:false,dx:0,dy:0};
      const ox=item.badgeOffsetPx?.[0]||0,oy=item.badgeOffsetPx?.[1]||0;
      if(!(hasCameraPlan||config.enable_3d_entities)){
        const bx=pt.x+ox,by=pt.y+oy;
        return {ok:bx>=W*.03&&bx<=W*.97&&by>=H*.14&&by<=H*.84,dx:0,dy:0};
      }
      if(pt.x<W*0.06||pt.x>W*0.94||pt.y<H*0.13||pt.y>H*0.82)return {ok:false,dx:0,dy:0};
      const bm=item.flag?._badgeMeta;
      if(!bm){
        const bx=pt.x+ox,by=pt.y+oy;
        return {ok:bx>=W*.14&&bx<=W*.82&&by>=H*.16&&by<=H*.78,dx:0,dy:0};
      }
      const sc=Math.max(0.75,Number(bm.scaleFn?.()??1));
      const rawL=pt.x-bm.dotX*sc,rawR=pt.x+(bm.width-bm.dotX)*sc;
      const rawT=pt.y-bm.dotY*sc,rawB=pt.y+(bm.height-bm.dotY)*sc;
      const sL=W*0.125,sR=W*0.875,sT=H*0.175,sB=H*0.760;
      let dx=0,dy=0;
      if(rawR>sR)dx=sR-rawR;
      if(rawL+dx<sL)dx=(rawR-rawL)<=(sR-sL)?(sL-rawL):((sL+sR)*0.5-(rawL+rawR)*0.5);
      if(rawB>sB)dy=sB-rawB;
      if(rawT+dy<sT)dy=(rawB-rawT)<=(sB-sT)?(sT-rawT):((sT+sB)*0.5-(rawT+rawB)*0.5);
      const fits=(rawL+dx)>=sL-1&&(rawR+dx)<=sR+1&&(rawT+dy)>=sT-1&&(rawB+dy)<=sB+1;
      const maxShiftOk=Math.abs(dx)<=W*0.24&&Math.abs(dy)<=H*0.18;
      if(item.flag)item.flag._dynShift=(fits&&maxShiftOk)?{x:dx,y:dy}:{x:0,y:0};
      return {ok:fits&&maxShiftOk,dx:fits&&maxShiftOk?dx:0,dy:fits&&maxShiftOk?dy:0};
    };
    for(const spec of config.map.countries||[]){
      const feature=boundaryByIso.get(String(spec.iso_a3||'').toUpperCase())||boundaryByName.get(String(spec.name||'').toLowerCase());
      if(!feature)continue;
      const entities=[];let reveal=0, popRaw=0;const rings=outerRings(feature.geometry);
      const popScale=()=>softPopScale(popRaw);
      const primaryBorderColor=colorWithAlpha(spec.border_color,spec.border_alpha??210,isCuriousEarth?[255,203,69,225]:[255,214,76,210]);
      const showBoundary=(spec.show_boundary??ci.show_boundary??true)!==false;
      if(showBoundary){
        for(const ring of rings){
          // Use the sourced ring for political outlines.
          const shadowPoints=simplify(ring,Number(spec.border_simplify_degrees??0)).map(([lon,lat])=>Cesium.Cartesian3.fromDegrees(lon,lat,hasCameraPlan?80:9000));
          const points=simplify(ring,Number(spec.border_simplify_degrees??0)).map(([lon,lat])=>Cesium.Cartesian3.fromDegrees(lon,lat,hasCameraPlan?180:28000));
          const borderColor=primaryBorderColor;
          const shadowBorder=hasCameraPlan?Cesium.Color.fromBytes(14,24,36,105):(isCuriousEarth?Cesium.Color.fromBytes(32,59,83,165):Cesium.Color.fromBytes(2,10,20,176));
          const shadowEntity=viewer.entities.add({polyline:{positions:new Cesium.CallbackProperty(()=>shadowPoints.slice(0,Math.max(2,Math.ceil(shadowPoints.length*reveal))),false),width:Number(spec.border_width||(hasCameraPlan?1.5:3.0))+(hasCameraPlan?1.0:3.6),material:new Cesium.ColorMaterialProperty(shadowBorder),depthFailMaterial:new Cesium.ColorMaterialProperty(shadowBorder)},show:false});
          const glowPulse=hasCameraPlan?0.08:new Cesium.CallbackProperty(()=>0.10+0.075*Math.sin((viewer.__vebayTime||0)*Math.PI*1.4),false);
          const entity=viewer.entities.add({polyline:{positions:new Cesium.CallbackProperty(()=>points.slice(0,Math.max(2,Math.ceil(points.length*reveal))),false),width:Number(spec.border_width||3.0),material:new Cesium.PolylineGlowMaterialProperty({glowPower:glowPulse,taperPower:.78,color:borderColor}),depthFailMaterial:new Cesium.ColorMaterialProperty(borderColor)},show:false});
          entities.push(shadowEntity,entity);
        }
      }
      const hasIdWindows=Array.isArray(spec.identity_windows)&&spec.identity_windows.length>0;
      const allowPolygonFlagTex=(spec.show_polygon_flag_texture??ci.show_polygon_flag_texture??true)!==false;
      const effectiveFlagMode=String(spec.flag_render_mode||ci.flag_render_mode||'territory_texture');
      const useFlagTexture=hasIdWindows
        ?(Boolean(spec.flag_url)&&spec.identity_windows.some(w=>w&&w.show_flag_tex))
        :(Boolean(spec.flag_url)&&effectiveFlagMode!=='badge_only'&&allowPolygonFlagTex);
      const showTerritoryFill=hasIdWindows
        ?true
        :(!useFlagTexture&&((spec.show_territory_fill??ci.show_territory_fill??false)!==false));
      let flagLayers=[];
      let fillAlphaProp={value:0};
      if(useFlagTexture){
        flagLayers=await flagOverlay(viewer,spec.flag_url,feature.geometry);
      }
      if(showTerritoryFill){
        const ds=await Cesium.GeoJsonDataSource.load({type:'FeatureCollection',features:[feature]},{clampToGround:false});
        viewer.dataSources.add(ds);
        for(const entity of ds.entities.values)if(entity.polygon){
          const baseColor=colorWithAlpha(spec.color,spec.alpha??58,[32,126,196,58]);
          const accentColor=Cesium.Color.fromBytes(255,203,69,255);
          entity.polygon.height=0;
          entity.polygon.extrudedHeight=(!hasCameraPlan&&spec.extrude===true)?new Cesium.CallbackProperty(()=>22000*reveal,false):undefined;
          entity.polygon.outline=false;
          entity.polygon.material=new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(()=>hasIdWindows?accentColor.withAlpha(fillAlphaProp.value):baseColor.withAlpha(baseColor.alpha*reveal),false));
          entity.show=false;
          entities.push(entity);
        }
      }
      let flag=null;const center=ringCenter([...rings].sort((a,b)=>b.length-a.length)[0]);
      const properties=feature.properties||{};
      const flagCenter=(Number.isFinite(Number(spec.flag_lon))&&Number.isFinite(Number(spec.flag_lat)))?[Number(spec.flag_lon),Number(spec.flag_lat)]:(Number.isFinite(Number(properties.LABEL_X))&&Number.isFinite(Number(properties.LABEL_Y))?[Number(properties.LABEL_X),Number(properties.LABEL_Y)]:center);
      const beaconCenter=(Number.isFinite(Number(spec.label_lon))&&Number.isFinite(Number(spec.label_lat)))?[Number(spec.label_lon),Number(spec.label_lat)]:flagCenter;
      const beaconLabel=String(spec.display_name||spec.name||'').trim();
      const showLabel=(spec.show_label!==false)&&(ci.show_country_label!==false);
      // Independent round flag medallion: never blocked by subtle_outline / show_polygon_flag_texture=false
      const showRoundBadge=Boolean(spec.flag_url)&&Boolean(flagCenter)&&(spec.show_round_flag_badge??ci.show_round_flag_badge??true)!==false&&spec.show_flag_pin!==false;
      let beaconCore=null;
      let beaconPos=null;
      let badgePos=null;
      let badgeOffsetPx=[0,0];
      if(showRoundBadge){
        const anchorCoord=beaconCenter||flagCenter;
        badgePos=Cesium.Cartesian3.fromDegrees(anchorCoord[0],anchorCoord[1],hasCameraPlan?450:68000);
        const badgeOffset=spec.badge_offset||spec.label_offset||spec.flag_pixel_offset||[0,-34];
        badgeOffsetPx=[Number(badgeOffset?.[0]??0)*badgeCanvasScale,Number(badgeOffset?.[1]??-34)*badgeCanvasScale];
        const flagOpacity=Math.max(0,Math.min(1,Number(spec.flag_alpha??250)/255));
        const grouped=await buildRoundFlagGroupCanvas(spec.flag_url,beaconLabel,badgeOffset,badgeCanvasScale,showLabel);
        flag=viewer.entities.add({
          position:badgePos,
          billboard:{
            image:grouped.image,
            width:grouped.width,
            height:grouped.height,
            scale:new Cesium.CallbackProperty(()=>popScale(),false),
            pixelOffset:new Cesium.CallbackProperty(()=>{const sc=popScale();const dx=flag?._dynShift?.x||0;const dy=flag?._dynShift?.y||0;return new Cesium.Cartesian2((grouped.width*0.5-grouped.dotX)*sc+dx,(grouped.height*0.5-grouped.dotY)*sc+dy);},false),
            disableDepthTestDistance:Number.POSITIVE_INFINITY,
            scaleByDistance:new Cesium.NearFarScalar(7e5,1.0,1.4e7,.72),
            color:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(reveal*flagOpacity),false),
          },
          show:false,
        });
        flag._dynShift={x:0,y:0};
        flag._badgeMeta={width:grouped.width,height:grouped.height,dotX:grouped.dotX,dotY:grouped.dotY,scaleFn:()=>popScale()};
        entities.push(flag);
        if(beaconLabel&&showLabel){
          endpointLabels.add(beaconLabel.toLocaleLowerCase());
          if(spec.name)endpointLabels.add(String(spec.name).trim().toLocaleLowerCase());
        }
      }else if(beaconCenter&&spec.show_country_beacon!==false){
        beaconPos=Cesium.Cartesian3.fromDegrees(beaconCenter[0],beaconCenter[1],hasCameraPlan?380:56000);
        const labelAlpha=()=>smooth(reveal*2.4);
        const beaconLabelOffset=Array.isArray(spec.label_offset)&&spec.label_offset.length>=2?[Number(spec.label_offset[0]),Number(spec.label_offset[1])]:[0,-24];
        const beaconHalo=viewer.entities.add({position:beaconPos,point:{pixelSize:new Cesium.CallbackProperty(()=>18+7*Math.sin((viewer.__vebayTime||0)*Math.PI*2.2),false),color:new Cesium.CallbackProperty(()=>primaryBorderColor.withAlpha(.28*reveal),false),outlineColor:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(.55*reveal),false),outlineWidth:1.5,disableDepthTestDistance:Number.POSITIVE_INFINITY},show:false});
        beaconCore=viewer.entities.add({position:beaconPos,point:{pixelSize:7,color:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(.95*reveal),false),outlineColor:new Cesium.CallbackProperty(()=>primaryBorderColor.withAlpha(reveal),false),outlineWidth:2.5,disableDepthTestDistance:Number.POSITIVE_INFINITY},label:beaconLabel&&showLabel?{text:beaconLabel,font:isCuriousEarth?'800 22px Baloo2, BeVietnamPro':'800 22px BeVietnamPro',fillColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromCssColorString(isCuriousEarth?'#203B53':'#FFFFFF').withAlpha(.98*labelAlpha()),false),outlineColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromCssColorString(isCuriousEarth?'#FFFDF5':'#030a14').withAlpha(.96*labelAlpha()),false),outlineWidth:4,style:isCuriousEarth?Cesium.LabelStyle.FILL:Cesium.LabelStyle.FILL_AND_OUTLINE,showBackground:true,backgroundColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromBytes(isCuriousEarth?255:4,isCuriousEarth?253:11,isCuriousEarth?245:20,Math.round(228*labelAlpha())),false),backgroundPadding:new Cesium.Cartesian2(10,5),pixelOffset:new Cesium.Cartesian2(beaconLabelOffset[0],beaconLabelOffset[1]),disableDepthTestDistance:0}:undefined,show:false});
        entities.push(beaconHalo,beaconCore);
        if(beaconLabel&&showLabel){
          endpointLabels.add(beaconLabel.toLocaleLowerCase());
          if(spec.name)endpointLabels.add(String(spec.name).trim().toLocaleLowerCase());
        }
      }
      countries.push({spec,entities,flag,flagLayers,beaconCore,beaconPos,badgePos,badgeOffsetPx,fillAlphaProp,setReveal:value=>{reveal=value;},setPopRaw:value=>{popRaw=value;}});
    }

    const markers=[];
    const markerCanvasScale=Math.max(.55,(Number(config.width)||1080)/1080);
    for(const spec of config.map.markers||[]){
      let markerAlpha=0;const isSovMarker=Boolean(spec.sovereignty_required);const markerColor=color(spec.color,isCuriousEarth?[255,203,69,255]:[255,206,66,255]);const _rawLc=Array.isArray(spec.label_color)&&spec.label_color.length>=3?spec.label_color:null;const _lcLum=_rawLc?(0.299*Number(_rawLc[0])+0.587*Number(_rawLc[1])+0.114*Number(_rawLc[2])):255;const markerLabelColor=isSovMarker?Cesium.Color.fromBytes(255,232,136,255):(isCuriousEarth&&(!_rawLc||_lcLum>155)?Cesium.Color.fromBytes(32,59,83,255):color(_rawLc,isCuriousEarth?[32,59,83,255]:[255,255,255,255]));const labelOffset=spec.label_offset||[0,28];
      const spriteKind=String(spec.marker_kind||spec.kind||'').toLowerCase();
      const useSprite=['boat','ship','satellite','aircraft','train'].includes(spriteKind)||Boolean(spec.sprite_url);
      const spritePx=Math.round(Number(spec.icon_size||78)*markerCanvasScale);
      const entity=viewer.entities.add({position:Cesium.Cartesian3.fromDegrees(Number(spec.lon),Number(spec.lat),config.enable_3d_entities?0:52000),
        ...(useSprite?{billboard:{image:spec.sprite_url||routeMarkerSvg(spriteKind),width:spritePx,height:spritePx,scale:new Cesium.CallbackProperty(()=>softPopScale(markerAlpha)*(1+0.04*Math.sin((viewer.__vebayTime||0)*Math.PI*2.2)),false),disableDepthTestDistance:Number.POSITIVE_INFINITY,color:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(markerAlpha),false)}}:{}),
        point:useSprite?undefined:{pixelSize:new Cesium.CallbackProperty(()=>7+5*markerAlpha,false),color:new Cesium.CallbackProperty(()=>markerColor.withAlpha(markerAlpha),false),outlineColor:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(markerAlpha),false),outlineWidth:2,disableDepthTestDistance:Number.POSITIVE_INFINITY},
        label:{text:String(spec.label||spec.source_label||''),font:isCuriousEarth?'800 19px Baloo2, BeVietnamPro':'700 19px BeVietnamPro',fillColor:new Cesium.CallbackProperty(()=>markerLabelColor.withAlpha(markerAlpha),false),outlineColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromCssColorString((isSovMarker||!isCuriousEarth)?'#040C18':'#FFFDF5').withAlpha(markerAlpha),false),outlineWidth:(isSovMarker||!isCuriousEarth)?4:2,style:(!isSovMarker&&isCuriousEarth)?Cesium.LabelStyle.FILL:Cesium.LabelStyle.FILL_AND_OUTLINE,showBackground:true,backgroundColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromBytes((!isSovMarker&&isCuriousEarth)?255:7,(!isSovMarker&&isCuriousEarth)?253:19,(!isSovMarker&&isCuriousEarth)?245:34,Math.round((isSovMarker?238:230)*markerAlpha)),false),backgroundPadding:new Cesium.Cartesian2(10,5),...(config.enable_3d_entities?{horizontalOrigin:Cesium.HorizontalOrigin.CENTER,verticalOrigin:Cesium.VerticalOrigin.TOP}:{}),pixelOffset:new Cesium.Cartesian2(Number(labelOffset[0]),Number(labelOffset[1])),disableDepthTestDistance:Number.POSITIVE_INFINITY},show:false});
      markers.push({spec,entity,labelOffset,setAlpha:value=>{markerAlpha=value;}});
    }
    const routes=[];
    for(const spec of config.map.routes||[]){
      const arcCurve=Number(spec.arc_curve??(spec.type==='connector'&&spec.smooth?.16:0));
      const isRiver=spec.type==='river'||spec.path_type==='RIVER_PATH';
      const useSmooth=isRiver?false:(spec.smooth!==undefined?Boolean(spec.smooth):((spec.points?.length||0)>=3));
      const sampled=routeSamples(spec.points,hasCameraPlan?Math.min(Number(spec.route_altitude||42000),900):Number(spec.route_altitude||42000),useSmooth,arcCurve);const points=sampled.points;if(points.length<2)continue;
      let reveal=0;
      const routeWidth=Math.max(4,Number(spec.width||spec.width_px||7));const baseRouteColor=color(spec.color,[255,207,76,255]);
      let routeAlpha=1.0;
      const routeColor=new Cesium.CallbackProperty(()=>baseRouteColor.withAlpha(routeAlpha),false);
      const underlayColor=new Cesium.CallbackProperty(()=>Cesium.Color.fromBytes(2,10,18,Math.round(185*routeAlpha)),false);
      const visiblePoints=new Cesium.CallbackProperty(()=>pathSample(points,reveal).visible,false);
      const cometPoints=new Cesium.CallbackProperty(()=>{const vis=pathSample(points,reveal).visible;const tailLen=Math.max(3,Math.round(points.length*.16));return vis.length<=tailLen?vis:vis.slice(vis.length-tailLen);},false);
      const underlay=viewer.entities.add({polyline:{positions:visiblePoints,width:routeWidth+8,material:new Cesium.ColorMaterialProperty(underlayColor)},show:false});
      const entity=viewer.entities.add({polyline:{positions:visiblePoints,width:routeWidth+1.5,material:new Cesium.PolylineGlowMaterialProperty({glowPower:.32,taperPower:.68,color:routeColor})},show:false});
      const cometTrail=viewer.entities.add({polyline:{positions:cometPoints,width:routeWidth+5.0,material:new Cesium.PolylineGlowMaterialProperty({glowPower:.52,taperPower:.82,color:new Cesium.CallbackProperty(()=>Cesium.Color.fromBytes(255,244,200,Math.round(242*routeAlpha)),false)})},show:false});
      // A route's exact geometry can be illustrative while the narrated
      // journey is real. Only show a traveller when the shot actually asks
      // for that object; a conceptual country connector stays an arrow.
      const schematic=spec.schematic===true||spec.fact_status==='illustrative';
      const motionText=config.shots.filter(shot=>shotVisible(spec,shot.id))
        .map(shot=>String(shot.motion_rule||'').toLowerCase()).join(',');
      const scriptedShip=/\b(ship|shipping_flow|naval_landing)\b/.test(motionText);
      const scriptedAircraft=/\b(aircraft|airplane|plane|flight)\b/.test(motionText);
      const scriptedTrain=/\b(train|rail|shinkansen)\b/.test(motionText);
      const scriptedSatellite=/\b(satellite|iss|orbit|spacecraft)\b/.test(motionText);
      const scriptedKind=(['shipping','naval_landing'].includes(spec.type)&&scriptedShip)?'ship':
        (spec.type==='flight'&&scriptedAircraft)?'aircraft':
        (spec.type==='rail'&&scriptedTrain)?'train':
        scriptedSatellite?'satellite':null;
      const rawMarkerKind=String((schematic&&!scriptedKind?'arrowhead':null)||spec.marker_kind||scriptedKind||
        (schematic?'arrowhead':({shipping:'ship',naval_landing:'ship',flight:'aircraft',rail:'train',supply:'logistics',attack:'unit',advance:'unit'}[spec.type]))||'arrowhead').toLowerCase();
      // Never draw flat 2D SVG ship/boat/aircraft sprites when real 3D GLB entities are active
      const markerKind=(config.enable_3d_entities&&['ship','boat','aircraft','satellite'].includes(rawMarkerKind))?'dot':rawMarkerKind;
      const iconKinds=new Set(['aircraft','boat','ship','satellite','train','logistics','unit']);
      const canvasScale=Math.max(.55,(Number(config.width)||1080)/1080);
      const iconPx=Math.round(112*canvasScale);
      const headVisual=iconKinds.has(markerKind)?{
        billboard:{image:routeMarkerSvg(markerKind),width:iconPx,height:iconPx,scale:new Cesium.CallbackProperty(()=>Number(spec.entity_scale||1.08)*(1+.08*Math.sin(Math.PI*reveal)),false),scaleByDistance:new Cesium.NearFarScalar(6.5e5,1.18,1.2e7,.90),rotation:new Cesium.CallbackProperty(()=>VebayRouteMotion.sampleAngle(sampled.rotations,reveal)+(markerKind==='aircraft'?.08*Math.sin(Math.PI*2*reveal):0),false),color:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(routeAlpha),false),disableDepthTestDistance:Number.POSITIVE_INFINITY}
      }:{point:{pixelSize:new Cesium.CallbackProperty(()=>8+2*Math.sin(Math.PI*reveal),false),color:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(routeAlpha),false),outlineColor:new Cesium.CallbackProperty(()=>baseRouteColor.withAlpha(routeAlpha),false),outlineWidth:2.5,disableDepthTestDistance:Number.POSITIVE_INFINITY}};
      const focus=viewer.entities.add({position:new Cesium.CallbackProperty(()=>pathSample(points,reveal).head,false),billboard:{image:routeFocusSvg,width:Math.max(84,Number(spec.focus_halo_size||118)*canvasScale),height:Math.max(84,Number(spec.focus_halo_size||118)*canvasScale),color:new Cesium.CallbackProperty(()=>baseRouteColor.withAlpha(.42*routeAlpha),false),disableDepthTestDistance:Number.POSITIVE_INFINITY},show:false});
      const head=viewer.entities.add({position:new Cesium.CallbackProperty(()=>pathSample(points,reveal).head,false),...headVisual,show:false});
      const endpoints=[];
      if(spec.show_endpoint_labels!==false){
        const endpointSpecs=[{label:spec.start_label,point:spec.points?.[0],neighbor:spec.points?.[1],threshold:.03},{label:spec.end_label,point:spec.points?.at(-1),neighbor:spec.points?.at(-2),threshold:.94}];
        for(const endpoint of endpointSpecs){
          const label=String(endpoint.label||'').trim();
          if(!label||!endpoint.point||endpointLabels.has(label.toLocaleLowerCase()))continue;
          endpointLabels.add(label.toLocaleLowerCase());
          const fontSize=Math.max(17,Math.round((Number(config.width)||1080)*.022));
          const anchor=Cesium.Cartesian3.fromDegrees(Number(endpoint.point[0]),Number(endpoint.point[1]),hasCameraPlan?420:55000);
          const neighbor=endpoint.neighbor?Cesium.Cartesian3.fromDegrees(Number(endpoint.neighbor[0]),Number(endpoint.neighbor[1]),hasCameraPlan?420:55000):anchor;
          const marker=viewer.entities.add({position:anchor,
            point:{pixelSize:7,color:baseRouteColor,outlineColor:Cesium.Color.WHITE,outlineWidth:2,disableDepthTestDistance:0},
            label:{text:label,font:`700 ${fontSize}px BeVietnamPro`,fillColor:Cesium.Color.WHITE,outlineColor:Cesium.Color.fromCssColorString('#08131d'),outlineWidth:4,style:Cesium.LabelStyle.FILL_AND_OUTLINE,pixelOffset:endpointLabelOffset(scene,anchor,neighbor,label,fontSize,config.width,config.height),disableDepthTestDistance:0},show:false});
          endpoints.push({entity:marker,anchor,threshold:endpoint.threshold});
        }
      }
      const pulseCount=hasCameraPlan?0:Math.max(0,Math.min(4,Number(spec.flow_pulses||0)));
      const pulses=[];
      for(let pulseIndex=0;pulseIndex<pulseCount;pulseIndex+=1){
        const offset=.075*(pulseIndex+1);
        const state={progress:0};
        const pulseAlpha=Math.max(.34,.82-pulseIndex*.16);
        const pulse=viewer.entities.add({
          position:new Cesium.CallbackProperty(()=>pathSample(points,state.progress).head,false),
          point:{pixelSize:10-pulseIndex,color:new Cesium.CallbackProperty(()=>baseRouteColor.withAlpha(pulseAlpha*routeAlpha),false),outlineColor:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(.88*routeAlpha),false),outlineWidth:1,disableDepthTestDistance:Number.POSITIVE_INFINITY},
          show:false,
        });
        pulses.push({entity:pulse,offset,state,index:pulseIndex});
      }
      routes.push({spec,geo:sampled.geo,entity,underlay,cometTrail,focus,head,endpoints,pulses,setReveal:value=>{reveal=value;},setAlpha:value=>{routeAlpha=value;},getReveal:()=>reveal});
    }
    const measurements=[];
    for(const spec of config.map.measurements||[]){
      const rawPts=spec.points||((spec.from&&spec.to)?[spec.from,spec.to]:[]);
      if(!Array.isArray(rawPts)||rawPts.length<2)continue;
      const p0=rawPts[0], p1=rawPts[rawPts.length-1];
      const steps=24;
      const geoPts=[];
      for(let s_i=0;s_i<=steps;s_i+=1){
        const u=s_i/steps;
        const mlon=mixLon(Number(p0[0]),Number(p1[0]),u);
        const mlat=mix(Number(p0[1]),Number(p1[1]),u);
        geoPts.push(Cesium.Cartesian3.fromDegrees(mlon,mlat,hasCameraPlan?480:46000));
      }
      let reveal=0, measAlpha=1;
      const measCol=color(spec.color,[242,201,107,255]);
      const visPts=new Cesium.CallbackProperty(()=>pathSample(geoPts,reveal).visible,false);
      const underlay=viewer.entities.add({polyline:{positions:visPts,width:Number(spec.width||3)+4,material:new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(()=>Cesium.Color.fromBytes(3,10,20,Math.round(170*measAlpha)),false))},show:false});
      const line=viewer.entities.add({polyline:{positions:visPts,width:Number(spec.width||2.6),material:new Cesium.PolylineDashMaterialProperty({color:new Cesium.CallbackProperty(()=>measCol.withAlpha(.92*measAlpha),false),dashLength:18.0})},show:false});
      const midIdx=Math.floor(geoPts.length*0.52);
      const midPt=geoPts[midIdx];
      const lblText=String(spec.label||'').trim();
      const canvasScale=Math.max(.55,(Number(config.width)||1080)/1080);
      const lblSize=Math.max(15,Math.round(20*canvasScale));
      const midLabel=lblText?viewer.entities.add({
        position:midPt,
        label:{text:lblText,font:`700 ${lblSize}px BeVietnamPro`,fillColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromBytes(255,240,188,Math.round(255*measAlpha)),false),outlineColor:new Cesium.CallbackProperty(()=>Cesium.Color.fromCssColorString('#030a14').withAlpha(.95*measAlpha),false),outlineWidth:4,style:Cesium.LabelStyle.FILL_AND_OUTLINE,pixelOffset:new Cesium.Cartesian2(Number(spec.label_offset?.[0]??0),Number(spec.label_offset?.[1]??-14)),disableDepthTestDistance:Number.POSITIVE_INFINITY},
        show:false,
      }):null;
      measurements.push({spec,underlay,line,midLabel,midPt,setReveal:value=>{reveal=value;},setAlpha:value=>{measAlpha=value;}});
    }
    const lineLayers=[];
    for(const spec of [...(config.map.front_lines||[]),...(config.map.territory_spreads||[])]){
      const points=routePositions(spec.points||spec.path);if(points.length<2)continue;
      let reveal=0;
      const entity=viewer.entities.add({polyline:{positions:new Cesium.CallbackProperty(()=>pathSample(points,reveal).visible,false),width:Math.max(3,Number(spec.width||7)),material:new Cesium.PolylineGlowMaterialProperty({glowPower:.14,taperPower:.7,color:color(spec.color,[255,206,76,255])}),depthFailMaterial:new Cesium.ColorMaterialProperty(color(spec.color,[255,206,76,255]))},show:false});
      lineLayers.push({spec,entity,setReveal:value=>{reveal=value;}});
    }
    const zones=[];
    for(const spec of [...(config.map.control_zones||[]),...(config.map.territory_spreads||[])]){
      const polygon=spec.polygon||spec.points;if(!Array.isArray(polygon)||polygon.length<3)continue;
      const rawZoneAlpha=Number(spec.alpha??64);
      const entity=rawZoneAlpha>0?viewer.entities.add({polygon:{hierarchy:polygon.map(([lon,lat])=>Cesium.Cartesian3.fromDegrees(lon,lat)),height:hasCameraPlan?3000:15000,material:color([...(spec.color||[220,70,48]),rawZoneAlpha],[220,70,48,64]),outline:true,outlineColor:color(spec.border_color||spec.color,[255,180,90,210])},show:false}):null;
      let ringEntity=null;
      if(spec.sovereignty_required||Number(spec.border_width||0)>1.5){
        const ringClosed=(polygon[0][0]===polygon[polygon.length-1][0]&&polygon[0][1]===polygon[polygon.length-1][1])?polygon:[...polygon,polygon[0]];
        const ringPositions=ringClosed.map(([lon,lat])=>Cesium.Cartesian3.fromDegrees(lon,lat,hasCameraPlan?3200:16000));
        ringEntity=viewer.entities.add({polyline:{positions:ringPositions,width:Math.max(2.5,Number(spec.border_width||3.5)),material:new Cesium.PolylineGlowMaterialProperty({glowPower:.28,taperPower:1.0,color:color(spec.border_color||[255,212,74],[255,212,74,240])})},show:false});
      }
      zones.push({spec,entity,ringEntity});
    }
    const events=[];
    for(const spec of config.map.events||[]){
      let eventProgress=0;
      const entity=viewer.entities.add({position:Cesium.Cartesian3.fromDegrees(Number(spec.lon),Number(spec.lat),hasCameraPlan?450:56000),ellipse:{semiMajorAxis:new Cesium.CallbackProperty(()=>18000+Math.sin(eventProgress*Math.PI)*90000,false),semiMinorAxis:new Cesium.CallbackProperty(()=>18000+Math.sin(eventProgress*Math.PI)*90000,false),material:new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(()=>color(spec.color,[255,100,64,255]).withAlpha(.08+.34*(1-eventProgress)),false)),outline:true,outlineColor:color(spec.color,[255,100,64,235]),height:hasCameraPlan?360:30000},show:false});
      events.push({spec,entity,setProgress:value=>{eventProgress=value;}});
    }
    const equipment=[];
    for(const spec of config.map.military_assets||[]){
      const points=routePositions(spec.path||spec.points);if(!points.length)continue;let progress=0;
      const position=new Cesium.CallbackProperty(()=>pathSample(points,progress).head,false);
      const canvasScale=(Number(config.width)||1080)/1080;
      const iconSize=Math.max(22*canvasScale,Math.min(54*canvasScale,Number(spec.size||36)*canvasScale));
      const visual=spec.sprite_url?{billboard:{image:spec.sprite_url,width:iconSize,height:iconSize,disableDepthTestDistance:Number.POSITIVE_INFINITY,scaleByDistance:new Cesium.NearFarScalar(5e5,1.0,8e6,.68)}}:{point:{pixelSize:Math.max(7*canvasScale,Math.min(14*canvasScale,iconSize*.32)),color:color(spec.color,[255,221,116,255]),outlineColor:Cesium.Color.WHITE,outlineWidth:2,disableDepthTestDistance:Number.POSITIVE_INFINITY}};
      const entity=viewer.entities.add({position,...visual,show:false});
      equipment.push({spec,entity,setProgress:value=>{progress=value;}});
    }

    function activeShot(frame){return config.shots.find(item=>frame>=item.start_frame&&frame<item.end_frame)||config.shots[config.shots.length-1];}
    function framingCenter(fallback, framing){
      if(!framing)return {lon:Number(fallback.center_lon||0),lat:Number(fallback.center_lat||15),span:90};
      const lonMin=Number(framing.lon_min);
      let lonMax=Number(framing.lon_max);
      if(lonMax<lonMin)lonMax+=360;
      const latMin=Number(framing.lat_min), latMax=Number(framing.lat_max);
      const centerLon=((((lonMin+lonMax)/2+180)%360)+360)%360-180;
      return {lon:centerLon,lat:(latMin+latMax)/2,span:Math.max(lonMax-lonMin,latMax-latMin)};
    }
    function framingRange(framing,minimum){
      if(!framing)return minimum;
      const lonMin=Number(framing.lon_min);
      let lonMax=Number(framing.lon_max);
      if(lonMax<lonMin)lonMax+=360;
      const lonSpan=Math.max(0,lonMax-lonMin);
      const latSpan=Math.max(0,Number(framing.lat_max)-Number(framing.lat_min));
      const centerLat=(Number(framing.lat_min)+Number(framing.lat_max))/2;
      const widthMeters=111320*lonSpan*Math.max(.18,Math.cos(Cesium.Math.toRadians(centerLat)));
      const heightMeters=111320*latSpan;
      const halfVerticalFov=Cesium.Math.toRadians(22);
      const aspect=Number(config.width||720)/Math.max(1,Number(config.height||1280));
      const halfHorizontalTangent=Math.tan(halfVerticalFov)*aspect;
      return Math.max(minimum,1.22*Math.max(widthMeters/(2*halfHorizontalTangent),
                                             heightMeters/(2*Math.tan(halfVerticalFov))));
    }
    const shotEndPoses=new Map();
    function getShotEndPose(shotIndex){
      if(shotEndPoses.has(shotIndex))return shotEndPoses.get(shotIndex);
      const pose=computeShotPose(shotIndex,1);
      shotEndPoses.set(shotIndex,pose);
      return pose;
    }
    function computeShotPose(shotIndex,local){
      const shot=config.shots[shotIndex]||config.shots[0];
      const camera=shot.map_camera||{};
      const from=framingCenter(camera,camera.framing_start);
      const to=framingCenter(camera,camera.framing_end||camera.framing_start);
      const globe=String(camera.projection||'').toLowerCase()==='globe';
      // A geographic reveal should resolve early, then leave most of the beat
      // to borders, routes, imagery and typography.  These defaults mirror
      // the editorial grammar used by strong map-documentary shorts instead
      // of stretching one zoom across the whole shot.
      const moveStart=Number(camera.camera_move_start??(globe?camera.globe_to_map_start:.03)??.03);
      const shotSeconds=(shot.end_frame-shot.start_frame)/Math.max(1,Number(config.fps||60));
      const authoredEnd=Number(camera.camera_move_end??(globe?camera.globe_to_map_end:.36)??.36);
      // A geographic fly-in needs enough actual screen time to be legible;
      // short authored fractions otherwise finish before the first second.
      const moveEnd=globe?Math.min(.78,Math.max(authoredEnd,Math.min(2.1,shotSeconds*.62)/shotSeconds)):authoredEnd;
      const travel=cameraSmooth((local-moveStart)/Math.max(.08,moveEnd-moveStart));
      const holdDrift=cameraSmooth((local-moveEnd)/Math.max(.08,1-moveEnd));
      let lon=mixLon(from.lon,to.lon,travel),lat=mix(from.lat,to.lat,travel),range,pitch,heading,pitchDeg;
      if(globe){
        const startLon=Number(camera.center_lon_start??from.lon-32);const endLon=Number(camera.center_lon_end??to.lon);
        lon=mixLon(startLon,endLon,travel)+.18*Math.sin(Math.PI*holdDrift);
        lat=mix(Number(camera.center_lat_start??from.lat),Number(camera.center_lat_end??to.lat),travel);
        range=logMix(Math.max(19000000,Number(camera.range_start??16800000)),Math.max(2200000,Number(camera.range_end??to.span*116000)),travel);
        // Sculpt 3D perspective depth while preventing horizon clipping across portrait mid-frame.
        pitchDeg=mix(-89.0,Number(camera.pitch_end_deg??-80.5),travel);
        pitch=Cesium.Math.toRadians(pitchDeg);
        const headingDeg=mix(-7.5,2.4,travel);
        heading=Cesium.Math.toRadians(headingDeg);
      }else{
        // Carry the actual resolved end camera (including globe zoom, portrait
        // clamping, and followRoute endpoint) into the next continuous shot so
        // shot boundaries never snap back to a coarse framing box.
        const previous=shotIndex>0?config.shots[shotIndex-1]:null;
        const previousCamera=previous?.map_camera||{};
        const previousEnd=framingCenter(previousCamera,previousCamera.framing_end||previousCamera.framing_start);
        const prevPose=previous?getShotEndPose(shotIndex-1):null;
        const lonDelta=previous?Math.abs(((previousEnd.lon-from.lon+540)%360)-180):999;
        const actualLonDelta=prevPose?Math.abs(((prevPose.lon-from.lon+540)%360)-180):999;
        const continuous=Boolean(previous&&(
          (lonDelta<18&&Math.abs(previousEnd.lat-from.lat)<18)||
          (prevPose&&actualLonDelta<18&&Math.abs(prevPose.lat-from.lat)<18)
        ));
        const startRange=continuous&&prevPose
          ?prevPose.range
          :framingRange(camera.framing_start,650000);
        if(continuous&&prevPose){
          from.lon=prevPose.lon;
          from.lat=prevPose.lat;
          lon=mixLon(from.lon,to.lon,travel);lat=mix(from.lat,to.lat,travel);
        }
        const activeRoute=routes.find(item=>item.spec.reveal_shot===shot.id&&item.geo.length>1);
        const routeMargin=activeRoute&&to.span<45?1.15:1;
        // A narrated long route needs the moving subject to remain legible.
        // The camera rule "overhead_locked" locks pitch, not the geographic
        // position.  Derive tracking from the authored motion semantics when
        // the compiler left camera_motion at its generic hold_drift default.
        const routeMotion=String(shot.motion_rule||'').toLowerCase();
        const followRoute=activeRoute&&to.span>45&&camera.route_follow!==false&&
          (camera.camera_motion==='route_follow'||/\b(shipping_flow|flight|route_draw|naval_landing)\b/.test(routeMotion));
        let endRange=framingRange(camera.framing_end||camera.framing_start,650000)*routeMargin;
        // A portrait information beat must not fall back to a small, static
        // full-Earth disk merely because its route spans many longitudes.
        // Clamp target endRange before logMix so boundary transitions stay C0-continuous.
        if(config.height>config.width&&to.span>100&&!followRoute){
          endRange=Math.min(endRange,6500000);
        }
        range=logMix(startRange,endRange,travel)*(1.0-0.08*holdDrift);
        const targetPitchDeg=Number(camera.pitch_deg??(endRange<2600000?-62.0:(endRange<5200000?-70.0:-79.0)));
        const startPitchBase=continuous&&prevPose?(prevPose.pitchDeg??-78.0):-79.0;
        pitchDeg=mix(startPitchBase,targetPitchDeg,Math.min(1.0,travel+.12*holdDrift));
        pitch=Cesium.Math.toRadians(pitchDeg);
        let headingDeg=continuous&&prevPose?mix(prevPose.headingDeg??-6.0,(followRoute?4.5:5.5)*holdDrift,travel):mix(-9.5,5.5,Math.min(1.0,travel*.65+.35*holdDrift));
        heading=Cesium.Math.toRadians(headingDeg);
        if(followRoute){
          const routeStart=Number(activeRoute.spec.reveal_start??.08);
          const routeEnd=Number(activeRoute.spec.reveal_end??.86);
          const progress=smooth((local-routeStart)/Math.max(.01,routeEnd-routeStart));
          const position=progress*(activeRoute.geo.length-1);
          const index=Math.min(activeRoute.geo.length-2,Math.floor(position));
          const first=activeRoute.geo[index],second=activeRoute.geo[index+1];
          const headLon=mixLon(first[0],second[0],position-index);
          const headLat=mix(first[1],second[1],position-index);
          // Establish the complete route before entering the closer moving
          // viewpoint.  A fast early push hid the departure point while its
          // label was still being introduced.
          const track=cameraSmooth((local-.18)/.36);
          lon=mixLon(lon,headLon,track);
          // BMNG's high-latitude base contains an untextured polar disk.
          // Keep the geographic subject in frame without placing that disk
          // at the camera center; the route and its WGS84 points are unchanged.
          const safeCameraLat=Number(camera.route_follow_lat_cap??67);
          lat=mix(lat,Math.min(headLat,safeCameraLat),track);
          const closeRange=Math.max(2900000,Math.min(4800000,Number(activeRoute.spec.tracking_range_m||4300000)));
          range=logMix(range,closeRange,track);
          headingDeg=mix(headingDeg,1.2,track);
          heading=Cesium.Math.toRadians(headingDeg);
        }
        return {shot,camera,globe,travel,lon,lat,range,pitch,pitchDeg,heading,headingDeg};
      }
      return {shot,camera,globe,travel,lon,lat,range,pitch,pitchDeg,heading,headingDeg:mix(-5.5,1.6,travel)};
    }
    function setFrame(frame){
      const tStart=performance.now();
      const fpsVal=Math.max(1,Number(config.fps||60));
      const timeSec=frame/fpsVal;
      const tNorm=clamp01(frame/Math.max(1,Number(config.total_frames||1)-1));
      viewer.__vebayTime=timeSec;
      const shot=activeShot(frame);const shotIndex=Math.max(0,config.shots.indexOf(shot));const local=clamp01((frame-shot.start_frame)/Math.max(1,shot.end_frame-shot.start_frame-1));

      let pose3d=null;
      let heroPreview=null;
      if(entity3d&&config.enable_3d_entities){
        const ents=config.entity3d?.entities||[];
        const heroSpec=ents.find(e=>e.role==='hero'&&(!Number.isFinite(Number(e.active_start_s))||(timeSec>=Number(e.active_start_s)-0.02&&timeSec<=Number(e.active_end_s??1e9)+0.02)))||ents.find(e=>e.role==='hero')||ents[0];
        if(heroSpec){
          const previewBase=globalThis.VebayEntity3DRuntime.sampleKeyStates(heroSpec.key_states,tNorm);
          if(previewBase){
            heroPreview={...previewBase,domain:heroSpec.domain,base_length_m:heroSpec.base_length_m,scale_mode:heroSpec.scale_mode};
          }
        }
      }
      if((hasCameraPlan||(entity3d&&config.enable_3d_entities))&&config.entity3d&&globalThis.VebayCinematicCamera){
        pose3d=globalThis.VebayCinematicCamera.evaluatePose(
          config.entity3d,
          timeSec,
          heroPreview,
        );
      }

      const fallbackPose=pose3d?null:computeShotPose(shotIndex,local);
      const activePose=pose3d||fallbackPose;
      const activeFovDeg=Math.max(28,Math.min(68,Number(pose3d?.fov_deg??fallbackPose?.fov_deg??44.0)));
      const {lon,lat,range,heading,pitch}=activePose;
      if(activePose&&activePose.fov_deg==null)activePose.fov_deg=activeFovDeg;
      const globe=Boolean(fallbackPose?.globe);
      const travel=Number(fallbackPose?.travel??0);
      let entMetrics=null;
      if(entity3d){
        entMetrics=entity3d.updateEntities(tNorm,range,config.width,config.height);
      }

      const lookAlt=(pose3d&&(pose3d.target_mode==='hero_entity'||pose3d.target_mode==='hero_wipe')&&heroPreview)?Number(heroPreview.alt_m||0):0;
      viewer.camera.frustum.fov=Cesium.Math.toRadians(activeFovDeg);
      viewer.camera.lookAt(Cesium.Cartesian3.fromDegrees(lon,lat,lookAlt),new Cesium.HeadingPitchRange(heading,pitch,range));
      if(lighting3d&&config.enable_cinematic_map){
        var lightMetrics=lighting3d.updateFrame(activePose,globalTileLayer,regionalLayers,base);
      }else{
        var lightMetrics=null;
        const light=Cesium.Cartesian3.clone(viewer.camera.direction,new Cesium.Cartesian3());Cesium.Cartesian3.add(light,Cesium.Cartesian3.multiplyByScalar(viewer.camera.right,-.54,new Cesium.Cartesian3()),light);activeKeyLight.direction=Cesium.Cartesian3.normalize(light,light);
        scene.globe.maximumScreenSpaceError=range>9000000?0.95:(range>3500000?0.72:0.55);
        const regionalBlend=globe?smooth(clamp01((travel-.22)/.22)):1;
        const backgroundBlend=globe?smooth(clamp01((travel-.72)/.28)):1;
        scene.backgroundColor=isCuriousEarth
          ?new Cesium.Color(mix(14/255,20/255,backgroundBlend),mix(42/255,74/255,backgroundBlend),mix(71/255,112/255,backgroundBlend),1)
          :new Cesium.Color(mix(0,.025,backgroundBlend),mix(0,.105,backgroundBlend),mix(.006,.16,backgroundBlend),1);
        base.brightness=imageryGrade.brightness;
        if(globalTileLayer){globalTileLayer.alpha=1;globalTileLayer.show=true;}
        for(const layer of regionalLayers){layer.alpha=regionalBlend;layer.show=regionalBlend>.005;}
      }
      const post3dMetrics=entity3d?entity3d.updatePostCamera(entMetrics?.heroState,timeSec,config.width,config.height,pose3d):null;
      const macroWeight=pose3d?(pose3d.hide_macro_badges?0.0:smooth(clamp01((range-35000)/70000))):1.0;
      let cutawaySuppression=0;
      const cutawayWindows=Array.isArray(shot.cutaway_windows)?shot.cutaway_windows:[];
      for(const win of cutawayWindows){
        const wStart=Number(win.start??0.2),wEnd=Number(win.end??0.9),wRev=Math.max(.04,Number(win.reveal??0.10));
        if(local>=wStart-.04&&local<=wEnd+.04){
          const inB=smooth((local-(wStart-.04))/Math.max(.04,wRev));
          const outB=smooth(((wEnd+.04)-local)/0.04);
          cutawaySuppression=Math.max(cutawaySuppression,Math.min(inB,outB));
        }
      }
      const inCutawayZone=(pt,marginPx=8)=>{
        if(!pt)return false;
        for(const win of cutawayWindows){
          const b=win.bounds||[0.08,0.32,0.92,0.78];
          const wStart=Number(win.start??0.2),wEnd=Number(win.end??0.9);
          if(local<wStart-.04||local>wEnd+.04)continue;
          if(pt.x>=config.width*b[0]-marginPx&&pt.x<=config.width*b[2]+marginPx&&pt.y>=config.height*b[1]-marginPx&&pt.y<=config.height*b[3]+marginPx)return true;
        }
        return false;
      };
      const currentShotIndex=config.shot_order.indexOf(shot.id);
      const isLastShot=currentShotIndex>=0&&currentShotIndex===config.shot_order.length-1;
      const nextShotId=isLastShot?null:config.shot_order[currentShotIndex+1];
      const occluder=new Cesium.EllipsoidalOccluder(Cesium.Ellipsoid.WGS84,viewer.camera.positionWC);
      for(const item of countries){
        if(Array.isArray(item.spec.identity_windows)&&item.spec.identity_windows.length>0){
          const shotWins=item.spec.identity_windows.filter(w=>w&&w.shot_id===shot.id);
          let win=shotWins.find(w=>local>=Number(w.local_start)-0.002&&local<=Number(w.local_end)+0.002);
          if(!win&&shotWins.length)win=local>=0.5?shotWins[shotWins.length-1]:shotWins[0];
          const wMode=String(win?.mode||'none');
          const visible=Boolean(win)&&wMode!=='none';
          const w0=Number(win?.local_start??0),w1=Number(win?.local_end??1),wSpan=Math.max(0.01,w1-w0);
          const winEdge=Math.min(smooth((local-w0)/0.04),smooth((w1-local)/0.04));
          const reveal=(visible?Math.max(0.85,winEdge):0)*macroWeight;
          const popProgress=((win&&win.show_badge)?clamp01((local-w0)/Math.min(0.18,wSpan*0.45)):0)*macroWeight;
          item.setReveal(reveal);
          if(item.setPopRaw)item.setPopRaw(popProgress);
          const fillAlpha=((visible&&(wMode==='accent_fill'||wMode==='character_skin'||wMode==='short_reveal')&&!win?.show_flag_tex)
            ?Math.min(0.28,Number(win?.fill_alpha??0.20))*winEdge*(1.0-0.6*cutawaySuppression):0)*macroWeight;
          if(item.fillAlphaProp)item.fillAlphaProp.value=fillAlpha;
          for(const entity of item.entities){
            if(entity.polygon){entity.show=visible&&fillAlpha>0.005&&macroWeight>0.02;}
            else{entity.show=visible&&reveal>.01&&macroWeight>0.02;}
          }
          if(item.beaconCore&&item.beaconCore.label&&item.beaconPos){
            const pt=scene.cartesianToCanvasCoordinates(item.beaconPos);
            const backOk=ci.backface_occlusion===false||occluder.isPointVisible(item.beaconPos);
            const labelInMapZone=Boolean(pt)&&backOk&&pt.x>=config.width*.08&&pt.x<=config.width*.92&&pt.y>=config.height*.265&&pt.y<=config.height*.67;
            const suppressed=cutawaySuppression>0.02&&inCutawayZone(pt);
            item.beaconCore.label.show=visible&&Boolean(win?.show_pill)&&labelInMapZone&&!suppressed&&macroWeight>0.05;
            if(item.beaconCore.point)item.beaconCore.point.show=visible&&backOk&&!suppressed&&macroWeight>0.05;
          }
          const flagAlpha=((visible&&Boolean(win?.show_flag_tex))?Math.min(0.28,Number(win?.fill_alpha??0.22))*winEdge*(1.0-cutawaySuppression):0)*macroWeight;
          for(const fl of item.flagLayers||[]){fl.alpha=flagAlpha;fl.show=flagAlpha>.005;}
          if(item.flag){
            const pt=item.badgePos?scene.cartesianToCanvasCoordinates(item.badgePos):null;
            const backOk=!item.badgePos||ci.backface_occlusion===false||occluder.isPointVisible(item.badgePos);
            const fit=fitBadgeInSafeZone(pt,item);
            const bx=pt?(pt.x+(item.badgeOffsetPx?.[0]||0)+fit.dx):0;
            const by=pt?(pt.y+(item.badgeOffsetPx?.[1]||0)+fit.dy):0;
            const onScreen=fit.ok;
            const suppressed=cutawaySuppression>0.02&&(inCutawayZone({x:bx,y:by},8)||inCutawayZone(pt,4));
            item.flag.show=visible&&Boolean(win?.show_badge)&&backOk&&onScreen&&!suppressed&&macroWeight>0.05;
          }
          continue;
        }
        const shotAllowed=!Array.isArray(item.spec.visible_shots)||item.spec.visible_shots.includes(shot.id);
        const trigger=item.spec.reveal_shot;
        const persists=(item.spec.persist_after_reveal??ci.persist_across_shots)!==false;
        const currentIndex=config.shot_order.indexOf(shot.id);
        const triggerIndex=config.shot_order.indexOf(trigger);
        const alreadyRevealed=persists&&Boolean(trigger)&&triggerIndex>=0&&currentIndex>triggerIndex;
        const visible=shotAllowed&&((!trigger||triggerIndex<0)?true:(currentIndex===triggerIndex||(persists&&currentIndex>triggerIndex)));
        const start=trigger===shot.id?Number(item.spec.reveal_start??(use3dCameraMode?.01:.12)):0;
        const end=trigger===shot.id?Number(item.spec.reveal_end??(use3dCameraMode?.14:.48)):.01;
        const nextVisible=isLastShot?true:(Boolean(nextShotId)&&(!Array.isArray(item.spec.visible_shots)||item.spec.visible_shots.includes(nextShotId))&&(persists||item.spec.reveal_shot===nextShotId||!trigger));
        const cHideAfter=Number(item.spec.hide_after??(nextVisible?1.05:0.99));
        const cExitFade=(isLastShot&&cHideAfter>1.0)?1:smooth((cHideAfter-local)/.10);
        const popProgress=alreadyRevealed?1:(visible?clamp01((local-start)/Math.max(.01,end-start)):0);
        const reveal=(alreadyRevealed?1:visible?smooth((local-start)/Math.max(.01,end-start)):0)*(visible?cExitFade:0)*macroWeight;
        item.setReveal(reveal);
        if(item.setPopRaw)item.setPopRaw(popProgress*macroWeight);
        for(const entity of item.entities)entity.show=visible&&reveal>.01&&macroWeight>.02;
        if(item.beaconCore&&item.beaconCore.label&&item.beaconPos){
          const pt=scene.cartesianToCanvasCoordinates(item.beaconPos);
          const backOk=ci.backface_occlusion===false||occluder.isPointVisible(item.beaconPos);
          const labelInMapZone=Boolean(pt)&&backOk&&pt.x>=config.width*.08&&pt.x<=config.width*.92&&pt.y>=config.height*.265&&pt.y<=config.height*.67;
          const suppressed=cutawaySuppression>0.02&&inCutawayZone(pt);
          item.beaconCore.label.show=visible&&reveal>.04&&labelInMapZone&&!suppressed&&macroWeight>.05;
          if(item.beaconCore.point)item.beaconCore.point.show=visible&&reveal>.02&&backOk&&!suppressed&&macroWeight>.05;
          for(const ent of item.entities)if(ent!==item.beaconCore&&ent.point)ent.show=visible&&reveal>.02&&backOk&&!suppressed&&macroWeight>.05;
        }
        const allowTex=(item.spec.show_polygon_flag_texture??ci.show_polygon_flag_texture??true)!==false;
        const effectiveMode=String(item.spec.flag_render_mode||ci.flag_render_mode||'territory_texture');
        const defaultTexAlpha=effectiveMode==='subtle_outline'?.38:(ci.flag_territory_alpha??.54);
        const maxAllowedAlpha=effectiveMode==='subtle_outline'?.48:.85;
        const rawTexAlpha=Number(item.spec.flag_territory_alpha??defaultTexAlpha);
        const cutawayTexMul=cutawaySuppression>0.02?mix(1.0,0.68,cutawaySuppression):1.0;
        const flagAlpha=allowTex?Math.max(0,Math.min(maxAllowedAlpha,rawTexAlpha))*reveal*cutawayTexMul*macroWeight:0;
        for(const fl of item.flagLayers||[]){fl.alpha=flagAlpha;fl.show=visible&&flagAlpha>.005;}
        if(item.flag){
          const flagShots=item.spec.flag_visible_shots||item.spec.visible_shots;
          const pt=item.badgePos?scene.cartesianToCanvasCoordinates(item.badgePos):null;
          const backOk=!item.badgePos||ci.backface_occlusion===false||occluder.isPointVisible(item.badgePos);
          const fit=fitBadgeInSafeZone(pt,item);
          const bx=pt?(pt.x+(item.badgeOffsetPx?.[0]||0)+fit.dx):0;
          const by=pt?(pt.y+(item.badgeOffsetPx?.[1]||0)+fit.dy):0;
          const onScreen=fit.ok;
          const suppressed=cutawaySuppression>0.02&&(inCutawayZone({x:bx,y:by},8)||inCutawayZone(pt,4));
          item.flag.show=visible&&reveal>.02&&backOk&&onScreen&&!suppressed&&macroWeight>.05&&(!Array.isArray(flagShots)||flagShots.includes(shot.id));
        }
      }
      for(const item of markers){const eligible=shotVisible(item.spec,shot.id);const staysNext=isLastShot||(Boolean(nextShotId)&&shotVisible(item.spec,nextShotId));const start=Number(item.spec.reveal_start??item.spec.start??.06);const end=Number(item.spec.hide_after??item.spec.end??(isLastShot?1.05:(staysNext?1.05:.98)));const fadeIn=smooth((local-start)/Math.max(.04,Number(item.spec.reveal_duration??.10)));const fadeOut=(end>1.0)?1:smooth((end-local)/Math.max(.04,Number(item.spec.exit_duration??.10)));const mPos=Cesium.Cartesian3.fromDegrees(Number(item.spec.lon),Number(item.spec.lat),use3dCameraMode?0:52000);const backOk=occluder.isPointVisible(mPos);const pt=scene.cartesianToCanvasCoordinates(mPos);const isSov=Boolean(item.spec.sovereignty_required);const halfW=Math.min(config.width*0.34,Math.max(96,String(item.spec.label||item.spec.source_label||'').length*7.4+28));const dynOffX=use3dCameraMode&&pt?(Math.max(config.width*0.125+halfW,Math.min(config.width*0.855-halfW,pt.x+Number(item.labelOffset?.[0]??0)))-pt.x):Number(item.labelOffset?.[0]??0);const baseOffY=Number(item.labelOffset?.[1]??28);const dynOffY=(use3dCameraMode&&isSov&&pt)?(Math.max(config.height*0.185,Math.min(config.height*0.675,pt.y+baseOffY))-pt.y):baseOffY;if(use3dCameraMode&&item.entity?.label){item.entity.label.pixelOffset=new Cesium.Cartesian2(dynOffX,dynOffY);}const inSafeY=!use3dCameraMode||isSov||(Boolean(pt)&&pt.y>=config.height*0.16&&pt.y<=config.height*0.78);const onCanvasSov=!isSov||(Boolean(pt)&&pt.x>=-40&&pt.x<=config.width+40&&pt.y>=config.height*0.12&&pt.y<=config.height*0.82);const labelPt=pt?{x:pt.x+dynOffX,y:pt.y+dynOffY}:null;const markerInCut=cutawaySuppression>0&&(inCutawayZone(pt,28)||inCutawayZone(labelPt,34));const cutMul=(!backOk||!inSafeY||!onCanvasSov||markerInCut)?Math.max(0,backOk&&inSafeY&&onCanvasSov?1-1.45*cutawaySuppression:0):1;const effMacro=isSov?Math.max(macroWeight,0.96):macroWeight;const alpha=(eligible?Math.min(fadeIn,fadeOut)*cutMul:0)*effMacro;item.setAlpha(alpha);item.entity.show=alpha>.02;}
      const disclosure=document.getElementById('schematic-disclosure');let disclosureText='';let disclosureTop='73.5%';let disclosureRight='10%';
      for(const item of routes){const visible=shotVisible(item.spec,shot.id);const staysNext=isLastShot||(Boolean(nextShotId)&&shotVisible(item.spec,nextShotId));const rHideAfter=Number(item.spec.hide_after??(staysNext?1.05:.99));const rExitFade=(rHideAfter>1.0)?1:smooth((rHideAfter-local)/.10);const dimShots=Array.isArray(item.spec.dim_on_shots)?item.spec.dim_on_shots:[];const dimmed=dimShots.includes(shot.id);const baseA=dimmed?Number(item.spec.dim_alpha??.38):1.0;const routeMacroWeight=(hasCameraPlan&&pose3d?.target_mode==='geo')?Math.max(macroWeight,0.85):macroWeight;const routeAlphaEff=Math.max(0,baseA*(1-1.35*cutawaySuppression)*rExitFade)*routeMacroWeight;item.setAlpha(routeAlphaEff);item.entity.show=visible&&routeAlphaEff>.04;item.underlay.show=visible&&routeAlphaEff>.04;const triggerIndex=config.shot_order.indexOf(item.spec.reveal_shot);const currentIndex=config.shot_order.indexOf(shot.id);const pastReveal=triggerIndex<0||currentIndex>triggerIndex;const start=item.spec.reveal_shot===shot.id?Number(item.spec.reveal_start??item.spec.draw_start??.08):0;const end=item.spec.reveal_shot===shot.id?Number(item.spec.reveal_end??item.spec.draw_end??.86):.01;const routeReveal=visible?(pastReveal?1:currentIndex<triggerIndex?0:smooth((local-start)/Math.max(.01,end-start))):0;item.setReveal(routeReveal);if(item.cometTrail)item.cometTrail.show=visible&&!dimmed&&routeReveal>.03&&routeReveal<.995&&routeAlphaEff>.08;item.focus.show=visible&&!dimmed&&routeReveal>.03&&routeReveal<.995&&item.spec.focus_halo!==false&&routeAlphaEff>.08;item.head.show=visible&&!dimmed&&!config.enable_3d_entities&&Boolean(item.spec.head_marker!==false)&&routeReveal>.012&&routeAlphaEff>.08;for(const endpoint of item.endpoints){const point=scene.cartesianToCanvasCoordinates(endpoint.anchor);const onScreen=point&&point.x>=0&&point.x<=config.width&&point.y>=0&&point.y<=config.height;endpoint.entity.show=visible&&routeReveal>=endpoint.threshold&&Boolean(onScreen)&&!(cutawaySuppression>0.02&&inCutawayZone(point))&&routeAlphaEff>.08;}const completed=routeReveal>.995;const cycleSeconds=Math.max(2.4,Number(item.spec.pulse_cycle_seconds||3.6));for(const pulse of item.pulses||[]){pulse.state.progress=completed?(((frame/config.fps)/cycleSeconds)+pulse.index/Math.max(1,item.pulses.length))%1:Math.max(0,routeReveal-pulse.offset);pulse.entity.show=visible&&(completed||routeReveal>pulse.offset+.015)&&routeAlphaEff>.08;}if(!config.enable_3d_entities&&visible&&routeReveal>.03&&cutawaySuppression<0.05&&(item.spec.schematic===true||item.spec.fact_status==='illustrative')){disclosureText=String(item.spec.disclosure_label||'SƠ ĐỒ MINH HỌA');disclosureTop=String(item.spec.disclosure_top||'73.5%');disclosureRight=String(item.spec.disclosure_right||'10%');}}
      for(const item of measurements){const visible=shotVisible(item.spec,shot.id);const staysNext=isLastShot||(Boolean(nextShotId)&&shotVisible(item.spec,nextShotId));const mHideAfter=Number(item.spec.hide_after??(staysNext?1.05:.99));const mExitFade=(mHideAfter>1.0)?1:smooth((mHideAfter-local)/.10);const start=Number(item.spec.reveal_start??.16);const end=Number(item.spec.reveal_end??.62);const rev=visible?smooth((local-start)/Math.max(.01,end-start)):0;const mAlpha=Math.max(0,1-1.35*cutawaySuppression)*smooth((local-start+.04)/.10)*mExitFade;item.setReveal(rev);item.setAlpha(mAlpha);const showLine=visible&&rev>.01&&mAlpha>.03;item.underlay.show=showLine;item.line.show=showLine;if(item.midLabel){const pt=scene.cartesianToCanvasCoordinates(item.midPt);const onScreen=pt&&pt.x>=config.width*.08&&pt.x<=config.width*.92&&pt.y>=config.height*.26&&pt.y<=config.height*.78;item.midLabel.show=showLine&&rev>.65&&Boolean(onScreen)&&!(cutawaySuppression>0.02&&inCutawayZone(pt));}}
      if(disclosure){disclosure.textContent=disclosureText;disclosure.style.top=disclosureTop;disclosure.style.right=disclosureRight;disclosure.style.display=disclosureText?'block':'none';}
      for(const item of lineLayers){const visible=shotVisible(item.spec,shot.id);item.entity.show=visible;const triggerIndex=config.shot_order.indexOf(item.spec.reveal_shot);const currentIndex=config.shot_order.indexOf(shot.id);const pastReveal=triggerIndex<0||currentIndex>triggerIndex;const start=item.spec.reveal_shot===shot.id?Number(item.spec.reveal_start??.08):0;const end=item.spec.reveal_shot===shot.id?Number(item.spec.reveal_end??.78):.01;item.setReveal(visible?(pastReveal?1:currentIndex<triggerIndex?0:smooth((local-start)/Math.max(.01,end-start))):0);}
      for(const item of zones){const zVis=shotVisible(item.spec,shot.id)&&(!item.spec.reveal_shot||item.spec.reveal_shot===shot.id||config.shot_order.indexOf(shot.id)>config.shot_order.indexOf(item.spec.reveal_shot));if(item.entity)item.entity.show=zVis;if(item.ringEntity)item.ringEntity.show=zVis;}
      for(const item of events){const visible=shotVisible(item.spec,shot.id)&&(item.spec.event_shot===shot.id||(!item.spec.event_shot&&item.spec.reveal_shot===shot.id));const start=Number(item.spec.start??item.spec.reveal_start??.12);const end=Number(item.spec.end??item.spec.reveal_end??.72);item.entity.show=visible;item.setProgress(visible?smooth((local-start)/Math.max(.01,end-start)):0);}
      for(const item of equipment){const visible=!config.enable_3d_entities&&shotVisible(item.spec,shot.id);const start=item.spec.reveal_shot===shot.id?Number(item.spec.reveal_start??.08):0;const end=item.spec.reveal_shot===shot.id?Number(item.spec.reveal_end??.88):.01;const phase=clamp01((local-start)/Math.max(.01,end-start));const profile=String(item.spec.motion_profile||item.spec.kind||'').toLowerCase();const travel=profile.includes('air')?phase:profile.includes('ship')?cameraSmooth(phase):smooth(phase);item.entity.show=visible;item.setProgress(visible?travel:0);}
      const evalMs=Math.round((performance.now()-tStart)*100)/100;
      const heapMb=(globalThis.performance&&performance.memory&&Number.isFinite(performance.memory.usedJSHeapSize))
        ?Math.round((performance.memory.usedJSHeapSize/(1024*1024))*100)/100
        :null;
      const traceExtra=(entity3d||pose3d)?{
        eval_ms:evalMs,
        beat_id:pose3d?.beat_id||null,
        shot_id:pose3d?.shot_id||shot.id||null,
        phase_role:pose3d?.phase_role||null,
        rig:pose3d?.rig||null,
        shot_scale:pose3d?.shot_scale||null,
        target_mode:pose3d?.target_mode||null,
        intent:pose3d?.intent||null,
        transition_type:pose3d?.transition_type||null,
        transition_active:pose3d?.transition_active||'',
        is_camera_cut:Boolean(pose3d?.is_camera_cut),
        foreground_parallax:Boolean(pose3d?.foreground_parallax),
        depth_layer_count:Number(pose3d?.depth_layer_count??2),
        cam_alt_m:pose3d?.cam_alt_m??null,
        terrain_clearance_m:pose3d?.terrain_clearance_m??null,
        min_entity_clearance_m:pose3d?.min_entity_clearance_m??null,
        terrain_collision:Boolean(pose3d?.terrain_collision),
        model_camera_intersection:Boolean(pose3d?.model_camera_intersection),
        horizon_clipping:Boolean(pose3d?.horizon_clipping),
        fov_deg:activeFovDeg,
        active_3d_entities:entMetrics?.activeCount||0,
        active_triangles:entMetrics?.activeTriangles||0,
        active_draw_calls:entMetrics?.activeDrawCalls||0,
        hero_screen_height_frac:post3dMetrics?.heroScreenHeightFrac??0,
        hero_roll_deg:entMetrics?.heroState?.roll_deg??0,
        hero_pitch_deg:entMetrics?.heroState?.pitch_deg??0,
        hero_heading_deg:entMetrics?.heroState?.heading_deg??0,
        hud_collisions:Number(post3dMetrics?.hudCollisions??0),
        hero_waterline_error_m:entMetrics?.heroWaterlineError??0,
        hero_speed_mps:entMetrics?.heroState?.speed_mps??0,
        hero_lod:entMetrics?.heroLodUsed||null,
        effective_raster_overzoom:Boolean(lightMetrics?.effective_raster_overzoom),
        js_heap_used_mb:heapMb,
      }:{};
      return {shot:shot.id,local,travel,lon,lat,range,heading,pitch,tilesLoaded:scene.globe.tilesLoaded,...traceExtra};
    }
    let lastShotId=null;
    let hasRenderedFrame=false;
    let lastRenderedFrame=-999;
    const fixedClockEpoch=Cesium.JulianDate.fromIso8601('2026-01-15T06:00:00Z');
    const stepClock=(fIdx,passIdx)=>{
      if(use3dCameraMode){
        Cesium.JulianDate.addSeconds(fixedClockEpoch,(Number(fIdx)||0)/Math.max(1,Number(config.fps||60)),viewer.clock.currentTime);
      }else{
        viewer.clock.tick();
      }
    };
    let lastSceneRenderError=null;
    if(scene.renderError&&scene.renderError.addEventListener){
      scene.renderError.addEventListener((_s,err)=>{
        lastSceneRenderError=err||new Error('Cesium scene.renderError');
      });
    }
    window.renderCinematicEarthFrame=async frame=>{
      lastSceneRenderError=null;
      globalThis.__vebayAnimT=(Number(frame)||0)/Math.max(1,Number(config.fps||60));
      const state=setFrame(frame);
      const shotChanged=!hasRenderedFrame||state.shot!==lastShotId;
      const jumpOrCut=shotChanged||(use3dCameraMode&&Math.abs(frame-lastRenderedFrame)>1);
      stepClock(frame,0);viewer.dataSourceDisplay.update(viewer.clock.currentTime);scene.render();
      if(lastSceneRenderError)throw new Error(String(lastSceneRenderError?.message||lastSceneRenderError));
      // Block on tile readiness on cuts, non-contiguous jumps, first frame after browser recycle,
      // or whenever zooming in triggers new descendant tile requests. Contiguous warmed frames exit after pass 0.
      const startedAt=performance.now();
      const maxWaitMs=jumpOrCut?28000:(!scene.globe.tilesLoaded?22000:0);
      const maxPasses=jumpOrCut?650:(!scene.globe.tilesLoaded?600:1);
      const pollMs=use3dCameraMode?8:35;
      const requiredConsecutive=jumpOrCut?8:1;
      let consecutiveLoaded=scene.globe.tilesLoaded?1:0;
      for(let pass=1;pass<maxPasses;pass+=1){
        const surfaceQueuesEmpty=!scene.globe._surface||((scene.globe._surface._tileLoadQueueHigh?.length||0)+(scene.globe._surface._tileLoadQueueMedium?.length||0)+(scene.globe._surface._tileLoadQueueLow?.length||0)===0);
        if(scene.globe.tilesLoaded&&surfaceQueuesEmpty&&consecutiveLoaded>=requiredConsecutive)break;
        if(performance.now()-startedAt>=maxWaitMs)break;
        if(!scene.globe.tilesLoaded||jumpOrCut)await new Promise(resolve=>setTimeout(resolve,pollMs));
        await new Promise(resolve=>requestAnimationFrame(resolve));
        stepClock(frame,pass);viewer.dataSourceDisplay.update(viewer.clock.currentTime);scene.render();
        if(lastSceneRenderError)throw new Error(String(lastSceneRenderError?.message||lastSceneRenderError));
        consecutiveLoaded=(scene.globe.tilesLoaded&&surfaceQueuesEmpty)?(consecutiveLoaded+1):0;
      }
      if(jumpOrCut){
        setFrame(frame);
        stepClock(frame,999);
        viewer.dataSourceDisplay.update(viewer.clock.currentTime);
        scene.render();
      }
      hasRenderedFrame=true;lastShotId=state.shot;lastRenderedFrame=frame;
      state.tilesLoaded=scene.globe.tilesLoaded;return state;
    };
    setFrame(0);
    for(let i=0;i<10;i+=1){stepClock(0,i+1);viewer.dataSourceDisplay.update(viewer.clock.currentTime);scene.render();await new Promise(resolve=>requestAnimationFrame(resolve));if(i>=2&&scene.globe.tilesLoaded)break;}
    window.__cinematicEarthInfo={renderer:scene.context.webgl2?'WebGL2':'WebGL1',maximumTextureSize:scene.context.maximumTextureSize,countries:countries.length,markers:markers.length,routes:routes.length,fronts:lineLayers.length,zones:zones.length,events:events.length,equipment:equipment.length,...(entity3d?{entity3d:entity3d.info}:{})};
    window.__cinematicEarthReady=true;
  }
  boot().catch(error=>{window.__cinematicEarthError=String(error&&error.stack||error);console.error(error);});
})();
