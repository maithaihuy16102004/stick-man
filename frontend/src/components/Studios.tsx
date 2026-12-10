import React, {lazy, useCallback, useEffect, useState} from 'react';
import {Activity, Archive, Boxes, Check, CircleAlert, Clapperboard, Cpu, Film, FolderOpen, HardDrive, Mic2, Music2, ExternalLink, ShieldAlert, Play, Plus, RefreshCw, Save, Search, Settings, SlidersHorizontal, Sparkles, WandSparkles, Zap} from 'lucide-react';
import type {Project, Job, SystemStatus, Asset, VendorAsset, Voice, SceneTimeline, VoiceConfig, VoicePreviewResult, WarehouseItem, WarehouseSource, IconType, SfxLibraryItem, ProjectAudioOverview} from '../types';
import {api, json, bytes} from '../api';
import {StatusPill, Empty} from './Common';

export function Dashboard({system,projects,jobs,onCreate,onOpen,onOpenAll}:{system:SystemStatus|null;projects:Project[];jobs:Job[];onCreate:()=>void;onOpen:(id:string)=>void;onOpenAll:()=>void}){
  const metrics=[['Projects',system?.metrics.projects||0,FolderOpen],['Đang render',system?.metrics.running_jobs||0,Activity],['Hoàn thành',system?.metrics.completed_jobs||0,Check],['Lỗi',system?.metrics.failed_jobs||0,CircleAlert]] as const;
  return <><div className="page-head"><div><p className="eyebrow">PRODUCTION OVERVIEW</p><h1>Chào mừng trở lại</h1><p>Quản lý toàn bộ pipeline hoạt hình local từ một workspace.</p></div><button className="button primary" onClick={onCreate}><Plus size={17}/>Tạo video mới</button></div>
  <div className="metric-grid">{metrics.map(([label,value,Icon])=><div className="metric" key={label}><div><span>{label}</span><strong>{value}</strong></div><div className="metric-icon"><Icon size={20}/></div></div>)}</div>
  <div className="dashboard-grid"><section className="panel recent"><div className="panel-head"><div><h2>Project gần đây</h2><p>Dữ liệu thực tế từ thư mục episodes</p></div><button className="text-btn" onClick={onOpenAll}>Xem tất cả</button></div>{projects.slice(0,5).map(p=><button className="project-row" onClick={()=>onOpen(p.id)} key={p.id}><div className="thumb"><Film size={20}/></div><div className="project-main"><b>{p.name}</b><span>{p.id} · {p.aspect} · {p.assets} assets</span></div><StatusPill value={p.status}/><time>{new Date(p.updated_at).toLocaleDateString('vi-VN')}</time></button>)}{!projects.length&&<Empty icon={FolderOpen} title="Chưa có project" text="Tạo project đầu tiên để bắt đầu."/>}</section>
  <section className="panel system-panel"><div className="panel-head"><div><h2>Engine status</h2><p>Kiểm tra dependency thật</p></div><Activity size={18}/></div><div className="dep-list">{Object.entries(system?.dependencies||{}).map(([name,dep])=><div key={name}><span className={dep.ready?'dep-dot ok':'dep-dot bad'}/><div><b>{name.replace('_',' ')}</b><small title={dep.detail}>{dep.detail}</small></div><em>{dep.ready?'READY':'BLOCKED'}</em></div>)}</div><div className="storage"><div><HardDrive size={16}/><span>Local storage</span><b>{system?bytes(system.metrics.storage_used):'—'} / {system?bytes(system.metrics.storage_total):'—'}</b></div><div className="bar"><i style={{width:system?`${system.metrics.storage_used/system.metrics.storage_total*100}%`:'0%'}}/></div></div></section></div>
  <section className="panel pipeline-strip"><div><Zap size={18}/><span>Production pipeline</span></div>{['Script','NASA Imagery','Tile LOD','Graphics','Audio','FFmpeg','Vision QA'].map((x,i)=><React.Fragment key={x}><b>{x}</b>{i<6&&<i/>}</React.Fragment>)}</section></>
}

