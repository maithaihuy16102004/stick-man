/* global Cesium */
(() => {
  const clamp01 = value => Math.max(0, Math.min(1, value));
  const smoother = value => { const t = clamp01(value); return t*t*t*(t*(t*6-15)+10); };
  const mix = (a, b, t) => a + (b-a)*t;
  const phase = (p, a, b) => smoother((p-a)/Math.max(.0001, b-a));

  function outerRings(geometry) {
    if (!geometry) return [];
    if (geometry.type === 'Polygon') return geometry.coordinates.length ? [geometry.coordinates[0]] : [];
    if (geometry.type === 'MultiPolygon') return geometry.coordinates.map(polygon => polygon[0]).filter(Boolean);
    return [];
  }

  function simplifyForDisplay(ring, thresholdDegrees) {
    if (ring.length < 4 || thresholdDegrees <= 0) return ring;
    const output=[ring[0]];
    let previous=ring[0];
    for(let i=1;i<ring.length-1;i+=1){
      const point=ring[i];
      const dx=point[0]-previous[0],dy=point[1]-previous[1];
      if(Math.hypot(dx,dy)>=thresholdDegrees){output.push(point);previous=point;}
    }
    output.push(output[0]);
    return output;
  }

  function sampledRoute(start, end, count=180) {
    const a = Cesium.Cartographic.fromDegrees(start.longitude, start.latitude);
    const b = Cesium.Cartographic.fromDegrees(end.longitude, end.latitude);
    const geodesic = new Cesium.EllipsoidGeodesic(a, b);
    const positions = [];
    for (let i=0; i<count; i+=1) {
      const point = geodesic.interpolateUsingFraction(i/(count-1));
      positions.push(Cesium.Cartesian3.fromRadians(point.longitude, point.latitude, 43000));
    }
    return positions;
  }

  async function boot() {
    const [config, country] = await Promise.all([
      fetch('/story/config.json').then(r => r.json()),
      fetch('/story/country.geojson').then(r => r.json()),
    ]);
    const imagery = await Cesium.SingleTileImageryProvider.fromUrl('/nasa/earth.jpg', {
      rectangle: Cesium.Rectangle.MAX_VALUE, tileWidth: 8192, tileHeight: 4096,
    });
    const viewer = new Cesium.Viewer('earth', {
      animation:false, baseLayer:false, baseLayerPicker:false, fullscreenButton:false,
      geocoder:false, homeButton:false, infoBox:false, navigationHelpButton:false,
      sceneModePicker:false, selectionIndicator:false, timeline:false,
      useDefaultRenderLoop:false, useBrowserRecommendedResolution:false,
      contextOptions:{webgl:{alpha:false, antialias:true, preserveDrawingBuffer:true}},
    });
    const layer = viewer.imageryLayers.addImageryProvider(imagery);
    layer.brightness=.92; layer.contrast=1.09; layer.saturation=.94;
    const scene = viewer.scene;
    scene.highDynamicRange=true; scene.fxaa=true; scene.msaaSamples=4;
    scene.globe.enableLighting=true; scene.globe.showGroundAtmosphere=true;
    scene.globe.baseColor=Cesium.Color.fromCssColorString('#020610');
    scene.globe.maximumScreenSpaceError=1.0; scene.skyAtmosphere.show=true;
    scene.skyAtmosphere.saturationShift=-.12; scene.skyAtmosphere.brightnessShift=-.16;
    scene.atmosphere.dynamicLighting=Cesium.DynamicAtmosphereLightingType.SCENE_LIGHT;
    scene.atmosphere.lightIntensity=4.0; scene.atmosphere.mieAnisotropy=.82;
    const keyLight = new Cesium.DirectionalLight({
      direction:new Cesium.Cartesian3(-.8,.3,.4), color:Cesium.Color.fromCssColorString('#fff3dc'), intensity:1.42,
    });
    scene.light=keyLight; scene.postProcessStages.bloom.enabled=false;

    let borderProgress=0, fillProgress=0, routeProgress=0, markerProgress=0;
    const style=config.style;
    const borderColor=Cesium.Color.fromCssColorString(style.border);
    const fillColor=Cesium.Color.fromCssColorString(style.country_fill);
    const routeColor=Cesium.Color.fromCssColorString(style.route);
    const glowColor=Cesium.Color.fromCssColorString(style.route_glow);
    const rings=outerRings(country.features[0].geometry);
    const primaryRingSize=Math.max(...rings.map(ring=>ring.length));
    for (const ring of rings) {
      const primary=ring.length===primaryRingSize;
      const displayRing=simplifyForDisplay(ring,Number(style.border_simplify_degrees||0));
      const points=displayRing.map(([lon,lat])=>Cesium.Cartesian3.fromDegrees(lon,lat,26000));
      const ringColor=borderColor.withAlpha(primary?.82:.28);
      viewer.entities.add({polyline:{
        positions:new Cesium.CallbackProperty(()=>points.slice(0,Math.max(2,Math.ceil(points.length*borderProgress))),false),
        width:primary?3.6:1.4,
        material:new Cesium.PolylineGlowMaterialProperty({glowPower:primary?.11:.035,taperPower:.72,color:ringColor}),
        depthFailMaterial:new Cesium.ColorMaterialProperty(ringColor),
      }});
    }
    const dataSource=await Cesium.GeoJsonDataSource.load(country,{clampToGround:false});
    viewer.dataSources.add(dataSource);
    for (const entity of dataSource.entities.values) {
      if (entity.polygon) {
        entity.polygon.height=12000;
        entity.polygon.outline=false;
        entity.polygon.material=new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(
          ()=>fillColor.withAlpha(.05+.27*fillProgress),false));
      }
    }

    const routePoints=sampledRoute(config.route.start,config.route.end);
    viewer.entities.add({polyline:{
      positions:new Cesium.CallbackProperty(()=>routePoints.slice(0,Math.max(2,Math.ceil(routePoints.length*routeProgress))),false),
      width:7,
      material:new Cesium.PolylineGlowMaterialProperty({glowPower:.20,taperPower:.64,color:routeColor}),
      depthFailMaterial:new Cesium.ColorMaterialProperty(routeColor.withAlpha(.98)),
    }});
    const routeHead=new Cesium.CallbackProperty(()=>routePoints[Math.min(routePoints.length-1,Math.floor(routeProgress*(routePoints.length-1)))],false);
    viewer.entities.add({position:routeHead,billboard:{
      image:'/assets/aircraft.svg',width:42,height:42,verticalOrigin:Cesium.VerticalOrigin.CENTER,
      color:new Cesium.CallbackProperty(()=>Cesium.Color.WHITE.withAlpha(markerProgress),false),
      disableDepthTestDistance:Number.POSITIVE_INFINITY,
    }});
    for(let pulseIndex=0;pulseIndex<3;pulseIndex+=1){
      const offset=.045*(pulseIndex+1);
      viewer.entities.add({
        position:new Cesium.CallbackProperty(()=>{
          const p=clamp01(routeProgress-offset);
          return routePoints[Math.min(routePoints.length-1,Math.floor(p*(routePoints.length-1)))];
        },false),
        point:{pixelSize:6-pulseIndex,color:glowColor.withAlpha(.78-pulseIndex*.18),
          outlineColor:Cesium.Color.WHITE.withAlpha(.55),outlineWidth:1,
          disableDepthTestDistance:Number.POSITIVE_INFINITY,
          show:new Cesium.CallbackProperty(()=>routeProgress>offset,false)},
      });
    }
    for (const point of [config.route.start,config.route.end]) {
      viewer.entities.add({position:Cesium.Cartesian3.fromDegrees(point.longitude,point.latitude,52000),
        point:{pixelSize:new Cesium.CallbackProperty(()=>11+9*Math.sin(markerProgress*Math.PI),false),
          color:glowColor,outlineColor:Cesium.Color.WHITE,outlineWidth:2,disableDepthTestDistance:Number.POSITIVE_INFINITY},
        label:{text:point.name,font:'650 21px Segoe UI',fillColor:Cesium.Color.WHITE,
          outlineColor:Cesium.Color.fromCssColorString('#101722'),outlineWidth:3,style:Cesium.LabelStyle.FILL_AND_OUTLINE,
          pixelOffset:new Cesium.Cartesian2(0,28),disableDepthTestDistance:Number.POSITIVE_INFINITY,
          show:new Cesium.CallbackProperty(()=>markerProgress>.12,false)},
      });
    }

    const card=document.querySelector('#country-card');
    const routeCard=document.querySelector('#route-card');
    document.querySelector('#country-name').textContent=config.target.name;
    document.querySelector('#flag img').src=config.target.flag_asset;
    document.querySelector('#route-title').textContent=config.route.title;
    const tl=config.timeline;

    function setFrame(progress) {
      const spin=phase(progress,0,tl.spin_end);
      const fly=phase(progress,tl.spin_end,tl.fly_end);
      const local=phase(progress,tl.fly_end,1);
      const startLon=config.target.longitude-58;
      const startLat=Math.max(-25,config.target.latitude-42);
      const spinLon=startLon+18*spin;
      const lon=mix(spinLon,config.target.longitude-1.1,fly)+mix(0,-1.3,local);
      const lat=mix(startLat,config.target.latitude,fly)+mix(0,-.6,local);
      const range=mix(22800000,config.target.regional_range_m,fly);
      const pitch=mix(Cesium.Math.toRadians(-90),Cesium.Math.toRadians(-76),fly);
      const heading=mix(Cesium.Math.toRadians(-7),Cesium.Math.toRadians(7),spin)+mix(0,Cesium.Math.toRadians(-4),local);
      const target=Cesium.Cartesian3.fromDegrees(lon,lat,0);
      viewer.camera.lookAt(target,new Cesium.HeadingPitchRange(heading,pitch,range));
      const lightDirection=Cesium.Cartesian3.clone(viewer.camera.direction,new Cesium.Cartesian3());
      Cesium.Cartesian3.add(lightDirection,Cesium.Cartesian3.multiplyByScalar(viewer.camera.right,-.54,new Cesium.Cartesian3()),lightDirection);
      keyLight.direction=Cesium.Cartesian3.normalize(lightDirection,lightDirection);
      borderProgress=phase(progress,tl.border_start,tl.border_end);
      fillProgress=phase(progress,tl.border_start+.05,tl.border_end+.06);
      routeProgress=phase(progress,tl.route_start,tl.route_end);
      markerProgress=phase(progress,tl.route_start-.05,tl.route_start+.08);
      const cardT=phase(progress,tl.card_start,tl.card_start+.09);
      card.style.opacity=String(cardT);
      card.style.transform=`translateY(${mix(-18,0,cardT)}px) scale(${mix(.96,1,cardT)})`;
      const routeT=phase(progress,tl.route_start-.02,tl.route_start+.10);
      routeCard.style.opacity=String(routeT);
      routeCard.style.transform=`translateY(${mix(20,0,routeT)}px)`;
    }

    window.renderStoryFrame=async(frame,total)=>{
      const progress=total<=1?1:frame/(total-1);
      setFrame(progress);
      // With Cesium's default loop disabled for deterministic frame export,
      // entity collections do not advance unless DataSourceDisplay receives
      // the clock explicitly. Imagery and camera can appear correct while all
      // borders/routes/markers remain absent without these updates.
      viewer.clock.tick();
      viewer.dataSourceDisplay.update(viewer.clock.currentTime);
      scene.render();
      await new Promise(resolve=>requestAnimationFrame(resolve));
      viewer.dataSourceDisplay.update(viewer.clock.currentTime);
      scene.render();
      return {frame,progress};
    };
    setFrame(0);
    for(let i=0;i<180;i+=1){
      viewer.clock.tick();
      viewer.dataSourceDisplay.update(viewer.clock.currentTime);
      scene.render();
      await new Promise(r=>requestAnimationFrame(r));
      if(i>=20&&scene.globe.tilesLoaded)break;
    }
    window.__storyInfo={renderer:scene.context.webgl2?'WebGL2':'WebGL1',target:config.target.name,
      route_semantic:config.route.semantic,fact_status:config.route.fact_status};
    window.__storyReady=true;
  }
  boot().catch(error=>{window.__storyError=String(error&&error.stack||error);console.error(error);});
})();
