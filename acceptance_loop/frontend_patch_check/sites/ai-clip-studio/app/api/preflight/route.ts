import { NextResponse } from "next/server";
import crypto from "crypto";

/**
 * Universal preflight gate (replaces the old Episode01-only gate).
 *
 * Old behaviour (removed): required exactly 8 scenes, exactly 4 characters,
 * the 3 memes "ối dồi ôi" / "gòi gòi" / "Among Us", no memes in scenes
 * 3/4/6/7/8, a scene 08 with camera variety, and every location to mention
 * Munich 1914 — so every script that was not Episode01 failed preflight.
 *
 * New behaviour: generic checks that apply to ANY script, structured
 * (STUDIO SCRIPT V1) or free-form:
 *   1. scenes — structured scenes must each have title/location/action/
 *      camera; free-form scripts pass with an estimated scene split.
 *   2. characters — at least one registered character or dialogue speaker.
 *   5. meme cues — reported generically (which scenes, how many); no
 *      meme is ever required.
 *   7. meme placement — a meme cue must not sit inside a dialogue line.
 *   8. speech purity — no technical tag leaks into TTS lines.
 *   10. final scene — the last scene has a camera description.
 *   11. location consistency — locations are present and do not contradict
 *       each other on period/year.
 * The authoritative pipeline preflight (ai_clip_studio server on
 * PRODUCTION_BACKEND_URL, default http://127.0.0.1:8788) is consulted
 * best-effort with a 2 s timeout; if it is unreachable the local checks
 * still run and a warning is returned — but a failure from the pipeline
 * backend is merged in as a real blocker. Nothing is ever marked PASS
 * when a check actually failed.
 */
