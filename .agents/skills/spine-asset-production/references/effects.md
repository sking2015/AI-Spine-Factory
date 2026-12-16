# 追加独立视觉层

先检查旧图块能否复用。挂点由发射部位局部坐标推导，核对父骨旋转、俯仰与极限姿势。Cerberus 案例以双颌夹角定位喷口，分别控制喷流、余烬和飞散层。其他角色按实际发射结构选轴。

- 新骨、Slot 只在末尾追加。用 Rig.region 或 Rig.mesh 的 visible=False 令绑定姿势无挂载。需要调整前后遮挡时在新动作内用 animation.draw_order(clip,t,[(slot,offset)])，偏移按原 Slot 顺序给出，省略第三项恢复。
- 用 animation.attachment(clip,slot,t,None) 在起始和退场卸载，中间用附件名挂载。animation.color(clip,slot,t,"ffffff00") 控制透明度。把附件开关、渐变、网格弯曲、粒子位移分开。检查切入、中途切出和回到旧动作时无残留。
- 新图块仅在已确认单页且存在安全空位时用 core.atlas.append(src_atlas,dst_atlas,{name:(x,y,image)},gap=gap)。两个 Atlas 在不同目录，页文件与 Atlas 同目录。坐标从页左上按像素计，调用者预留过滤间隔。无自动找位；多页或无空位时保留原件并说明缺口，不擅自重排。
- 比较旧 Atlas 字节前缀、旧区域和新增矩形外全部 RGBA。案例中预旋转图块配合 core.rigging.clockwise_uv，Atlas 仍标记为未旋转，避免二次旋转。
