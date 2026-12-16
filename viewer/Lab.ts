import { _decorator, Color, Component, ImageAsset, Texture2D, director, Director, Graphics, Label, Layers, profiler, Node, resources, sp, UITransform, view, ResolutionPolicy } from 'cc';
const { ccclass, property } = _decorator;
import { config } from './Settings';
const { width, height } = config;
const buttonY = 60 - height / 2;
const ink = (hex: string) => new Color().fromHEX(hex);

@ccclass('Lab')
export class Lab extends Component {
    @property({ type: sp.SkeletonData, tooltip: '拖入 Spine JSON 对应的 SkeletonData，留空使用默认资源' })
    spineAsset: sp.SkeletonData | null = null;

    private title!: Label;
    private clips: string[] = [];
    private loops = new Set<string>();
    private controls: Node[] = [];
    private buttonWidth = 0;
    private revision = 0;
    private dropped: sp.SkeletonData | null = null;
    private actor!: sp.Skeleton;
    private info!: Label;
    private buttons: Graphics[] = [];
    private lastEvent = '';
    private recording = false;
    private current = '';
    private history: any[] = [];

    private ui(name: string, x: number, y: number, w: number, h: number) {
        const n = new Node(name);
        n.layer = Layers.Enum.UI_2D;
        this.node.addChild(n);
        n.addComponent(UITransform).setContentSize(w, h);
        n.setPosition(x, y);
        return n;
    }
    private text(s: string, x: number, y: number, size: number, color: string) {
        const label = this.ui(s,x,y,320,42).addComponent(Label);
        label.fontSize = size;
        label.lineHeight = size + 6;
        label.color = ink(color);
        label.string = s;
        return label;
    }
    start() {
        profiler.hideStats();
        view.setDesignResolutionSize(width,height,ResolutionPolicy.SHOW_ALL);
        this.info = this.text('Loading…',width / 2 - 205,height / 2 - 58,19,'ffc17e');
        this.title = this.text(config.title,205 - width / 2,height / 2 - 58,23,'f1d8b8');
        this.recording = typeof window !== 'undefined' && /[?&]capture=1/.test(location.search);
        if (typeof document !== 'undefined') {
            document.addEventListener('dragover', this.dragOver);
            document.addEventListener('drop', this.drop);
            if (!this.recording) this.text('Drop JSON + Atlas + PNG',0,height / 2 - 58,16,'b6afc6');
        }
        if (this.spineAsset) {
            this.show(this.spineAsset);
            return;
        }
        resources.load(config.resource,sp.SkeletonData,(err,data)=>{
            if (!this.isValid || this.dropped) return;
            if (err) { console.error(err); this.info.string = 'Load failed'; return; }
            this.show(data);
        });
    }

    private show(data: sp.SkeletonData) {
        const names = Object.keys((data.skeletonJson as any)?.animations ?? {});
        const matches = names.length === config.clips.length && config.clips.every(n=>names.includes(n));
        const clips = matches ? config.clips : names;
        if (!data.getRuntimeData()) throw new Error('Invalid Spine data');
        this.clips = clips;
        this.loops = new Set(matches ? config.loops : clips);
        this.title.string = data.name === config.resource ? config.title : data.name;
        if (!this.actor) {
            const n = this.ui('Actor',config.x,config.y,0,0);
            n.setScale(config.scale,config.scale,1);
            this.actor = n.addComponent(sp.Skeleton);
            this.actor.setAnimationCacheMode(sp.Skeleton.AnimationCacheMode.REALTIME);
            this.actor.premultipliedAlpha = false;
        }
        const s = this.actor;
        s.skeletonData = data;
        s.setEventListener((entry,e)=>{
            if (this.recording) this.history.push(['event',entry.animation.name,e.data.name,e.time,e.intValue]);
            this.lastEvent = e.data.name + (e.intValue ? '   '+e.intValue : '');
            this.status();
            console.log(entry.animation.name, this.lastEvent, e.time);
        });
        s.setCompleteListener(entry=>{ if (this.recording) this.history.push(['complete',entry.animation.name,entry.loop]); });
        this.controls.forEach(n=>n.destroy());
        this.controls = [];
        this.buttons = [];
        this.history.length = 0;
        const spacing = (width - 64) / Math.max(1,clips.length);
        const buttonWidth = this.buttonWidth = Math.min(176, spacing - 8);
        const buttonX = (i:number) => (i - (clips.length - 1) / 2) * spacing;
        clips.forEach((name,i)=>{
            const btn = this.ui(name,buttonX(i),buttonY,buttonWidth,50);
            this.buttons.push(btn.addComponent(Graphics));
            const label = this.text(name,buttonX(i),buttonY,Math.max(10,Math.min(18,buttonWidth * 1.55 / name.length)),'fff0db');
            this.controls.push(btn,label.node);
            btn.on(Node.EventType.TOUCH_END,()=>this.play(name));
        });
        if (clips.length) this.play(clips[0]);
        else this.info.string = 'Setup pose';
        if (this.recording) {
            (window as any).lab = {
                config, history:this.history, actor:s,
                centers:clips.map((_,i)=>[width/2+buttonX(i),height/2-buttonY]), play:(name:string)=>this.play(name),
                step:(dt:number)=>new Promise<void>(resolve=>{
                    s.paused=false;
                    s.updateAnimation(dt);
                    s.paused=true;
                    director.once(Director.EVENT_AFTER_DRAW,()=>resolve());
                }),
            };
        }
        console.log('PREVIEW_READY', data.name, clips);
    }

