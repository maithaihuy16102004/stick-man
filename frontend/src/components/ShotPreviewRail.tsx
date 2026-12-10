import {useCallback, useEffect, useRef, useState} from 'react';
import {AlertTriangle, AudioLines, Pause, Play, RefreshCw, Square, Volume2} from 'lucide-react';
import {api, json} from '../api';
import type {ShotPreviewItem, ShotPreviewMetaResponse, ShotVoPreviewResponse} from '../types';

const PHASE_COLORS: Record<string, string> = {
  setup: 'rgba(56, 189, 248, 0.30)',
  accent: 'rgba(249, 115, 22, 0.42)',
  settle: 'rgba(52, 211, 153, 0.34)',
};

export function ShotPreviewRail({
  projectId,
  scriptDirty,
  saveBeforePreview,
  notify,
}: {
  projectId: string;
  scriptDirty: boolean;
  saveBeforePreview?: () => Promise<void>;
  notify: (text: string, type?: 'ok' | 'bad') => void;
}) {
  const [meta, setMeta] = useState<ShotPreviewMetaResponse | null>(null);
  const [legacyBackend, setLegacyBackend] = useState(false);
  const [loading, setLoading] = useState(false);
  const [synthShot, setSynthShot] = useState<string | null>(null);
  const [playingShot, setPlayingShot] = useState<string | null>(null);
  const [progressSec, setProgressSec] = useState<Record<string, number>>({});
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const prevDirtyRef = useRef(scriptDirty);
  const activeProjectRef = useRef(projectId);
  activeProjectRef.current = projectId;

  const stopPlayback = useCallback(() => {
    const cur = audioRef.current;
    if (cur) {
      cur.pause();
      cur.src = '';
      audioRef.current = null;
    }
    setPlayingShot(null);
  }, []);

  const loadMeta = useCallback(async () => {
    if (!projectId) return;
    const pid = projectId;
    setLoading(true);
    setLegacyBackend(false);
    try {
      const res = await api<ShotPreviewMetaResponse>(`/api/v1/projects/${pid}/shots/preview-meta`);
      if (activeProjectRef.current === pid) setMeta(res);
    } catch (e) {
      if (activeProjectRef.current === pid) {
        const msg = (e as Error).message;
        if (msg.includes('Not Found') || msg.includes('404')) {
          setLegacyBackend(true);
        } else {
          notify(msg, 'bad');
        }
      }
    } finally {
      if (activeProjectRef.current === pid) setLoading(false);
    }
  }, [projectId, notify]);

  useEffect(() => {
    stopPlayback();
    setMeta(null);
    setSynthShot(null);
    setProgressSec({});
    void loadMeta();
    return () => {
      stopPlayback();
    };
  }, [projectId, loadMeta, stopPlayback]);

  useEffect(() => {
    // Refresh meta automatically when autosave clears dirty state on script.md.
    if (prevDirtyRef.current && !scriptDirty) {
      void loadMeta();
    }
    prevDirtyRef.current = scriptDirty;
  }, [scriptDirty, loadMeta]);

  const playUrl = useCallback(
    (shotId: string, url: string, seekSec?: number) => {
      if (playingShot === shotId && seekSec === undefined && audioRef.current) {
        stopPlayback();
        return;
      }
      stopPlayback();
      const el = new Audio(url);
      audioRef.current = el;
      el.ontimeupdate = () => {
        setProgressSec(prev => ({...prev, [shotId]: el.currentTime}));
      };
      el.onended = () => {
        setPlayingShot(cur => (cur === shotId ? null : cur));
      };
      el.onerror = () => {
        notify(`Không phát được WAV của ${shotId}`, 'bad');
        setPlayingShot(cur => (cur === shotId ? null : cur));
      };
      if (seekSec !== undefined && Number.isFinite(seekSec)) {
        el.currentTime = Math.max(0, seekSec);
      }
      setPlayingShot(shotId);
      void el.play().catch(err => {
        notify(`Trình duyệt chặn phát audio: ${(err as Error).message}`, 'bad');
        setPlayingShot(null);
      });
    },
    [playingShot, stopPlayback, notify],
  );

  async function handleGenerateAndPlay(shot: ShotPreviewItem, force = false) {
    if (!projectId || synthShot === shot.shot_id) return;
    const pid = projectId;
    setSynthShot(shot.shot_id);
    try {
      if (scriptDirty && saveBeforePreview) {
        await saveBeforePreview();
      }
      const res = await api<ShotVoPreviewResponse>(
        `/api/v1/projects/${pid}/shots/${shot.shot_id}/vo-preview`,
        json('POST', {
          expected_revision: scriptDirty ? undefined : meta?.script_revision,
          force,
        }),
      );
      if (activeProjectRef.current !== pid) return;
      setMeta(prev =>
        prev
          ? {
              ...prev,
              script_revision: res.script_revision,
              shots: prev.shots.map(item =>
                item.shot_id === shot.shot_id
                  ? {
                      ...item,
                      audio_url: res.audio_url,
                      audio_source: 'preview',
                      missing_audio: !res.audio_url,
                      duration_seconds: res.duration_seconds,
                      cache_hit: res.cache_hit,
                      expressive_profile: res.expressive_profile,
                      waveform_peaks: res.waveform_peaks,
                      markers: res.markers,
                    }
                  : item,
              ),
            }
          : prev,
      );
      if (res.audio_url) {
        playUrl(shot.shot_id, res.audio_url, 0);
      }
    } catch (e) {
      const msg = (e as Error).message;
      if (!msg.includes('VO_PREVIEW_CANCELLED')) {
        notify(msg, 'bad');
        if (msg.toLowerCase().includes('revision')) {
          void loadMeta();
        }
      }
    } finally {
      setSynthShot(cur => (cur === shot.shot_id ? null : cur));
    }
  }

  async function handleCancel(shotId: string) {
    if (!projectId) return;
    try {
      await api(`/api/v1/projects/${projectId}/shots/${shotId}/vo-preview/cancel`, json('POST', {}));
      notify(`Đã hủy preview ${shotId}`);
    } catch (e) {
      notify((e as Error).message, 'bad');
    } finally {
      setSynthShot(cur => (cur === shotId ? null : cur));
    }
  }

  return (
    <aside className="shot-preview-rail" data-testid="shot-preview-rail">
      <div className="shot-rail-head">
        <div>
          <b>
            <AudioLines size={15} /> Shot VO Preview
          </b>
          <span>
            {['Phất Bậy', 'Giọng chính chủ (Phất Bậy)', 'owner_cloned_v3turbo'].includes(meta?.voice_config.voice_id || 'Phất Bậy')
              ? 'Giọng chính chủ (Phất Bậy)'
              : meta?.voice_config.voice_id}{' '}
            · {meta?.expressive_version || 'v23_1'}
          </span>
        </div>
        <button
          type="button"
          className="button ghost shot-rail-refresh"
          data-testid="shot-rail-refresh"
          disabled={loading}
          onClick={() => void loadMeta()}
        >
          <RefreshCw className={loading ? 'spin' : ''} size={13} />
          Tải lại
        </button>
      </div>

      <div className="shot-rail-legend">
        <span><i style={{background: '#38bdf8'}} />setup</span>
        <span><i style={{background: '#f97316'}} />accent</span>
        <span><i style={{background: '#34d399'}} />settle</span>
        <span><i style={{background: '#facc15'}} />wow pause</span>
        <span><i style={{background: '#22d3ee'}} />SFX</span>
        <span><i style={{background: '#fbbf24'}} />ducking</span>
      </div>

      <div className="shot-rail-list">
        {legacyBackend ? (
          <div className="shot-rail-empty">
            Backend đang chạy phiên bản trước khi cập nhật — hãy chạy lại <code>python -m backend.launch_studio</code> (hoặc mở <code>http://127.0.0.1:8789</code>) để nạp API V23.1 mới.
          </div>
        ) : loading && !meta ? (
          <div className="shot-rail-empty">Đang phân tích waveform và preflight từng shot...</div>
        ) : !meta?.shots.length ? (
          <div className="shot-rail-empty">Chưa có SHOT trong `script.md`.</div>
        ) : (
          meta.shots.map(shot => {
            const totalDur = Math.max(0.5, shot.duration_seconds || shot.slot_duration_sec || 3.0);
            const curSec = progressSec[shot.shot_id] || 0;
            const playFrac = Math.max(0, Math.min(1, curSec / totalDur));
            const isBusy = synthShot === shot.shot_id;
            const isPlaying = playingShot === shot.shot_id;
            const highWarn = shot.warnings.find(w => w.code === 'VOICE_SENTENCE_OVER_24_WORDS');
            const midWarn = shot.warnings.find(w => w.code === 'VOICE_SENTENCE_OVER_18_WORDS');
            const activeWarn = highWarn || midWarn;
            const peaks = shot.waveform_peaks.length ? shot.waveform_peaks : Array.from({length: 48}, () => 0.12);

            return (
              <article
                key={shot.shot_id}
                className={`shot-preview-card ${highWarn ? 'warn-high' : midWarn ? 'warn-mid' : ''}`}
                data-testid={`shot-preview-card-${shot.shot_id}`}
              >
                <div className="shot-card-top">
                  <div className="shot-card-title">
                    <b>{shot.shot_id}</b>
                    <span>{shot.word_count} từ</span>
                    <span>
                      {shot.duration_seconds !== null ? `${shot.duration_seconds.toFixed(2)}s WAV` : `slot ${shot.slot_duration_sec}s`}
                    </span>
                  </div>
                  <span
                    className={`shot-cache-tag ${shot.missing_audio ? 'missing' : shot.cache_hit ? 'cached' : 'fresh'}`}
                    data-testid={`shot-cache-badge-${shot.shot_id}`}
                  >
                    {shot.missing_audio ? 'CHƯA CÓ WAV' : shot.cache_hit ? 'CACHE' : 'MỚI TẠO'}
                  </span>
                </div>

                {activeWarn && (
                  <div
                    className={`shot-preflight-alert ${highWarn ? 'high' : 'mid'}`}
                    data-testid={`shot-word-warn-${shot.shot_id}`}
                  >
                    <AlertTriangle size={13} />
                    <div>
                      <strong>{activeWarn.message}</strong>
                      {activeWarn.hint && <p>{activeWarn.hint}</p>}
                    </div>
                  </div>
                )}

                <div
                  className="shot-wave-box"
                  title="Bấm lên waveform để nghe từ vị trí bất kỳ"
                  onClick={e => {
                    if (!shot.audio_url) return;
                    const rect = e.currentTarget.getBoundingClientRect();
                    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(1, rect.width)));
                    playUrl(shot.shot_id, shot.audio_url, ratio * totalDur);
                  }}
                >
                  <svg viewBox="0 0 360 56" preserveAspectRatio="none" className="shot-wave-svg">
                    {shot.markers.phases.map((ph, idx) => {
                      const x0 = Math.max(0, Math.min(360, (ph.start_s / totalDur) * 360));
                      const x1 = Math.max(x0, Math.min(360, (ph.end_s / totalDur) * 360));
                      return (
                        <rect
                          key={`ph-${idx}`}
                          x={x0}
                          y={44}
                          width={Math.max(2, x1 - x0)}
                          height={8}
                          fill={PHASE_COLORS[ph.role] || 'rgba(148,163,184,0.28)'}
                        />
                      );
                    })}
                    {shot.markers.ducking_intervals.map((iv, idx) => {
                      const x0 = Math.max(0, Math.min(360, (iv.start_s / totalDur) * 360));
                      const x1 = Math.max(x0 + 2, Math.min(360, (iv.end_s / totalDur) * 360));
                      return <rect key={`dk-${idx}`} x={x0} y={0} width={x1 - x0} height={5} fill="rgba(251, 191, 36, 0.72)" />;
                    })}
                    {peaks.map((pk, idx) => {
                      const x = (idx / peaks.length) * 360 + 0.8;
                      const bw = Math.max(1.8, 360 / peaks.length - 1.6);
                      const bh = Math.max(3, pk * 34);
                      const y = 24 - bh * 0.5;
                      const played = idx / peaks.length <= playFrac && isPlaying;
                      return (
                        <rect
                          key={`bar-${idx}`}
                          x={x}
                          y={y}
                          width={bw}
                          height={bh}
                          rx={1}
                          fill={shot.missing_audio ? '#334155' : played ? '#47d7c8' : '#7dd3fc'}
                          opacity={shot.missing_audio ? 0.5 : 0.92}
                        />
                      );
                    })}
                    {shot.markers.shock_pauses_sec.map((_, idx) => {
                      const px = Math.round(((idx + 1) / (shot.markers.shock_pauses_sec.length + 1)) * 360);
                      return <line key={`wp-${idx}`} x1={px} y1={4} x2={px} y2={44} stroke="#facc15" strokeWidth={1.6} strokeDasharray="3 2" />;
                    })}
                    {shot.markers.sfx_cues.map((ev, idx) => {
                      const sx = Math.max(4, Math.min(356, (ev.at_s / totalDur) * 360));
                      return <circle key={`sfx-${idx}`} cx={sx} cy={8} r={3.2} fill="#22d3ee" />;
                    })}
                    {isPlaying && (
                      <line x1={playFrac * 360} y1={0} x2={playFrac * 360} y2={56} stroke="#ffffff" strokeWidth={1.5} />
                    )}
                  </svg>
                </div>

                {shot.markers.sfx_cues.length > 0 && (
                  <div className="shot-sfx-chips">
                    {shot.markers.sfx_cues.map((ev, i) => (
                      <span key={`${ev.cue}-${i}`}>
                        {ev.cue} @{ev.at_s.toFixed(2)}s{ev.mean_gr_db !== null ? ` (${ev.mean_gr_db} dB)` : ''}
                      </span>
                    ))}
                  </div>
                )}

                <div className="shot-card-actions">
                  {shot.audio_url && (
                    <button
                      type="button"
                      className="button ghost shot-btn-sm"
                      data-testid={`shot-play-${shot.shot_id}`}
                      onClick={() => shot.audio_url && playUrl(shot.shot_id, shot.audio_url)}
                    >
                      {isPlaying ? <Pause size={13} /> : <Play size={13} />}
                      {isPlaying ? 'Dừng' : 'Nghe'}
                    </button>
                  )}
                  <button
                    type="button"
                    className="button primary shot-btn-sm"
                    data-testid={`shot-vo-preview-${shot.shot_id}`}
                    disabled={isBusy}
                    onClick={() => void handleGenerateAndPlay(shot, false)}
                  >
                    {isBusy ? <RefreshCw className="spin" size={13} /> : <Volume2 size={13} />}
                    {isBusy ? 'Đang tạo VO...' : 'Nghe thử VO'}
                  </button>
                  {isBusy && (
                    <button
                      type="button"
                      className="button danger shot-btn-sm"
                      data-testid={`shot-vo-cancel-${shot.shot_id}`}
                      onClick={() => void handleCancel(shot.shot_id)}
                    >
                      <Square size={12} />
                      Hủy
                    </button>
                  )}
                </div>
              </article>
            );
          })
        )}
      </div>
    </aside>
  );
}

export default ShotPreviewRail;
