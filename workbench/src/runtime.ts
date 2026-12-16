import { Application, BaseTexture, MIPMAP_MODES } from 'pixi.js'
import { TextureAtlas, Vector2 } from '@pixi-spine/base'
import { Spine, SkeletonJson, AtlasAttachmentLoader } from '@pixi-spine/runtime-3.8'

export type Files = Record<string, Uint8Array>
export type Camera = { zoom: number; x: number; y: number }
export const urlFor = (bytes: Uint8Array) =>
  URL.createObjectURL(new Blob([new Uint8Array(bytes)], { type: 'image/png' }))

export async function load38(files: Files) {
  const find = (ext: string) =>
    new TextDecoder().decode(files[Object.keys(files).find((n) => n.endsWith(ext))!])
  const textures = new Map<string, BaseTexture>()
  try {
    for (const [name, bytes] of Object.entries(files)) {
      if (!name.endsWith('.png')) continue
      const image = new Image()
      image.src = urlFor(bytes)
      try {
        await image.decode()
      } finally {
        URL.revokeObjectURL(image.src)
      }
      textures.set(name, new BaseTexture(image, { mipmap: MIPMAP_MODES.OFF }))
    }
    const atlas = new TextureAtlas(find('.atlas'), (name, done) => {
      const tex = textures.get(name)
      if (!tex) throw Error('缺少纹理 ' + name)
      done(tex)
    })
    const doc = JSON.parse(find('.json'))
    for (const anim of Object.values<any>(doc.animations ?? {})) {
      if (anim.paths && !anim.path) anim.path = anim.paths
    }
    const parser = new SkeletonJson(new AtlasAttachmentLoader(atlas))
    const actor = new Spine(parser.readSkeletonData(doc))
    actor.autoUpdate = false
    return {
      actor,
      textures,
      dispose() {
        actor.destroy()
        textures.forEach((t) => t.destroy())
      },
    }
  } catch (e) {
    textures.forEach((t) => t.destroy())
    throw e
  }
}
export type Model = Awaited<ReturnType<typeof load38>>
export class Stage {
  app: Application
  model?: Model
  clip = ''
  constructor(public canvas: HTMLCanvasElement) {
    this.app = new Application({
      view: canvas,
      autoStart: false,
      backgroundAlpha: 0,
      antialias: true,
      autoDensity: true,
      resolution: Math.min(devicePixelRatio, 2),
    })
  }
  set(model: Model) {
    this.model?.dispose()
    this.model = model
    this.clip = ''
    this.app.stage.addChild(model.actor)
  }
  pose(clip: string, time: number) {
    if (!this.model) return
    const { actor } = this.model
    if (this.clip !== clip) {
      actor.state.clearTracks()
      actor.skeleton.setToSetupPose()
      if (clip) actor.state.setAnimation(0, clip, false)
      this.clip = clip
    }
    if (clip) actor.state.tracks[0].trackTime = time
    actor.update(0)
  }
  bounds() {
    const offset = new Vector2(),
      size = new Vector2()
    this.model!.actor.skeleton.getBounds(offset, size)
    return { width: size.x, height: size.y, x: offset.x, y: -offset.y - size.y }
  }
  draw(cam: Camera, scale: number, cx: number, cy: number) {
    const actor = this.model!.actor
    const { clientWidth: w, clientHeight: h } = this.canvas.parentElement!
    if (!w || !h) return
    if (this.app.screen.width !== w || this.app.screen.height !== h) this.app.renderer.resize(w, h)
    const z = scale * cam.zoom
    actor.scale.set(z)
    actor.position.set(w / 2 + cam.x - cx * z, h / 2 + cam.y + cy * z)
    this.app.render()
  }
  destroy() {
    this.model?.dispose()
    this.app.destroy()
  }
}
