<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, shallowRef, nextTick } from 'vue';
import {
  Power,
  Upload,
  Download,
  Box,
  ChevronDown,
  Play,
  Pause,
  Repeat2,
  StepForward,
  StepBack,
  RotateCcw,
  ZoomIn,
  ZoomOut,
  Maximize,
  Grid2X2,
  Layers,
  ChartNoAxesColumn,
  Link2,
  X,
  LoaderCircle,
  Image as ImageIcon,
  ScanLine,
} from 'lucide-vue-next';
import { Stage, load38, urlFor } from './runtime';
import {
  defaults,
  request,
  formOf,
  exportBundle,
  size,
  dimensions,
  sheets,
  saving,
  type Bundle,
  type Recipe,
  type Stats,
} from './api';
import Operations from './Operations.vue';

const original = shallowRef<Bundle>(),
  result = shallowRef<Bundle>();
const left = ref<HTMLCanvasElement>(),
  right = ref<HTMLCanvasElement>(),
  picker = ref<HTMLInputElement>();
const recipe = ref<Recipe>({ ...defaults });
try {
  const saved = localStorage.getItem('spine-recipe');
  if (saved) recipe.value = JSON.parse(saved);
} catch {}
const before = computed(() => original.value?.stats),
  after = computed(() => result.value?.stats);
const filename = computed(() => Object.keys(original.value?.files ?? {}).find((n) => n.endsWith('.json')));
const dirty = computed(
  () =>
    !result.value ||
    Object.keys(defaults).some(
      (k) => recipe.value[k as keyof Recipe] !== result.value!.recipe[k as keyof Recipe],
    ),
);
const busy = ref(''),
  error = ref(''),
  dragging = ref(false),
  metadata = ref(false),
  menu = ref(false);
const clip = ref(''),
  playing = ref(false),
  loop = ref(true),
  speed = ref(1),
  time = ref(0);
const animation = computed(() => before.value?.animations[clip.value]);
const duration = computed(() => animation.value?.duration ?? 0);
const event = computed(() =>
  animation.value?.events.find((e) => time.value >= e.time && time.value < e.time + 0.35),
);
const cam = ref({ zoom: 1, x: 0, y: 0 }),
  equal = ref(false),
  background = ref(0);
const atlasMode = ref(false),
  page = ref(0),
  images = ref<string[]>([]);
let stages: Stage[] = [];
let framing: Stats['bounds'] | undefined;
let raf = 0,
  last = 0,
  invalid = true;
