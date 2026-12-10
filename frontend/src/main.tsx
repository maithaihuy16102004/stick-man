import React, {lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {Boxes, Check, CircleAlert, Clapperboard, Cpu, FileCode2, FolderOpen, Gauge, Layers3, LayoutDashboard, Library, Menu, Mic2, Music2, Plus, RefreshCw, Settings, Sparkles, Users, Video, WandSparkles, X} from 'lucide-react';
import type {Project, Job, SystemStatus, Asset, VendorAsset, StylePreset, ScriptPreflight, NavKey, IconType} from './types';
import {api, json} from './api';
import {createRoot} from 'react-dom/client';
import './style.css';
import './audio.css';
import './warehouse.css';
import './scene-studio.css';
import './vendor-assets.css';
import './studio-ux.css';
import {Dashboard, Projects, LibraryPage, MemeWarehouse, AudioStudio, Queue, SettingsPage, SceneStudio} from './components/Studios';
import {Workspace} from './components/Workspace';

const QualityCenter=lazy(()=>import('./components/QualityCenter'));

const nav:[NavKey,string,IconType][]=[
  ['dashboard','Dashboard',LayoutDashboard],['projects','Projects',FolderOpen],['workspace','Script Studio',FileCode2],
  ['characters','Map Labels',Users],['assets','Map Assets',Library],['memes','Meme & SFX',Music2],['scenes','Map Studio',Clapperboard],
  ['audio','Audio Studio',Mic2],['queue','Render Queue',Layers3],['quality','Quality Check',Gauge],['settings','Settings',Settings]
];

function App(){
  const [page,setPage]=useState<NavKey>('dashboard'); const [mobile,setMobile]=useState(false);
  const [system,setSystem]=useState<SystemStatus|null>(null); const [projects,setProjects]=useState<Project[]>([]); const [jobs,setJobs]=useState<Job[]>([]);
  const [selected,setSelected]=useState(''); const [script,setScript]=useState(''); const [assets,setAssets]=useState<Asset[]>([]); const [vendorAssets,setVendorAssets]=useState<VendorAsset[]>([]);
  const [presets,setPresets]=useState<StylePreset[]>([]); const [artPresets,setArtPresets]=useState<StylePreset[]>([]); const [preset,setPreset]=useState('vebay_signature'); const [enable3d,setEnable3d]=useState(true);
  const [job,setJob]=useState<Job|null>(null); const [toast,setToast]=useState<{type:'ok'|'bad',text:string}|null>(null); const [busy,setBusy]=useState('');
  const [createOpen,setCreateOpen]=useState(false); const [newName,setNewName]=useState('EP_058 — New project'); const [newAspect,setNewAspect]=useState<'9:16'|'16:9'>('9:16'); const [newQuality,setNewQuality]=useState('Fast Preview'); const [search,setSearch]=useState('');
  const [scriptDirty,setScriptDirty]=useState(false);
  const [preflight,setPreflight]=useState<ScriptPreflight|null>(null);
  const [lastAutoFixes,setLastAutoFixes]=useState<string[]>([]);

  const saveTimer=useRef<number>(); const validateTimer=useRef<number>(); const validateAbort=useRef<AbortController|null>(null);
  const toastTimer=useRef<number>(); const scriptRevision=useRef<string|null>(null); const scriptDirtyRef=useRef(false);
  const selectedRef=useRef(selected); selectedRef.current=selected;
  const saveQueue=useRef<Promise<unknown>>(Promise.resolve()); const project=projects.find(p=>p.id===selected)||null;

  const notify=useCallback((text:string,type:'ok'|'bad'='ok')=>{clearTimeout(toastTimer.current);setToast({text,type});toastTimer.current=window.setTimeout(()=>setToast(null),3800)},[]);
  const refresh=useCallback(async()=>{try{const [s,p,j]=await Promise.all([api<SystemStatus>('/api/v1/system/status'),api<{items:Project[]}>('/api/v1/projects'),api<{items:Job[]}>('/api/v1/jobs?limit=30')]);setSystem(s);setProjects(p.items);setJobs(j.items);setSelected(current=>current||p.items[0]?.id||'');const active=j.items.find(item=>['PENDING','RUNNING'].includes(item.status));const latest=active||j.items[0]||null;setJob(current=>active||current||latest)}catch(e){notify((e as Error).message,'bad')}},[notify]);
  useEffect(()=>{refresh();const tick=()=>{if(document.visibilityState==='visible')refresh()};const id=window.setInterval(tick,20000);document.addEventListener('visibilitychange',tick);return()=>{clearInterval(id);document.removeEventListener('visibilitychange',tick)}},[refresh]);
  useEffect(()=>{api<{items:VendorAsset[]}>('/api/v1/vendor-assets').then(x=>setVendorAssets(x.items)).catch(e=>notify((e as Error).message,'bad'))},[notify]);
  useEffect(()=>{api<{items:StylePreset[],art_direction_presets?:StylePreset[]}>('/api/v1/presets').then(x=>{setPresets(x.items);setArtPresets(x.art_direction_presets||[])}).catch(()=>{})},[]);
  useEffect(()=>{if(!selected)return;let active=true;clearTimeout(saveTimer.current);saveTimer.current=undefined;clearTimeout(validateTimer.current);validateTimer.current=undefined;validateAbort.current?.abort();scriptRevision.current=null;scriptDirtyRef.current=false;setScriptDirty(false);setPreflight(null);setLastAutoFixes([]);Promise.all([api<{markdown:string,revision:string,preflight?:ScriptPreflight}>(`/api/v1/projects/${selected}/script`),api<{items:Asset[]}>(`/api/v1/projects/${selected}/assets`)]).then(([s,a])=>{if(!active)return;scriptRevision.current=s.revision;setScript(s.markdown);setPreflight(s.preflight??null);setAssets(a.items);scriptDirtyRef.current=false;setScriptDirty(false)}).catch(e=>{if(active)notify(e.message,'bad')});return()=>{active=false}},[selected,notify]);
  useEffect(()=>{if(!job||!['PENDING','RUNNING'].includes(job.status))return;let finished=false;const protocol=location.protocol==='https:'?'wss':'ws';const ws=new WebSocket(`${protocol}://${location.host}/ws/jobs/${job.id}`);let poll=0;const apply=(next:Job)=>{setJob(next);setJobs(old=>[next,...old.filter(x=>x.id!==next.id)]);if(!finished&&['SUCCESS','FAILED','CANCELLED','BLOCKED','INTERRUPTED'].includes(next.status)){finished=true;clearInterval(poll);ws.close();notify(next.status==='SUCCESS'?'Job hoàn tất':next.message,next.status==='SUCCESS'?'ok':'bad');refresh()}};ws.onmessage=(event)=>apply(JSON.parse(event.data) as Job);poll=window.setInterval(()=>api<Job>(`/api/v1/jobs/${job.id}`).then(apply).catch((err)=>{if(String(err?.message||'').includes('404')){clearInterval(poll);ws.close()}}),1000);return()=>{ws.close();clearInterval(poll)}},[job?.id,notify,refresh]);
  const filtered=useMemo(()=>projects.filter(p=>(p.name+p.id).toLowerCase().includes(search.toLowerCase())),[projects,search]);

  async function runLiveValidate(projectId:string,markdownText:string){
    validateAbort.current?.abort();
    const controller=new AbortController();
    validateAbort.current=controller;
    try{
      const report=await api<ScriptPreflight>(`/api/v1/projects/${projectId}/script/validate`,{...json('POST',{markdown:markdownText,apply_autofix:false}),signal:controller.signal});
      if(selectedRef.current===projectId)setPreflight(report);
    }catch(e){
      if((e as Error).name==='AbortError')return;
    }
  }

  async function createProject(){setBusy('create');try{const p=await api<Project>('/api/v1/projects',json('POST',{name:newName,aspect:newAspect,quality:newQuality,render_engine:'Cinematic Earth + NASA',voice_language:'Vietnamese'}));setCreateOpen(false);setProjects(old=>[p,...old.filter(x=>x.id!==p.id)]);setSelected(p.id);setPage('workspace');notify('Đã tạo project và kịch bản mẫu READY');await refresh()}catch(e){notify((e as Error).message,'bad')}finally{setBusy('')}}
  function autosave(value:string){
    const pid=selectedRef.current;
    setScript(value);scriptDirtyRef.current=true;setScriptDirty(true);
    clearTimeout(validateTimer.current);
    if(pid)validateTimer.current=window.setTimeout(()=>{validateTimer.current=undefined;void runLiveValidate(pid,value)},260);
    clearTimeout(saveTimer.current);
    saveTimer.current=window.setTimeout(()=>{saveTimer.current=undefined;void saveScript(value,true,false).catch(()=>{})},900);
  }
  async function saveScript(value=script,silent=false,applyAutofix=false){if(!selected)return;const projectId=selected;clearTimeout(saveTimer.current);saveTimer.current=undefined;clearTimeout(validateTimer.current);validateTimer.current=undefined;validateAbort.current?.abort();
    const pending=saveQueue.current.catch(()=>{}).then(async()=>{
      if(selectedRef.current!==projectId)return;
      if(scriptRevision.current===null)throw new Error('Kịch bản chưa nạp xong; thử lại sau');
      const result=await api<{markdown?:string,revision:string,preflight?:ScriptPreflight,applied_auto_fixes?:string[],auto_media?:{status:string;detail?:string;labels:number;assets:number}}>(`/api/v1/projects/${projectId}/script`,json('PUT',{markdown:value,expected_revision:scriptRevision.current,apply_autofix:applyAutofix}));
      if(selectedRef.current!==projectId)return;
      scriptRevision.current=result.revision;
      if(applyAutofix&&typeof result.markdown==='string'&&result.markdown!==value){setScript(result.markdown)}
      scriptDirtyRef.current=false;setScriptDirty(false);
      if(result.preflight)setPreflight(result.preflight);
      if(applyAutofix)setLastAutoFixes(result.applied_auto_fixes||[]);
      else if(result.preflight?.valid)setLastAutoFixes([]);
      if(!silent){
        if(applyAutofix){
          const n=(result.applied_auto_fixes||[]).length;
          notify(result.preflight?.valid?`Đã tự chuẩn hóa ${n} mục · kịch bản READY`:`Đã tự sửa ${n} mục nhưng còn lỗi cần bạn kiểm tra`,result.preflight?.valid?'ok':'bad');
        }else if(result.preflight&&!result.preflight.valid){
          notify(`Đã lưu, nhưng script còn lỗi: ${result.preflight.errors[0]?.message||result.auto_media?.detail||'Chưa hợp chuẩn'}`,'bad');
        }else{
          notify(result.auto_media?.status==='READY'?`Đã lưu · tự gắn ${result.auto_media.labels} labels, ${result.auto_media.assets} assets`:'Đã lưu script.md');
        }
      }
    });saveQueue.current=pending;try{await pending}catch(e){notify((e as Error).message,'bad');throw e}}
  async function autofixScript(){await saveScript(script,false,true)}
  async function applyPastedScript(rawMarkdown:string,runPreview=false){
    const cleaned=rawMarkdown.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');
    if(!cleaned.trim()||!selected){notify('Nội dung kịch bản dán vào đang trống','bad');return}
    clearTimeout(saveTimer.current);saveTimer.current=undefined;
    clearTimeout(validateTimer.current);validateTimer.current=undefined;
    setScript(cleaned);scriptDirtyRef.current=true;setScriptDirty(true);
    await saveScript(cleaned,false,true);
    await refresh();
    if(runPreview){
      const active3d=enable3d||preset==='vebay_v23_3d';
      const next=await api<Job>('/api/v1/jobs',json('POST',{project_id:selected,kind:'AI_PRODUCTION_PREVIEW',preset:preset||undefined,enable_3d:active3d}));
      setJob(next);setPage('workspace');
      notify(`Đã nạp kịch bản & bắt đầu Preview ≤18s (${next.id})`);
    }
  }
  async function importScript(file?:File){
    if(!file)return;
    const extension=file.name.toLowerCase().split('.').pop();
    if(!['md','markdown'].includes(extension||'')){notify('Chỉ hỗ trợ file .md hoặc .markdown','bad');return}
    if(file.size>2*1024*1024){notify('SCRIPT.MD vượt quá giới hạn 2 MB','bad');return}
    try{
      const markdown=(await file.text()).replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');
      if(!markdown.trim()){notify('SCRIPT.MD đang trống','bad');return}
      clearTimeout(saveTimer.current);saveTimer.current=undefined;
      const res=await api<{count:number;imported:Array<{project_id:string;name:string;preflight_status:string;shot_count:number}>}>('/api/v1/scripts/import-md',json('POST',{filename:file.name,markdown,overwrite:true}));
      await refresh();
      const first=res.imported?.[0];
      if(first?.project_id){
        setSelected(first.project_id);
        setPage('workspace');
      }
      if(res.count>1){
        notify(`Đã import ${res.count} tập từ ${file.name} (chọn ${first?.project_id})`);
      }else if(first){
        notify(`Đã import ${first.project_id} (${first.shot_count} shots · ${first.preflight_status})`);
      }else{
        notify(`Không tìm thấy tập hợp lệ trong ${file.name}`,'bad');
      }
    }catch(e){notify(`Không thể import ${file.name}: ${(e as Error).message}`,'bad')}
  }
  async function startJob(kind:Job['kind'],overridePreset?:string,stayOnPage=false,overrideEnable3d?:boolean){if(!selected)return;setBusy(kind);try{if(validateTimer.current){clearTimeout(validateTimer.current);validateTimer.current=undefined}const shouldAutoRepair=!!(preflight&&!preflight.valid&&preflight.can_autofix&&preflight.repaired_valid);if(shouldAutoRepair){await saveScript(script,true,true)}else if(scriptDirtyRef.current||saveTimer.current){clearTimeout(saveTimer.current);saveTimer.current=undefined;await saveScript(script,true,false)}const activePreset=(overridePreset!==undefined?overridePreset:preset)||undefined;const active3d=overrideEnable3d!==undefined?overrideEnable3d:(enable3d||activePreset==='vebay_v23_3d');const next=await api<Job>('/api/v1/jobs',json('POST',{project_id:selected,kind,preset:activePreset,enable_3d:active3d}));setJob(next);if(!stayOnPage)setPage('workspace');notify(`Đã tạo job ${next.id}${activePreset?` (${activePreset}${active3d?' + 3D':''})`:''}`)}catch(e){notify((e as Error).message,'bad')}finally{setBusy('')}}
  async function resumeJob(targetJobId?:string,stayOnPage=false){const id=targetJobId||job?.id;if(!id)return;setBusy('RESUME');try{const next=await api<Job>(`/api/v1/jobs/${id}/resume`,{method:'POST'});setJob(next);setJobs(old=>[next,...old.filter(x=>x.id!==next.id)]);setSelected(next.project_id);if(!stayOnPage)setPage('workspace');notify(`Đã chạy tiếp từ cache (${next.id})`)}catch(e){notify((e as Error).message,'bad')}finally{setBusy('')}}
  async function cancelJob(){if(!job)return;try{setJob(await api<Job>(`/api/v1/jobs/${job.id}/cancel`,{method:'POST'}))}catch(e){notify((e as Error).message,'bad')}}
  async function patchProject(data:Partial<Project>){if(!selected)return;try{await api(`/api/v1/projects/${selected}`,json('PATCH',data));await refresh()}catch(e){notify((e as Error).message,'bad')}}

  return <div className="app-shell">
    <aside className={mobile?'sidebar open':'sidebar'}>
      <div className="brand"><div className="brand-mark"><Sparkles size={18}/></div><div><b>VEBAY</b><span>STUDIO</span></div><button className="icon-btn mobile-close" onClick={()=>setMobile(false)}><X size={18}/></button></div>
      <div className="local-badge"><i/>Local engine <span>127.0.0.1</span></div>
      <p className="nav-label">WORKSPACE</p>
      <nav>{nav.map(([key,label,Icon])=><button key={key} data-testid={`nav-${key}`} className={page===key?'active':''} onClick={()=>{setPage(key);setMobile(false)}}><Icon size={18}/><span>{label}</span>{key==='queue'&&system?.metrics.running_jobs? <em>{system.metrics.running_jobs}</em>:null}</button>)}</nav>
      <div className="sidebar-foot"><div className="engine-mini"><div className="engine-icon"><Cpu size={18}/></div><div><b>Universal Engine</b><span>{Object.values(system?.dependencies||{}).filter(x=>x.ready).length}/{Object.keys(system?.dependencies||{}).length||0} services ready</span></div></div><button className="icon-btn" onClick={refresh}><RefreshCw size={16}/></button></div>
    </aside>
    <section className="main-shell">
      <header className="topbar"><button className="icon-btn mobile-menu" onClick={()=>setMobile(true)}><Menu size={20}/></button><div className="crumb"><span>VEBAY Studio</span><b>/</b><strong>{nav.find(x=>x[0]===page)?.[1]}</strong></div><div className="top-actions"><div className="engine-ready"><i/> Production {system?.dependencies.map_renderer?.ready?'ready':'blocked'}</div><button data-testid="create-project-open" className="button ghost" onClick={()=>setCreateOpen(true)}><Plus size={16}/>Tạo project</button><button className="button primary" disabled={!selected||!!busy} onClick={()=>startJob('AI_PRODUCTION')}><WandSparkles size={16}/>Generate Video</button></div></header>
      <main className="content">
        {page==='dashboard'&&<Dashboard system={system} projects={projects} jobs={jobs} onCreate={()=>setCreateOpen(true)} onOpen={(id)=>{setSelected(id);setPage('workspace')}} onOpenAll={()=>setPage('projects')}/>}
        {page==='projects'&&<Projects items={filtered} search={search} setSearch={setSearch} onCreate={()=>setCreateOpen(true)} onOpen={(id)=>{setSelected(id);setPage('workspace')}} onArchive={(id)=>{setSelected(id);patchProject({archived:true})}}/>}
        {page==='workspace'&&<Workspace project={project} projects={projects} selected={selected} setSelected={setSelected} script={script} scriptDirty={scriptDirty} preflight={preflight} lastAutoFixes={lastAutoFixes} autosave={autosave} saveScript={()=>saveScript()} autofixScript={autofixScript} applyPastedScript={applyPastedScript} importScript={importScript} assets={assets} startJob={startJob} resumeJob={resumeJob} job={job} cancelJob={cancelJob} busy={busy} patchProject={patchProject} presets={presets} artPresets={artPresets} preset={preset} setPreset={setPreset} enable3d={enable3d} setEnable3d={setEnable3d} notify={notify} onOpenQuality={()=>setPage('quality')}/>}
        {page==='characters'&&<LibraryPage title="Map Label Studio" subtitle="Quản lý marker, nhãn địa danh và chú thích bản đồ; character renderer đã tắt" icon={Users} items={assets.filter(x=>x.category==='map')}/>}
        {page==='assets'&&<LibraryPage title="Map Asset Library" subtitle="Asset có nguồn, license và nhãn phong cách; chỉ dùng khi hợp nội dung kịch bản" icon={Boxes} items={assets.filter(x=>x.category!=='character')} vendorItems={vendorAssets}/>}
        {page==='memes'&&<MemeWarehouse notify={notify}/>}
        {page==='scenes'&&<SceneStudio project={project} job={job} startJob={startJob} notify={notify}/>}
        {page==='audio'&&<AudioStudio selected={selected} projects={projects} setSelected={setSelected} notify={notify} startJob={startJob}/>}
        {page==='queue'&&<Queue jobs={jobs} busy={busy} onResume={id=>resumeJob(id)} onOpen={async (item)=>{try{const full=await api<Job>(`/api/v1/jobs/${item.id}`);setJob(full)}catch{setJob(item)}setSelected(item.project_id);setPage('workspace')}}/>}
        {page==='quality'&&<Suspense fallback={<div className="editor-loading"><RefreshCw className="spin" size={18}/>Đang tải Quality Center…</div>}><QualityCenter selected={selected} projects={projects} setSelected={setSelected} presets={presets} job={job} setJob={setJob} cancelJob={cancelJob} startJob={startJob} busy={busy} notify={notify} onRefreshProjects={refresh}/></Suspense>}
        {page==='settings'&&<SettingsPage system={system}/>}
      </main>
    </section>
    {createOpen&&<div className="modal-backdrop" onMouseDown={()=>setCreateOpen(false)}><div className="modal" onMouseDown={e=>e.stopPropagation()}><button className="icon-btn modal-x" onClick={()=>setCreateOpen(false)}><X size={18}/></button><div className="modal-icon"><Sparkles size={22}/></div><h2>Tạo production project</h2><p>Project được lưu trực tiếp trong <code>episodes/&lt;ID&gt;</code>, không ghi đè dữ liệu cũ.</p><label>TÊN PROJECT<input data-testid="create-project-name" autoFocus value={newName} onChange={e=>setNewName(e.target.value)}/></label><div className="modal-grid"><label>FORMAT<select data-testid="create-project-aspect" value={newAspect} onChange={e=>setNewAspect(e.target.value as '9:16'|'16:9')}><option value="9:16">Shorts · 9:16</option><option value="16:9">Landscape · 16:9</option></select></label><label>QUALITY<select data-testid="create-project-quality" value={newQuality} onChange={e=>setNewQuality(e.target.value)}><option value="Fast Preview">Fast Preview</option><option value="Balanced">Balanced</option><option value="Max Quality">Max Quality</option></select></label></div><button data-testid="create-project-submit" className="button primary wide" disabled={busy==='create'||newName.trim().length<2} onClick={createProject}>{busy==='create'?<RefreshCw className="spin" size={17}/>:<Plus size={17}/>}Tạo project</button></div></div>}
    {toast&&<div className={`toast ${toast.type}`} data-testid="studio-toast"><span>{toast.type==='ok'?<Check size={17}/>:<CircleAlert size={17}/>}</span>{toast.text}</div>}
  </div>
}

createRoot(document.getElementById('app')!).render(<React.StrictMode><App/></React.StrictMode>);
