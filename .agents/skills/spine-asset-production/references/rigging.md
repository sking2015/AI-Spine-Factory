# 绑定与变形

**RIG 初步接入** 清点拆分图、原始画布偏移、透明裁边、层次、轴心与像素密度。在同一坐标系还原静姿。若轴心在当前图左上角起的 (px,py)，每场景单位 k 像素，局部矩形为 (-px/k,-py/k,W/k,H/k)。先用一条链验证拼合与极限弯曲，再扩展全身。缺轴心时标记估计值，外部任意拆图自动对齐尚未验证。

**已验证接口** 从 core 导入 spine、rigging。新建用 data = spine.new()（默认 3.8.99，按目标设 version 与边界），已有数据用 spine.load(path)。rects 按图块名索引。使用 rig = rigging.Rig(data, rects, skin="default")，确认目标皮肤存在。

1. rig.bone(n,parent=None,x=0,y=0,r=0,length=0) 先父后子。Spine 的 Y 向上，角度用度。先建完影响骨，再编码网格。直接修改骨数组后重建 Rig 以更新缓存。
2. 按后到前顺序用 rig.region(slot,bone,path) 绑定刚性部件，rig.mesh(slot,bone,path,nx,ny,fn=weights) 绑定连续弯曲部件。两者都会创建 Slot 和附件，已有 Slot 增补附件用 spine.add_attachment(data,slot,name,attachment,skin="default")。
3. 网格采样点为 (x+w*u,-y-h*v)。省略 fn 得普通网格；加权时 weights(x,y) 返回若干 (骨名,该骨局部x,该骨局部y,权重)，每点权重和为 1。用 rigging.world_matrices(data["bones"]) 配合 to_world、to_local 将同一绑定点换到各影响骨空间，仅适用 normal 继承、约束求解前。由 SDK 编码索引和三角形。
4. 沿弯曲引导线求段位置，用 rigging.blend(t,bns)（t 从 0 到骨数减一） 混合相邻骨，影响区跨过关节。Cerberus 的尾部沿多段线分配权重，网格密度与段数由当前曲率和变形决定。
5. rig.ik(name,bones,target,bend=True,mix=1) 支持单骨或连续父子双骨，目标独立于链。检查压身与最远跨步的可达性、弯曲方向、接缝及内弯折叠。运行时复核滑步和翻面，见[验收](quality-gates.md)。
