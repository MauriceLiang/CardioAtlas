# 历史记录：独立冠脉 CFD 样例数据来源与处理

> **已由当前 HRA 模型路径演示取代。** 本文记录先前的 VMR 独立病例 CFD 几何和轨迹数据；它们不与当前 HRA 心脏模型空间配准。当前页面不加载这里的 CFD 资产。请以 [`HRA_CORONARY_PATH.md`](./HRA_CORONARY_PATH.md) 和本轮课程演示验收记录为准。

## 展示内容

演示中的血管表面和粒子轨迹均派生自同一份公开 CFD 体网格：Vascular Model Repository（VMR）案例 `0140_H_CORO_KD` 的 `0140_H_CORO_KD_3D_FSI_VTU.zip`，其中的文件为 `KDR13_FSI.vtu`。这是 PHASTA 1.5 的时变流固耦合（FSI）体结果，源网格包含 106,315 个点和 583,400 个四面体单元。

VMR 案例说明将该病例列为川崎病相关冠状动脉瘤及血栓风险研究案例。页面展示的是这一公开案例的计算结果，不代表正常个体、当前 HRA 模型或任意用户的心脏。它的几何范围是主动脉根部和冠状动脉流体域，不含心腔；流场模型与 HRA/BodyParts3D 整心几何不匹配，因此演示时直接展示 CFD 自身的几何。

## 从源数据到浏览器画面

- `coronary-cfd-domain.glb`：由 VTK 外表面提取和三角化生成，20,989 个顶点、41,974 个三角面；不补造心脏、病灶或血管。
- `coronary-cfd-pathlines.json`：读取源网格中的 20 个 `velocity_05000` 至 `velocity_05950` 速度向量快照。根据边界面法向与入口速度方向识别入口面，在入口面按面积均匀布置 72 个初始粒子种子；使用相邻速度快照的时间线性插值和显式中点 RK2 方法积分，步长 0.0030151 秒。离开流体域或到达一个 0.60302 秒数据窗口后停止。共生成 70 条有效粒子轨迹。
- 浏览器读取这组预先计算的轨迹，在 CFD 几何内播放粒子位置。页面播放的是从 VMR 求解结果派生的路径线回放；浏览器不执行 CFD 求解，也不表示实时病人数据。
- 表面网格和所有粒子位置使用原始 VTU 的同一坐标，避免将流线叠加到不相符的整心模型上。回放按最后一帧到首帧循环速度窗口；显示几何固定在源网格参考形态，不播放 FSI 壁面形变。

可用脚本重建以上派生文件：

```sh
python3 -m venv /tmp/cardioatlas-cfd
source /tmp/cardioatlas-cfd/bin/activate
python -m pip install numpy vtk
python scripts/generate_coronary_cfd_assets.py --input /path/to/KDR13_FSI.vtu
```

脚本会在 `data/assets/coronary_cfd_asset_manifest.json` 写入生成资产 SHA-256、大小、网格统计、源 VTU SHA-256 和求解步长。源结果文件本身约 181 MB，未随前端仓库重复打包。

## 来源与使用限制

- 病例：[VMR 0140_H_CORO_KD 描述页 PDF](https://www.vascularmodel.com/vmr-pdfs/0140_H_CORO_KD.pdf)
- 结果目录：[Vascular Model Repository](https://www.vascularmodel.com/dataset.html)
- 许可和版权声明：[VMR FAQ](https://www.vascularmodel.com/FAQs.html)；同目录的 [`frontend/public/assets/README-COPYRIGHT`](../../../frontend/public/assets/README-COPYRIGHT) 随派生资产一同提供。
- 致谢：数据由 NIH/NLM 与 NHLBI 资助项目提供；并按 VMR FAQ 引用 Wilson、Ortiz 与 Johnson，*The Vascular Model Repository: A Public Resource of Medical Imaging Data and Blood Flow Simulation Results*，J. Med. Devices 7(4), 040923 (2013), doi:10.1115/1.4025983。

VMR 许可允许研究与开发用途，并要求复制数据片段时携带版权与 `README-COPYRIGHT` 声明；数据按“现状”提供。此课堂页面只用于医学知识学习和软件交互展示，不能用于个人诊断、分诊、治疗决策或医疗评估。