export function Projects({items,search,setSearch,onCreate,onOpen,onArchive}:{items:Project[];search:string;setSearch:(v:string)=>void;onCreate:()=>void;onOpen:(id:string)=>void;onArchive:(id:string)=>void}){
  const [filterMode,setFilterMode]=useState<'ALL'|'RENDERED'|'DRAFT'|'VEBAY_BENCH'>('ALL');
  const nextFilter=()=>{const order:Array<'ALL'|'RENDERED'|'DRAFT'|'VEBAY_BENCH'>=['ALL','RENDERED','DRAFT','VEBAY_BENCH'];setFilterMode(order[(order.indexOf(filterMode)+1)%order.length])};
  const visible=items.filter(p=>filterMode==='ALL'?true:filterMode==='VEBAY_BENCH'?p.id.startsWith('VEBAY_BENCH_'):filterMode==='RENDERED'?p.status==='RENDERED':p.status!=='RENDERED');
  const filterLabels={ALL:'Tất cả',RENDERED:'Đã render',DRAFT:'Draft / Mới',VEBAY_BENCH:'VEBAY 18.0'};
  return <><div className="page-head"><div><p className="eyebrow">PROJECT MANAGER</p><h1>Projects</h1><p>Episode hiện có được import tự động, không thay đổi dữ liệu nguồn.</p></div><button className="button primary" onClick={onCreate}><Plus size={17}/>Tạo project</button></div><div className="toolbar"><label className="search"><Search size={16}/><input placeholder="Tìm project..." value={search} onChange={e=>setSearch(e.target.value)}/></label><button data-testid="projects-filter-btn" className="button ghost" onClick={nextFilter}><SlidersHorizontal size={16}/>Bộ lọc: {filterLabels[filterMode]}</button></div><div className="project-grid">{visible.map(p=><article className="project-card" key={p.id}><div className="card-preview">{p.latest_output?<video src={p.latest_output} muted preload="metadata"/>:<Clapperboard size={30}/>}<StatusPill value={p.status}/></div><div className="card-body"><h3>{p.name}</h3><p>{p.id}</p><div className="card-meta"><span>{p.aspect}</span><span>{p.assets} assets</span><span>{p.quality}</span></div><div className="card-actions"><button className="button primary" onClick={()=>onOpen(p.id)}><FolderOpen size={15}/>Mở</button><button className="icon-btn" title="Archive" onClick={()=>onArchive(p.id)}><Archive size={16}/></button></div></div></article>)}</div></>
}

export function LibraryPage({title,subtitle,icon:Icon,items,vendorItems=[]}:{title:string;subtitle:string;icon:IconType;items:Asset[];vendorItems?:VendorAsset[]}){return <><div className="page-head"><div><p className="eyebrow">SOURCE VERIFIED ASSETS</p><h1>{title}</h1><p>{subtitle}</p></div></div>{vendorItems.length>0&&<><h2 className="vendor-section-title">Thư viện nguồn · {vendorItems.length} asset</h2><div className="vendor-grid">{vendorItems.map(x=><article className="vendor-card" key={x.id}><div className="vendor-preview"><img src={x.preview_url} alt={x.name} loading="lazy"/></div><div className="vendor-copy"><h3>{x.name}</h3><p>{x.style.replaceAll('_',' ')} · {bytes(x.size)}</p><div className="vendor-tags">{x.tags.slice(0,4).map(tag=><span key={tag}>{tag}</span>)}</div><div className="vendor-meta"><a href={x.source_url} target="_blank" rel="noreferrer">Nguồn gốc</a><span>{x.license}</span><span>{x.kind==='flag'?'SVG · tự ghép theo ISO':x.render_ready?'PNG sẵn dùng':'Model cần dựng sprite'}</span></div>{x.documentary_fit==='low'&&<small>Phong cách minh họa; không tự gán vào bản đồ vệ tinh lịch sử.</small>}</div></article>)}</div></>}{items.length?<><h2 className="vendor-section-title">Asset trong project</h2><div className="asset-grid">{items.map(x=><article key={x.relative_path}><div><Icon size={26}/></div><h3>{x.name}</h3><p>{x.relative_path}</p><span>{bytes(x.size)}</span><StatusPill value="AUTO"/></article>)}</div></>:vendorItems.length===0?<Empty icon={Icon} title="Chưa có asset" text="Asset sẽ được tạo hoặc gắn sau khi Analyze Project."/>:null}</>}