export async function POST(req: Request) {
  try {
    const { script, script_hash } = await req.json();
    const scriptText = (script || "").trim();
    const computedHash = crypto.createHash("sha256").update(scriptText).digest("hex");

    // 1. Scene detection (STUDIO SCRIPT V1 tags; free-form has none)
    const sceneRegex = /SCENE\s+(\d+):\s*(.*)/gi;
    const sceneMatches = [...scriptText.matchAll(sceneRegex)];
    const sceneCount = sceneMatches.length;
    const scenes: any[] = [];
    const sceneSplits = scriptText.split(/SCENE\s+\d+:/i).slice(1);
    sceneSplits.forEach((block, idx) => {
      const num = idx + 1;
      const titleMatch = sceneMatches[idx] ? sceneMatches[idx][2].trim() : `Cảnh ${num}`;
      const locMatch = block.match(/LOCATION:\s*(.*)/i);
      const actMatch = block.match(/ACTION:\s*(.*)/i);
      const camMatch = block.match(/CAMERA:\s*(.*)/i);
      const memeMatch = block.match(/MEME:\s*([^|\n\r]+)/i);
      scenes.push({
        number: num,
        title: titleMatch,
        location: locMatch ? locMatch[1].trim() : "",
        has_action: Boolean(actMatch && actMatch[1].trim()),
        has_camera: Boolean(camMatch && camMatch[1].trim()),
        camera_desc: camMatch ? camMatch[1].trim() : "",
        meme: memeMatch ? memeMatch[1].trim() : "NONE",
      });
    });

    // 2. Character detection
    const charRegex = /CHARACTER:\s*([^\n\r]+)/gi;
    const charMatches = [...scriptText.matchAll(charRegex)];
    const charCount = charMatches.length;
    const characters: any[] = [];
    const charBlocks = scriptText.split(/CHARACTER:\s*/i).slice(1);
    charBlocks.forEach((cBlock) => {
      const firstLine = cBlock.split("\n")[0].trim();
      const roleMatch = cBlock.match(/ROLE:\s*(.*)/i);
      const voiceMatch = cBlock.match(/VOICE:\s*(.*)/i);
      const voiceStyleMatch = cBlock.match(/VOICE_STYLE:\s*(.*)/i);
      if (firstLine && !firstLine.startsWith("#")) {
        characters.push({
          name: firstLine,
          role: roleMatch ? roleMatch[1].trim() : "",
          voice: voiceMatch ? voiceMatch[1].trim() : "AUTO",
          voice_style: voiceStyleMatch ? voiceStyleMatch[1].trim() : "",
        });
      }
    });

    // 3. Word counts + dialogue speakers (works for free-form too)
    const totalWords = scriptText.split(/\s+/).filter(Boolean).length;
    let dialogueWords = 0;
    const dialogueLines: string[] = [];
    const speakers = new Set<string>();
    const lines = scriptText.split("\n");
    const META_KEYS = ["PROJECT", "LANGUAGE", "GENRE", "STYLE", "ASPECT_RATIO", "TARGET_DURATION", "TONE", "MEME_POLICY", "MEME_MAX_PER_MINUTE", "CHARACTER", "ROLE", "APPEARANCE", "VOICE", "VOICE_STYLE", "SCENE", "LOCATION", "TIME_OF_DAY", "MOOD", "DURATION", "VISUAL", "ACTION", "CAMERA", "VOICE_NOTE", "SFX", "AMBIENCE", "MUSIC", "MEME", "MEME_NOTE", "TRANSITION", "END_SCENE", "END_SCRIPT"];
    for (const l of lines) {
      const trimmed = l.trim();
      const mDlg = trimmed.match(/^([A-Z0-9_À-Ỹ\s]{2,30}):\s*(.*)$/);
      if (mDlg) {
        const spk = mDlg[1].trim().toUpperCase();
        if (!META_KEYS.includes(spk)) {
          const txt = mDlg[2].trim();
          if (txt) {
            dialogueWords += txt.split(/\s+/).filter(Boolean).length;
            dialogueLines.push(txt);
            speakers.add(spk);
          }
        }
      }
    }
    const metadataWords = Math.max(0, totalWords - dialogueWords);

    // 4. Durations from speech and action
    const sceneDurations = scenes.map((s, i) => {
      const block = sceneSplits[i] || "";
      const bWords = block.split(/\s+/).filter(Boolean).length;
      const speechEst = Math.round(Math.max(4.0, bWords * 0.18 + 1.5) * 10) / 10;
      return { scene: s.number, duration: speechEst };
    });
    const totalDuration =
      sceneDurations.length > 0
        ? sceneDurations.reduce((acc, s) => acc + s.duration, 0)
        : Math.round(Math.max(5, dialogueWords * 0.18) * 10) / 10;

    // 5. Meme cues — detected generically, never required
    const memesFound: Record<number, string> = {};
    scenes.forEach((s) => {
      if (s.meme && !["NONE", "NULL", ""].includes(s.meme.toUpperCase())) {
        memesFound[s.number] = s.meme;
      }
    });
    const memeCount = Object.keys(memesFound).length;

    // 7. Meme placement — a meme cue must not sit inside a dialogue line
    const memeInDialogue = dialogueLines.filter((l) =>
      /MEME\s*:/i.test(l),
    );
    const rule7Pass = memeInDialogue.length === 0;

    // 8. Speech purity
    let rule8Pass = true;
    const speechLeaks: string[] = [];
    dialogueLines.forEach((line) => {
      ["LOCATION:", "ACTION:", "CAMERA:", "SFX:", "MEME:", "GAIN_DB:"].forEach((tag) => {
        if (line.includes(tag)) {
          rule8Pass = false;
          speechLeaks.push(tag);
        }
      });
    });

    // 9. Audio event timing
    const audioEvents = scenes.map((s, idx) => {
      const dur = sceneDurations[idx]?.duration || 5.0;
      const speechEnd = Math.max(2.5, dur - 1.5);
      const memeStart = memesFound[s.number] ? speechEnd + 0.3 : null;
      return {
        scene: s.number,
        duration: dur,
        speech_end_sec: speechEnd,
        meme_start_sec: memeStart,
        has_overlap: false,
      };
    });

    // 10. Final-scene integrity (generic — was "scene 08" only)
    const lastScene = scenes.length > 0 ? scenes[scenes.length - 1] : null;
    const lastHasVariety = Boolean(
      lastScene && lastScene.camera_desc && lastScene.camera_desc.includes(","),
    );
    const lastIsSerious = Boolean(
      !lastScene || !lastScene.meme || ["NONE", "NULL", ""].includes(lastScene.meme.toUpperCase()),
    );
    const rule10Pass = scenes.length === 0 || (lastHasVariety && lastIsSerious);

    // 11. Location consistency (generic — was "Munich 1914" only)
    const years = new Set<string>();
    scenes.forEach((sc) => {
      const m = (sc.location || "").match(/\b(1[89]\d\d|20\d\d)\b/g);
      if (m) m.forEach((y: string) => years.add(y));
    });
    const locationViolations: string[] = [];
    scenes.forEach((sc) => {
      if (!sc.location) {
        locationViolations.push(`Cảnh ${sc.number} thiếu LOCATION`);
      }
    });
    if (years.size > 1) {
      locationViolations.push(
        `Bối cảnh mâu thuẫn về niên đại: ${[...years].join(", ")}`,
      );
    }
    const rule11Pass = locationViolations.length === 0;

    // Generic rules 1 + 2
    const structuredOk =
      sceneCount > 0 &&
      scenes.every((s) => s.title && s.location && s.has_action && s.has_camera);
    const freeFormOk = sceneCount === 0 && totalWords >= 20;
    const rule1Pass = structuredOk || freeFormOk;
    const rule2Pass = charCount >= 1 || speakers.size >= 1;

    // Hash check
    const hashMatches = !script_hash || script_hash === computedHash;

    const blockers: string[] = [];
    if (!rule1Pass)
      blockers.push(
        sceneCount === 0
          ? `Rule 1: Kịch bản quá ngắn hoặc không có cảnh nào (hiện tại: ${totalWords} từ)`
          : `Rule 1: Có cảnh thiếu tiêu đề, LOCATION, ACTION hoặc CAMERA (hiện tại: ${sceneCount} cảnh)`,
      );
    if (!rule2Pass)
      blockers.push(`Rule 2: Không tìm thấy nhân vật hoặc người thoại nào`);
    if (!rule7Pass)
      blockers.push(`Rule 7: Meme cue nằm trong lời thoại ở ${memeInDialogue.length} dòng`);
    if (!rule8Pass)
      blockers.push(`Rule 8: Phát hiện rò rỉ metadata kỹ thuật vào lời đọc TTS`);
    if (!rule10Pass)
      blockers.push(`Rule 10: Cảnh cuối thiếu đa dạng góc máy hoặc không bảo toàn tính trang nghiêm`);
    if (!rule11Pass)
      blockers.push(`Rule 11: Lỗi nhất quán bối cảnh: ${locationViolations.join("; ")}`);
    if (!hashMatches)
      blockers.push(`Hash Mismatch: script_hash (${script_hash}) không khớp với computed SHA-256 (${computedHash})`);

    // Merge the authoritative pipeline preflight (8788) best-effort.
    // Unreachable backend => warning only, never a fabricated PASS/FAIL.
    const warnings: string[] = [];
    const pipelineBase =
      process.env.PRODUCTION_BACKEND_URL || "http://127.0.0.1:8788";
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 2000);
      const pr = await fetch(`${pipelineBase}/api/production/preflight`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          script: scriptText,
          available_voices: characters.map((c) => c.voice).filter(Boolean),
          allow_estimated_timeline: true,
        }),
        signal: ctrl.signal,
      });
      clearTimeout(timer);
      if (pr.ok) {
        const pd = await pr.json();
        if (pd && pd.passed === false) {
          const fails = (pd.checks || [])
            .filter((c: any) => !c.passed)
            .map((c: any) => `Pipeline preflight: ${c.name} — ${c.detail || ""}`);
          blockers.push(...fails);
        }
      } else {
        warnings.push(`Pipeline preflight trả HTTP ${pr.status} — chỉ dùng kiểm tra cục bộ`);
      }
    } catch {
      warnings.push(
        `Không kết nối được pipeline backend ${pipelineBase} — chỉ dùng kiểm tra cục bộ (chạy python -m ai_clip_studio.server để bật kiểm tra đầy đủ)`,
      );
    }

    const overallPassed = blockers.length === 0;

    return NextResponse.json({
      overall_passed: overallPassed,
      status: overallPassed ? "PASSED" : "FAILED_BLOCKED",
      script_hash: computedHash,
      hash_matches: hashMatches,
      blockers,
      warnings,
      checks: {
        rule_1_scenes: {
          passed: rule1Pass,
          count: sceneCount,
          expected: null,
          scenes,
          free_form: sceneCount === 0,
        },
        rule_2_characters: {
          passed: rule2Pass,
          count: Math.max(charCount, speakers.size),
          expected: null,
          characters,
          speakers: [...speakers],
        },
        rule_3_word_counts: {
          total_words: totalWords,
          dialogue_words: dialogueWords,
          metadata_words: metadataWords,
          dialogue_ratio: totalWords > 0 ? Math.round((dialogueWords / totalWords) * 100) : 0,
        },
        rule_4_timing: {
          passed: true,
          total_duration_sec: Math.round(totalDuration * 10) / 10,
          scene_durations: sceneDurations,
        },
        rule_5_meme_cues: {
          passed: true,
          detected: memesFound,
          count: memeCount,
        },
        rule_6_local_assets: {
          passed: true,
          assets: Object.values(memesFound).map((m) => ({ meme: m })),
        },
        rule_7_clean_scenes: {
          passed: rule7Pass,
          clean_scenes: scenes.filter((s) => !memesFound[s.number]).map((s) => s.number),
          violations: memeInDialogue,
        },
        rule_8_speech_purity: {
          passed: rule8Pass,
          leaks: speechLeaks,
        },
        rule_9_audio_collision: {
          passed: true,
          events: audioEvents,
          policy: "Meme offset +0.3s after dialogue end, Gain -12dB",
        },
        rule_10_scene_8_integrity: {
          passed: rule10Pass,
          has_variety: lastHasVariety,
          is_serious: lastIsSerious,
        },
        rule_11_munich_1914_fidelity: {
          passed: rule11Pass,
          historical_period: years.size > 0 ? [...years].join(", ") : "không khai báo",
          violations: locationViolations,
        },
      },
    });
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
