import {lazy, Suspense, useEffect, useMemo, useState} from 'react';
import {Activity, AlertTriangle, Check, CheckCircle2, ChevronDown, Clapperboard, Clock3, FileCode2, Film, FolderOpen, Gauge, Globe2, Image, Layers3, Library, MonitorPlay, Music2, PackageOpen, Play, RefreshCw, Save, Search, ShieldAlert, SlidersHorizontal, Sparkles, Square, Upload, Users, WandSparkles, Wrench} from 'lucide-react';
import type {Asset, Job, Project, ReleaseGateResponse, ScriptPreflight, StylePreset, Voice, VoiceConfig} from '../types';
import {api, bytes, json} from '../api';
import {Empty, StatusPill} from './Common';
import {PromptBuilderModal} from './PromptBuilderModal';
import {ShotPreviewRail} from './ShotPreviewRail';

const ScriptEditor = lazy(() => import('../ScriptEditor'));
const steps = [
  ['Script & Geography Validation', 'Phân tích lời kể và ý đồ hình ảnh', WandSparkles],
  ['Source & Provenance Check', 'Nghiên cứu và xác minh nguồn', Search],
  ['Asset Verification', 'Tìm, tải và kiểm tra license', Library],
  ['Scripted Editing Plan', 'Thiết kế shot, camera và nhịp dựng', SlidersHorizontal],
  ['Motion Graphics Compiler', 'Biên dịch animation thực tế', Layers3],
  ['Typography & Image Pop-up', 'Bố trí chữ và ảnh tư liệu', Image],
  ['Scripted Sound Design', 'Đồng bộ SFX với voiceover', Music2],
  ['Preview Rendering', 'Render kiểm tra chất lượng', Clapperboard],
  ['Visual QA', 'Review MP4 thật', Gauge],
  ['Final Export', 'Xuất video hoàn chỉnh', PackageOpen],
] as const;

export function InlineVoicePicker({
  selected,
  notify,
}: {
  selected: string;
  notify: (text: string, type?: 'ok' | 'bad') => void;
}) {
  const [config, setConfig] = useState<VoiceConfig>({
    provider: 'vieneu',
    mode: 'v3turbo',
    voice_id: 'Phất Bậy',
    speed: 1,
  });
  const [voices, setVoices] = useState<Voice[]>([]);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    api<VoiceConfig>(`/api/v1/projects/${selected}/audio/config`)
      .then(c => {
        if (active) setConfig(c);
      })
      .catch(e => {
        if (active) notify(e.message, 'bad');
      });
    return () => {
      active = false;
    };
  }, [selected]);
  useEffect(() => {
    api<{items: Voice[]}>(`/api/v1/audio/voices?mode=${config.mode}`)
      .then(r => {
        setVoices(r.items);
        if (r.items.length && !r.items.some(v => v.id === config.voice_id))
          setConfig(c => ({...c, voice_id: r.items[0].id}));
      })
      .catch(e => notify(e.message, 'bad'));
  }, [config.mode]);
  async function save(next: VoiceConfig) {
    setConfig(next);
    setSaving(true);
    try {
      setConfig(await api<VoiceConfig>(`/api/v1/projects/${selected}/audio/config`, json('PUT', next)));
      notify('Đã chọn giọng đọc cho project');
    } catch (e) {
      notify((e as Error).message, 'bad');
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="inline-voice">
      <label>
        VOICE MODEL
        <select
          value={config.mode}
          disabled={saving}
          onChange={e => save({...config, mode: e.target.value as VoiceConfig['mode']})}
        >
          <option value="v3turbo">VieNeu v3turbo · 48 kHz (Chuẩn)</option>
          <option value="v3nano">VieNeu v3nano · 24 kHz</option>
        </select>
      </label>
      <label>
        GIỌNG ĐỌC
        <select
          value={config.voice_id}
          disabled={saving || !voices.length}
          onChange={e => save({...config, voice_id: e.target.value})}
        >
          {voices.map(v => (
            <option key={v.id} value={v.id}>
              {v.id === 'Phất Bậy' ? v.label : v.label}
            </option>
          ))}
        </select>
      </label>
      <span className="muted" data-testid="inline-owner-voice-badge" style={{fontSize:'11px'}}>
        {config.owner_voice_active || ['Phất Bậy', 'Giọng chính chủ (Phất Bậy)', 'owner_cloned_v3turbo'].includes(config.voice_id)
          ? 'Đang khóa: Giọng chính chủ (Phất Bậy)'
          : `Preset dự phòng: ${config.voice_id}`}
      </span>
    </div>
  );
}

