import {useEffect, useMemo, useRef, useState} from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Boxes,
  Check,
  CheckCircle2,
  ClipboardPaste,
  Copy,
  Download,
  ExternalLink,
  FileCode2,
  Film,
  Globe2,
  Layers,
  Music2,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
  WandSparkles,
  Wrench,
  X,
} from 'lucide-react';
import type {PromptPack, ScriptPreflight, StylePreset} from '../types';
import {api, json} from '../api';

const FALLBACK_TOPIC_PRESETS = [
  {
    label: 'Eo biển Malacca',
    topic: 'Vì sao gần 1/4 hàng hóa đường biển toàn cầu phải chui qua nút thắt 2,8 km ở eo biển Malacca?',
    focus: 'Nhấn mạnh 23,7% thương mại biển, khúc cua Phillip Channel rộng 2,8 km gần Singapore và rủi ro chuỗi cung ứng.',
  },
  {
    label: 'Kênh đào Suez',
    topic: 'Vì sao một con kênh nhân tạo 193 km ở Ai Cập lại tiết kiệm được 8.900 km vòng qua châu Phi?',
    focus: 'So sánh tuyến Suez với mũi Hảo Vọng, 12% thương mại toàn cầu và điểm nghẽn tàu container 400m.',
  },
  {
    label: 'Điểm Nemo',
    topic: 'Vì sao ở Điểm Nemo giữa Thái Bình Dương, con người gần trạm vũ trụ ISS hơn cả đất liền?',
    focus: 'Đối chiếu khoảng cách 2.688 km tới đảo gần nhất với độ cao quỹ đạo 400 km của trạm ISS.',
  },
  {
    label: 'Eo biển Hormuz',
    topic: 'Vì sao eo biển Hormuz giữa Iran và Oman lại nắm mạch dầu mỏ sống còn của cả thế giới?',
    focus: 'Nêu ~20% lượng dầu mỏ vận chuyển đường biển toàn cầu đi qua luồng tàu hẹp trong Vịnh Ba Tư.',
  },
  {
    label: 'Kênh đào Panama',
    topic: 'Kênh đào Panama nâng tàu khổng lồ vượt cao độ 26 mét qua lục địa châu Mỹ bằng cơ chế nào?',
    focus: 'Giải thích hệ thống âu thuyền bậc thang hồ Gatun cao 26 m trên mực nước biển nối hai đại dương.',
  },
];

const FALLBACK_SFX_GROUPS: Array<{role: string; label: string; match: Set<string>}> = [
  {
    role: 'transition',
    label: 'Chuyển cảnh & Mở nhịp',
    match: new Set(['soft_swoosh', 'whoosh', 'riser', 'cloth_anticipation', 'breath_swell']),
  },
  {
    role: 'foreground_accent',
    label: 'Nhấn tiêu điểm & Số liệu',
    match: new Set([
      'tiny_chime',
      'soft_pop',
      'comic_pop',
      'pop',
      'marimba_accent',
      'location_ping',
      'route_trace',
      'tick',
      'hit',
      'bass_drop',
      'gate_mech',
      'water_plop',
      'wood_pop',
      'metal_latch',
      'scissors_snip',
      'comic_boing_soft',
    ]),
  },
  {
    role: 'ambience',
    label: 'Không gian / Phương tiện',
    match: new Set(['water_flow', 'ship_wake', 'aircraft_hum', 'wind_sweep', 'train_pass']),
  },
];

const INTERNAL_ASSET_PREFIXES = [
  'reference_photos/',
  'satellite/',
  'nasa/',
  'natural_earth/',
  'flags/',
  'script_links/',
  '3d/',
];
const INTERNAL_ASSET_FILES = new Set([
  'manifest.json',
  'source.json',
  'source_manifest.json',
  'provenance.json',
  'asset_provenance.json',
]);

function filterUserProjectAssets(items: string[]): string[] {
  return items.filter(raw => {
    const norm = raw.replace(/\\/g, '/').toLowerCase();
    const base = norm.split('/').pop() || norm;
    if (INTERNAL_ASSET_FILES.has(base) || base.startsWith('license')) return false;
    return !INTERNAL_ASSET_PREFIXES.some(prefix => norm.startsWith(prefix));
  });
}

function phaseToneClass(phase: string): string {
  if (phase.includes('PHA 1')) return 'p1';
  if (phase.includes('PHA 4')) return 'p4';
  if (phase.includes('PHA 2') && !phase.includes('PHA 3')) return 'p2';
  return 'p3';
}