export function MemeWarehouse({notify}:{notify:(text:string,type?:'ok'|'bad')=>void}){
  const [items,setItems]=useState<WarehouseItem[]>([]); const [sources,setSources]=useState<WarehouseSource[]>([]);
  const [search,setSearch]=useState(''); const [kind,setKind]=useState<'all'|'sfx'|'meme'>('all'); const [busy,setBusy]=useState('');
  const load=useCallback(async()=>{try{const query=new URLSearchParams();if(search)query.set('search',search);if(kind!=='all')query.set('media_type',kind);const [catalog,sourceList]=await Promise.all([api<{items:WarehouseItem[]}>(`/api/v1/warehouse/items?${query}`),api<{items:WarehouseSource[]}>('/api/v1/warehouse/sources')]);setItems(catalog.items);setSources(sourceList.items)}catch(e){notify((e as Error).message,'bad')}},[search,kind]);
  useEffect(()=>{const timer=window.setTimeout(load,180);return()=>clearTimeout(timer)},[load]);
  async function starter(){setBusy('starter');try{const result=await api<{created_or_existing:number}>('/api/v1/warehouse/starter-pack',{method:'POST'});await load();notify(`Đã đồng bộ ${result.created_or_existing} meme và SFX nguyên bản`)}catch(e){notify((e as Error).message,'bad')}finally{setBusy('')}}
  return <><div className="page-head"><div><p className="eyebrow">RIGHTS-AWARE MEDIA LIBRARY</p><h1>Meme & SFX Warehouse</h1><p>Tổng kho dùng chung cho mọi episode. Engine tự chọn theo label khi bạn lưu hoặc import kịch bản.</p></div><div className="warehouse-actions"><button className="button primary" disabled={!!busy} onClick={starter}><Sparkles size={17}/>Đồng bộ kho tự động</button></div></div>
  <section className="source-notice"><ShieldAlert size={20}/><div><b>Không mirror nội dung không rõ quyền</b><p>Myinstants chỉ được dùng làm nguồn tham khảo; Memekoo cần xác minh quyền từng file. File nhập thủ công mặc định bị khóa production.</p></div></section>
  <div className="source-grid">{sources.map(source=><article key={source.id}><div><b>{source.name}</b><StatusPill value={source.access}/></div><p>{source.reason}</p><footer><span>Kiểm tra {source.checked_at}</span><a href={source.url} target="_blank" rel="noreferrer">Mở nguồn <ExternalLink size={14}/></a></footer></article>)}</div>
  <div className="warehouse-toolbar"><label className="search"><Search size={17}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Tìm reaction, whoosh, impact..."/></label><div className="segmented"><button className={kind==='all'?'active':''} onClick={()=>setKind('all')}>Tất cả</button><button className={kind==='sfx'?'active':''} onClick={()=>setKind('sfx')}>Sound effects</button><button className={kind==='meme'?'active':''} onClick={()=>setKind('meme')}>Meme images</button></div><span>{items.length} assets</span></div>
  {items.length?<div className="warehouse-grid">{items.map(item=><article key={item.id}><div className="warehouse-preview">{item.media_type==='sfx'?<audio controls preload="none" src={`/api/v1/warehouse/media/${item.id}`}/>:<img src={`/api/v1/warehouse/media/${item.id}`} alt={item.title}/>}</div><div className="warehouse-info"><div><span>{item.category}</span><StatusPill value={item.rights_status}/></div><h3>{item.title}</h3><div className="media-labels">{(item.labels||[]).map(label=><b key={label}>{label}</b>)}</div><p>{item.tags.join(' · ')||'Chưa có tag'}</p><small>{item.license_name||'License chưa xác minh'} · {bytes(item.size)}</small><div className={item.rights_status==='NEEDS_CLEARANCE'?'auto-ready blocked':'auto-ready'}>{item.rights_status==='NEEDS_CLEARANCE'?<><ShieldAlert size={14}/>Chờ duyệt quyền</>:<><Check size={14}/>Engine tự dùng khi label phù hợp</>}</div></div></article>)}</div>:<Empty icon={Music2} title="Tổng kho đang trống" text="Đồng bộ kho nguyên bản hoặc nhập file mà bạn có quyền sử dụng." action={<button className="button primary" onClick={starter}>Đồng bộ kho nguyên bản</button>}/>}</>;
}

