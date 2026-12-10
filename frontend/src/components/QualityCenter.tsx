import {useCallback, useEffect, useRef, useState} from 'react';
import {Activity, Gauge, ExternalLink, Lock, RefreshCw, ShieldCheck, Square, WandSparkles} from 'lucide-react';
import type {
  Project,
  Job,
  StylePreset,
  BenchmarkItem,
  Vebay18Summary,
  HumanReviewSignoff,
  QaV23Summary,
  QaV23HumanCheckStatus,
} from '../types';
import {api, json} from '../api';
import {StatusPill, Empty} from './Common';

const V23_CHECK_LABELS: Record<string, string> = {
  voice_natural: '1. Giọng chính chủ (Phất Bậy) tự nhiên, không méo/nuốt chữ',
  sfx_not_masking_vo: '2. SFX có lực nhưng không lấn giọng VO',
  hook_readable_on_phone: '3. Hook 0–3s hiểu ngay trên màn hình điện thoại',
  text_readable_without_pause: '4. Chữ & số liệu đọc kịp không cần dừng hình',
  humor_appropriate: '5. Nhịp & ngữ điệu phù hợp chủ đề khoa học',
  payoff_satisfying: '6. Kết thúc (Payoff) thỏa mãn & rõ hệ quả',
  no_uncanny_motion: '7. Không lỗi chuyển động thô / lặp / che khuất',
};

