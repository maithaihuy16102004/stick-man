import { NextResponse } from "next/server";

const emotions = ["curious", "serious", "intrigued", "excited", "confident"];
const shots = [
  "extreme close-up",
  "over-shoulder",
  "orbit medium",
  "insert shot",
  "dutch close-up",
  "low angle",
  "top-down",
  "hero medium",
];
const sfxList = [
  "whoosh-cinematic",
  "artillery-boom",
  "riser-short",
  "impact-bass",
  "medal-chime",
  "beer-hall-clink",
];
const femaleNames = new Set([
  "linh",
  "anna",
  "emma",
  "sarah",
  "mary",
  "jenny",
  "sonia",
  "aria",
  "alice",
  "lisa",
  "melania",
  "hillary",
]);

// Voice casting rules (Mai, 2026-11-17): NORTHERN (miền Bắc) voices
// only; male voices for male characters, female voices for female
// characters; non-human characters get story-flexible voices (via the
// script's VOICE field or a production override, never a random pool
// pick). Pools are ordered by documented quality: VieNeu editors'
// picks first (hand-selected for naturalness and stability), then
// News voices (clearest articulation — "tròn vành rõ chữ").
// Region/character per the VieNeu-TTS v3 Turbo preset roster
// (SDK 3.7.1; 3.8.2 renames: Minh Quân Pro -> Hải Đăng,
// Anh Khôi -> Thiện Minh, Mạnh Dũng -> Quốc Tuấn; old names work).
// EXCLUDED on purpose: Quang Sơn (Central), Thùy Dung (Southern),
// Thái Sơn / Minh Triết / Đức Trí / Adam (Southern).
const viFemaleVoices = [
  "vieneu-Trúc Ly", "vieneu-Mai Anh", "vieneu-Ngọc Huyền",
  "vieneu-Ngọc Linh", "vieneu-Đoan Trang", "vieneu-Quỳnh Anh",
];
const viMaleVoices = [
  "vieneu-Thiện Minh", "vieneu-Hải Đăng", "vieneu-Minh Đức",
  "vieneu-Quốc Tuấn", "vieneu-Phạm Tuyên", "vieneu-Xuân Vĩnh",
  "vieneu-Thanh Bình", "vieneu-Thiền Tâm Đức",
];