export function AudioStudio({selected,projects,setSelected,notify,startJob}:{selected:string;projects:Project[];setSelected:(id:string)=>void;notify:(text:string,type?:'ok'|'bad')=>void;startJob:(kind:Job['kind'])=>void}){
  const [config,setConfig]=useState<VoiceConfig>({provider:'vieneu',mode:'v3turbo',voice_id:'Phất Bậy',speed:1});
  const [voices,setVoices]=useState<Voice[]>([]); const [text,setText]=useState('Kênh đào Suez dài 193 km qua Egypt chỉ mất 4–5 giây tóm tắt 12% thương mại biển.');
  const [preview,setPreview]=useState<VoicePreviewResult|null>(null); const [loading,setLoading]=useState('');
  const [overview,setOverview]=useState<ProjectAudioOverview|null>(null);
  const [sfxLib,setSfxLib]=useState<SfxLibraryItem[]>([]);
  const [sfxRole,setSfxRole]=useState<'all'|'transition'|'foreground_accent'|'ambience'|'movement_bed'>('all');
  const selectedRef=React.useRef(selected);
  selectedRef.current=selected;

  const num=(v:unknown):number|null=>(typeof v==='number'&&Number.isFinite(v)?v:null);

  const fetchOverview=useCallback(async(pid:string)=>{
    if(!pid)return null;
    return api<ProjectAudioOverview>(`/api/v1/projects/${pid}/audio/overview`);
  },[]);

  useEffect(()=>{
    if(!selected)return;
    let active=true;
    setOverview(null);
    setPreview(null);
    api<VoiceConfig>(`/api/v1/projects/${selected}/audio/config`).then(c=>{if(active)setConfig(c)}).catch(e=>{if(active)notify(e.message,'bad')});
    fetchOverview(selected).then(o=>{if(active&&o)setOverview(o)}).catch(()=>{if(active)setOverview(null)});
    return()=>{active=false};
  },[selected,fetchOverview,notify]);

  useEffect(()=>{
    let active=true;
    api<{items:SfxLibraryItem[]}>('/api/v1/audio/sfx-library').then(r=>{if(active)setSfxLib(r.items||[])}).catch(()=>{});
    return()=>{active=false};
  },[]);

  useEffect(()=>{
    let active=true;
    setLoading('voices');
    api<{items:Voice[]}>(`/api/v1/audio/voices?mode=${config.mode}`).then(r=>{
      if(!active)return;
      setVoices(r.items);
      if(!r.items.some(v=>v.id===config.voice_id)&&r.items[0])setConfig(c=>({...c,voice_id:r.items[0].id}));
    }).catch(e=>{if(active)notify(e.message,'bad')}).finally(()=>{if(active)setLoading('')});
    return()=>{active=false};
  },[config.mode,notify]);

  async function save(next=config){
    const reqPid=selectedRef.current;
    if(!reqPid)return;
    setLoading('save');
    try{
      const saved=await api<VoiceConfig>(`/api/v1/projects/${reqPid}/audio/config`,json('PUT',next));
      if(selectedRef.current!==reqPid)return;
      setConfig(saved);
      try{
        const nextOv=await fetchOverview(reqPid);
        if(selectedRef.current===reqPid&&nextOv)setOverview(nextOv);
      }catch{}
      if(selectedRef.current===reqPid)notify('Đã lưu cấu hình VieNeu-TTS cho project');
    }catch(e){
      if(selectedRef.current===reqPid)notify((e as Error).message,'bad');
      throw e;
    }finally{
      if(selectedRef.current===reqPid)setLoading('');
    }
  }
  async function makePreview(){
    const reqPid=selectedRef.current;
    if(!reqPid)return;
    setLoading('preview');
    try{
      await save(config);
      if(selectedRef.current!==reqPid)return;
      const result=await api<VoicePreviewResult>(`/api/v1/projects/${reqPid}/audio/preview`,json('POST',{text,mode:config.mode,voice_id:config.voice_id,speed:config.speed}));
      if(selectedRef.current!==reqPid)return;
      setPreview({...result,url:`${result.url}?t=${Date.now()}`});
      notify(result.cache_hit?'Đã phát preview từ cache (<1ms)':'Đã tạo preview bằng Giọng chính chủ (Phất Bậy)');
    }catch(e){
      if(selectedRef.current===reqPid)notify((e as Error).message,'bad');
    }finally{
      if(selectedRef.current===reqPid)setLoading('');
    }
  }
  async function copySfx(cueId:string){try{await navigator.clipboard?.writeText(cueId);notify(`Đã copy SFX: ${cueId}`)}catch{notify(`SFX cue: ${cueId}`)}}

  if(!selected)return <Empty icon={Mic2} title="Chọn một project" text="Audio Studio lưu voice config và WAV trong đúng thư mục episode."/>;
  const filteredSfx=sfxRole==='all'?sfxLib:sfxLib.filter(item=>item.role===sfxRole);
  const stems=overview?.stems;
  const speedVal=num(config.speed)??1.0;
  const bgmDur=num(overview?.bgm?.duration_seconds);
  const prevDur=num(preview?.duration_seconds);
  const prevRate=num(preview?.sample_rate);
  const intLufs=num(stems?.integrated_lufs);
  const tpDbtp=num(stems?.true_peak_dbtp);
  const isOwnerVoice=Boolean(config.owner_voice_active)||['Phất Bậy','Giọng chính chủ (Phất Bậy)','owner_cloned_v3turbo'].includes(config.voice_id);
  const voiceBadgeLabel=isOwnerVoice?'Giọng chính chủ (Phất Bậy)':(config.voice_label||config.voice_id);
  return <><div className="page-head"><div><p className="eyebrow">LOCAL VIETNAMESE VOICE &amp; MASTERING</p><h1>Audio Studio</h1><p>VieNeu‑TTS · {voiceBadgeLabel}: chuẩn hóa đọc số/đơn vị tiếng Việt, Broadcast Presence EQ + Micro-Pause, cache WAV thông minh, stems &amp; 26 SFX.</p></div><div className="audio-project"><span>PROJECT</span><select value={selected} onChange={e=>setSelected(e.target.value)}>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></div></div>
  <div className="audio-grid"><section className="panel voice-card"><div className="panel-head"><div><h2>VieNeu‑TTS · {voiceBadgeLabel}</h2><p data-testid="audio-owner-voice-status">Local · {config.voice_profile||'owner_cloned_v3turbo'} · {overview?.phonetic_engine_version||'v23_2_multipref_presence_pause'} · watermark enabled</p></div><StatusPill value={overview?.voice_current?'READY':'PENDING'}/></div><div className="voice-form"><label>MODEL<select value={config.mode} onChange={e=>setConfig({...config,mode:e.target.value as VoiceConfig['mode']})}><option value="v3turbo">v3turbo · CPU ONNX · 48 kHz · khuyến nghị</option><option value="v3nano">v3nano · CPU · 24 kHz</option></select></label><label>GIỌNG ĐỌC<select value={config.voice_id} onChange={e=>setConfig({...config,voice_id:e.target.value})}>{voices.map(v=><option key={v.id} value={v.id}>{v.label}</option>)}</select></label><label>TỐC ĐỘ <b>{speedVal.toFixed(2)}×</b><input type="range" min="0.75" max="1.25" step="0.05" value={speedVal} onChange={e=>setConfig({...config,speed:Number(e.target.value)})}/></label><button className="button ghost" disabled={!!loading} onClick={()=>save()}><Save size={16}/>Lưu voice config</button></div></section>
  <section className="panel preview-card"><div className="panel-head"><div><h2>Voice &amp; Phonetic Preview</h2><p>Nghe thử giọng thật + kiểm tra cách đọc số/tên địa lý trước khi render</p></div><Mic2 size={18}/></div><div className="voice-form">{!!overview?.shots.length&&<div className="audio-shot-chips">{overview.shots.slice(0,8).map(s=><button type="button" key={s.shot_id} onClick={()=>setText(String(s.voice_text||'').slice(0,500))}>Nạp {s.shot_id}</button>)}</div>}<label>NỘI DUNG<textarea value={text} maxLength={500} onChange={e=>setText(e.target.value)}/><small>{text.length}/500 ký tự</small></label><button className="button primary" disabled={!!loading||!text.trim()||!voices.length} onClick={makePreview}>{loading==='preview'?<RefreshCw className="spin" size={16}/>:<Play size={16}/>}Tạo và nghe preview</button>{preview&&<div className="audio-result"><audio controls src={preview.url}/><p>{preview.voice_id} · {preview.mode} · {prevRate!==null?(prevRate/1000).toFixed(0):'48'} kHz · {prevDur!==null?`${prevDur.toFixed(2)}s`:'—'}{preview.expressive_profile?` · ${preview.expressive_profile}`:''}{preview.cache_hit?' · Cache hit':''}</p>{preview.shaped_text&&<div className="audio-phonetic-box" data-testid="voice-phonetic-preview"><b>Đọc chuẩn âm Việt:</b> {preview.shaped_text}</div>}</div>}</div></section></div>
  <section className="panel episode-voice"><div><Mic2 size={20}/><div><h2>Tạo voiceover toàn tập</h2><p>Đọc trường VOICE của từng shot, xuất <code>audio/SHOT_XX.wav</code> 48 kHz EQ Giọng chính chủ (Phất Bậy) và khóa timeline khớp lời thoại.</p></div></div><button className="button primary" disabled={!!loading} onClick={async()=>{try{await save();startJob('VOICE_GENERATE')}catch{}}}><WandSparkles size={16}/>Generate shot WAVs</button></section>
  <section className="panel audio-section" data-testid="audio-shot-table"><div className="audio-section-head"><div><h2>Shot Voiceover &amp; Timing Inspector</h2><p>{overview?`${overview.shots.length} shots · ${overview.voice_current?'WAV đang đồng bộ kịch bản':'Có shot cần tạo/cập nhật WAV'}`:'Đang tải thông tin shot...'}</p></div><button className="button ghost" onClick={()=>{const reqPid=selectedRef.current;fetchOverview(reqPid).then(o=>{if(selectedRef.current===reqPid&&o)setOverview(o)}).catch(()=>{})}}><RefreshCw size={14}/>Làm mới</button></div>{overview?.shots.length?<div className="audio-shot-list">{overview.shots.map(s=>{const slotDur=num(s.duration_slot_sec)??0;const wavDur=num(s.wav_duration_sec);const extDur=num(s.extended_sec)??0;return <article className="audio-shot-row" key={s.shot_id}><div className="audio-shot-id"><b>{s.shot_id}</b><StatusPill value={s.wav_ready?'READY':'PENDING'}/><span>Slot {slotDur.toFixed(1)}s{wavDur!==null?` · WAV ${wavDur.toFixed(2)}s`:''}</span>{extDur>0.1&&<em className="audio-shot-ext">+{extDur.toFixed(2)}s mở rộng</em>}</div><div className="audio-shot-copy"><p>{s.voice_text||'—'}</p>{s.shaped_text&&s.shaped_text!==s.voice_text&&<small>Phiên âm đọc: {s.shaped_text}</small>}<small>Nhịp đọc: {s.expressive_profile}</small></div><div>{s.audio_url?<audio controls preload="none" src={s.audio_url}/>:<span style={{fontSize:'11px',color:'#7d8691'}}>Chưa có WAV cho shot này</span>}</div></article>})}</div>:<Empty icon={Mic2} title="Chưa có shot" text="Thêm ## SHOT 01 trong Script Studio để xem lời thoại và thời lượng WAV."/>}</section>
  <section className="panel audio-section" data-testid="audio-stems-panel"><div className="audio-section-head"><div><h2>4-Stem Broadcast Mastering (-14 LUFS)</h2><p>Soi riêng từng lớp VO, SFX, Ambience/BGM và bản Master sau nén/ducking.</p></div><StatusPill value={stems?.ready?'READY':'PENDING'}/></div>{stems?.ready?<><div className="audio-stems-metrics">{intLufs!==null&&<span className="audio-metric-pill" data-testid="audio-integrated-lufs">Integrated: {intLufs.toFixed(2)} LUFS (chuẩn -14)</span>}{tpDbtp!==null&&<span className="audio-metric-pill" data-testid="audio-true-peak">True Peak: {tpDbtp.toFixed(2)} dBTP (≤ -1.15)</span>}{num(stems.vo_rms_dbfs)!==null&&<span className="audio-metric-pill">VO RMS: {stems.vo_rms_dbfs} dBFS</span>}{num(stems.sfx_rms_dbfs)!==null&&<span className="audio-metric-pill">SFX RMS: {stems.sfx_rms_dbfs} dBFS</span>}{num(stems.sfx_to_vo_rms_db)!==null&&<span className="audio-metric-pill">SFX/VO: {stems.sfx_to_vo_rms_db} dB (mục tiêu ≤ -6 dB)</span>}{num(stems.max_vo_pause_seconds)!==null&&<span className="audio-metric-pill">Max VO Pause: {stems.max_vo_pause_seconds}s</span>}<span className="audio-metric-pill">{stems.listening_status}</span></div><div className="audio-stems-grid">{[['VO (Giọng chính chủ Phất Bậy)',stems.vo_url,'Voiceover sạch nền · Broadcast EQ'],['SFX (Hiệu ứng 2.4kHz-carved)',stems.sfx_url,'Ducking tự động dưới VO'],['AMBIENCE & BGM Bed',stems.ambience_url,'Sidechain nền -22 dB'],['MASTER Mix (-14 LUFS)',stems.master_url,'Âm thanh MP4 hoàn chỉnh']].map(([title,url,sub])=>url?<div className="audio-stem-card" key={title as string}><b>{title}</b><span>{sub}</span><audio controls preload="none" src={url as string}/></div>:null)}{overview?.bgm.ready&&overview.bgm.audio_url&&<div className="audio-stem-card"><b>BGM Gốc VEBAY</b><span>{bgmDur!==null?`${bgmDur.toFixed(1)}s · 48 kHz`:'48 kHz stereo'}</span><audio controls preload="none" src={overview.bgm.audio_url}/></div>}</div></>:<Empty icon={Zap} title="Chưa có 4 stems" text="Chạy Render đủ kịch bản để hệ thống xuất riêng VO, SFX, AMBIENCE và MASTER phục vụ kiểm thính."/>}</section>
  <section className="panel audio-section" data-testid="audio-sfx-board"><div className="audio-section-head"><div><h2>Kho 26 SFX Chuẩn VEBAY ({filteredSfx.length}/{sfxLib.length})</h2><p>Nghe thử trước từng hiệu ứng và copy nhanh mã SFX để dán vào trường <code>SFX:</code> trong kịch bản.</p></div><div className="audio-sfx-filters">{([['all','Tất cả'],['transition','Transition'],['foreground_accent','Accent'],['ambience','Ambience'],['movement_bed','Movement']] as const).map(([key,label])=><button type="button" key={key} className={sfxRole===key?'active':''} onClick={()=>setSfxRole(key)}>{label}</button>)}</div></div><div className="audio-sfx-grid">{filteredSfx.map(cue=>{const cueDur=num(cue.duration_seconds)??0;const cueRate=num(cue.sample_rate)??48000;return <article className="audio-sfx-card" key={cue.id}><div className="audio-sfx-top"><b>{cue.id}</b><span>{cue.role}</span></div><audio controls preload="none" src={cue.url}/><div className="audio-sfx-foot"><span>{cueDur.toFixed(2)}s · {(cueRate/1000).toFixed(0)} kHz</span><button type="button" className="text-btn" onClick={()=>copySfx(cue.id)}>Copy ID</button></div></article>})}</div></section></>;
}

