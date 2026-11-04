# 原生几何与坐标规则

## 正确关系，不是“全部固定绝对坐标”

Visio 的顶层图元位于页面坐标系；组合成员位于组合的局部坐标系；Geometry 位于图元自身的局部坐标系。正常人工绘图也使用这些关系，它们不应妨碍整体移动。

移动后错位的诊断重点是：缓存值与公式是否一致、端点与变换是否关联、组合前后坐标系是否正确、是否有意外粘附/重排或移动保护。不要笼统归因于“有相对约束”。

## 标准 1D 线条

在标准直线、零高度、中心局部锚点的情况下，端点位于父坐标系，使用一致的 ShapeSheet 依赖：

```text
PinX    = (BeginX+EndX)*0.5
PinY    = (BeginY+EndY)*0.5
Width   = SQRT((EndX-BeginX)^2+(EndY-BeginY)^2)
Height  = 0
LocPinX = Width*0.5
LocPinY = 0
Angle   = ATAN2(EndY-BeginY,EndX-BeginX)
Geometry.MoveTo: X=0, Y=0
Geometry.LineTo: X=Width, Y=0
```

Visio 的 `ATAN2(y,x)` 参数顺序与 Excel 不同。

已有折线、非中心锚点、非零高度的 1D 图形不能套用直线公式强制重建。先解析实际 Geometry 和变换，再决定保留、分段还是修复。

缓存值 `V` 和公式 `F` 必须表达同一几何。只改 `PinX/PinY` 而遗留旧端点、只改端点而遗留旧 Geometry，或把所有公式改成互不关联的数值，都可能只在第一次显示时看似正确。

如果原文件本身存在显示变换与端点缓存不一致，先确认用户期望保持哪一个。保留当前可见形状时，从实际局部几何经完整变换计算端点，不能盲信旧 Begin/End。

## 组合与缩放

- 优先让 Visio 原生 Group 操作创建成员关系。手工重组时，需完整合成或逆变换父矩阵，考虑 Pin、LocPin、Angle、FlipX/FlipY 及嵌套组合。
- 把页面图元纳入组，必须将 Pin 和 1D 端点一起转换到新父坐标系。不可只移动外层边框。
- 成员的位置与尺寸若采用组宽高比例公式，引用的 `Sheet.ID` 必须在同页存在。复制、重编 ID 后同步更新；取消组合行为也要实测。
- Geometry 的绝对坐标应随本图形宽高变化，或使用原生相对几何行。Ellipse/Arc/Polyline/NURBS 的参数含义不同，不能把每个数值都乘同一个轴比例。
- 字体、文本框锚点与设备内部笔画同样要检查。不要保留已经失去对应 master/父组的 `Inh` 或失效跨形状公式。
- 使用明确单位。例如 2 pt 在 VSDX 内部长度为 `2/72` 英寸；可同时写入对应的 `2 pt` 公式。0.72 pt 为 `0.01` 英寸。
- 保留有意义的粘附关系；固定原理图管段不需要自动路由时，不要让意外动态连接或过期 Connects 自动改变形状。不能不加区分地清空有效工程连接。

## VSDX 包检查

保持 Content Types、页面列表、页面关系、master 依赖及 XML 元素顺序有效。Shape 的 Cell 应在其 Section 等后续内容之前，别在 Geometry 后随意追加顶层 Cell。

唯一 ID 和可解析 XML 只能证明部分结构有效；必须另外检查引用目标、公式重算、移动行为和真实渲染。

参考：
- [Microsoft：BeginX](https://learn.microsoft.com/en-us/office/client-developer/visio/beginx-cell-1-d-endpoints-section)
- [Microsoft：ATAN2](https://learn.microsoft.com/en-us/office/client-developer/visio/atan2-function)
