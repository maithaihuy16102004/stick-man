import fs from 'node:fs';
import path from 'node:path';
import {chromium} from 'playwright-core';

const root = path.resolve(import.meta.dirname, '..');
const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const base = process.argv[2] || 'http://127.0.0.1:8790';
const resumeEpisode = process.argv[3] || '';
const scenario = (process.argv[4] || 'iceland').toLowerCase();
const runMode = (process.argv[5] || 'preview').toLowerCase();
const browser = await chromium.launch({headless: true, executablePath: chrome});
const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
const jobRequests = [];
const jobResponses = [];
page.on('request', request => {
  if (request.url().endsWith('/api/v1/jobs') && request.method() === 'POST') {
    jobRequests.push(request.postDataJSON());
  }
});
page.on('response', async response => {
  if (response.url().endsWith('/api/v1/jobs') && response.request().method() === 'POST') {
    try { jobResponses.push(await response.json()); } catch {}
  }
});
try {
  await page.goto(base, {waitUntil: 'networkidle'});
  let name = '';
  let episodeId = resumeEpisode;
  if (!resumeEpisode) {
    await page.getByRole('button', {name: 'Tạo project'}).first().click();
    const scenarioLabel = {japan: 'Japan', iceland: 'Iceland', chile: 'Chile', indonesia: 'Indonesia', norway: 'Norway', newzealand: 'New Zealand'}[scenario] || scenario;
    name = `AI Acceptance ${scenarioLabel} ${Date.now()}`;
    await page.getByLabel('TÊN PROJECT').fill(name);
    await page.getByRole('button', {name: 'Tạo project', exact: true}).last().click();
    await page.locator('.workspace-head').waitFor({state: 'visible'});
    episodeId = (await page.locator('.workspace-head span').first().textContent()).trim();
    const scripts = {
      iceland: `EPISODE_ID: ${episodeId}
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:06
VOICE: Iceland nằm trên ranh giới hai mảng kiến tạo, nơi lửa và băng cùng tạo nên một hòn đảo đặc biệt.
HÌNH ẢNH: Quả Đất vệ tinh xoay về Bắc Đại Tây Dương, bay tới Iceland; đường bờ được truy vết và ảnh tư liệu núi lửa xuất hiện.
CHARACTERS:
POPUP: LỬA VÀ BĂNG
SFX: whoosh
MOTION RULE: reveal, fly_to, boundary_reveal, highlight
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:06–00:12
VOICE: Năng lượng địa nhiệt sưởi ấm thành phố và biến sức nóng dưới lòng đất thành điện năng cho người dân.
HÌNH ẢNH: Camera chuyển từ bản đồ sang ảnh nhà máy địa nhiệt có nguồn, sau đó hiện callout dữ liệu và marker Reykjavík.
CHARACTERS:
POPUP: NĂNG LƯỢNG ĐỊA NHIỆT
SFX: pop
MOTION RULE: photo_reveal, marker, data_callout, hold
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage
`,
      japan: `EPISODE_ID: ${episodeId}
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:06
VOICE: Nhật Bản là một chuỗi đảo nằm trên Vành đai lửa Thái Bình Dương, nơi địa hình núi lửa định hình cả đất nước.
HÌNH ẢNH: Quả Đất vệ tinh xoay về Tây Thái Bình Dương rồi bay tới Nhật Bản; ảnh núi Phú Sĩ có nguồn xuất hiện sau đường bờ.
CHARACTERS:
POPUP: VÀNH ĐAI LỬA
SFX: whoosh
MOTION RULE: reveal, fly_to, boundary_reveal, photo_reveal
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:06–00:12
VOICE: Từ Tokyo, mạng lưới Shinkansen nối các đô thị bằng những chuyến tàu nhanh, chính xác và nổi tiếng trên thế giới.
HÌNH ẢNH: Camera đẩy vào Tokyo, hiện ảnh tàu Shinkansen có nguồn rồi chuyển sang callout tên thành phố trên bản đồ vệ tinh.
CHARACTERS:
POPUP: SHINKANSEN
SFX: pop
MOTION RULE: push_in, photo_reveal, marker, data_callout
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage
`,
      chile: `EPISODE_ID: ${episodeId}
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: Chile kéo dài như một dải đất hẹp giữa dãy Andes và Thái Bình Dương, với chiều dài hơn bốn nghìn ba trăm ki-lô-mét.
HÌNH ẢNH: Quả Đất vệ tinh chỉ xuất hiện rất ngắn rồi bay tới Nam Mỹ. Biên giới Chile được truy vết từ bắc xuống nam, lãnh thổ hiện màu cờ nhẹ và số 4.300 km đếm lên.
CHARACTERS:
POPUP: DẢI ĐẤT 4.300 KM
SFX: whoosh
MOTION RULE: fly_to, boundary_reveal, flag_territory, data_callout
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:10
VOICE: Ở phía bắc, sa mạc Atacama thuộc nhóm nơi khô hạn nhất Trái Đất, nhưng lại là địa điểm quan sát bầu trời nổi tiếng.
HÌNH ẢNH: Camera trượt lên miền bắc Chile. Marker Atacama mọc lên sau đường biên, ảnh tư liệu sa mạc có nguồn lướt vào theo mặt nạ rồi rời đi.
CHARACTERS:
POPUP: ATACAMA
SFX: pop
MOTION RULE: pan, marker, photo_reveal, highlight
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:10–00:15
VOICE: Còn ở cực nam, Patagonia mở ra những vịnh hẹp, sông băng và tuyến hàng hải quanh mũi Horn.
HÌNH ẢNH: Bản đồ vệ tinh di chuyển xuống phía nam, marker Patagonia và mũi Horn xuất hiện lệch nhịp; kết thúc bằng toàn cảnh Chile trên nền vệ tinh.
CHARACTERS:
POPUP: PATAGONIA
SFX: none
MOTION RULE: pan, marker, marker, pull_back, hold
CAMERA RULE: top_down_dolly
SCENE TYPE: map_studio_stage
`,
      indonesia: `EPISODE_ID: ${episodeId}
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: Indonesia trải dài hơn năm nghìn ki-lô-mét từ tây sang đông, băng qua một vùng biển rộng lớn quanh đường xích đạo.
HÌNH ẢNH: Quả Đất vệ tinh xuất hiện rất ngắn rồi bay tới Đông Nam Á. Biên giới Indonesia tự vẽ, hai đầu cực tây và cực đông bật sáng, đường đo chạy ngang quần đảo và số 5.000 km tăng dần.
CHARACTERS:
POPUP: QUẦN ĐẢO KHỔNG LỒ
SFX: whoosh
MOTION RULE: fly_to, boundary_reveal, geographic_measurement, data_callout
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:10
VOICE: Hàng nghìn hòn đảo tạo nên những trung tâm dân cư cách xa nhau, với Jakarta nằm ở phía tây của quần đảo.
HÌNH ẢNH: Camera pan có chủ đích dọc quần đảo. Marker Jakarta xuất hiện trước, sau đó ảnh tư liệu đô thị có nguồn mở theo mask và liên kết với marker bằng tracking callout.
CHARACTERS:
POPUP: JAKARTA
SFX: pop
MOTION RULE: pan, marker, tracking_label, photo_reveal
CAMERA RULE: top_down_dolly
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:10–00:15
VOICE: Vị trí trên Vành đai lửa Thái Bình Dương khiến núi lửa trở thành một phần quan trọng của địa lý Indonesia.
HÌNH ẢNH: Ảnh tư liệu chuyển trở lại bản đồ bằng match cut. Các điểm núi lửa xuất hiện lệch nhịp, headline kết luận bật theo từng từ rồi camera pull back.
CHARACTERS:
POPUP: VÀNH ĐAI LỬA
SFX: impact
MOTION RULE: match_cut, marker, marker, kinetic_headline, pull_back
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage
`,
      norway: `EPISODE_ID: ${episodeId}
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:05
VOICE: Na Uy kéo dài dọc rìa bắc châu Âu, từ biển Bắc tới vùng Bắc Cực với hình dáng hẹp và rất dài.
HÌNH ẢNH: Quả Đất vệ tinh chỉ định hướng trong chốc lát rồi lao đúng tới Scandinavia. Biên giới Na Uy tự vẽ, lãnh thổ nhận màu cờ nhẹ và đường đo bắc nam xuất hiện theo nhịp lời kể.
CHARACTERS:
POPUP: DẢI ĐẤT PHƯƠNG BẮC
SFX: whoosh
MOTION RULE: fly_to, boundary_reveal, flag_territory, geographic_measurement
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:05–00:10
VOICE: Những vịnh hẹp khoét sâu vào đất liền tạo nên cảnh quan đặc trưng, trong đó Geirangerfjord nổi tiếng trên toàn thế giới.
HÌNH ẢNH: Camera pan có chủ đích tới Geirangerfjord. Marker xuất hiện trước; ảnh tư liệu có nguồn mở rộng trực tiếp từ marker thành toàn màn hình bằng iris mask, giữ đủ lâu để quan sát.
CHARACTERS:
POPUP: GEIRANGERFJORD
SFX: pop
MOTION RULE: pan, marker, photo_reveal, tracking_label
CAMERA RULE: top_down_dolly
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:10–00:15
VOICE: Từ các vịnh hẹp, hình ảnh quay lại bản đồ và kết thúc tại Oslo, thủ đô nằm ở phía nam đất nước.
HÌNH ẢNH: Ảnh trở về bản đồ bằng match cut. Marker Oslo bật sáng, headline kết luận chạy theo từ và camera lùi nhẹ để thấy trọn Na Uy.
CHARACTERS:
POPUP: OSLO
SFX: impact
MOTION RULE: match_cut, marker, kinetic_headline, pull_back
CAMERA RULE: slow_push_in
SCENE TYPE: map_studio_stage
`,
      newzealand: `EPISODE_ID: ${episodeId}
FORMAT: 9:16
FPS: 30
SCENE_TYPE: map_studio_stage

## SHOT 01 — 00:00–00:04
VOICE: New Zealand biệt lập giữa Nam Thái Bình Dương, gồm hai đảo chính kéo dài.
HÌNH ẢNH: Earth view định hướng thật ngắn rồi match cut xuống vệ tinh. Biên giới, màu cờ và headline phối hợp thành một identity reveal; hai đảo được nhấn lệch nhịp, không zoom lặp.
CHARACTERS:
POPUP: QUỐC ĐẢO PHƯƠNG NAM
SFX: whoosh
MOTION RULE: fly_to, boundary_reveal, flag_territory, kinetic_headline
CAMERA RULE: wide_reveal
SCENE TYPE: map_studio_stage

## SHOT 02 — 00:04–00:08
VOICE: Đảo Nam có dãy Southern Alps và Aoraki, đỉnh cao nhất đất nước.
HÌNH ẢNH: Camera trượt dọc đảo Nam theo marker. Connector dẫn vào ảnh Aoraki có nguồn; ảnh mở rộng theo hướng chuyển động rồi trả về map bằng match cut.
CHARACTERS:
POPUP: AORAKI
SFX: pop
MOTION RULE: pan, marker, tracking_label, photo_reveal
CAMERA RULE: top_down_dolly
SCENE TYPE: map_studio_stage

## SHOT 03 — 00:08–00:12
VOICE: Auckland là đô thị lớn nhất, nằm giữa hai bến cảng tự nhiên.
HÌNH ẢNH: Bố cục đổi sang city evidence. Marker Auckland ping mượt, ảnh skyline có nguồn chiếm khung theo object-driven transition; headline và âm thanh kết thúc đồng nhịp.
CHARACTERS:
POPUP: AUCKLAND
SFX: impact
MOTION RULE: marker, photo_reveal, kinetic_headline, hold
CAMERA RULE: reaction_close_up
SCENE TYPE: map_studio_stage
`,
    };
    const script = scripts[scenario];
    if (!script) throw new Error(`Unknown scenario: ${scenario}`);
    const editor = page.locator('.monaco-editor').first();
    await editor.click();
    await page.keyboard.press('Control+A');
    await page.keyboard.insertText(script);
  } else {
    await page.getByRole('button', {name: 'Script Studio'}).click();
    await page.locator('.project-select select').selectOption(resumeEpisode);
    await page.waitForTimeout(500);
    name = (await page.locator('.project-select select option:checked').textContent())?.trim() || resumeEpisode;
  }
  const buttonName = runMode === 'production' ? 'Generate Video' : 'Generate AI Preview';
  const expectedKind = runMode === 'production' ? 'AI_PRODUCTION' : 'AI_PRODUCTION_PREVIEW';
  await page.getByRole('button', {name: buttonName, exact: true}).first().click();
  const requestDeadline = Date.now() + 15000;
  while (!jobRequests.length && Date.now() < requestDeadline) await page.waitForTimeout(100);
  if (!jobRequests.length) throw new Error('Generate AI Preview did not submit /api/v1/jobs');
  if (jobRequests.at(-1)?.kind !== expectedKind) {
    throw new Error(`Frontend submitted wrong job kind: ${JSON.stringify(jobRequests.at(-1))}`);
  }
  while (!jobResponses.length && Date.now() < requestDeadline) await page.waitForTimeout(100);
  const submittedJobId = jobResponses.at(-1)?.id;
  if (!submittedJobId) throw new Error('Frontend POST did not return a job id');
  await page.locator('.job-summary').waitFor({state: 'visible'});
  const deadline = Date.now() + 15 * 60 * 1000;
  let status = '';
  let authoritativeJob = null;
  while (Date.now() < deadline) {
    const response = await page.request.get(`${base}/api/v1/jobs`);
    const body = await response.json();
    authoritativeJob = body.items.find(item => item.id === submittedJobId) || null;
    status = authoritativeJob?.status || '';
    if (['SUCCESS', 'FAILED', 'BLOCKED', 'CANCELLED', 'INTERRUPTED'].includes(status)) break;
    await page.waitForTimeout(1000);
  }
  if (status === 'SUCCESS') {
    await page.locator('video.output-video').waitFor({state: 'visible', timeout: 10000}).catch(() => {});
  }
  const result = {
    episode_id: episodeId,
    project_name: name,
    frontend_url: base,
    submitted_jobs: jobRequests,
    submitted_job_id: submittedJobId,
    status,
    stage: authoritativeJob?.stage || '',
    message: authoritativeJob?.message || '',
    output_visible: await page.locator('video.output-video').count() > 0,
  };
  const target = path.join(root, 'output', 'frontend_ai_acceptance.json');
  fs.writeFileSync(target, JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));
  if (status !== 'SUCCESS') process.exitCode = 1;
} finally {
  await browser.close();
}