const frame = 1 / 30;
function reset() {
  cam.value = { zoom: 1, x: 0, y: 0 };
  invalid = true;
}
function zoom(by: number) {
  cam.value.zoom = Math.max(0.15, Math.min(10, cam.value.zoom * by));
  invalid = true;
}
function pan(e: PointerEvent) {
  if ((e.target as HTMLElement).hasPointerCapture(e.pointerId)) {
    cam.value.x += e.movementX;
    cam.value.y += e.movementY;
    invalid = true;
  }
}
function seek(t: number) {
  time.value = Math.max(0, Math.min(duration.value, t));
  invalid = true;
}
function step(dir: number) {
  playing.value = false;
  seek(time.value + dir * frame);
}
function toggle() {
  if (time.value >= duration.value) seek(0);
  playing.value = !playing.value;
}
function switchClip() {
  if (atlasMode.value) viewAtlas();
  seek(0);
  playing.value = true;
}
function draw(now: number) {
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (playing.value && duration.value) {
    let t = time.value + dt * speed.value;
    if (t > duration.value) {
      if (loop.value) t %= duration.value;
      else playing.value = false;
    }
    seek(t);
  }
  if (invalid && before.value && after.value && !atlasMode.value) {
    invalid = false;
    try {
      for (const stage of stages) stage.pose(clip.value, time.value);
      if (!framing) {
        const bounds = stages[0].bounds();
        framing =
          Number.isFinite(bounds.width) && bounds.width > 0 && bounds.height > 0
            ? bounds
            : before.value.bounds;
      }
      const base = framing;
      const view = left.value!.parentElement!;
      const fit = Math.min(
        (view.clientWidth * 0.93) / (base.width || 900),
        (view.clientHeight - 80) / (base.height || 500),
      );
      const r = result.value!.recipe;
      stages.forEach((stage, i) => {
        const ratio = i && equal.value && r.resize && r.mode === 'asset' ? r.percent / 100 : 1;
        stage.draw(
          cam.value,
          fit / ratio,
          (base.x + base.width / 2) * ratio,
          (base.y + base.height / 2) * ratio,
        );
      });
    } catch (e) {
      playing.value = false;
      error.value = String(e);
    }
  }
  raf = requestAnimationFrame(draw);
}
function updateImages() {
  images.value.forEach((s) => URL.revokeObjectURL(s));
  images.value = atlasMode.value
    ? [original.value!, result.value!].map((b) => urlFor(b.files[b.stats.textures[page.value].name]))
    : [];
  invalid = true;
}
function viewAtlas() {
  atlasMode.value = !atlasMode.value;
  page.value = 0;
  updateImages();
  if (atlasMode.value) playing.value = false;
}
async function install(bundle: Bundle, fresh = false) {
  const a = await load38(bundle.files);
  const b = fresh
    ? await load38(bundle.files).catch((e) => {
        a.dispose();
        throw e;
      })
    : a;
  if (fresh) {
    stages[0].set(a);
    framing = undefined;
    original.value = bundle;
    const names = Object.keys(bundle.stats.animations);
    clip.value = names.includes('attack_breath') ? 'attack_breath' : names[0] || '';
    playing.value = false;
    reset();
    page.value = 0;
  }
  stages[1].set(b);
  result.value = bundle;
  if (fresh) {
    await nextTick();
    seek(clip.value === 'attack_breath' ? 1 : 0);
  }
  updateImages();
  error.value = bundle.warnings.join(' · ');
  invalid = true;
}
async function process() {
  const current = JSON.parse(JSON.stringify(recipe.value));
  const out =
    current.resize || current.pixel
      ? await request(formOf(original.value!.files), current)
      : { ...original.value!, recipe: current };
  await install(out);
  try {
    localStorage.setItem('spine-recipe', JSON.stringify(out.recipe));
  } catch {}
}
async function task(label: string, fn: () => Promise<void>) {
  if (busy.value || stopped.value) return;
  busy.value = label;
  error.value = '';
  menu.value = false;
  try {
    await fn();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = '';
  }
}
const stopped = ref(false);
function shutdown() {
  if (busy.value || stopped.value) return;
  if (!window.confirm('确认关闭工作台？所有页面将停止处理资源。仅关闭当前标签页会保留后台服务。')) return;
  task('正在关闭', async () => {
    const res = await fetch('/api/shutdown', { method: 'POST', headers: { 'X-Workbench': '1' } });
    const reply = await res.json();
    if (!res.ok || !reply.stopping) throw Error(reply.error || '关闭失败，请运行 status.bat 查看状态');
    playing.value = false;
    stopped.value = true;
  });
}
function load(files?: FileList) {
  if (files && !files.length) return;
  const list = Array.from(files ?? []);
  task('载入资产', async () => {
    let form;
    if (files) {
      form = new FormData();
      for (const f of list) form.append('files', f);
    }
    const src = await request(form);
    await install(src, true);
    if (recipe.value.resize || recipe.value.pixel) {
      busy.value = '正在处理';
      await process();
    } else {
      result.value = { ...src, recipe: { ...recipe.value } };
    }
  });
}
function onDrop(e: DragEvent) {
  dragging.value = false;
  if (e.dataTransfer?.files.length) load(e.dataTransfer.files);
}
function key(e: KeyboardEvent) {
  if (stopped.value || (e.target as HTMLElement)?.matches('input,select,button')) return;
  if (e.code === 'Space') {
    e.preventDefault();
    toggle();
  }
  if (e.code === 'ArrowLeft' || e.code === 'ArrowRight') {
    e.preventDefault();
    step(e.code === 'ArrowLeft' ? -1 : 1);
  }
}
const observer = new ResizeObserver(() => (invalid = true));
onMounted(() => {
  try {
    stages = [new Stage(left.value!), new Stage(right.value!)];
  } catch {
    error.value = '无法启动 WebGL，请开启浏览器硬件加速';
    return;
  }
  observer.observe(left.value!.parentElement!);
  window.addEventListener('keydown', key);
  raf = requestAnimationFrame(draw);
  load();
});
onBeforeUnmount(() => {
  cancelAnimationFrame(raf);
  stages.forEach((s) => s.destroy());
  observer.disconnect();
  window.removeEventListener('keydown', key);
  images.value.forEach((s) => URL.revokeObjectURL(s));
});
function metrics(s: Stats) {
  return [
    dimensions(s),
    sheets(s),
    size(s.bytes.png),
    size(s.bytes.json),
    size(s.bytes.atlas),
    size(s.bytes.total),
    size(s.rgba8888Bytes),
    s.paletteSize?.toLocaleString() ?? '—',
  ];
}
const labels = ['角色尺寸', '图集尺寸', 'PNG', 'JSON', 'Atlas', '资源总计', '纹理显存', '有效 RGB'];
const outputLabel = computed(() => {
  const r = result.value?.recipe;
  return r
    ? [
        r.resize ? r.percent + '% ' + r.mode : '',
        r.pixel ? [r.block + ' px', r.colors ? r.colors + ' 色' : '原色', r.output].join(' · ') : '',
      ]
        .filter(Boolean)
        .join(' + ') || '未处理'
    : '';
});
</script>

