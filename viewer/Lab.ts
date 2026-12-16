import { _decorator, Color, Component, director, Director, Graphics, Label, Layers, profiler, Node, resources, sp, UITransform, view, ResolutionPolicy } from 'cc';
const { ccclass } = _decorator;
import { config } from './Settings';
const { clips, width, height } = config;
const loops = new Set(config.loops);
const spacing = (width - 64) / clips.length;
const buttonWidth = Math.min(176, spacing - 8);
const buttonY = 60 - height / 2;
const buttonX = (i: number) => (i - (clips.length - 1) / 2) * spacing;
const ink = (hex: string) => new Color().fromHEX(hex);

@ccclass('Lab')
export class Lab extends Component {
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
        this.text(config.title,205 - width / 2,height / 2 - 58,23,'f1d8b8');
        resources.load(config.resource,sp.SkeletonData,(err,data)=>{
            if (err) { console.error(err); this.info.string = 'Load failed'; return; }
            const n = this.ui('Actor',config.x,config.y,0,0);
            n.setScale(config.scale,config.scale,1);
            const s = this.actor = n.addComponent(sp.Skeleton);
            s.setAnimationCacheMode(sp.Skeleton.AnimationCacheMode.REALTIME);
            s.premultipliedAlpha = false;
            s.skeletonData = data;
            s.setEventListener((entry,e)=>{
                if (this.recording) this.history.push(['event',entry.animation.name,e.data.name,e.time,e.intValue]);
                this.lastEvent = e.data.name + (e.intValue ? '   '+e.intValue : '');
                this.status();
                console.log(entry.animation.name, this.lastEvent, e.time);
            });
            s.setCompleteListener(entry=>{ if (this.recording) this.history.push(['complete',entry.animation.name,entry.loop]); });
            clips.forEach((name,i)=>{
                const btn = this.ui(name,buttonX(i),buttonY,buttonWidth,50);
                this.buttons.push(btn.addComponent(Graphics));
                this.text(name,buttonX(i),buttonY,Math.max(10,Math.min(18,buttonWidth * 1.55 / name.length)),'fff0db');
                btn.on(Node.EventType.TOUCH_END,()=>this.play(name));
            });
            this.play(clips[0]);
            // The deterministic recorder is only available in an explicitly requested web run.
            if (typeof window !== 'undefined' && /[?&]capture=1/.test(location.search)) {
                this.recording = true;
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
        });
    }
    private status() {
        this.info.string = (loops.has(this.current) ? 'LOOP' : 'ONCE') + '    /    ' + (this.lastEvent || this.current);
    }
    private play(name:string) {
        const s = this.actor;
        const index = clips.indexOf(name);
        this.current = name;
        this.lastEvent = '';
        s.clearTracks();
        s.setToSetupPose();
        const entry = s.setAnimation(0,name,loops.has(name));
        this.status();
        this.buttons.forEach((g,i)=>{
            g.clear();
            g.fillColor=ink(i===index?'aa432b':'433a55');
            g.roundRect(-buttonWidth/2,-25,buttonWidth,50,9);
            g.fill();
        });
        return entry.animation.duration;
    }
}