const fmtPillar=(b?:{score?:number;max?:number}|null)=>b&&b.score!=null&&b.max!=null?`${b.score}/${b.max}`:'—';
export function QualityCenter({selected,projects,setSelected,presets,job,setJob,cancelJob,startJob,busy,notify,onRefreshProjects}:{selected:string;projects:Project[];setSelected:(id:string)=>void;presets:StylePreset[];job:Job|null;setJob:(j:Job)=>void;cancelJob:()=>void;startJob:(k:Job['kind'],overridePreset?:string,stayOnPage?:boolean)=>void;busy:string;notify:(text:string,type?:'ok'|'bad')=>void;onRefreshProjects:()=>void}){
  const [items,setItems]=useState<BenchmarkItem[]>([]); const [loading,setLoading]=useState(false);
  const [v18,setV18]=useState<Vebay18Summary|null>(null); const [v18Busy,setV18Busy]=useState('');
  const [review,setReview]=useState<HumanReviewSignoff|null>(null); const [reviewBusy,setReviewBusy]=useState(false);
  const [draft,setDraft]=useState<{visual:HumanReviewSignoff['visual_status'];audio:HumanReviewSignoff['audio_status'];reviewer:string;notes:string}>({visual:'PENDING',audio:'AUDIO_LISTENING_PENDING',reviewer:'',notes:''});
  const [qaV23,setQaV23]=useState<QaV23Summary|null>(null);
  const [qaV23LegacyBackend,setQaV23LegacyBackend]=useState(false);
  const [v23Busy,setV23Busy]=useState(false);
  const [v23Form,setV23Form]=useState<{
    reviewer:string;
    playback_device:'headphones'|'speakers'|'phone_speaker'|'none';
    sha_prefix:string;
    note_text:string;
    passphrase:string;
    confirm_passphrase:string;
    checklist:Record<string,QaV23HumanCheckStatus>;
  }>({
    reviewer:'',
    playback_device:'headphones',
    sha_prefix:'',
    note_text:'',
    passphrase:'',
    confirm_passphrase:'',
    checklist:{},
  });
  const selectedRef=useRef(selected);selectedRef.current=selected;const emptyDraft={visual:'PENDING' as const,audio:'AUDIO_LISTENING_PENDING' as const,reviewer:'',notes:''};
  useEffect(()=>{setItems([]);setReview(null);setDraft(emptyDraft);setQaV23(null)},[selected]);
  const activeJob=job&&((job.project_id===selected)||job.kind==='VEBAY18_RUN')?job:null;
  const running=!!activeJob&&['PENDING','RUNNING'].includes(activeJob.status);
  const load=useCallback(async()=>{if(!selected)return;const targetId=selected;setLoading(true);try{const res=await api<{items:BenchmarkItem[]}>(`/api/v1/projects/${targetId}/benchmarks`);if(selectedRef.current===targetId)setItems(res.items)}catch(e){if(selectedRef.current===targetId)notify((e as Error).message,'bad')}finally{if(selectedRef.current===targetId)setLoading(false)}},[selected]);
  const loadQaV23=useCallback(async()=>{if(!selected)return;const targetId=selected;setQaV23LegacyBackend(false);try{const res=await api<QaV23Summary>(`/api/v1/projects/${targetId}/qa-v23`);if(selectedRef.current!==targetId)return;setQaV23(res);const rec=res.human_review_record;const initChecks:Record<string,QaV23HumanCheckStatus>={};(res.checklist_keys||[]).forEach(k=>{initChecks[k]=(rec?.checklist?.[k] as QaV23HumanCheckStatus)||'not_checked'});setV23Form(prev=>({...prev,reviewer:rec?.reviewer||'',playback_device:rec?.playback_device&&rec.playback_device!=='none'?rec.playback_device:'headphones',note_text:(rec?.notes||[]).join('\n'),checklist:initChecks,passphrase:'',confirm_passphrase:'',sha_prefix:''}))}catch(e){if(selectedRef.current===targetId){const msg=(e as Error).message;if(msg.includes('Not Found')||msg.includes('404'))setQaV23LegacyBackend(true);else notify(msg,'bad')}}},[selected]);
  const loadV18=useCallback(async()=>{try{setV18(await api<Vebay18Summary>('/api/v1/benchmark18/summary'))}catch(e){notify((e as Error).message,'bad')}},[]);
  const applyReview=(r:HumanReviewSignoff)=>{setReview(r);setDraft({visual:r.visual_status,audio:r.audio_status,reviewer:r.reviewer,notes:r.notes})};
  const loadReview=useCallback(async()=>{if(!selected)return;const targetId=selected;try{const r=await api<HumanReviewSignoff>(`/api/v1/projects/${targetId}/human-review`);if(selectedRef.current===targetId)applyReview(r)}catch(e){if(selectedRef.current===targetId){setReview(null);setDraft(emptyDraft);notify((e as Error).message,'bad')}}},[selected]);
  async function submitV23HumanReview(nextStatus:'approved'|'rejected'){
    if(!selected||!qaV23?.available||!qaV23.run_id||!qaV23.iter_name||!qaV23.video_sha256)return;
    const notes=v23Form.note_text.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
    setV23Busy(true);
    try{
      const updated=await api<QaV23Summary>(
        `/api/v1/projects/${selected}/qa-v23/human-review`,
        json('POST',{
          run_id:qaV23.run_id,
          iter_name:qaV23.iter_name,
          expected_video_sha256:qaV23.video_sha256,
          sha_prefix:v23Form.sha_prefix.trim(),
          status:nextStatus,
          reviewer:v23Form.reviewer.trim(),
          playback_device:v23Form.playback_device,
          checklist:v23Form.checklist,
          notes,
          passphrase:v23Form.passphrase,
          confirm_passphrase:v23Form.confirm_passphrase,
        }),
      );
      setQaV23(updated);
      setV23Form(prev=>({...prev,passphrase:'',confirm_passphrase:''}));
      notify(nextStatus==='approved'?'Đã ký duyệt PUBLICATION_APPROVED bằng Schnorr':'Đã ghi nhận kết quả TỪ CHỐI cần sửa');
    }catch(e){
      notify((e as Error).message,'bad');
    }finally{
      setV23Busy(false);
    }
  }
  async function buildV23Pack(){
    if(!selected)return;
    setV23Busy(true);
    try{
      const updated=await api<QaV23Summary>(`/api/v1/projects/${encodeURIComponent(selected)}/qa-v23/build-pack`,{method:'POST'});
      setQaV23(updated);
      notify(`Đã tạo V23 Artifact Pack (${updated.run_id||''})`,'ok');
    }catch(e){
      notify((e as Error).message,'bad');
    }finally{
      setV23Busy(false);
    }
  }
  async function saveReview(){if(!selected||!review)return;const targetId=selected;const body={visual_status:draft.visual,audio_status:draft.audio,reviewer:draft.reviewer,notes:draft.notes};setReviewBusy(true);try{const r=await api<HumanReviewSignoff>(`/api/v1/projects/${targetId}/human-review`,json('PUT',body));if(selectedRef.current!==targetId)return;applyReview(r);notify('Đã lưu human sign-off');await load()}catch(e){notify((e as Error).message,'bad')}finally{setReviewBusy(false)}}
  useEffect(()=>{void load();void loadQaV23();void loadV18();void loadReview()},[load,loadQaV23,loadV18,loadReview,activeJob?.status,activeJob?.id]);
  async function runV18(episodeId:string,profile:'A'|'B'|'D'){
    setV18Busy(`${episodeId}:${profile}`);
    try{
      const next=await api<Job>('/api/v1/jobs',json('POST',{project_id:episodeId,kind:'VEBAY18_RUN',profile}));
      setJob(next);notify(`VEBAY 18.0 Profile ${profile}: ${episodeId} (${next.id})`);
    }catch(e){notify((e as Error).message,'bad')}finally{setV18Busy('')}
  }
  if(!selected)return <Empty icon={Gauge} title="Chọn một project" text="Visual QA Center hiển thị điểm benchmark thật từ MP4 và contact sheet."/>;
  const masterPresets=presets.filter(p=>p.name==='vebay_master');
  const activeRunPresets=masterPresets.length?masterPresets:[{name:'vebay_master',label:'VEBAY Signature Master'} as StylePreset];
  return <div className="qa-center"><div className="page-head"><div><p className="eyebrow">100-POINT BENCHMARK QA &amp; V23 4-GATE</p><h1>Visual QA Center</h1><p>Chấm điểm thật trên MP4 (0.25s/0.75s frame sampling, AV/SFX sync, LUFS/dBTP, WCAG contrast, safe-zone + Schnorr Human Review).</p></div><div className="audio-project"><span>PROJECT</span><select data-testid="qa-project-select" value={selected} onChange={e=>setSelected(e.target.value)}>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></div></div>
  <div className="preset-bar">{activeRunPresets.map(p=><button key={p.name} data-testid={`qa-run-${p.name}`} className="button primary" disabled={!!busy||running} onClick={()=>startJob('BENCHMARK_PRESET',p.name,true)}>{running?<RefreshCw className="spin" size={15}/>:<WandSparkles size={15}/>}Render &amp; QA VEBAY Master</button>)}<button type="button" data-testid="qa-run-vebay_signature" className="button ghost" disabled={!!busy||running} onClick={()=>startJob('AI_PRODUCTION_PREVIEW','vebay_signature',true)}><WandSparkles size={15}/>Preview VEBAY Signature</button><button type="button" data-testid="qa-v23-build-pack" className="button ghost" disabled={!!busy||running||v23Busy} onClick={()=>void buildV23Pack()}><ShieldCheck size={15}/>{v23Busy?'Đang trích V23 Pack...':'Tạo / Làm mới V23 Artifact Pack'}</button><button className="button ghost" onClick={()=>{void load();void loadQaV23();void loadV18();void loadReview();onRefreshProjects()}}><RefreshCw size={15}/>Làm mới</button></div>
  {activeJob&&<section className="panel qa-job" data-testid="qa-job-status"><div className="console-head"><div><Activity size={17}/><b>Job {activeJob.id} ({activeJob.project_id})</b><StatusPill value={activeJob.status}/><span>{activeJob.stage}</span></div>{running&&<button className="button danger" onClick={cancelJob}><Square size={14}/>Dừng</button>}</div><p>{activeJob.message}</p>{activeJob.progress_total&&<div className="progress"><i style={{width:`${(activeJob.progress_current||0)/activeJob.progress_total*100}%`}}/></div>}</section>}
  {qaV23LegacyBackend&&<section className="panel qa-v23-panel" data-testid="qa-v23-legacy-notice"><p>Backend đang chạy phiên bản trước khi cập nhật — hãy chạy lại <code>python -m backend.launch_studio</code> (hoặc mở <code>http://127.0.0.1:8789</code>) để nạp API V23.1 mới.</p></section>}
  {qaV23&&<section className="panel qa-v23-panel" data-testid="qa-v23-panel">
    <div className="panel-head">
      <div>
        <p className="eyebrow">VEBAY V23 FOUR-GATE OFFICIAL QA</p>
        <h2>Cổng kiểm định V23 {qaV23.available?`· ${qaV23.run_id} (${qaV23.iter_name})`:''}</h2>
        <p>{qaV23.available?`SHA-256: ${qaV23.video_sha256}`:'Chưa có bản chạy run_qa_v23.py nào cho episode này.'}</p>
      </div>
      <StatusPill value={qaV23.available?(qaV23.overall_status||'PENDING'):'PENDING'}/>
    </div>
    {qaV23.available&&<>
      {qaV23.stale_video&&<div className="qa-v23-stale" data-testid="qa-v23-stale">CẢNH BÁO: File MP4 hiện tại ({qaV23.live_video_sha256?.slice(0,12)}) đã thay đổi so với bản QA ({qaV23.video_sha256?.slice(0,12)}) — cần chạy lại QA V23 trước khi ký duyệt!</div>}
      <div className="qa-v23-gates">
        {(['technical','artifact','editorial','human_review'] as const).map(gateKey=>(
          <div key={gateKey} className="qa-v23-gate-card" data-testid={`qa-v23-gate-${gateKey}`}>
            <span>{gateKey.toUpperCase().replace('_',' ')}</span>
            <StatusPill value={(qaV23.gates?.[gateKey]||'missing').toUpperCase()}/>
          </div>
        ))}
      </div>
      {qaV23.editorial_scores&&<div className="qa-v23-score-row" data-testid="qa-v23-editorial-scores">
        <b>Editorial Weighted Total: {qaV23.editorial_scores.weighted_total ?? '—'}/100</b>
        <span>Hook {qaV23.editorial_scores.hook ?? '—'} · Clarity {qaV23.editorial_scores.story_clarity ?? '—'} · Pacing {qaV23.editorial_scores.pacing ?? '—'} · Motion {qaV23.editorial_scores.motion_acting ?? '—'} · Payoff {qaV23.editorial_scores.payoff ?? '—'}</span>
        {qaV23.blind_ab_summary&&<span>Blind A/B: preferred <b>{qaV23.blind_ab_summary.preferred}</b> (A={qaV23.blind_ab_summary.scores_A_total ?? '—'} vs B={qaV23.blind_ab_summary.scores_B_total ?? '—'})</span>}
      </div>}
      {qaV23.blocking_findings&&qaV23.blocking_findings.length>0&&<details className="qa-v23-blockers"><summary>Blocking findings ({qaV23.blocking_findings.length})</summary><ul>{qaV23.blocking_findings.slice(0,12).map((b,i)=><li key={i}>{b}</li>)}</ul></details>}
      <div className="qa-v23-media">
        {qaV23.sheets?.hook_contact_sheet_url&&<figure><figcaption>Hook Sheet · <code>QA CODE: {qaV23.sheets.hook_qa_code}</code></figcaption><img data-testid="qa-v23-hook-sheet" src={qaV23.sheets.hook_contact_sheet_url} alt="V23 Hook Contact Sheet" loading="lazy"/></figure>}
        {qaV23.sheets?.waveform_url&&<figure><figcaption>Master Audio Waveform</figcaption><img data-testid="qa-v23-waveform" src={qaV23.sheets.waveform_url} alt="V23 Waveform" loading="lazy"/></figure>}
      </div>
      {qaV23.sheets?.safezone_pages&&qaV23.sheets.safezone_pages.length>0&&<div className="qa-v23-safezone-grid" data-testid="qa-v23-safezone-grid">
        {qaV23.sheets.safezone_pages.map(pg=>(
          <figure key={pg.page} className="qa-v23-safezone-card">
            <figcaption>{pg.page} · <strong data-testid="qa-v23-canary">QA CODE: {pg.qa_code}</strong></figcaption>
            <img src={pg.url} alt={pg.page} loading="lazy"/>
          </figure>
        ))}
      </div>}
      <div className="qa-v23-human-form" data-testid="qa-v23-human-form">
        <div className="panel-head">
          <div><h3><ShieldCheck size={16}/> Cổng 4: Human Review &amp; Chữ ký Schnorr</h3><p>Mặc định là PENDING. Chỉ người thật sau khi nghe/xem trọn MP4 mới ký duyệt để mở khóa PUBLICATION_APPROVED.</p></div>
          <StatusPill value={(qaV23.gates?.human_review||'pending').toUpperCase()}/>
        </div>
        <div className="qa-v23-cli-note"><code>{qaV23.cli_command}</code></div>
        <div className="modal-grid">
          <label>TÊN NGƯỜI DUYỆT (HUMAN)<input data-testid="qa-v23-reviewer" value={v23Form.reviewer} placeholder="Ví dụ: Nguyễn Văn A" maxLength={120} onChange={e=>setV23Form({...v23Form,reviewer:e.target.value})}/></label>
          <label>THIẾT BỊ NGHE/XEM<select data-testid="qa-v23-device" value={v23Form.playback_device} onChange={e=>setV23Form({...v23Form,playback_device:e.target.value as 'headphones'|'speakers'|'phone_speaker'})}><option value="headphones">Tai nghe (headphones)</option><option value="speakers">Loa (speakers)</option><option value="phone_speaker">Loa điện thoại (phone_speaker)</option></select></label>
          <label>12 KÝ TỰ ĐẦU VIDEO SHA-256 ({qaV23.video_sha256?.slice(0,12)})<input data-testid="qa-v23-sha-prefix" value={v23Form.sha_prefix} placeholder={qaV23.video_sha256?.slice(0,12)} maxLength={16} onChange={e=>setV23Form({...v23Form,sha_prefix:e.target.value})}/></label>
        </div>
        <div className="qa-v23-checklist">
          {(qaV23.checklist_keys||[]).map(key=>(
            <div key={key} className="qa-v23-check-item">
              <span>{V23_CHECK_LABELS[key]||key}</span>
              <select data-testid={`qa-v23-check-${key}`} value={v23Form.checklist[key]||'not_checked'} onChange={e=>setV23Form({...v23Form,checklist:{...v23Form.checklist,[key]:e.target.value as QaV23HumanCheckStatus}})}>
                <option value="not_checked">CHƯA KIỂM (not_checked)</option>
                <option value="pass">ĐẠT (pass)</option>
                <option value="fail">KHÔNG ĐẠT (fail)</option>
              </select>
            </div>
          ))}
        </div>
        <label>NHẬN XÉT THỰC TẾ (mỗi dòng 1 ý)<textarea data-testid="qa-v23-notes" rows={2} value={v23Form.note_text} placeholder="Ghi nhận rõ chất lượng giọng chính chủ (Phất Bậy), SFX, hook, chữ trên màn hình nhỏ..." onChange={e=>setV23Form({...v23Form,note_text:e.target.value})}/></label>
        <div className="modal-grid">
          <label><Lock size={12}/> PASSPHRASE SCHNORR (&gt;=8 ký tự, không lưu đĩa)<input type="password" data-testid="qa-v23-passphrase" value={v23Form.passphrase} onChange={e=>setV23Form({...v23Form,passphrase:e.target.value})}/></label>
          {!qaV23.pubkey_registered&&<label>XÁC NHẬN PASSPHRASE (đăng ký lần đầu)<input type="password" data-testid="qa-v23-confirm-passphrase" value={v23Form.confirm_passphrase} onChange={e=>setV23Form({...v23Form,confirm_passphrase:e.target.value})}/></label>}
        </div>
        <div className="qa-v23-actions">
          <button type="button" className="button primary" data-testid="qa-v23-approve" disabled={v23Busy||!!qaV23.stale_video} onClick={()=>void submitV23HumanReview('approved')}>Duyệt xuất bản (Schnorr Sign)</button>
          <button type="button" className="button danger" data-testid="qa-v23-reject" disabled={v23Busy||!!qaV23.stale_video} onClick={()=>void submitV23HumanReview('rejected')}>Từ chối cần sửa</button>
        </div>
      </div>
    </>}
  </section>}
  {review&&<section className="panel human-review" data-testid="human-review-panel"><div className="panel-head"><div><h2>Human Visual &amp; Audio Sign-off</h2><p>Chỉ duyệt sau khi thực sự xem và nghe MP4. Render lại sẽ tự đặt về PENDING.</p></div><StatusPill value={review.stale?'STALE':(review.visual_status==='NEEDS_FIX'||review.audio_status==='NEEDS_FIX')?'NEEDS_FIX':review.visual_status==='APPROVED'&&review.audio_status==='APPROVED'?'APPROVED':'PENDING'}/></div>{review.stale&&<p data-testid="human-review-stale">STALE · video đã đổi, cần duyệt lại sau rerender</p>}<div className="modal-grid"><label>VISUAL<select data-testid="human-visual-select" value={draft.visual} onChange={e=>setDraft({...draft,visual:e.target.value as HumanReviewSignoff['visual_status']})}><option value="PENDING">PENDING</option><option value="APPROVED">APPROVED</option><option value="NEEDS_FIX">NEEDS_FIX</option></select></label><label>AUDIO<select data-testid="human-audio-select" value={draft.audio} onChange={e=>setDraft({...draft,audio:e.target.value as HumanReviewSignoff['audio_status']})}><option value="AUDIO_LISTENING_PENDING">AUDIO_LISTENING_PENDING</option><option value="APPROVED">APPROVED</option><option value="NEEDS_FIX">NEEDS_FIX</option></select></label></div><label>REVIEWER<input data-testid="human-review-reviewer" value={draft.reviewer} maxLength={120} onChange={e=>setDraft({...draft,reviewer:e.target.value})}/></label><label>GHI CHÚ<textarea data-testid="human-review-notes" value={draft.notes} maxLength={2000} onChange={e=>setDraft({...draft,notes:e.target.value})}/></label><button data-testid="human-review-save" className="button primary" disabled={reviewBusy||(!review.has_video&&(draft.visual==='APPROVED'||draft.audio==='APPROVED'))} onClick={()=>void saveReview()}>Lưu sign-off</button></section>}
  {loading&&!items.length?<Empty icon={RefreshCw} title="Đang nạp báo cáo QA..." text="Đang đọc benchmark_report.json từ episode."/>:items.length?<><section className="panel qa-table-wrap"><h2>Bảng đối chiếu Technical Compliance vs Artistic &amp; Semantic QA</h2><table className="qa-table" data-testid="qa-comparison-table"><thead><tr><th>Chế độ</th><th>Technical</th><th>Tech Status</th><th>Artistic QA</th><th>Audio Balance</th><th>Listening Gate</th><th>Pacing</th><th>Motion</th><th>AV/SFX</th><th>Contrast</th><th>Delivery</th><th>LUFS / Peak</th></tr></thead><tbody>{items.map(item=>{const rep=item.report||{};const p=rep.pillars||{};const av=p.av_sync_and_sfx as {score?:number;max?:number;loudness?:{integrated_lufs?:number;true_peak_dbtp?:number}}|undefined;const pac=p.visual_density_and_pacing;const mot=p.motion_smoothness_and_easing;const con=p.visual_contrast_and_safe_zone as {score?:number;max?:number;min_measured_contrast?:number}|undefined;const del=p.delivery_and_style_fidelity;const art=rep.editorial_semantic_quality||rep.artistic_semantic_review;const relDb=art?.audio_metrics?.sfx_to_vo_rms_db;return <tr key={item.key} data-testid={`qa-row-${item.key}`}><td><b>{item.key==='baseline'?'Baseline (Before)':item.preset}</b></td><td><strong>{rep.total_score??'—'}/{rep.max_score??'—'}</strong></td><td><StatusPill value={rep.technical_compliance?.status||rep.status||'UNKNOWN'}/></td><td>{art?<StatusPill value={art.status||art.artistic_status||'N/A'}/>:'—'}</td><td>{relDb!==undefined&&relDb!==null?`${relDb.toFixed(1)} dB`:'—'}</td><td><small>{art?.listening_status||'AUDIO_LISTENING_PENDING'}</small></td><td>{fmtPillar(pac)}</td><td>{fmtPillar(mot)}</td><td>{fmtPillar(av)}</td><td>{fmtPillar(con)} ({con?.min_measured_contrast ?? '—'}:1)</td><td>{fmtPillar(del)}</td><td>{av?.loudness?.integrated_lufs ?? '—'} / {av?.loudness?.true_peak_dbtp ?? '—'} dBTP</td></tr>})}</tbody></table></section>
  <div className="qa-grid">{items.filter(item=>item.key!=='baseline').map(item=>{const rep=item.report||{};const art=rep.editorial_semantic_quality||rep.artistic_semantic_review;const relDb=art?.audio_metrics?.sfx_to_vo_rms_db;return <article className="panel qa-card" key={item.key} data-testid={`qa-card-${item.key}`}><div className="panel-head"><div><h3>{item.preset}</h3><p>Technical: {rep.total_score??'—'}/{rep.max_score??'—'}{art?` · Artistic: ${art.status||art.artistic_status||'N/A'} · Gate: ${art.publication_status}`:''}</p></div><StatusPill value={art?.status||art?.artistic_status||rep.status||'UNKNOWN'}/></div>{art&&<div className="qa-art-meta" style={{display:'flex',flexWrap:'wrap',gap:'8px',fontSize:'12px',color:'#cbd5e1',marginBottom:'8px'}}><span>Mode: <b>{art.editorial_mode||'legacy'}</b></span><span>Listening: <b>{art.listening_status}</b></span><span>SFX-to-VO: <b>{relDb!==undefined&&relDb!==null?`${relDb.toFixed(1)} dB`:'N/A'}</b></span></div>}{item.three_tier_qa&&<div className="qa-tiers" data-testid={`qa-tiers-${item.key}`} style={{display:'flex',flexWrap:'wrap',gap:'8px',fontSize:'12px',marginBottom:'8px'}}><span>Technical: <b>{item.three_tier_qa.technical_status||'N/A'}</b></span><span>Editorial: <b>{item.three_tier_qa.editorial_status||'N/A'}</b></span><span>Story Performance: <b>{item.three_tier_qa.story_performance_present?(item.three_tier_qa.story_performance_status||'N/A'):'CHƯA CÓ (legacy)'}</b></span><span>Human: <b>{item.three_tier_qa.human_visual_status}/{item.three_tier_qa.human_audio_status}</b></span><StatusPill value={item.three_tier_qa.publication_ready?'PUBLICATION_READY':'NOT_READY'}/></div>}{item.hook_strip_url&&<img data-testid={`qa-hook-strip-${item.key}`} src={item.hook_strip_url} alt={`Hook strip ${item.preset}`} loading="lazy"/>}{item.video_url&&<video key={item.video_url} controls playsInline preload="metadata" src={item.video_url} onError={()=>notify(`Lỗi tải MP4 preset ${item.preset}`,'bad')}/>}{item.contact_sheet_url&&<img src={item.contact_sheet_url} alt={`Contact sheet ${item.preset}`} loading="lazy"/>}{art?.defects?.length?<ul className="v18-defects">{art.defects.slice(0,5).map((d,i)=><li key={i}>{d.timestamp_seconds!==undefined?`${d.timestamp_seconds}s · `:''}{d.gate}: {d.detail}</li>)}</ul>:null}<div className="qa-links">{item.video_url&&<a className="button ghost" href={item.video_url} target="_blank" rel="noreferrer"><ExternalLink size={14}/>MP4</a>}{item.contact_sheet_url&&<a className="button ghost" href={item.contact_sheet_url} target="_blank" rel="noreferrer"><ExternalLink size={14}/>Contact Sheet</a>}</div></article>})}</div></>:<Empty icon={Gauge} title="Chưa có benchmark report" text="Bấm một nút Render & QA ở trên để dựng MP4 thật và chấm điểm 100 điểm."/>}
  {v18&&<section className="panel v18-panel" data-testid="vebay18-section"><div className="panel-head"><div><p className="eyebrow">VEBAY 18.0 TEN-SCENARIO BENCHMARK</p><h2>10-Scenario Editing Suite ({v18.count}/10)</h2><p>Đánh giá độc lập theo Profile A (Storyboard), B (540p30 Animatic), D (1080p60 Production) · Tests 09–10 là Holdout.</p></div><span className="pill idle" data-testid="v18-audio-status"><i/>{v18.audio_listening_status}</span></div>
  <div className="qa-table-wrap"><table className="qa-table" data-testid="v18-matrix-table"><thead><tr><th>Kịch bản</th><th>Preset</th><th>Role</th><th>Capabilities</th><th>VO</th><th>Camera</th><th>Profile Score</th><th>Lỗi phát hiện</th><th>Chạy Profile</th></tr></thead><tbody>{v18.items.map(sc=>{const qa=sc.profile_reports?.D||sc.profile_reports?.B||sc.profile_reports?.A||sc.latest_qa;return <tr key={sc.episode_id} data-testid={`v18-row-${sc.episode_id}`}><td><b>{sc.episode_id}</b></td><td>{sc.preset}</td><td>{sc.holdout?<span className="pill run"><i/>HOLDOUT</span>:'DEV'}</td><td><div className="v18-tags">{sc.capability_tags.map(tag=><span key={tag}>{tag}</span>)}</div></td><td>{sc.shot_count} shot · {sc.voice_seconds}s</td><td>{sc.camera_continuity?.status||'—'}</td><td>{qa?<><strong>{qa.total_score!==null?`${qa.total_score}/100`:'SB'}</strong> <StatusPill value={qa.status}/></>:'Chưa chạy'}</td><td>{qa?.defects?.length||0}</td><td><div className="v18-actions">{(['A','B','D'] as const).map(prof=><button key={prof} data-testid={`v18-run-${sc.episode_id}-${prof}`} className={prof==='D'?'button primary':'button ghost'} disabled={!!v18Busy||running} onClick={()=>void runV18(sc.episode_id,prof)}>{v18Busy===`${sc.episode_id}:${prof}`?'...':`Run ${prof}`}</button>)}</div></td></tr>})}</tbody></table></div>
  <div className="qa-grid v18-grid">{v18.items.filter(sc=>sc.storyboard_url||sc.contact_sheet_b_url||sc.contact_sheet_d_url||sc.latest_video_url).map(sc=>{const qa=sc.profile_reports?.D||sc.profile_reports?.B||sc.latest_qa;const video=sc.production_video_url||sc.animatic_video_url||sc.latest_video_url;const sheet=sc.contact_sheet_d_url||sc.contact_sheet_b_url||sc.storyboard_url;return <article className="panel qa-card" key={sc.episode_id} data-testid={`v18-card-${sc.episode_id}`}><div className="panel-head"><div><h3>{sc.title}</h3><p>{sc.preset} · {qa?.profile||'A'} · {qa?.total_score!==null&&qa?.total_score!==undefined?`${qa.total_score}/100`:qa?.status||'READY'}</p></div>{qa&&<StatusPill value={qa.status}/>}</div>{video&&<video key={video} controls playsInline preload="metadata" src={video}/>}{sheet&&<img src={sheet} alt={`Sheet ${sc.episode_id}`} loading="lazy"/>}{qa?.defects?.length?<ul className="v18-defects">{qa.defects.slice(0,4).map((d,i)=><li key={i}>{d.timestamp_sec!==undefined?`${d.timestamp_sec}s · `:''}{d.category}: {d.defect}</li>)}</ul>:null}<div className="qa-links">{sc.storyboard_url&&<a className="button ghost" href={sc.storyboard_url} target="_blank" rel="noreferrer"><ExternalLink size={14}/>Storyboard A</a>}{sc.contact_sheet_b_url&&<a className="button ghost" href={sc.contact_sheet_b_url} target="_blank" rel="noreferrer"><ExternalLink size={14}/>Sheet B</a>}{sc.production_video_url&&<a className="button ghost" href={sc.production_video_url} target="_blank" rel="noreferrer"><ExternalLink size={14}/>MP4 D</a>}</div></article>})}</div></section>}
  </div>;
}

export default QualityCenter;
