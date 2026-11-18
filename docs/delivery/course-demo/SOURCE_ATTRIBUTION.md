# 课程展示来源与资产署名

## 使用原则

课程版使用公开来源的链接、元数据和 CardioAtlas 原创中文短摘要。项目不复制第三方长段文字、图片、视频、Logo 或 PDF；外部页面的存在不意味着其内容可以整页复用。来源和摘要的 ID 通过 `data/demo/course_content_manifest.json` 限定，所有候选记录保持 `draft`。

## 3D 资产

### 首页外观模型

Realistic Human Heart by neshallads, via Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CardioAtlas uses the downloaded GLB unchanged. [来源页面](https://sketchfab.com/3d-models/realistic-human-heart-3f8072336ce94d18b3d0d055a1ece089)

### 房室分区模型

BodyParts3D，© The Database Center for Life Science，CC BY 4.0；GLB 由 [OrganUI Heart](https://github.com/organui/heart-3d) 分发。模型用于静态房室分区观察，不接入 HRA 知识映射。

### 细部定位模型

Human Reference Atlas (HuBMAP)，Heart, Male v1.3 与 Blood Vasculature, Male v1.3；Kristen Browne、Heidi Schlehlein；CC BY 4.0。CardioAtlas 将心脏与心脏血管子树合并用于交互展示，并保留源标签和 ontology ID。

资产 SHA-256、源地址、模型尺寸和处理说明以 [`data/assets/ATTRIBUTION.md`](../../../data/assets/ATTRIBUTION.md) 与 `data/assets/model_asset_manifest.json` 为准。实体到网格的映射也必须通过课程 manifest 的真实 mesh 校验；模型文件上游许可不代替 CardioAtlas 自身的映射证据。

## 医学与教学资料

| 来源 ID | 官方页面 | 用于支持的概述 |
|---|---|---|
| `source.nhlbi_heart_blood_flow` | [NHLBI：How Blood Flows through the Heart](https://www.nhlbi.nih.gov/health/heart/blood-flow) | 冠状动脉起点、左右冠状动脉和部分分支的一般供血描述。 |
| `source.nhlbi_heart_anatomy` | [NHLBI：What the Heart Looks Like](https://www.nhlbi.nih.gov/health/heart/anatomy) | 心脏腔室与心肌层的基本结构。 |
| `source.nhlbi_chd_causes` | [NHLBI：Coronary Heart Disease Causes](https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes) | 斑块、动脉变窄和冠心病一般机制概述。 |
| `source.nhlbi_chd_symptoms` | [NHLBI：Coronary Heart Disease Symptoms](https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms) | 可能出现的胸部不适、气促、颈部不适等一般表现。 |
| `source.nhlbi_chd_diagnosis` | [NHLBI：Coronary Heart Disease Diagnosis](https://www.nhlbi.nih.gov/health/coronary-heart-disease/diagnosis) | 医疗服务人员综合评估诊断信息的一般说明。 |
| `source.aha_heart_attack_warning_signs` | [AHA：Warning Signs of a Heart Attack](https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack) | 疑似心肌梗死警讯需及时寻求急救帮助。界面采用地区中性“联系所在地急救服务”提示。 |
| `source.ahrq_teachback` | [AHRQ：Teach-Back Intervention](https://www.ahrq.gov/patient-safety/reports/engage/interventions/teachback.html) | Teach-back 用于帮助服务人员确认说明是否清楚，以及患者和家属是否理解。 |

页面内容为 CardioAtlas 项目原创概述，并链接到上述公开机构资料。不得将网站链接或本次课程使用描述成对内容的医学、法律或临床批准，也不得宣称真实医生/医院审核已完成。

## 急救与安全文案

AHA/NHLBI 面向美国读者的网页可能包含美国急救电话号码。CardioAtlas 不复制这些号码，页面采用联系所在地急救服务的通用表达；不同地区的具体号码由当地现场资料决定，本项目不在课程通用界面中推断。