export function PromptBuilderModal({
  open,
  onClose,
  projectId,
  aspect,
  defaultStyle = 'vebay_signature',
  busy = false,
  onApplyScript,
  notify,
}: {
  open: boolean;
  onClose: () => void;
  projectId: string;
  aspect: string;
  defaultStyle?: string;
  presets?: StylePreset[];
  busy?: boolean;
  onApplyScript?: (markdown: string, runPreview?: boolean) => Promise<void>;
  notify: (text: string, type?: 'ok' | 'bad') => void;
}) {
  const [step, setStep] = useState<'build' | 'paste'>('build');
  const [topic, setTopic] = useState('');
  const [focusNotes, setFocusNotes] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState({topic: '', focus: ''});
  const [durationSec, setDurationSec] = useState(36);
  const [styleMode, setStyleMode] = useState<string>(defaultStyle === 'editor_nhieuchuyen' || defaultStyle === 'vebay_signature' || defaultStyle === 'vebay_master' ? defaultStyle : 'vebay_signature');
  const [toneMode, setToneMode] = useState<'curious_earth' | 'serious_documentary'>('curious_earth');
  const [promptView, setPromptView] = useState<'combined' | 'system' | 'user'>('combined');
  const [showBlueprint, setShowBlueprint] = useState(true);

  const [pack, setPack] = useState<PromptPack | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [copiedRules, setCopiedRules] = useState(false);
  const [copiedAssetJson, setCopiedAssetJson] = useState(false);

  const [pastedText, setPastedText] = useState('');
  const [pasteValidating, setPasteValidating] = useState(false);
  const [pasteReport, setPasteReport] = useState<ScriptPreflight | null>(null);
  const [applying, setApplying] = useState(false);

  const textRef = useRef<HTMLTextAreaElement | null>(null);
  const pasteRef = useRef<HTMLTextAreaElement | null>(null);
  const notifyRef = useRef(notify);
  notifyRef.current = notify;

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery({topic, focus: focusNotes}), 160);
    return () => window.clearTimeout(timer);
  }, [topic, focusNotes]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    setStyleMode(defaultStyle === 'editor_nhieuchuyen' || defaultStyle === 'vebay_signature' || defaultStyle === 'vebay_master' ? defaultStyle : 'vebay_signature');
  }, [open, defaultStyle]);

  useEffect(() => {
    if (!open) return;
    let active = true;
    const controller = new AbortController();
    setLoading(true);
    const params = new URLSearchParams({
      aspect: aspect === '16:9' ? '16:9' : '9:16',
      style: styleMode,
      tone_mode: toneMode,
      duration_sec: String(durationSec),
      topic: debouncedQuery.topic,
      focus_notes: debouncedQuery.focus,
    });
    if (projectId) params.set('project_id', projectId);

    api<PromptPack>(`/api/v1/prompt-template?${params.toString()}`, {signal: controller.signal})
      .then(result => {
        if (active) setPack(result);
      })
      .catch(err => {
        if (!active || (err as Error).name === 'AbortError') return;
        notifyRef.current((err as Error).message, 'bad');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [open, projectId, aspect, styleMode, durationSec, toneMode, debouncedQuery]);

  useEffect(() => {
    if (!open || step !== 'paste' || !projectId) return;
    const trimmed = pastedText.trim();
    if (!trimmed) {
      setPasteReport(null);
      setPasteValidating(false);
      return;
    }
    let active = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setPasteValidating(true);
      api<ScriptPreflight>(`/api/v1/projects/${projectId}/script/validate`, {
        ...json('POST', {markdown: pastedText, apply_autofix: true}),
        signal: controller.signal,
      })
        .then(rep => {
          if (active) setPasteReport(rep);
        })
        .catch(err => {
          if (!active || (err as Error).name === 'AbortError') return;
          notifyRef.current((err as Error).message, 'bad');
        })
        .finally(() => {
          if (active) setPasteValidating(false);
        });
    }, 220);

    return () => {
      active = false;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [open, step, projectId, pastedText]);

  const sfxGroups = useMemo(() => {
    if (pack?.cheat_sheet.sfx_groups?.length) return pack.cheat_sheet.sfx_groups;
    const allIds = pack?.cheat_sheet.sfx_ids || [];
    const grouped = FALLBACK_SFX_GROUPS.map(g => ({
      role: g.role,
      label: g.label,
      ids: allIds.filter(id => g.match.has(id)),
    })).filter(g => g.ids.length > 0);
    const covered = new Set(grouped.flatMap(g => g.ids));
    const extras = allIds.filter(id => !covered.has(id));
    if (extras.length) grouped.push({role: 'other', label: 'Khác', ids: extras});
    return grouped;
  }, [pack]);

  const userCustomAssets = useMemo(
    () => filterUserProjectAssets(pack?.cheat_sheet.project_assets || []),
    [pack],
  );

  const displayedPrompt = useMemo(() => {
    if (!pack) return '';
    let sys = pack.system_prompt;
    let usr = pack.user_prompt;
    // Client-side fallback if an un-restarted backend didn't inject focusNotes yet
    if (focusNotes.trim() && !pack.focus_notes && !usr.includes(focusNotes.trim())) {
      usr += `\n\nDữ kiện / góc nhìn bắt buộc cần lồng ghép chính xác:\n- ${focusNotes.trim()}`;
    }
    if (promptView === 'system') return sys;
    if (promptView === 'user') return usr;
    return `${sys}\n\n---\n\n${usr}`;
  }, [pack, promptView, focusNotes]);

  const tokenEst = useMemo(() => {
    if (promptView === 'combined' && pack?.estimated_tokens && !focusNotes.trim()) {
      return pack.estimated_tokens;
    }
    return Math.max(1, Math.round(displayedPrompt.length / 3.6));
  }, [displayedPrompt, promptView, pack, focusNotes]);

  if (!open) return null;

  const counts = pack?.cheat_sheet.counts;
  const blueprint = pack?.pacing_blueprint || [];
  const topicPresets = pack?.topic_presets?.length ? pack.topic_presets : FALLBACK_TOPIC_PRESETS;
  const threeDAssets = pack?.cheat_sheet.three_d_assets || [];

  async function copyText(content: string, successMsg: string) {
    if (!content) return false;
    let copiedOk = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(content);
        copiedOk = true;
      }
    } catch {
      copiedOk = false;
    }
    if (!copiedOk && textRef.current) {
      try {
        textRef.current.focus();
        textRef.current.select();
        copiedOk = document.execCommand('copy');
      } catch {
        copiedOk = false;
      }
    }
    notify(
      copiedOk ? successMsg : 'Hãy chọn toàn bộ ô Prompt và nhấn Ctrl+C để sao chép',
      copiedOk ? 'ok' : 'bad',
    );
    return copiedOk;
  }

  async function handleCopyPrompt() {
    const ok = await copyText(
      displayedPrompt,
      'Đã sao chép Prompt chuẩn V23 — gửi ChatGPT xong hãy qua Bước 2 dán kết quả!',
    );
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2600);
    }
  }

  async function copyExternalContent(content: string): Promise<boolean> {
    if (!content) return false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(content);
        return true;
      }
    } catch {
      // Fallback to temporary textarea copy below
    }
    const tmp = document.createElement('textarea');
    tmp.value = content;
    tmp.style.position = 'fixed';
    tmp.style.opacity = '0';
    document.body.appendChild(tmp);
    tmp.focus();
    tmp.select();
    try {
      return document.execCommand('copy');
    } catch {
      return false;
    } finally {
      document.body.removeChild(tmp);
    }
  }

  async function handleCopyRulesMd() {
    try {
      const data = await api<{markdown: string}>('/api/v1/prompt-rules');
      const content = data?.markdown || '';
      if (!content) {
        notify('Không đọc được nội dung rules.md từ Studio', 'bad');
        return;
      }
      if (await copyExternalContent(content)) {
        setCopiedRules(true);
        window.setTimeout(() => setCopiedRules(false), 2600);
        notify('Đã sao chép trọn bộ rules.md — dán vào Custom GPT / Project ChatGPT!', 'ok');
      } else {
        notify('Không tự copy được — hãy bấm nút Tải rules.md bên cạnh', 'bad');
      }
    } catch {
      notify('Không tải được rules.md từ backend Studio', 'bad');
    }
  }

  async function handleCopyAssetJson() {
    try {
      const data = await api<Record<string, unknown>>('/api/v1/chatbot-asset-catalog?compact=1');
      const content = JSON.stringify(data, null, 2);
      if (!content || content === '{}') {
        notify('Không đọc được JSON Asset V23.6 từ Studio', 'bad');
        return;
      }
      if (await copyExternalContent(content)) {
        setCopiedAssetJson(true);
        window.setTimeout(() => setCopiedAssetJson(false), 2600);
        notify('Đã sao chép JSON Asset V23.6 — dán hoặc đính kèm vào ChatGPT/Custom GPT!', 'ok');
      } else {
        notify('Không tự copy được — hãy bấm nút Tải JSON Asset bên cạnh', 'bad');
      }
    } catch {
      notify('Không tải được JSON Asset V23.6 từ backend Studio', 'bad');
    }
  }

  async function handlePasteClipboard() {
    try {
      if (!navigator.clipboard?.readText) {
        pasteRef.current?.focus();
        notify('Trình duyệt không cho đọc clipboard tự động — nhấn Ctrl+V vào ô bên dưới', 'bad');
        return;
      }
      const clip = await navigator.clipboard.readText();
      if (!clip.trim()) {
        notify('Clipboard hiện đang trống', 'bad');
        return;
      }
      setPastedText(clip);
      notify('Đã dán nội dung từ Clipboard — đang tự động kiểm tra & chuẩn hóa...');
    } catch {
      pasteRef.current?.focus();
      notify('Hãy nhấn Ctrl+V trực tiếp vào ô kịch bản bên dưới', 'bad');
    }
  }

  async function handleApplyToProject(runPreview = false) {
    if (!onApplyScript || !pastedText.trim()) return;
    setApplying(true);
    try {
      await onApplyScript(pastedText, runPreview);
      onClose();
    } catch {
      // Error toast already shown by saveScript
    } finally {
      setApplying(false);
    }
  }

  const pasteTone =
    !pasteReport
      ? 'idle'
      : pasteReport.status === 'INVALID'
        ? 'bad'
        : pasteReport.status === 'READY_WITH_WARNINGS'
          ? 'warn'
          : 'ok';

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div
        className="modal prompt-modal"
        data-testid="chatgpt-prompt-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Trợ lý tạo Prompt & nạp kịch bản ChatGPT chuẩn VEBAY V23"
        onMouseDown={e => e.stopPropagation()}
      >
        <button
          type="button"
          className="icon-btn modal-x"
          data-testid="close-chatgpt-prompt-btn"
          aria-label="Đóng"
          onClick={onClose}
        >
          <X size={18} />
        </button>

        <div className="prompt-modal-top">
          <div className="prompt-modal-head">
            <div className="modal-icon">
              <WandSparkles size={22} />
            </div>
            <div>
              <p className="eyebrow">CHATGPT MASTER PROMPT &amp; SCRIPT IMPORTER · V23</p>
              <h2>Trợ lý tạo Prompt &amp; nạp kịch bản VEBAY Master</h2>
            </div>
          </div>

          <div className="prompt-step-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={step === 'build'}
              data-testid="prompt-step-build"
              className={step === 'build' ? 'active' : ''}
              onClick={() => setStep('build')}
            >
              <span>1</span> Tạo &amp; Copy Prompt
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={step === 'paste'}
              data-testid="prompt-step-paste"
              className={step === 'paste' ? 'active' : ''}
              onClick={() => setStep('paste')}
            >
              <span>2</span> Dán kết quả &amp; Nạp ngay
              {pasteReport && (
                <em className={`step-dot ${pasteTone}`}>
                  {pasteReport.valid ? 'READY' : `${pasteReport.errors.length} lỗi`}
                </em>
              )}
            </button>
          </div>
        </div>

        {step === 'build' ? (
          <>
            <div className="research-callout">
              <Sparkles size={17} />
              <div>
                <b>
                  Prompt tinh gọn ~{tokenEst} token · Khóa chuẩn QA V23 (Safe-Zone · Số liệu khớp VO · Payoff)
                </b>
                <p>
                  {pack?.research_note ||
                    'Không đổ thô 2.600+ file (~45.000 token) vào ChatGPT. Prompt V23 khóa sẵn Nhịp Sóng 4 Pha, 26 SFX thật 48kHz, 271 quốc kỳ tự động & chống tràn chữ 9:16.'}
                </p>
              </div>
            </div>

            <div className="prompt-preset-row">
              <span className="preset-row-label">Gợi ý chủ đề nhanh:</span>
              <div className="preset-chip-list">
                {topicPresets.map(item => (
                  <button
                    key={item.label}
                    type="button"
                    className={`topic-preset-chip ${topic === item.topic ? 'active' : ''}`}
                    onClick={() => {
                      setTopic(item.topic);
                      setFocusNotes(item.focus);
                    }}
                  >
                    {item.label}
                  </button>
                ))}
                {(topic || focusNotes) && (
                  <button
                    type="button"
                    className="topic-preset-chip clear"
                    onClick={() => {
                      setTopic('');
                      setFocusNotes('');
                    }}
                  >
                    Xóa trắng
                  </button>
                )}
              </div>
            </div>

            <div className="prompt-controls v23">
              <label className="prompt-topic-field">
                CHỦ ĐỀ VIDEO / CÂU HỎI NGHỊCH LÝ MỞ ĐẦU
                <input
                  data-testid="prompt-topic-input"
                  placeholder="Ví dụ: Vì sao eo biển Malacca rộng 2,8 km là yết hầu thương mại toàn cầu?"
                  value={topic}
                  maxLength={360}
                  onChange={e => setTopic(e.target.value)}
                />
              </label>

              <label>
                THỜI LƯỢNG MỤC TIÊU
                <select value={durationSec} onChange={e => setDurationSec(Number(e.target.value))}>
                  <option value={18}>18s · Preview nhanh (4 shots)</option>
                  <option value={24}>24s · Ngắn súc tích (5 shots)</option>
                  <option value={36}>36s · Chuẩn Shorts (7 shots)</option>
                  <option value={48}>48s · Phân tích sâu (9 shots)</option>
                  <option value={60}>60s · Đầy đủ 4 pha (11 shots)</option>
                  <option value={90}>90s · Documentary dài (17 shots)</option>
                </select>
              </label>

              <label>
                PHONG CÁCH KÊNH &amp; RENDER
                <select
                  data-testid="prompt-style-select"
                  value={styleMode}
                  onChange={e => setStyleMode(e.target.value)}
                >
                  <option value="vebay_signature">VEBAY Signature · 3D Globe × Satellite × @editornhieuchuyen</option>
                  <option value="vebay_master">VEBAY Master 3D · Địa cầu Cesium</option>
                  <option value="editor_nhieuchuyen">@editornhieuchuyen · Data Explainer &amp; Ảnh Crawl</option>
                </select>
              </label>

              <label>
                TÔNG BIÊN TẬP V23
                <select
                  data-testid="prompt-tone-select"
                  value={toneMode}
                  onChange={e => setToneMode(e.target.value as 'curious_earth' | 'serious_documentary')}
                >
                  <option value="curious_earth">Curious Earth · Tò mò khoa học</option>
                  <option value="serious_documentary">Nghiêm cẩn · Lịch sử / Nhạy cảm</option>
                </select>
              </label>

              <label className="prompt-focus-field">
                DỮ KIỆN / CON SỐ BẮT BUỘC LỒNG GHÉP (TUỲ CHỌN — GIÚP CHATGPT KHÔNG BỊA LỆCH SỐ)
                <input
                  data-testid="prompt-focus-input"
                  placeholder="Ví dụ: 23,7% hàng biển thế giới, khúc cua Phillip Channel 2,8 km, tàu container 400m..."
                  value={focusNotes}
                  maxLength={420}
                  onChange={e => setFocusNotes(e.target.value)}
                />
              </label>
            </div>

            <div className="unified-pacing-card" data-testid="unified-pacing-card">
              <div className="unified-pacing-head">
                <b>
                  <WandSparkles size={15} />
                  {styleMode === 'vebay_signature'
                    ? 'Phong cách Hợp Nhất VEBAY Signature (3D Globe × Vệ tinh × @editornhieuchuyen)'
                    : styleMode === 'editor_nhieuchuyen'
                    ? 'Chuẩn @editornhieuchuyen (Thanh 4 Bước · Ảnh Crawl · Zero Sub)'
                    : 'Nhịp Dựng Độc Quyền VEBAY Master (Nhịp Sóng 4 Pha)'}
                </b>
                <div className="pacing-head-right">
                  <span>
                    {blueprint.length
                      ? `${blueprint.length} shots · ${durationSec}s · Hook ${blueprint[0].duration_sec}s · Giọng chính chủ (Phất Bậy) ~3.2 từ/s`
                      : 'Đang tính khung shot...'}
                  </span>
                  <button
                    type="button"
                    className="text-toggle-btn"
                    onClick={() => setShowBlueprint(v => !v)}
                  >
                    {showBlueprint ? 'Thu gọn timeline' : 'Xem timeline từng shot'}
                  </button>
                </div>
              </div>

              <div className="phase-pills">
                <span>1. Hook Nghịch Lý 4–5s (vượt @VaryKhamPha)</span>
                <span>2. Số Liệu 1 Tiêu Điểm (vượt @MapMath)</span>
                <span>3. Cắt Tỷ Lệ 3D + J-cut 0.14s (vượt @GeoGlobeTales)</span>
                <span>4. Kết Đọng Payoff + 0.6s nghỉ</span>
              </div>

              {showBlueprint && blueprint.length > 0 && (
                <div className="blueprint-strip" aria-label="Khung phân cảnh tự động">
                  {blueprint.map(b => (
                    <div key={b.shot} className={`bp-shot-tile ${phaseToneClass(b.phase)}`}>
                      <div className="bp-shot-top">
                        <strong>{b.shot}</strong>
                        <span>{b.window}</span>
                      </div>
                      <small className="bp-phase">{b.phase.replace(/^PHA\s+[\d/]+\s*·\s*/, '')}</small>
                      {b.voice_guide && (
                        <small className="bp-voice" title={b.voice_guide}>
                          {b.voice_guide}
                        </small>
                      )}
                      <div className="bp-meta">
                        <code>~{b.words_target} từ</code>
                        <code>{b.camera_rule}</code>
                        <code className="sfx">{b.sfx}</code>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="cheat-grid">
              <div className="cheat-card">
                <div className="cheat-title">
                  <Music2 size={14} />
                  <span>
                    {counts?.sfx ?? 26} SFX thật 48kHz theo nhóm (bấm để copy nhanh ID)
                  </span>
                </div>
                <div className="sfx-role-groups">
                  {sfxGroups.map(group => (
                    <div key={group.role} className="sfx-role-row">
                      <small>{group.label}:</small>
                      <div className="cheat-chips">
                        {group.ids.map(id => (
                          <button
                            key={id}
                            type="button"
                            className="chip-copy-btn"
                            title={`Sao chép SFX ID: ${id}`}
                            onClick={() => void copyText(id, `Đã copy SFX ID: ${id}`)}
                          >
                            <code>{id}</code>
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="cheat-card">
                <div className="cheat-title">
                  <Layers size={14} />
                  <span>
                    MOTION / CAMERA RULE + Tự gắn {counts?.flags ?? 271} Quốc kỳ &amp; 3D CC0
                  </span>
                </div>
                <div className="sfx-role-groups">
                  <div className="sfx-role-row">
                    <small>Motion an toàn 100% cho SCRIPT.MD:</small>
                    <div className="cheat-chips">
                      {(pack?.cheat_sheet.safe_motion_rules || []).map(rule => (
                        <code key={rule}>{rule}</code>
                      ))}
                    </div>
                  </div>
                  <div className="sfx-role-row">
                    <small>Camera 3D Cesium luân phiên:</small>
                    <div className="cheat-chips">
                      {(pack?.cheat_sheet.camera_rules || []).map(cam => (
                        <code key={cam} className="cam-chip">
                          {cam}
                        </code>
                      ))}
                    </div>
                  </div>
                  {threeDAssets.length > 0 && (
                    <div className="sfx-role-row">
                      <small>
                        <Boxes size={11} style={{verticalAlign: 'middle', marginRight: 4}} />
                        Thực thể 3D tỷ lệ mét thật có sẵn:
                      </small>
                      <div className="cheat-chips">
                        {threeDAssets.map(a => (
                          <code key={a.id} className="asset3d-chip">
                            {a.label}
                          </code>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="sfx-role-row" data-testid="mapeffect-v23-6-summary">
                    <small>Kho MapEffect V23.6.1 (1 Map vệ tinh duy nhất · 0 Người/Stickman · Split-Flap Counter):</small>
                    <div className="cheat-chips">
                      <code>{counts?.mapeffect_icons ?? 100} Icon Động</code>
                      <code>{counts?.mapeffect_models_3d ?? 35} GLB + {(pack?.cheat_sheet.three_d_assets || []).length} Blender 3D</code>
                      <code>18 Tiện ích &amp; Ghim</code>
                      <code>{counts?.mapeffect_callouts ?? 132} Callout</code>
                      <code>{counts?.mapeffect_sfx_132 ?? 132} WAV SFX</code>
                      <code>Phất Bậy local</code>
                    </div>
                  </div>
                </div>

                {userCustomAssets.length > 0 && (
                  <p className="cheat-assets-note">
                    File riêng bạn đã upload ({userCustomAssets.length}): {userCustomAssets.join(', ')}
                  </p>
                )}
              </div>
            </div>

            <div className="prompt-preview-wrap">
              <div className="prompt-preview-bar">
                <div className="preview-bar-left">
                  <span>
                    PROJECT <code>{projectId || 'MẶC ĐỊNH'}</code> ({aspect})
                  </span>
                  <span className="token-pill">~{tokenEst} tokens</span>
                  {loading && (
                    <span className="prompt-loading-tag">
                      <RefreshCw size={12} className="spin" /> Đang đồng bộ…
                    </span>
                  )}
                </div>
                <div className="prompt-view-switch">
                  <button
                    type="button"
                    className={promptView === 'combined' ? 'active' : ''}
                    onClick={() => setPromptView('combined')}
                  >
                    Prompt gộp
                  </button>
                  <button
                    type="button"
                    className={promptView === 'system' ? 'active' : ''}
                    onClick={() => setPromptView('system')}
                  >
                    System
                  </button>
                  <button
                    type="button"
                    className={promptView === 'user' ? 'active' : ''}
                    onClick={() => setPromptView('user')}
                  >
                    User
                  </button>
                </div>
              </div>
              <textarea
                ref={textRef}
                data-testid="chatgpt-prompt-textarea"
                className="prompt-textarea"
                readOnly
                value={displayedPrompt}
              />
            </div>

            <div className="prompt-modal-actions">
              <button type="button" className="button ghost" onClick={onClose}>
                Đóng
              </button>
              <button
                type="button"
                data-testid="copy-rules-md-btn"
                className="button ghost"
                onClick={() => void handleCopyRulesMd()}
                title="Sao chép trọn bộ rules.md để dán vào Custom GPT / Project ChatGPT"
              >
                {copiedRules ? <Check size={15} /> : <FileCode2 size={15} />}
                {copiedRules ? 'Đã chép rules.md!' : 'Copy rules.md'}
              </button>
              <a
                data-testid="download-rules-md-btn"
                className="button ghost"
                href="/api/v1/prompt-rules/download"
                download="rules.md"
                title="Tải file rules.md để upload lên ChatGPT"
              >
                <Download size={15} />
                Tải rules.md
              </a>
              <button
                type="button"
                data-testid="copy-asset-json-btn"
                className="button ghost"
                onClick={() => void handleCopyAssetJson()}
                title="Sao chép JSON gọn (<15 KB) chứa toàn bộ ID asset V23.6.1 & luật 1 bản đồ vệ tinh"
              >
                {copiedAssetJson ? <Check size={15} /> : <Boxes size={15} />}
                {copiedAssetJson ? 'Đã chép JSON Asset!' : 'Copy JSON Asset V23.6'}
              </button>
              <a
                data-testid="download-asset-json-btn"
                className="button ghost"
                href="/api/v1/chatbot-asset-catalog/download"
                download="vebay_v23_6_chatbot_asset_catalog.json"
                title="Tải file Master JSON đầy đủ asset MapEffect V23.6.1 để upload vào Knowledge của ChatGPT"
              >
                <Download size={15} />
                Tải JSON Asset
              </a>
              <a
                className="button ghost"
                href="https://chatgpt.com/"
                target="_blank"
                rel="noopener noreferrer"
              >
                <ExternalLink size={15} />
                Mở ChatGPT
              </a>
              {onApplyScript && (
                <button type="button" className="button ghost" onClick={() => setStep('paste')}>
                  Qua Bước 2: Dán kịch bản
                  <ArrowRight size={15} />
                </button>
              )}
              <button
                type="button"
                data-testid="copy-chatgpt-prompt-btn"
                className="button primary"
                disabled={!displayedPrompt}
                onClick={() => void handleCopyPrompt()}
              >
                {copied ? <Check size={16} /> : <Copy size={16} />}
                {copied ? 'Đã sao chép Prompt!' : 'Sao chép Prompt gửi ChatGPT'}
              </button>
            </div>
          </>
        ) : (
          <div className="paste-workflow-pane">
            <div className="research-callout">
              <Wrench size={17} />
              <div>
                <b>Dán nguyên văn phản hồi từ ChatGPT — Studio tự bóc code-fence, sửa nhãn &amp; gắn SFX WAV</b>
                <p>
                  Kể cả khi ChatGPT bọc <code>**VOICE:**</code>, viết giây lẻ <code>.5</code>, hở timecode, bịa tên SFX
                  đồng nghĩa hay thêm câu chào cuối bài, bộ lọc Preflight sẽ tự làm sạch chuẩn 100% trước khi lưu.
                </p>
              </div>
            </div>

            <div className="paste-toolbar">
              <span>DÁN KỊCH BẢN CHATGPT TRẢ VỀ CHO <code>{projectId}</code></span>
              <div className="paste-toolbar-actions">
                <button
                  type="button"
                  data-testid="prompt-clipboard-paste-btn"
                  className="button ghost sm"
                  onClick={() => void handlePasteClipboard()}
                >
                  <ClipboardPaste size={14} />
                  Dán nhanh từ Clipboard
                </button>
                {pastedText && (
                  <button
                    type="button"
                    className="button ghost sm"
                    onClick={() => {
                      setPastedText('');
                      setPasteReport(null);
                    }}
                  >
                    <Trash2 size={14} />
                    Xóa
                  </button>
                )}
              </div>
            </div>

            <textarea
              ref={pasteRef}
              data-testid="prompt-paste-textarea"
              className="prompt-textarea paste-input"
              placeholder={`Dán toàn bộ câu trả lời của ChatGPT vào đây...\n\nVí dụ:\nEPISODE_ID: ${projectId}\nFORMAT: ${aspect}\nFPS: 60\n\n## SHOT 01 — 00:00–00:05\nVOICE: ...\nHÌNH ẢNH: ...`}
              value={pastedText}
              onChange={e => setPastedText(e.target.value)}
            />

            {pasteValidating && (
              <div className="paste-status-card idle">
                <RefreshCw size={15} className="spin" />
                <span>Đang phân tích cú pháp, kiểm tra nhịp đọc Giọng chính chủ (Phất Bậy) &amp; quốc kỳ Natural Earth…</span>
              </div>
            )}

            {!pasteValidating && pasteReport && (
              <div className={`paste-status-card ${pasteTone}`}>
                <div className="paste-status-head">
                  <div className="preflight-title">
                    {pasteTone === 'bad' ? (
                      <ShieldAlert size={18} color="#ef6d72" />
                    ) : pasteTone === 'warn' ? (
                      <AlertTriangle size={18} color="#f0b95b" />
                    ) : (
                      <CheckCircle2 size={18} color="#43d5c6" />
                    )}
                    <b>
                      {pasteReport.valid
                        ? pasteReport.warnings.length
                          ? `Hợp lệ sau tự chuẩn hóa (${pasteReport.warnings.length} gợi ý tối ưu)`
                          : 'Kịch bản đạt chuẩn 100% (READY)'
                        : `Còn ${pasteReport.errors.length} lỗi nội dung cần chỉnh`}
                    </b>
                  </div>
                  <div className="preflight-metrics">
                    <span className="pf-chip">
                      <Film size={13} /> {pasteReport.summary.shot_count} shots · {pasteReport.summary.total_duration_sec}s
                    </span>
                    <span className="pf-chip">{pasteReport.summary.avg_words_per_sec} từ/s</span>
                    {pasteReport.summary.detected_countries.map(c => (
                      <span className="pf-chip country" key={c.iso3}>
                        <Globe2 size={13} /> {c.name} ({c.iso2})
                      </span>
                    ))}
                  </div>
                </div>

                {pasteReport.auto_fixes.length > 0 && (
                  <div className="paste-fixes-list">
                    <small>Sẽ tự động chuẩn hóa ({pasteReport.auto_fixes.length} mục):</small>
                    <ul>
                      {pasteReport.auto_fixes.slice(0, 5).map((fx, i) => (
                        <li key={i}>{fx}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {(pasteReport.errors.length > 0 || pasteReport.warnings.length > 0) && (
                  <div className="preflight-list">
                    {pasteReport.errors.slice(0, 4).map((err, i) => (
                      <div key={`e-${i}`} className="preflight-item">
                        <strong>
                          {err.shot ? `[${err.shot}] ` : ''}
                          {err.message}
                        </strong>
                        <small>{err.hint}</small>
                      </div>
                    ))}
                    {pasteReport.warnings.slice(0, 3).map((warn, i) => (
                      <div key={`w-${i}`} className="preflight-item warn">
                        <strong>
                          {warn.shot ? `[${warn.shot}] ` : ''}
                          {warn.message}
                        </strong>
                        <small>{warn.hint}</small>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div className="prompt-modal-actions">
              <button type="button" className="button ghost" onClick={() => setStep('build')}>
                ← Quay lại Bước 1 (Prompt)
              </button>
              {onApplyScript && (
                <>
                  <button
                    type="button"
                    className="button ghost"
                    disabled={!pastedText.trim() || applying || busy || Boolean(pasteReport && !pasteReport.valid)}
                    onClick={() => void handleApplyToProject(true)}
                  >
                    <Play size={15} />
                    Chuẩn hóa &amp; Chạy Preview ≤18s
                  </button>
                  <button
                    type="button"
                    data-testid="prompt-apply-script-btn"
                    className="button primary"
                    disabled={!pastedText.trim() || applying || busy}
                    onClick={() => void handleApplyToProject(false)}
                  >
                    {applying ? <RefreshCw size={16} className="spin" /> : <Check size={16} />}
                    Tự chuẩn hóa &amp; Nạp vào Script Studio
                  </button>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