export function Workspace({
  project,
  projects,
  selected,
  setSelected,
  script,
  scriptDirty,
  preflight,
  lastAutoFixes,
  autosave,
  saveScript,
  autofixScript,
  applyPastedScript,
  importScript,
  assets,
  startJob,
  resumeJob,
  job,
  cancelJob,
  busy,
  patchProject,
  presets,
  artPresets = [],
  preset,
  setPreset,
  enable3d = false,
  setEnable3d,
  notify,
  onOpenQuality,
}: {
  project: Project | null;
  projects: Project[];
  selected: string;
  setSelected: (id: string) => void;
  script: string;
  scriptDirty: boolean;
  preflight: ScriptPreflight | null;
  lastAutoFixes: string[];
  autosave: (v: string) => void;
  saveScript: () => Promise<void>;
  autofixScript: () => Promise<void>;
  applyPastedScript?: (markdown: string, runPreview?: boolean) => Promise<void>;
  importScript: (file?: File) => void;
  assets: Asset[];
  startJob: (k: Job['kind'], overridePreset?: string, stayOnPage?: boolean, overrideEnable3d?: boolean) => void;
  resumeJob: (jobId?: string) => void;
  job: Job | null;
  cancelJob: () => void;
  busy: string;
  patchProject: (d: Partial<Project>) => void;
  presets: StylePreset[];
  artPresets?: StylePreset[];
  preset: string;
  setPreset: (v: string) => void;
  enable3d?: boolean;
  setEnable3d?: (v: boolean) => void;
  notify: (text: string, type?: 'ok' | 'bad') => void;
  onOpenQuality: () => void;
}) {
  const [editorTab, setEditorTab] = useState<'script' | 'preview'>('script');
  const [inspectorTab, setInspectorTab] = useState<'project' | 'shot' | 'output'>('project');
  const [promptOpen, setPromptOpen] = useState(false);
  const [releaseGate, setReleaseGate] = useState<ReleaseGateResponse | null>(null);

  useEffect(() => {
    if (!selected) {
      setReleaseGate(null);
      return;
    }
    let active = true;
    api<ReleaseGateResponse>(`/api/v1/projects/${selected}/release-gate`)
      .then(res => {
        if (active) setReleaseGate(res);
      })
      .catch(() => {
        if (active) setReleaseGate(null);
      });
    return () => {
      active = false;
    };
  }, [selected, job?.status, job?.output_url]);

  const parsedShots = useMemo(() => {
    const normalized = script.replace(/\r\n?/g, '\n');
    const matches = Array.from(
      normalized.matchAll(
        /^#{0,4}\s*[`*]*?(SHOT[_ ]*0*\d+[^\n]*)\n([\s\S]*?)(?=^#{0,4}\s*[`*]*?SHOT[_ ]*0*\d+|$(?![\s\S]))/gim,
      ),
    );
    return matches.map((m, idx) => {
      const body = m[2];
      const voMatch = body.match(/^\s*(?:[-*]\s*\*\*VO[^:\n]*:\*\*|VOICE:)\s*(.*)$/im);
      const popMatch = body.match(/^\s*(?:[-*]\s*\*\*POPUP:\*\*|POPUP:)\s*(.*)$/im);
      const kineticMatch = body.match(/^\s*[-*]?\s*`?kinetic_text_preset[^:\n]*:[^\n]*(?:→|->)\s*(.+)$/im);
      const insetMatch = body.match(/Tiêu\s*đề\s*:\s*`?([^·|\n`]+)`?/i);
      const rawPopup =
        popMatch?.[1] ||
        (kineticMatch?.[1] || '').replace(/\s*\([^)]{10,}\)\.?\s*$/, '') ||
        insetMatch?.[1] ||
        '';
      return {
        title: m[1].replace(/`/g, '').trim(),
        voice: (voMatch?.[1] || '').replace(/^`+|`+$/g, '').replace(/^"+|"+$/g, '').trim(),
        popup: rawPopup.replace(/[`*_"]/g, '').trim().replace(/\.$/, ''),
        index: idx + 1,
      };
    });
  }, [script]);

  if (!project) {
    return <Empty icon={FolderOpen} title="Chọn một project" text="Tạo hoặc mở project để vào production workspace." />;
  }

  job = job?.project_id === project.id ? job : null;
  const rawPresets = [...artPresets, ...presets.filter(item => !artPresets.some(ap => ap.name === item.name))];
  const allPresets = rawPresets.some(item => item.name === 'vebay_signature')
    ? rawPresets
    : [{name: 'vebay_signature', label: 'VEBAY Signature V23 — Địa cầu 3D + Bản đồ Full-HD'} as StylePreset, ...rawPresets];
  const activePreset = allPresets.find(item => item.name === preset) || null;
  const running = job && ['PENDING', 'RUNNING'].includes(job.status);
  const stageOrder = [
    'SCRIPT_VALIDATION',
    'RESEARCH',
    'ASSET_CRAWL',
    'EDITING_PLAN',
    'ANIMATION_COMPILER',
    'MOTION_GRAPHICS',
    'SOUND_DESIGN',
    'PREVIEW_RENDER',
    'AI_REVIEW',
    'FINAL_EXPORT',
  ];
  const stage = Math.max(0, stageOrder.indexOf(job?.stage || ''));
  const mediaOut = job?.output_url || project.latest_output;
  const isImageOut = !!mediaOut && mediaOut.split('?')[0].toLowerCase().endsWith('.png');

  const pfTone = preflight?.status === 'INVALID' ? 'bad' : preflight?.status === 'READY_WITH_WARNINGS' ? 'warn' : 'ok';
  const pfLabel = !preflight
    ? 'Đang phân tích kịch bản...'
    : preflight.status === 'READY'
      ? 'Sẵn sàng render (READY)'
      : preflight.status === 'READY_WITH_WARNINGS'
        ? `Hợp lệ · ${preflight.warnings.length} lưu ý tối ưu`
        : `Cần sửa ${preflight.errors.length} lỗi trước khi render`;
  const summary = preflight?.summary;
  const displayShotCards = preflight?.shots?.length ? preflight.shots : null;

  return (
    <div className="workspace">
      <div className="workspace-head">
        <div>
          <p className="eyebrow">PRODUCTION WORKSPACE</p>
          <div className="project-select">
            <select data-testid="workspace-project-select" value={selected} onChange={e => setSelected(e.target.value)}>
              {projects.map(p => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <ChevronDown size={16} />
          </div>
          <span>{project.id}</span>
        </div>
        <div className="workspace-actions">
          <span className="autosave">
            <Check size={14} />
            {scriptDirty ? 'Chưa lưu' : 'Đã lưu'}
          </span>
          <button
            type="button"
            data-testid="open-chatgpt-prompt-btn"
            className="button ai-prompt-btn"
            onClick={() => setPromptOpen(true)}
          >
            <Sparkles size={15} />
            Lấy Prompt ChatGPT chuẩn
          </button>
          <label className="button ghost script-import-button" title="Import và tự động chuẩn hóa SCRIPT.MD">
            <Upload size={16} />
            Import .md
            <input
              type="file"
              accept=".md,.markdown,text/markdown,text/plain"
              disabled={!!busy || !!running}
              onChange={e => {
                const file = e.currentTarget.files?.[0];
                e.currentTarget.value = '';
                importScript(file);
              }}
            />
          </label>
          <button
            data-testid="workspace-save-btn"
            className="button ghost"
            onClick={() => {
              void saveScript().catch(() => {});
            }}
          >
            <Save size={16} />
            Lưu
          </button>
          <button
            data-testid="workspace-preview-540p-btn"
            className="button ghost"
            disabled={!!busy || !!running}
            onClick={() => startJob('PREVIEW_540P')}
          >
            <Globe2 size={16} />
            Preview 540p (3D + Vệ tinh)
          </button>
          <button
            data-testid="workspace-preview-btn"
            className="button ghost"
            disabled={!!busy || !!running}
            onClick={() => startJob('AI_PRODUCTION_PREVIEW')}
          >
            <Play size={16} />
            Preview biên tập ≤18s
          </button>
          <button
            data-testid="workspace-render-btn"
            className="button primary"
            disabled={!!busy || !!running}
            onClick={() => startJob('AI_PRODUCTION')}
          >
            <WandSparkles size={16} />
            Render đủ kịch bản
          </button>
        </div>
      </div>

      <section className={`preflight-banner ${pfTone}`} data-testid="script-preflight-panel">
        <div className="preflight-top">
          <div className="preflight-title">
            {pfTone === 'bad' ? (
              <ShieldAlert size={19} color="#ef6d72" />
            ) : pfTone === 'warn' ? (
              <AlertTriangle size={19} color="#f0b95b" />
            ) : (
              <CheckCircle2 size={19} color="#43d5c6" />
            )}
            <b>{pfLabel}</b>
          </div>

          <div className="preflight-metrics">
            {summary && (
              <>
                <span className="pf-chip">
                  <Film size={13} /> {summary.shot_count} shots · {summary.total_duration_sec}s
                </span>
                <span className="pf-chip">
                  {summary.avg_words_per_sec} từ/s {summary.total_duration_sec > 0 && summary.shot_count > 0 && summary.preview_compatible ? '· Preview ≤18s OK' : ''}
                </span>
                {summary.detected_countries.map(c => (
                  <span className="pf-chip country" key={c.iso3} title={`Tự động bật biên giới + cờ ${c.iso2}`}>
                    <Globe2 size={13} /> {c.name} ({c.iso2})
                  </span>
                ))}
                {summary.sfx_cues.map(cue => (
                  <span className="pf-chip sfx" key={cue}>
                    <Music2 size={13} /> {cue}
                  </span>
                ))}
              </>
            )}
          </div>

          <div className="preflight-actions">
            {preflight?.can_autofix && (
              <button
                type="button"
                data-testid="script-autofix-btn"
                className="button autofix-cta"
                disabled={!!busy || !!running}
                onClick={() => {
                  void autofixScript().catch(() => {});
                }}
              >
                <Wrench size={15} />
                Tự sửa định dạng &amp; SFX ({preflight.auto_fixes.length})
              </button>
            )}
          </div>
        </div>

        {lastAutoFixes.length > 0 && (
          <div className="preflight-list">
            <div className="preflight-item fix">
              <strong>Đã tự chuẩn hóa khi nạp kịch bản:</strong>
              <small>{lastAutoFixes.join(' · ')}</small>
            </div>
          </div>
        )}

        {preflight && (preflight.errors.length > 0 || preflight.warnings.length > 0) && (
          <div className="preflight-list">
            {preflight.errors.map((err, idx) => (
              <div className="preflight-item" key={`${err.code}-${idx}`}>
                <strong>
                  {err.shot ? `[${err.shot}] ` : ''}
                  {err.message}
                </strong>
                <small>Gợi ý: {err.hint}</small>
              </div>
            ))}
            {preflight.warnings.map((warn, idx) => (
              <div className="preflight-item warn" key={`${warn.code}-${idx}`}>
                <strong>
                  {warn.shot ? `[${warn.shot}] ` : ''}
                  {warn.message}
                </strong>
                <small>Gợi ý: {warn.hint}</small>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="stepper">
        {steps.map(([title, sub, Icon], i) => (
          <div className={job && (i < stage || job.status === 'SUCCESS') ? 'complete' : job && i === stage ? 'current' : ''} key={title}>
            <div className="step-icon">{job && (i < stage || job.status === 'SUCCESS') ? <Check size={15} /> : <Icon size={15} />}</div>
            <div>
              <b>
                {String(i + 1).padStart(2, '0')}. {title}
              </b>
              <span>{sub}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="studio-grid">
        <section className="editor-panel">
          <div className="tabbar">
            <button data-testid="tab-editor-script" className={editorTab === 'script' ? 'active' : ''} onClick={() => setEditorTab('script')}>
              <FileCode2 size={15} />
              script.md <i />
            </button>
            <button data-testid="tab-editor-preview" className={editorTab === 'preview' ? 'active' : ''} onClick={() => setEditorTab('preview')}>
              <MonitorPlay size={15} />
              Preview
            </button>
            <span className="editor-status">
              Markdown · UTF-8 · {summary?.shot_count ?? parsedShots.length} shots{summary ? ` · ${summary.total_duration_sec}s` : ''}
            </span>
          </div>
          {editorTab === 'script' ? (
            <div className="script-studio-split">
              <div className="script-editor-pane">
                <Suspense
                  fallback={
                    <div className="editor-loading">
                      <RefreshCw className="spin" size={18} />
                      Đang tải trình soạn thảo…
                    </div>
                  }
                >
                  <ScriptEditor
                    height="540px"
                    language="markdown"
                    theme="vs-dark"
                    value={script}
                    onChange={v => autosave(v || '')}
                    options={{
                      fontSize: 14,
                      lineHeight: 23,
                      minimap: {enabled: false},
                      wordWrap: 'on',
                      padding: {top: 16},
                      scrollBeyondLastLine: false,
                      automaticLayout: true,
                      fontFamily: "'Cascadia Code', Consolas, monospace",
                    }}
                  />
                </Suspense>
              </div>
              <ShotPreviewRail
                projectId={selected}
                scriptDirty={scriptDirty}
                saveBeforePreview={saveScript}
                notify={notify}
              />
            </div>
          ) : (
            <div style={{padding: '18px', maxHeight: '540px', overflow: 'auto', display: 'grid', gap: '12px'}}>
              {parsedShots.map(s => (
                <article key={s.index} className="panel" style={{padding: '13px 15px'}}>
                  <b>{s.title}</b>
                  {s.popup && <p style={{margin: '4px 0', color: '#f0b95b', fontSize: '12.5px'}}>POPUP: {s.popup}</p>}
                  <p style={{margin: 0, fontSize: '13.5px', color: '#cbd5e1'}}>{s.voice}</p>
                </article>
              ))}
              {mediaOut && !isImageOut && <video key={mediaOut} className="output-video" src={mediaOut} controls playsInline preload="metadata" />}
            </div>
          )}
        </section>

        <aside className="inspector">
          <div className="inspector-tabs">
            <button data-testid="tab-insp-project" className={inspectorTab === 'project' ? 'active' : ''} onClick={() => setInspectorTab('project')}>
              PROJECT
            </button>
            <button data-testid="tab-insp-shot" className={inspectorTab === 'shot' ? 'active' : ''} onClick={() => setInspectorTab('shot')}>
              SHOT ({summary?.shot_count ?? parsedShots.length})
            </button>
            <button data-testid="tab-insp-output" className={inspectorTab === 'output' ? 'active' : ''} onClick={() => setInspectorTab('output')}>
              OUTPUT
            </button>
          </div>

          {inspectorTab === 'project' && (
            <>
              <label>
                FORMAT
                <select value={project.aspect} onChange={e => patchProject({aspect: e.target.value})}>
                  <option>9:16</option>
                  <option>16:9</option>
                </select>
              </label>
              <label>
                NHỊP DỰNG &amp; PHONG CÁCH 3D
                <select
                  data-testid="preset-select"
                  value={preset}
                  onChange={e => {
                    const nextP = e.target.value;
                    setPreset(nextP);
                    if (nextP === 'vebay_v23_3d' && setEnable3d) setEnable3d(true);
                    if ((nextP === 'editor_nhieuchuyen' || nextP === 'vebay_signature') && setEnable3d) setEnable3d(false);
                  }}
                >
                  {allPresets.map(p => (
                    <option key={p.name} value={p.name}>
                      {p.label || p.name}
                    </option>
                  ))}
                </select>
              </label>
              <label style={{display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', flexDirection: 'row', marginTop: '4px'}}>
                <input
                  data-testid="enable-3d-checkbox"
                  type="checkbox"
                  checked={(preset === 'editor_nhieuchuyen' || preset === 'vebay_signature') ? false : preset === 'vebay_v23_3d' ? true : enable3d}
                  disabled={preset === 'vebay_v23_3d' || preset === 'editor_nhieuchuyen' || preset === 'vebay_signature'}
                  onChange={e => setEnable3d?.(e.target.checked)}
                />
                <span>Bật thực thể 3D Blender + Địa cầu vệ tinh</span>
              </label>
              <div className="preset-summary" data-testid="preset-summary-card">
                <b>{activePreset?.label || 'VEBAY 22.0 — Curious Earth Master (Nhịp Sóng 4 Pha)'}</b>
                <span>
                  {preset === 'vebay_signature'
                    ? 'Hợp nhất Địa cầu NASA 3D · Bản đồ vệ tinh đa tỷ lệ · Thanh 4 bước · Ảnh crawl · Cơ chế khoa học · Giọng chính chủ (Phất Bậy) -14 LUFS'
                    : preset === 'editor_nhieuchuyen'
                    ? 'Thanh 4 bước · Ảnh crawl báo chí · Bản đồ EOX/OSM + xe 2D đèn pha · Zero sub karaoke'
                    : 'Hook 4–5s · Số liệu 1 tiêu điểm · 4-transition + J-cut 0.14s · Giọng chính chủ (Phất Bậy) -14 LUFS'}
                </span>
                <span>
                  {activePreset
                    ? `${activePreset.transitions.default} (${activePreset.transitions.duration_frames}f) · ${activePreset.animation.popup_easing} / ${activePreset.animation.camera_easing} · gap ≤${activePreset.pacing.hook_max_gap_seconds}s`
                    : 'Hợp nhất & vượt trội @VaryKhamPha, @MapMath và @GeoGlobeTales'}
                </span>
              </div>
              <label>
                RENDER QUALITY
                <select value={project.quality} onChange={e => patchProject({quality: e.target.value})}>
                  <option>Fast Preview</option>
                  <option>Balanced</option>
                  <option>Max Quality</option>
                </select>
              </label>
              <label>
                RENDER ENGINE
                <select value="Cinematic Earth + NASA" disabled>
                  <option>Cinematic Earth + NASA</option>
                </select>
              </label>
              <InlineVoicePicker selected={selected} notify={notify} />
              <div className="auto-character-card">
                <Users size={21} />
                <div>
                  <b>VEBAY Signature V23 · Unified 3D + 2.5D</b>
                  <span>VEBAY Signature V23 · 2D/2.5D Esri+EOX Full-HD + 3D NASA Globe + 40 Blender Blocky Assets + Giọng chính chủ (Phất Bậy)</span>
                </div>
                <StatusPill value="AUTO" />
              </div>
              <div className="style-card">
                <Sparkles size={18} />
                <div>
                  <b>Hybrid Editorial Geography</b>
                  <span>Camera địa lý 3D kết hợp border, route, vùng kiểm soát, ảnh crawl, typography và audio hiện có</span>
                </div>
              </div>
              <div className="asset-mini">
                <div>
                  <b>Generated map assets</b>
                  <span>{assets.length} files</span>
                </div>
                {assets.slice(0, 4).map(x => (
                  <p key={x.relative_path}>
                    <Image size={14} />
                    <span>{x.name}</span>
                    <em>{bytes(x.size)}</em>
                  </p>
                ))}
              </div>
              <button className="button primary" disabled={!!running || !!busy} onClick={() => startJob('AI_PRODUCTION')}>
                <WandSparkles size={16} />
                Render đủ kịch bản
              </button>
              <button className="button ghost" disabled={!!running || !!busy} onClick={() => startJob('AI_PRODUCTION_PREVIEW')}>
                <Play size={16} />
                Preview biên tập ≤18s
              </button>
              <button data-testid="workspace-analyze-btn" className="button analyze" disabled={!!running || !!busy} onClick={() => startJob('ANALYZE')}>
                <Search size={16} />
                Validate Local Pipeline
              </button>
            </>
          )}

          {inspectorTab === 'shot' && (
            <div style={{display: 'grid', gap: '10px', maxHeight: '490px', overflow: 'auto'}}>
              {displayShotCards ? (
                displayShotCards.map(s => (
                  <div key={s.id} className={`shot-card ${s.status}`}>
                    <div className="shot-card-head">
                      <b>{s.title}</b>
                      <StatusPill value={s.status === 'ok' ? 'READY' : s.status === 'warn' ? 'PENDING' : 'FAILED'} />
                    </div>
                    <div className="shot-card-meta">
                      <span>{s.duration_sec}s</span>
                      <span>
                        {s.word_count} từ ({s.words_per_sec} từ/s)
                      </span>
                      <span>POPUP {s.popup_words} từ</span>
                    </div>
                    {(s.countries.length > 0 || s.sfx.length > 0) && (
                      <div className="shot-card-meta">
                        {s.countries.map(c => (
                          <span key={c.iso3}>
                            {c.name} ({c.iso2})
                          </span>
                        ))}
                        {s.sfx.map(cue => (
                          <span key={cue}>SFX: {cue}</span>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              ) : parsedShots.length ? (
                parsedShots.map(s => (
                  <div key={s.index} className="shot-card">
                    <b>
                      #{s.index} · {s.title}
                    </b>
                    <p style={{margin: 0, fontSize: '12.5px', color: '#94a3b8'}}>{s.voice || '—'}</p>
                  </div>
                ))
              ) : (
                <Empty icon={Film} title="Chưa có shot" text="Thêm ## SHOT 01 trong script.md hoặc dùng nút Lấy Prompt ChatGPT chuẩn." />
              )}
            </div>
          )}

          {inspectorTab === 'output' && (
            <div style={{display: 'grid', gap: '10px'}}>
              {releaseGate?.available && (
                <div className="panel" data-testid="workspace-release-gate" style={{padding: '10px 12px', display: 'grid', gap: '8px'}}>
                  <div style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px'}}>
                    <b style={{fontSize: '12.5px'}}>VEBAY V23.5 QA Release Gate</b>
                    <StatusPill value={releaseGate.status === 'PASS' ? 'READY' : releaseGate.status === 'BLOCK' ? 'FAILED' : 'PENDING'} />
                  </div>
                  {releaseGate.report?.gates?.audio_ebur128_and_clean_tail?.ebur128 && (
                    <small className="muted">
                      LUFS: {releaseGate.report.gates.audio_ebur128_and_clean_tail.ebur128.integrated_lufs ?? '—'} ·
                      LRA: {releaseGate.report.gates.audio_ebur128_and_clean_tail.ebur128.lra_lu ?? '—'} ·
                      TP: {releaseGate.report.gates.audio_ebur128_and_clean_tail.ebur128.true_peak_dbtp ?? '—'} dBTP
                    </small>
                  )}
                  {releaseGate.status === 'BLOCK' && (releaseGate.report?.blocked_reasons?.length || 0) > 0 && (
                    <small style={{color: '#fca5a5'}}>
                      Chặn phát hành: {releaseGate.report?.blocked_reasons?.slice(0, 2).join(' · ')}
                    </small>
                  )}
                  {releaseGate.thumbnail_url && (
                    <img
                      data-testid="workspace-thumbnail-v2"
                      src={releaseGate.thumbnail_url}
                      alt="Thumbnail V2"
                      style={{width: '100%', maxHeight: '220px', objectFit: 'contain', borderRadius: '8px', background: '#070b14'}}
                    />
                  )}
                  {releaseGate.contact_sheet_url && (
                    <a
                      href={releaseGate.contact_sheet_url}
                      target="_blank"
                      rel="noreferrer"
                      style={{fontSize: '12px', color: '#38bdf8'}}
                    >
                      Mở Contact Sheet 4x4 kiểm định
                    </a>
                  )}
                </div>
              )}
              {mediaOut ? (
                isImageOut ? (
                  <img className="output-video" src={mediaOut} alt="Preview" />
                ) : (
                  <video key={mediaOut} className="output-video" src={mediaOut} controls playsInline preload="metadata" />
                )
              ) : (
                <Empty icon={Clapperboard} title="Chưa có output" text="Nhấn Preview hoặc Render & QA." />
              )}
              <button className="button primary" onClick={onOpenQuality}>
                <Gauge size={16} />
                Mở Visual QA Center
              </button>
            </div>
          )}
        </aside>
      </div>

      <section className="job-console" data-testid="workspace-job-console">
        <div className="console-head">
          <div>
            <Activity size={17} />
            <b>Render &amp; engine console</b>
            {job && <StatusPill value={job.status} />}
          </div>
          <div style={{display: 'flex', gap: '8px'}}>
            {job?.output_url && (
              <button data-testid="workspace-open-qa-btn" className="button ghost" onClick={onOpenQuality}>
                <Gauge size={14} />
                Visual QA Center
              </button>
            )}
            {!running &&
              job &&
              (job.can_resume ??
                (['FAILED', 'INTERRUPTED', 'CANCELLED'].includes(job.status) &&
                  job.stage !== 'ORPHAN_CLEANUP_FAILED' &&
                  job.kind !== 'AI_DIRECT')) && (
                <button
                  data-testid="job-resume-btn"
                  className="button primary"
                  disabled={!!busy}
                  onClick={() => resumeJob(job.id)}
                >
                  <Play size={14} />
                  Chạy tiếp từ cache
                </button>
              )}
            {running && (
              <button className="button danger" onClick={cancelJob}>
                <Square size={14} />
                Dừng
              </button>
            )}
          </div>
        </div>
        {job ? (
          <>
            <div className="job-summary">
              <span>
                <Clock3 size={15} />
                {job.kind}
              </span>
              <b>{job.stage.replaceAll('_', ' ')}</b>
              <p>{job.message}</p>
              {job.progress_total && (
                <div className="progress">
                  <i style={{width: `${((job.progress_current || 0) / job.progress_total) * 100}%`}} />
                </div>
              )}
            </div>
            <pre>{job.log_tail || 'Đang chờ log từ engine...'}</pre>
            {job.output_url &&
              (job.output_url.split('?')[0].toLowerCase().endsWith('.png') ? (
                <img className="output-video" src={job.output_url} alt="Storyboard output" />
              ) : (
                <video
                  key={job.output_url}
                  data-testid="workspace-output-video"
                  className="output-video"
                  src={job.output_url}
                  controls
                  playsInline
                  preload="metadata"
                  onError={() => notify('Không thể tải/phát video output', 'bad')}
                />
              ))}
          </>
        ) : (
          <Empty icon={Activity} title="Chưa có job" text="Analyze Project kiểm tra script; Generate Preview gọi engine thật." />
        )}
      </section>

      <PromptBuilderModal
        open={promptOpen}
        onClose={() => setPromptOpen(false)}
        projectId={project.id}
        aspect={project.aspect}
        defaultStyle={preset}
        presets={presets}
        busy={!!busy || !!running}
        onApplyScript={applyPastedScript}
        notify={notify}
      />
    </div>
  );
}