    private dragOver = (e: DragEvent) => {
        if (e.dataTransfer?.types.includes('Files')) e.preventDefault();
    };

    private drop = async (e: DragEvent) => {
        if (!e.dataTransfer?.files.length) return;
        e.preventDefault();
        const files = Array.from(e.dataTransfer.files);
        const id = ++this.revision;
        const data = new sp.SkeletonData();
        this.info.string = 'Loading…';
        try {
            const one = (test: (f: File)=>boolean, label: string) => {
                const found = files.filter(test);
                if (found.length !== 1) throw new Error('Expected one ' + label);
                return found[0];
            };
            const json = one(f=>/\.json$/i.test(f.name),'JSON');
            const atlas = one(f=>/\.atlas$/i.test(f.name),'Atlas');
            const doc = JSON.parse(await json.text());
            if (!/^3\.8\.\d+$/.test(doc.skeleton?.spine) || !doc.bones?.length)
                throw new Error('Expected Spine 3.8 JSON');
            data.name = json.name;
            data.skeletonJson = doc;
            data.atlasText = (await atlas.text()).trim();
            for (const page of data.atlasText.split(/\r?\n[ \t]*\r?\n+/)) {
                const name = page.split(/\r?\n/)[0].trim();
                const file = one(f=>f.name === name.split('/').pop(),name);
                const img = new Image();
                img.src = URL.createObjectURL(file);
                try { await img.decode(); }
                finally { URL.revokeObjectURL(img.src); }
                const tex = new Texture2D();
                tex.image = new ImageAsset(img);
                const filters = page.match(/^filter:\s*(Nearest|Linear),\s*(Nearest|Linear)/m);
                if (filters) {
                    const filter = (v:string)=>v==='Nearest' ? Texture2D.Filter.NEAREST : Texture2D.Filter.LINEAR;
                    tex.setFilters(filter(filters[1]),filter(filters[2]));
                }
                data.textureNames.push(name);
                data.textures.push(tex);
            }
            if (id !== this.revision) return;
            this.show(data);
            this.release(this.dropped);
            this.dropped = data;
        } catch (error) {
            console.error(error);
            if (id === this.revision) this.info.string = String(error);
        } finally {
            if (this.dropped !== data) this.release(data);
        }
    };

    private release(data: sp.SkeletonData | null) {
        if (!data) return;
        const textures = data.textures.slice();
        data.destroy();
        for (const tex of textures) {
            tex.image?.destroy();
            tex.destroy();
        }
    }

    onDestroy() {
        this.revision++;
        if (typeof document !== 'undefined') {
            document.removeEventListener('dragover',this.dragOver);
            document.removeEventListener('drop',this.drop);
        }
        this.release(this.dropped);
    }

    private status() {
        this.info.string = (this.loops.has(this.current) ? 'LOOP' : 'ONCE') + '    /    ' + (this.lastEvent || this.current);
    }
    private play(name:string) {
        const s = this.actor;
        const index = this.clips.indexOf(name);
        this.current = name;
        this.lastEvent = '';
        s.clearTracks();
        s.setToSetupPose();
        const entry = s.setAnimation(0,name,this.loops.has(name));
        this.status();
        this.buttons.forEach((g,i)=>{
            g.clear();
            g.fillColor=ink(i===index?'aa432b':'433a55');
            g.roundRect(-this.buttonWidth/2,-25,this.buttonWidth,50,9);
            g.fill();
        });
        return entry.animation.duration;
    }
}