export function Queue({jobs,busy,onOpen,onResume}:{jobs:Job[];busy?:string;onOpen:(j:Job)=>void;onResume:(jobId:string)=>void}){return <><div className="page-head"><div><p className="eyebrow">PERSISTENT LOCAL QUEUE</p><h1>Render Queue</h1><p>Trạng thái được lưu trong SQLite và phục hồi an toàn sau restart.</p></div></div><section className="panel table-panel"><div className="table-row queue-row table-head"><span>JOB</span><span>PROJECT</span><span>MODE</span><span>STAGE</span><span>STATUS</span></div>{jobs.map(j=>{const resumable=j.can_resume??(['FAILED','INTERRUPTED','CANCELLED'].includes(j.status)&&j.stage!=='ORPHAN_CLEANUP_FAILED'&&j.kind!=='AI_DIRECT');return <div className="table-row queue-row" role="button" tabIndex={0} key={j.id} onClick={()=>onOpen(j)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onOpen(j)}}}><b>{j.id}</b><span>{j.project_id}</span><span>{j.kind}</span><span>{j.stage}</span><div className="queue-status-cell"><StatusPill value={j.status}/>{resumable&&<button type="button" data-testid={`queue-resume-${j.id}`} className="button ghost queue-resume-btn" disabled={!!busy} onClick={e=>{e.stopPropagation();onResume(j.id)}}><Play size={12}/>Chạy tiếp</button>}</div></div>})}</section></>}