function adaptStudioV1Plan(analysis: any, defaultVoice: string, energy?: string) {
  const pkg = analysis?.package || {};
  const characters = Array.isArray(pkg.characters) ? pkg.characters : [];
  const sourceScenes = Array.isArray(pkg.scenes) ? pkg.scenes : [];
  const lines = sourceScenes.flatMap((scene: any) =>
    (Array.isArray(scene.lines) ? scene.lines : []).map((line: any) => ({ ...line, scene })),
  );
  const byName = new Map(characters.map((character: any) => [String(character.name), character]));
  // A STUDIO SCRIPT cast is the declared CHARACTER library, not every token
  // that happens to look like a speaker. This guard prevents metadata fields
  // such as PROJECT_ID, CAMERA, QA, or OUTPUT from becoming voices.
  const spokenNames = [...new Set(lines.map((line: any) => String(line.speaker || "").trim()).filter(Boolean))]
    .filter((name) => byName.has(name)) as string[];
  const used = new Set<string>();
  let femaleIndex = 0;
  let maleIndex = 0;

  const cast = spokenNames.map((name, index) => {
    const character: any = byName.get(name) || {};
    const scripted = String(character.voice_id || character.voice || "").trim();
    const scriptedUsable = scripted && !["NONE", "AUTO"].includes(scripted.toUpperCase());
    const gender = String(character.gender || character.render_traits?.gender || "").toLowerCase();
    const female = gender.includes("female") || gender.includes("nữ");
    let voice = scriptedUsable ? scripted : index === 0 ? defaultVoice : female
      ? viFemaleVoices[femaleIndex++ % viFemaleVoices.length]
      : viMaleVoices[maleIndex++ % viMaleVoices.length];
    if (used.has(voice) && spokenNames.length > 1) {
      const pool = female ? viFemaleVoices : viMaleVoices;
      voice = pool.find((candidate) => !used.has(candidate)) || voice;
    }
    used.add(voice);
    return {
      name,
      voice,
      character: String(character.identity_id || character.id || name),
      rate: "-3%",
      pitch: "+0Hz",
      role: character.role || "SPEAKER",
      kind: lines.find((line: any) => line.speaker === name)?.kind || "narration",
    };
  });
  const castByName = new Map(cast.map((entry) => [entry.name, entry]));
  const scenes = lines.map((line: any, index: number) => {
    const speaker: any = castByName.get(String(line.speaker));
    const text = String(line.text || "");
    const v1Scene = line.scene?.v1_scene || {};
    const v1Shots = Array.isArray(v1Scene.shots) ? v1Scene.shots : [];
    const sourceLineId = String(line.line_id || "");
    const v1Shot = v1Shots.find((shot: any) =>
      Array.isArray(shot.spoken_line_ids) && shot.spoken_line_ids.map(String).includes(sourceLineId),
    ) || {};
    return {
      id: String(line.line_id || `line_${String(index + 1).padStart(3, "0")}`),
      sceneNumber: Number(line.scene?.number || 0),
      sceneTitle: String(line.scene?.title || ""),
      text,
      speaker: String(line.speaker),
      voice: speaker?.voice || defaultVoice,
      character: speaker?.character || String(line.speaker),
      emotion: String(
        line.emotion ||
          ["curious", "serious", "intrigued", "reflective"][index % 4],
      ),
      shot: index === 0 ? "hook close-up" : index % 2 === 0 ? "two-shot" : "cinematic medium",
      duration: Number(Math.min(12, Math.max(2.6, text.split(/\s+/).length / 2.15)).toFixed(1)),
      sfx: "semantic-event",
      kind: line.kind || "narration",
      shotId: String(v1Shot.id || ""),
      locationId: String(v1Shot.location_override || v1Scene.location_ref || line.scene?.location?.v1_location?.location_id || ""),
      costume: String(v1Scene.costume || line.scene?.costume || ""),
      visibleCharacters: Array.isArray(line.scene?.visible_characters) ? line.scene.visible_characters : [],
      subject: String(v1Shot.subject || ""),
      action: String(v1Shot.action || line.scene?.action_text || ""),
      expression: String(v1Shot.expression || line.expression || ""),
      vfx: Array.isArray(v1Shot.vfx) ? v1Shot.vfx : [],
    };
  });
  const rawDuration = pkg.v1_meta?.target_duration;
  const durationText = String(rawDuration ?? "").trim().toLowerCase();
  const parsedDuration = durationText.match(/(\d+(?:\.\d+)?)/);
  const declaredDuration = parsedDuration
    ? Number(parsedDuration[1])
    : Number(pkg.v1_meta?.target_duration_min || 0);
  const contentDuration = Number(scenes.reduce((sum: number, scene: any) => sum + scene.duration, 0).toFixed(1));
  const timelineDuration = declaredDuration > 0 ? declaredDuration : contentDuration;
  const timelineScale = contentDuration > 0 && declaredDuration > 0
    ? declaredDuration / contentDuration
    : 1;
  const timedScenes = scenes.map((scene: any) => ({
    ...scene,
    duration: Number((scene.duration * timelineScale).toFixed(1)),
  }));
  return {
    title: pkg.v1_meta?.title || sourceScenes[0]?.title || "STUDIO SCRIPT V1",
    // TARGET_DURATION is authoritative for the storyboard timeline. The
    // renderer can use the remaining time for reaction beats, camera holds,
    // transitions and end-card timing; never silently shorten the episode to
    // the raw word-count estimate.
    duration: timelineDuration,
    voice: defaultVoice,
    energy,
    resolution: "1920x1080",
    aspectRatio: "16:9",
    subtitlesBurnedIn: false,
    scenes: timedScenes,
    cast,
    characters: Array.isArray(pkg.v1_characters) ? pkg.v1_characters : [],
    locations: Array.isArray(pkg.v1_locations) ? pkg.v1_locations : [],
    props: Array.isArray(pkg.v1_props) ? pkg.v1_props : [],
    productionData: {
      characters: Array.isArray(pkg.v1_characters) ? pkg.v1_characters : [],
      locations: Array.isArray(pkg.v1_locations) ? pkg.v1_locations : [],
      props: Array.isArray(pkg.v1_props) ? pkg.v1_props : [],
      scenes: sourceScenes,
      shotDirectives: Array.isArray(pkg.shot_directives) ? pkg.shot_directives : [],
      traitBlocks: Array.isArray(pkg.trait_blocks) ? pkg.trait_blocks : [],
      audioCues: Array.isArray(pkg.v1_audio_cues) ? pkg.v1_audio_cues : [],
      meta: pkg.v1_meta || {},
    },
    multiVoice: cast.length > 1,
    voicePlan: {
      engine: "VieNeu-TTS v3 Turbo 48kHz Studio",
      source: "STUDIO SCRIPT V1 speakers only",
      speakerCount: cast.length,
      narrationLines: scenes.filter((scene: any) => scene.kind === "narration").length,
      dialogueLines: scenes.filter((scene: any) => scene.kind === "dialogue").length,
      normalization: "YouTube Master -14 LUFS",
      ducking: "BGM/SFX duck dưới lời kể",
    },
  };
}