<template>
  <div
    class="shell"
    @dragover.prevent="dragging = true"
    @dragleave="!$event.relatedTarget && (dragging = false)"
    @drop.prevent="onDrop"
    @click="menu = false"
  >
    <div v-if="stopped" class="shutdown-notice">
      <Power /><strong>工作台已收到关闭请求</strong>
      <span>可以关闭此页面。再次使用时，请双击 start.bat。</span>
      <button v-if="result" class="border" @click="exportBundle(result,metadata)"><Download />导出当前 ZIP</button>
    </div>
    <header class="row">
      <div class="brand row">
        <svg width="32" height="34" viewBox="0 0 32 34" fill="none">
          <path d="M16 1 31 9 16 17 1 9Z" fill="#ffad60" />
          <path d="m1 13 15 8 15-8v5l-15 8-15-8Z" fill="#ff823e" />
          <path d="m1 22 15 8 15-8v4l-15 8-15-8Z" fill="#dc5933" /></svg
        >Spine Factory
      </div>
      <span class="vline" /><span class="sub">资产工作台</span>
      <span class="grow" />
      <button class="plain" id="shutdown" :disabled="!!busy" @click="shutdown"><Power />关闭工作台</button>
      <button class="plain" id="sample" :disabled="!!busy" @click="load()"><Box />加载示例</button>
      <input
        ref="picker"
        id="files"
        hidden
        type="file"
        accept=".json,.atlas,.png"
        multiple
        @change="
          load(picker!.files!);
          picker!.value = '';
        "
      />
      <button id="import" class="border" :disabled="!!busy" @click="picker!.click()">
        <Upload />导入资产
      </button>
      <div class="export row" @click.stop>
        <button
          id="export"
          :disabled="!!busy || !result"
          @click="
            exportBundle(result!, metadata);
            menu = false;
          "
        >
          <Download />导出 ZIP
        </button>
        <button title="导出选项" @click="menu = !menu"><ChevronDown /></button>
        <div class="popover" v-if="menu">
          <label class="row"><input type="checkbox" v-model="metadata" />附带统计和配方 JSON</label>
        </div>
      </div>
    </header>
    <main>
      <div class="workspace">
        <div class="panel preview">
          <div class="row tools">
            <Layers class="accent" /><strong>{{ filename || '拖入 Spine 三件套' }}</strong
            ><span v-if="before" class="tag">{{ before.version }}</span>
            <span class="grow" />
            <div class="seg">
              <button
                id="actual"
                :class="{ on: !equal && !atlasMode }"
                @click="
                  equal = false;
                  if (atlasMode) viewAtlas();
                  invalid = true;
                "
              >
                实际尺寸</button
              ><button
                id="equal"
                :class="{ on: equal && !atlasMode }"
                @click="
                  equal = true;
                  if (atlasMode) viewAtlas();
                  invalid = true;
                "
              >
                等大显示
              </button>
            </div>
            <button id="atlas" :class="{ accent: atlasMode }" :disabled="!result" @click="viewAtlas">
              <ImageIcon />图集
            </button>
            <span class="vline"></span>
            <button title="切换背景" @click="background = (background + 1) % 3"><Grid2X2 /></button>
            <button title="缩小" @click="zoom(1 / 1.2)"><ZoomOut /></button>
            <button @click="reset" title="重置视角">{{ Math.round(cam.zoom * 100) }}%</button
            ><button title="放大" @click="zoom(1.2)"><ZoomIn /></button
            ><button title="适合窗口" @click="reset"><Maximize /></button>
          </div>
          <div
            class="panes"
            :class="'bg' + background"
            @wheel.prevent="zoom($event.deltaY < 0 ? 1.12 : 1 / 1.12)"
          >
            <div
              class="pane"
              v-for="(s, i) of [before, after]"
              :key="i"
              @pointerdown="($event.currentTarget as HTMLElement).setPointerCapture($event.pointerId)"
              @pointermove="pan"
            >
              <canvas
                :ref="
                  (el) => {
                    if (i) right = el as HTMLCanvasElement;
                    else left = el as HTMLCanvasElement;
                  }
                "
                v-show="!atlasMode"
              />
              <img
                v-if="atlasMode"
                :src="images[i]"
                draggable="false"
                :style="{ transform: 'translate(' + cam.x + 'px,' + cam.y + 'px) scale(' + cam.zoom + ')' }"
              />
              <div class="caption row">
                <b :class="{ teal: i }">{{ i ? 'B' : 'A' }}</b>{{ i ? '处理结果' : '原始资产'
                }}<small v-if="i">{{ outputLabel }}</small>
              </div>
              <div class="foot" v-if="s">
                {{ atlasMode ? s.textures[page].name : dimensions(s)
                }}<span
                  >{{ s.textures[page].width }} × {{ s.textures[page].height }}
                  <small>{{ atlasMode ? size(s.textures[page].bytes) : 'PNG' }}</small></span
                >
              </div>
            </div>
            <div v-if="busy" class="loading row"><LoaderCircle class="spin" />{{ busy }}…</div>
          </div>
          <div v-if="atlasMode" class="row player">
            <ImageIcon />图集页<select v-model="page" @change="updateImages">
              <option v-for="(t, i) of before?.textures" :value="i">{{ t.name }}</option>
            </select>
            <small>滚轮缩放 · 拖动平移</small>
          </div>
          <div class="player" v-else>
            <div class="row controls">
              <select id="clip" v-model="clip" @change="switchClip">
                <option v-for="(a, n) of before?.animations" :value="n">{{ n }}　{{ a.duration }}s</option>
              </select>
              <button id="restart" title="重播" @click="switchClip"><RotateCcw /></button>
              <button id="prev" title="上一帧" @click="step(-1)"><StepBack /></button>
              <button class="play" id="play" title="播放 / 暂停" @click="toggle">
                <Pause v-if="playing" fill="currentColor" /><Play v-else fill="currentColor" />
              </button>
              <button id="next" title="下一帧" @click="step(1)"><StepForward /></button>
              <button id="loop" title="循环" :class="{ accent: loop }" @click="loop = !loop">
                <Repeat2 />
              </button>
              <select id="speed" v-model="speed">
                <option v-for="v of [0.25, 0.5, 1, 2]" :value="v">{{ v }}×</option>
              </select>
              <small class="live">{{ event?.name }}</small>
              <span class="grow" /><small class="sync row"><Link2 />同步</small
              ><span class="clock"
                >{{ time.toFixed(2) }} <small>/ {{ duration.toFixed(2) }} s</small></span
              >
            </div>
            <div class="timeline">
              <input
                id="timeline"
                type="range"
                min="0"
                step="any"
                :max="duration"
                :value="time"
                @input="
                  playing = false;
                  seek(+($event.target as HTMLInputElement).value);
                "
                :style="{ '--progress': (time / (duration || 1)) * 100 + '%' }"
              />
              <button
                v-for="e of animation?.events"
                :title="e.name + ' · ' + e.time + 's'"
                :style="{ left: (e.time / (duration || 1)) * 100 + '%' }"
                @click="
                  playing = false;
                  seek(e.time);
                "
              ></button>
            </div>
          </div>
        </div>
        <div v-if="before && after" class="panel stats">
          <div class="row heading">
            <ChartNoAxesColumn />资源对比<span class="grow" /><small>资源节省</small
            ><b class="mint">{{ saving(before.bytes.total, after.bytes.total) }}</b
            ><span class="vline" /><small>显存节省</small
            ><b class="mint">{{ saving(before.rgba8888Bytes, after.rgba8888Bytes) }}</b>
          </div>
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>版本</th>
                  <th v-for="name of labels">{{ name }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(s, i) of [before, after]">
                  <td><span class="dot" :class="{ green: i }"></span>{{ i ? '处理后' : '原始' }}</td>
                  <td v-for="v in metrics(s)">{{ v }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="inspector row">
            <ScanLine />
            <span
              v-for="(label, k) in {
                bones: '骨骼',
                slots: 'Slot',
                attachments: '附件',
                meshes: 'Mesh',
                ik: 'IK',
                animations: '动画',
                regions: '区域',
              }"
              >{{ label }} <b>{{ before.counts[k] }}</b></span
            ><span
              >图集利用率
              <b
                >{{ (before.utilization * 100).toFixed(1) }}% → {{ (after.utilization * 100).toFixed(1) }}%</b
              ></span
            >
          </div>
          <details>
            <summary>动画与事件 · {{ before.counts.animations }} 段</summary>
            <div class="events" v-for="(a, k) in before.animations">
              <button
                @click="
                  clip = String(k);
                  switchClip();
                "
              >
                {{ k }}</button>{{ a.duration }} s
              <button
                v-for="e in a.events"
                @click="
                  clip = String(k);
                  if (atlasMode) viewAtlas();
                  playing = false;
                  seek(e.time);
                "
              >
                {{ e.name }} · {{ e.time }}s
              </button>
            </div>
          </details>
        </div>
      </div>
      <Operations
        v-model="recipe"
        :busy="busy"
        :dirty="dirty"
        @error="error = $event"
        @apply="original ? task('正在处理', process) : load()"
      />
    </main>
    <footer class="row">
      <span class="dot green"></span>本地运行 <span class="vline"></span>Spine 3.8.x <span class="grow"></span
      >{{ dirty ? '参数已修改，导出仍使用当前预览' : '拖入 JSON、Atlas 和全部 PNG 文件'
      }}<span class="vline" />步进 1/30 s
    </footer>
    <div class="error row" v-if="error">
      {{ error }}<button @click="error = ''"><X /></button>
    </div>
    <div v-if="dragging" class="drop"><Upload />松开以导入 Spine JSON、Atlas 和 PNG</div>
  </div>
</template>
