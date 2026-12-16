<script setup lang="ts">
import { ref, computed } from 'vue';
import {
  Scaling,
  Grid2X2,
  RotateCcw,
  Save,
  FolderOpen,
  Play,
  LoaderCircle,
  SlidersHorizontal,
} from 'lucide-vue-next';
import { defaults, save, type Recipe } from './api';
const r = defineModel<Recipe>({ required: true });
defineProps<{ busy: string; dirty: boolean }>();
const emit = defineEmits<{ apply: []; error: [message: string] }>();
const presets: Record<string, Partial<Recipe>> = {
  轻度像素风: { block: 2, colors: 64, output: 'preserve' },
  现代像素风: {},
  复古像素风: { block: 8, colors: 16, alpha: 'threshold' },
  '50% Asset': { resize: true, pixel: false },
};
function preset(name: string) {
  custom.value = false;
  r.value = { ...defaults, ...presets[name] };
}
const choices = [16, 32, 64, 128, 256];
const custom = ref(false);
const useCustom = computed(
  () => custom.value || (r.value.colors !== null && !choices.includes(r.value.colors)),
);
function change(e: Event) {
  const v = (e.target as HTMLSelectElement).value;
  custom.value = v === 'custom';
  r.value.colors = custom.value ? 24 : v ? Number(v) : null;
}
function download() {
  save('recipe.json', new TextEncoder().encode(JSON.stringify(r.value, null, 2)));
}
async function read(e: Event) {
  const input = e.target as HTMLInputElement;
  try {
    const file = input.files?.[0];
    if (!file) return;
    if (file.size > 4096) throw Error();
    const obj = JSON.parse(await file.text());
    if (
      !obj ||
      Object.keys(obj).length !== Object.keys(defaults).length ||
      !Object.keys(defaults).every((k) => k in obj)
    )
      throw Error();
    custom.value = obj.colors !== null && !choices.includes(obj.colors);
    r.value = obj;
  } catch {
    emit('error', '请选择工作台保存的 recipe.json');
  } finally {
    input.value = '';
  }
}
</script>
<template>
  <form class="ops panel" @submit.prevent="emit('apply')">
    <div class="row heading">
      <SlidersHorizontal />处理参数 <span class="grow" /><button
        type="button"
        title="加载配方"
        @click="($refs.recipe as HTMLInputElement).click()"
      >
        <FolderOpen /></button
      ><input type="file" hidden ref="recipe" accept=".json" @change="read" /><button
        type="button"
        title="保存配方"
        @click="download"
      >
        <Save /></button
      ><button
        type="button"
        title="重置参数"
        @click="
          preset('现代像素风');
          custom = false;
        "
      >
        <RotateCcw />
      </button>
    </div>
    <div class="opbody">
      <section>
        <label class="field"
          >快速预设<select
            id="preset"
            value=""
            @change="
              preset(($event.target as HTMLSelectElement).value);
              ($event.target as HTMLSelectElement).value = '';
              custom = false;
            "
          >
            <option value="" disabled>选择预设</option>
            <option v-for="(_, name) in presets" :key="name">{{ name }}</option>
          </select></label
        >
      </section>
      <section>
        <label class="row sectionTitle"
          ><Scaling />缩放 <small>Resize</small><span class="grow" /><input
            id="resize"
            type="checkbox"
            class="toggle"
            v-model="r.resize"
        /></label>
        <fieldset :disabled="!r.resize">
          <div class="seg">
            <button
              type="button"
              v-for="m in ['asset', 'texture']"
              :class="{ on: r.mode === m }"
              @click="r.mode = m"
            >
              {{ m === 'asset' ? '整体 Asset' : '纹理 Texture' }}
            </button>
          </div>
          <label class="field"
            >比例<input type="range" min="1" max="200" step="1" v-model.number="r.percent" /><input
              id="percent"
              type="number"
              min="1"
              max="200"
              step="any"
              v-model.number="r.percent"
              required
            />%</label
          >
          <label class="field"
            >重采样<select v-model="r.filter">
              <option value="lanczos">Lanczos</option>
              <option value="nearest">Nearest</option>
            </select></label
          >
        </fieldset>
      </section>
      <section>
        <label class="row sectionTitle"
          ><Grid2X2 />像素化 <small>Pixelate</small><span class="grow" /><input
            id="pixel"
            type="checkbox"
            class="toggle"
            v-model="r.pixel"
        /></label>
        <fieldset :disabled="!r.pixel">
          <div class="seg">
            <button
              type="button"
              v-for="m in ['preserve', 'compact']"
              :class="{ on: r.output === m }"
              @click="r.output = m"
            >
              {{ m === 'preserve' ? '保留 Preserve' : '紧凑 Compact' }}
            </button>
          </div>
          <label class="field"
            >像素块<input type="range" min="1" max="32" v-model.number="r.block" /><input
              id="block"
              type="number"
              min="1"
              max="256"
              required
              v-model.number="r.block"
            />px</label
          >
          <label class="field"
            >共享色板<select id="colors" :value="useCustom ? 'custom' : (r.colors ?? '')" @change="change">
              <option value="">原色</option>
              <option v-for="v of choices" :value="v">{{ v }} 色</option>
              <option value="custom">自定义</option></select
            ><input v-if="useCustom" type="number" min="2" max="256" required v-model.number="r.colors"
          /></label>
          <label class="field"
            >Bayer 抖动<span class="grow" /><input type="checkbox" class="toggle" v-model="r.dither"
          /></label>
          <label class="field"
            >Alpha 边缘<select v-model="r.alpha">
              <option value="default">默认连续</option>
              <option value="preserve">保留 Alpha</option>
              <option value="threshold">阈值硬化</option>
            </select></label
          >
          <label v-if="r.alpha === 'threshold'" class="field"
            >阈值<input type="range" min="1" max="255" v-model.number="r.threshold" /><input
              type="number"
              min="1"
              max="255"
              required
              v-model.number="r.threshold"
          /></label>
          <label class="field"
            >纹理采样<select v-model="r.sampling">
              <option value="nearest">Nearest</option>
              <option value="linear">Linear</option>
            </select></label
          >
        </fieldset>
      </section>
    </div>
    <div class="action">
      <button type="submit" id="apply" class="primary" :disabled="!!busy">
        <LoaderCircle class="spin" v-if="busy" /><Play v-else fill="currentColor" />{{ busy || '应用参数'
        }}<i v-if="dirty && !busy">•</i>
      </button>
    </div>
  </form>
</template>