export function SettingsPage({system}:{system:SystemStatus|null}){return <><div className="page-head"><div><p className="eyebrow">LOCAL CONFIGURATION</p><h1>Settings</h1><p>Dependency được dò từ máy thật; secret không hiển thị hoặc ghi log.</p></div></div><div className="settings-grid">{Object.entries(system?.dependencies||{}).map(([name,dep])=><section className="setting-card" key={name}><div className={dep.ready?'setting-icon ok':'setting-icon bad'}>{name==='blender'?<Boxes size={20}/>:name.includes('ff')?<Film size={20}/>:name==='tts'?<Mic2 size={20}/>:<Cpu size={20}/>}</div><div><h3>{name.replace('_',' ')}</h3><p>{dep.detail}</p></div><StatusPill value={dep.ready?'READY':'BLOCKED'}/></section>)}</div></>}

export function SceneStudio({project,job,startJob,notify}:{project:Project|null;job:Job|null;startJob:(kind:Job['kind'])=>void;notify:(text:string,type?:'ok'|'bad')=>void}){
  job=job?.project_id===project?.id?job:null;
  const [timeline,setTimeline]=useState<SceneTimeline|null>(null); const [loading,setLoading]=useState(false);
  const running=job&&['PENDING','RUNNING'].includes(job.status);
  const outputPath=job?.output_url||project?.latest_output;
  const revision=job?.status==='SUCCESS'?job.id:project?.updated_at;
  const output=outputPath?`${outputPath}${outputPath.includes('?')?'&':'?'}revision=${encodeURIComponent(revision||'')}`:null;
  const safeFps=timeline&&timeline.fps>0?timeline.fps:60;const shots=Array.isArray(timeline?.shots)?timeline!.shots:[];
  useEffect(()=>{if(!project)return;let active=true;setLoading(true);api<SceneTimeline>(`/api/v1/projects/${project.id}/timeline`).then(t=>{if(active)setTimeline(t)}).catch(e=>{if(!active)return;setTimeline(null);if(e.message&&!e.message.includes('episode_timeline'))notify(e.message,'bad')}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[project?.id,job?.status]);
  useEffect(()=>{setTimeline(null)},[project?.id]);
  if(!project)return <Empty icon={Clapperboard} title="Chọn một project" text="Map Studio hiển thị timeline và video của project đang chọn."/>;
  return <><div className="page-head scene-head"><div><p className="eyebrow">SATELLITE QUALITY PRODUCTION REVIEW</p><h1>Map Studio</h1><p>{project.id} · {timeline?`${shots.length} shots · ${((Number(timeline.total_frames)||0)/safeFps).toFixed(1)} giây`:'Đang chờ timeline'}</p></div><div className="workspace-actions"><button className="button ghost" disabled={!!running} onClick={()=>startJob('AI_PRODUCTION_PREVIEW')}><Play size={16}/>Preview biên tập ≤18s</button><button className="button primary" disabled={!!running} onClick={()=>startJob('AI_PRODUCTION')}>{running?<RefreshCw className="spin" size={16}/>:<WandSparkles size={16}/>} {running?'Đang render':'Render đủ kịch bản'}</button></div></div>
  {running&&job&&<section className="scene-render-state"><div><Activity size={17}/><b>{job.stage.replaceAll('_',' ')}</b><span>{job.message}</span></div>{job.progress_total&&<div className="scene-progress"><i style={{width:`${(job.progress_current||0)/job.progress_total*100}%`}}/></div>}</section>}
  <div className="scene-review-grid"><section className="scene-player panel">{output?<video key={output} src={output} controls playsInline preload="metadata"/>:<div className="scene-player-empty"><Clapperboard size={34}/><b>{running?'Satellite map đang dựng clip…':'Chưa có clip render'}</b><span>Clip sẽ tự xuất hiện ở đây khi job hoàn tất.</span></div>}<footer><div><b>OUTPUT PREVIEW</b><span>{timeline?`${timeline.width}×${timeline.height} · ${safeFps} FPS`:'Chưa có thông số'}</span></div>{output&&<a className="button ghost" href={output} target="_blank" rel="noreferrer"><ExternalLink size={15}/>Mở clip</a>}</footer></section>
  <section className="scene-shot-list panel"><div className="panel-head"><div><h2>Shot timeline</h2><p>Dữ liệu thật từ episode_timeline.json</p></div><Film size={18}/></div>{loading?<div className="scene-loading"><RefreshCw className="spin" size={18}/>Đang tải shot…</div>:(timeline?shots:null)?.map((shot,index)=><article className="scene-shot" key={shot.id||index}><strong>{String(index+1).padStart(2,'0')}</strong><div><b>{shot.id}</b><span>{((Number(shot.start_frame)||0)/safeFps).toFixed(1)}–{((Number(shot.end_frame)||0)/safeFps).toFixed(1)}s · {shot.scene_type}</span><p>{shot.voice}</p>{shot.narrative_beats&&shot.narrative_beats.length>0&&<div className="v18-tags" data-testid={`scene-beats-${shot.id}`}>{shot.narrative_beats.map((b,i)=><span key={b.id||i}>{b.narrative_role||'beat'}{b.visual_verb?` · ${b.visual_verb}`:''}</span>)}</div>}</div><em>{String(shot.camera?.projection||'PERSP')}</em></article>)||<Empty icon={Clapperboard} title="Chưa có timeline" text="Nhấn Analyze Project hoặc Render clip để biên dịch kịch bản."/>}</section></div></>;
}

export function Coming({title,text,icon:Icon}:{title:string;text:string;icon:IconType}){return <><div className="page-head"><div><p className="eyebrow">CONNECTED MODULE</p><h1>{title}</h1><p>{text}</p></div></div><Empty icon={Icon} title="Chưa có production data" text="Module này sẽ hiển thị dữ liệu thật sau khi pipeline tạo artifact tương ứng; không dùng mock data."/></>}