function isStudioScriptV1(script: string): boolean {
  // Accept both the canonical header and the Markdown form used by the
  // authoring template: "STUDIO SCRIPT V1" and "# STUDIO SCRIPT V1".
  return /^\s*(?:#+\s*)?STUDIO\s+SCRIPT\s+V1\b/im.test(script);
}

function inferContextualSfx(text: string, idx: number): string {
  const t = text.toLowerCase();
  if (/(pháo|nổ|somme|bắn|đạn|xóa cả khu vực)/.test(t)) return "artillery-boom";
  if (/(khí độc|ypres|mù)/.test(t)) return "gas-hiss";
  if (/(bệnh viện|pasewalk|hồi phục)/.test(t)) return "hospital-clock";
  if (/(quán bia|dap|đảng công nhân)/.test(t)) return "beer-hall-clink";
  if (/(huân chương|thập tự sắt)/.test(t)) return "medal-chime";
  return sfxList[idx % sfxList.length];
}

function dialoguePlan(script: string, defaultVoice: string) {
  const blocks: { name: string; text: string }[] = [];
  let current = "",
    buffer: string[] = [];
  const flush = () => {
    if (current && buffer.length) {
      const text = buffer.join(" ").trim();
      let chunk = "";
      for (const sentence of text.split(/(?<=[.!?…])\s+/)) {
        const next = (chunk + " " + sentence).trim();
        if (chunk && next.split(/\s+/).length > 22) {
          blocks.push({ name: current, text: chunk });
          chunk = sentence;
        } else chunk = next;
      }
      if (chunk) blocks.push({ name: current, text: chunk });
    }
    buffer = [];
  };
  const IGNORED_NAME_PREFIXES = [
    "tập", "cảnh", "hồi", "phần", "bước", "lưu ý", "chú ý", "lịch sử", "thời gian",
    "năm", "hết", "ghi chú", "hướng dẫn", "nhân vật", "bối cảnh", "phong cách",
    "ngôi kể", "dark comedy", "ước tính", "bài học", "nội dung", "yêu cầu",
    "trạm", "con phố", "cây cầu", "ngôi nhà", "đây là", "hãy", "không", "đoạn",
    "chính trị", "thời", "lưu", "đây", "ngôi", "dark", "hã", "hư", "hú", "iế", "hế", "bướ",
    "scene", "act", "chapter", "note", "prompt", "test", "haru (kể", "haru kể"
  ];

  for (const raw of script.split(/\n+/)) {
    const line = raw.trim().replace(/^[-*#_~`“”•\d.]+|[*#_~`“”]+$/g, "").trim();
    const m = line.match(/^([A-ZÀ-ỸĐ0-9][A-ZÀ-ỸĐ0-9 ._\-()]{1,42}):\s*(.*)$/i);
    if (m) {
      const rawSpeaker = m[1].trim();
      const cleanSpeaker = rawSpeaker.replace(/\(.*?\)/g, "").trim();
      const lowerClean = cleanSpeaker.toLowerCase();
      const isHeader = IGNORED_NAME_PREFIXES.some((p) => lowerClean.startsWith(p) || lowerClean === p);
      if (!isHeader && cleanSpeaker.length >= 2 && cleanSpeaker.length <= 32 && !/^\d+$/.test(cleanSpeaker)) {
        flush();
        current = cleanSpeaker;
        if (m[2].trim()) buffer.push(m[2].trim());
      }
    } else if (
      line &&
      !line.startsWith("[") &&
      !line.startsWith("---") &&
      !line.startsWith("**") &&
      !line.startsWith("##") &&
      current
    )
      buffer.push(line);
  }
  flush();
  const names = [...new Set(blocks.map((m) => m.name))];
  if (names.length < 2) return null;
  const vietnamese =
    defaultVoice.startsWith("vi-") || defaultVoice.startsWith("vieneu-");
  let fi = 0,
    mi = 0;
  const femaleVoices = vietnamese
    ? [
        "vieneu-Trúc Ly",
        "vieneu-Mai Anh",
        "vieneu-Thùy Dung",
        "vieneu-Ngọc Huyền",
        "vieneu-Mỹ Duyên",
        "vieneu-Gia Hân",
        "vieneu-Khánh Ngân",
        "vieneu-Hồng Nhung",
        "vieneu-Bích Ngọc",
        "vieneu-Cẩm Tú",
        "vieneu-Thảo Vy",
        "vieneu-Hải Yến",
      ]
    : ["en-US-AriaNeural", "en-GB-SoniaNeural"];
  const maleVoices = vietnamese
    ? [
        "vieneu-Thiện Minh",
        "vieneu-Hải Đăng",
        "vieneu-Quang Sơn",
        "vieneu-Minh Đức",
        "vieneu-Adam bựa",
        "vieneu-Phạm Tuyên",
        "vieneu-Thanh Bình",
        "vieneu-Thái Sơn",
        "vieneu-Đan Trường",
        "vieneu-Bảo Long",
        "vieneu-Quốc Bảo",
        "vieneu-Văn Khải",
        "vieneu-Hoàng Nam",
      ]
    : ["en-GB-RyanNeural", "en-US-GuyNeural", "en-US-ChristopherNeural"];
  const roleVoices: Record<string, string> = {
    narrator: "vieneu-Thiện Minh",
    hitler: "vieneu-Hải Đăng",
    soldier: "vieneu-Quốc Tuấn", // was Quang Sơn (Central) — Northern-only rule
    soldier1: "vieneu-Minh Đức",
    soldier2: "vieneu-Adam bựa",
    officer: "vieneu-Phạm Tuyên",
    doctor: "vieneu-Thanh Bình",
    dap: "vieneu-Thái Sơn",
    haru: "vieneu-Đức Trí",
    aiko: "vieneu-Trúc Ly",
    ong_chu: "vieneu-Mạnh Dũng",
    ban_ca: "vieneu-Thái Sơn",
  };
  const usedVoices = new Set<string>();
  const cast = names.map((name) => {
    const normalized = name.toLowerCase(),
      key = normalized
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z]/g, "");
    const female =
      !/(lính|sĩ quan|bác sĩ|hitler|người dẫn|thành viên|ông chủ|bán cá|haru)/.test(normalized) &&
      (femaleNames.has(key) || normalized.includes("aiko") || normalized.includes("cô"));
    const character = key.includes("haru")
      ? "haru"
      : key.includes("aiko")
        ? "aiko"
        : normalized.includes("ông chủ") || normalized.includes("chủ trạm")
          ? "ong_chu"
          : normalized.includes("bán cá")
            ? "ban_ca"
            : key.includes("trump")
              ? "trump"
              : key.includes("hitler")
                ? "hitler"
                : normalized.includes("dẫn")
                  ? "narrator"
                  : normalized.includes("bác sĩ")
                    ? "doctor"
                    : normalized.includes("sĩ quan")
                      ? "officer"
                      : normalized.includes("lính 1")
                        ? "soldier1"
                        : normalized.includes("lính 2")
                          ? "soldier2"
                          : normalized.includes("lính")
                            ? "soldier"
                            : normalized.includes("dap") || normalized.includes("đảng")
                              ? "dap"
                              : female
                                ? "female"
                                : "male";
    let voice =
      vietnamese && roleVoices[character]
        ? roleVoices[character]
        : female
          ? femaleVoices[fi++ % femaleVoices.length]
          : maleVoices[mi++ % maleVoices.length];
    if (usedVoices.has(voice)) {
      const pool = female ? femaleVoices : maleVoices;
      for (const candidate of pool) {
        if (!usedVoices.has(candidate)) {
          voice = candidate;
          break;
        }
      }
    }
    usedVoices.add(voice);
    const styles: { [key: string]: [string, string] } = {
      narrator: ["-4%", "+0Hz"],
      hitler: ["-3%", "-5Hz"],
      soldier: ["-2%", "+2Hz"],
      soldier1: ["-6%", "-3Hz"],
      soldier2: ["-5%", "-4Hz"],
      officer: ["-6%", "-6Hz"],
      doctor: ["-4%", "+1Hz"],
      dap: ["-3%", "-2Hz"],
    };
    const [rate, pitch] = styles[character] || ["-3%", "+0Hz"];
    return { name, voice, character, rate, pitch };
  });
  const byName = Object.fromEntries(cast.map((c) => [c.name, c]));
  const scenes = blocks.map((m, i) => {
    const c = byName[m.name];
    const text = m.text;
    const tLow = text.toLowerCase();
    const shot =
      tLow.includes("pháo kích") || tLow.includes("thông điệp")
        ? "pov"
        : tLow.includes("tuyệt vời") ||
            tLow.includes("spoiler") ||
            tLow.includes("vinh quang") ||
            tLow.includes("nhận ra")
          ? "reaction close-up"
          : tLow.includes("giáng sinh") || tLow.includes("tưởng tượng")
            ? "low angle"
            : tLow.includes("khổng lồ") || tLow.includes("mặt trận")
              ? "extreme wide"
              : i % 2 === 0
                ? "two-shot"
                : "over-shoulder";
    return {
      id: `dialogue_${String(i + 1).padStart(3, "0")}`,
      text,
      speaker: c.name,
      voice: c.voice,
      character: c.character,
      listener: cast[(cast.indexOf(c) + 1) % cast.length]?.character,
      emotion: ["curious", "serious", "intrigued", "excited"][i % 4],
      shot,
      duration: Number(
        Math.min(9.5, Math.max(2.6, text.split(/\s+/).length / 2.15)).toFixed(1),
      ),
      sfx: inferContextualSfx(text, i),
    };
  });
  return { cast, scenes };
}

function semanticChunks(script: string) {
  const sentences = script
      .split(/(?<=[.!?])\s+|\n+/)
      .map((s) => s.trim())
      .filter(Boolean),
    pieces: string[] = [];
  for (const sentence of sentences) {
    const words = sentence.split(/\s+/);
    if (words.length <= 11) pieces.push(sentence);
    else
      for (let i = 0; i < words.length; i += 9)
        pieces.push(words.slice(i, i + 9).join(" "));
  }
  const chunks: string[] = [];
  let current = "";
  for (const piece of pieces) {
    const combined = (current + " " + piece).trim();
    if (current && combined.split(/\s+/).length > 11) {
      chunks.push(current);
      current = piece;
    } else current = combined;
  }
  if (current) chunks.push(current);
  while (chunks.length > 110) {
    let best = 0,
      bestWords = Infinity;
    for (let i = 0; i < chunks.length - 1; i++) {
      const n = (chunks[i] + " " + chunks[i + 1]).split(/\s+/).length;
      if (n < bestWords) {
        best = i;
        bestWords = n;
      }
    }
    chunks.splice(best, 2, chunks[best] + " " + chunks[best + 1]);
  }
  return chunks;
}

export async function POST(request: Request) {
  try {
    const b = (await request.json()) as {
      script?: string;
      voice?: string;
      energy?: string;
      multiVoice?: boolean;
    };
    const script = (b.script || "").trim();
    if (script.length < 10)
      return NextResponse.json({ error: "Kịch bản quá ngắn" }, { status: 400 });
    if (isStudioScriptV1(script)) {
      const productionBackend = process.env.PRODUCTION_BACKEND_URL || "http://127.0.0.1:8788";
      const response = await fetch(`${productionBackend}/api/production/analyze`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ script }),
        signal: AbortSignal.timeout(30000),
        cache: "no-store",
      });
      const analysis = await response.json();
      if (!response.ok) {
        return NextResponse.json({ error: analysis?.error || "STUDIO SCRIPT V1 không hợp lệ", details: analysis }, { status: response.status });
      }
      return NextResponse.json(adaptStudioV1Plan(analysis, b.voice || "vieneu-Thiện Minh", b.energy));
    }
    try {
      const backend = process.env.RENDER_BACKEND_URL || "http://127.0.0.1:8787";
      const response = await fetch(`${backend}/api/story-world`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(b),
      });
      if (response.ok) return NextResponse.json(await response.json());
    } catch {
      // Backend unavailable: retain the lightweight local planner below.
    }
    const dialogue =
      b.multiVoice !== false
        ? dialoguePlan(script, b.voice || "vieneu-Thiện Minh")
        : null;
    const chunks = semanticChunks(script);
    const scenes =
      dialogue?.scenes ||
      chunks.map((text, i) => ({
        id: `scene_${String(i + 1).padStart(3, "0")}`,
        text,
        emotion:
          emotions[
            Math.min(4, Math.floor(i / Math.max(1, chunks.length / 5)))
          ],
        shot: shots[i % shots.length],
        duration: Number(
          Math.min(5.2, Math.max(2.2, text.split(/\s+/).length / 2.55)).toFixed(
            1,
          ),
        ),
        sfx: inferContextualSfx(text, i),
      }));
    return NextResponse.json({
      title: scenes[0]?.text.slice(0, 42),
      duration: Number(scenes.reduce((n, s) => n + s.duration, 0).toFixed(1)),
      voice: b.voice || "vieneu-Thiện Minh",
      energy: b.energy,
      resolution: "1920x1080",
      aspectRatio: "16:9",
      subtitlesBurnedIn: false,
      scenes,
      cast: dialogue?.cast || [],
      multiVoice: Boolean(dialogue),
      voicePlan: {
        engine: "VieNeu-TTS v3 Turbo 48kHz Studio",
        clarity: "EQ speech + paralinguistic emotion tags ([thở dài], [cười], [hắng giọng])",
        normalization: "YouTube Master -15.2 LUFS",
        ducking: "Multi-track Foley SFX + BGM tự hạ khi có thoại",
      },
    });
  } catch {
    return NextResponse.json({ error: "Dữ liệu không hợp lệ" }, { status: 400 });
  }
}
