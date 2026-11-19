# Source URL and reuse boundary check

> **课程范围说明（2026-11-18）**：下文的人工临床/法律审核结论用于未来正式医疗产品或广泛分发的风险记录，不构成课程演示阻塞项。课程版仅使用公开权威来源链接和项目原创中文概述，不复制第三方长文本、图像、Logo 或 PDF；课程模式通过 `data/demo/course_content_manifest.json` 限定展示范围。所有底层内容仍保持 `draft`，本说明不代表医疗或法律批准。课程界面急救提示使用“联系所在地急救服务”的地区中性表达。

**Checked:** 2026-11-17. This is an automated-source/metadata review by the development agent, not a medical, copyright, or legal approval. The source JSONL was left unchanged because the live Neo4j seed is protected against metadata collisions; its existing `checkedAt` values were not overwritten. Every source remains `draft`.

## Source records

All seven source URLs opened successfully and displayed titles matching the source records. Their summaries, citations, medical accuracy, regional suitability, and eventual reuse still require human review.

| Source ID | Page and URL | Access/title check | Reuse boundary observed |
|---|---|---|---|
| `source.nhlbi_heart_blood_flow` | [How the Heart Works: How Blood Flows through the Heart](https://www.nhlbi.nih.gov/health/heart/blood-flow) | Opened; title matches | NIH FAQ says most NIH web information is public domain, with third-party materials as exceptions. Keep only metadata and original short summaries; inspect page-level notices before publication. |
| `source.nhlbi_chd_causes` | [Coronary Heart Disease Causes and Prevention](https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes) | Opened; title matches | Same NIH-wide caveat; no page images or long passages copied into the project. |
| `source.nhlbi_chd_symptoms` | [Coronary Heart Disease Symptoms](https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms) | Opened; title matches | Same NIH-wide caveat. The page contains U.S.-specific emergency direction; CardioAtlas wording must remain location-neutral unless separately localized and reviewed. |
| `source.nhlbi_heart_anatomy` | [How the Heart Works: What the Heart Looks Like](https://www.nhlbi.nih.gov/health/heart/anatomy) | Opened; title matches | Same NIH-wide caveat; page-level third-party content still needs inspection. |
| `source.nhlbi_chd_diagnosis` | [Coronary Heart Disease Diagnosis](https://www.nhlbi.nih.gov/health/coronary-heart-disease/diagnosis) | Opened; title matches | Same NIH-wide caveat; the project keeps only an original summary and a source link. |
| `source.aha_heart_attack_warning_signs` | [Warning Signs of a Heart Attack](https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack) | Opened; title matches | AHA's linking policy encourages links, requires text-only links, disallows copying/reuse of its website materials, and prohibits implying endorsement. No AHA artwork or copied passage is included. The original summary and localized emergency language remain for human rights/content review. |
| `source.ahrq_teachback` | [Teach-Back: Intervention](https://www.ahrq.gov/patient-safety/reports/engage/interventions/teachback.html) | Opened; title matches | AHRQ says many government works are public domain only within the U.S.; global-access website republication needs specific permission, and some page materials are third-party copyrighted. CardioAtlas retains an original method summary, but global deployment permission still needs confirmation. |

## Official policy references

- [NIH FAQ on use of NIH website content](https://www.nih.gov/about-nih/frequently-asked-questions): most information is public domain unless otherwise marked; third-party materials and NIH logos are exceptions.
- [AHA Linking Policy](https://www.heart.org/en/about-us/statements-and-policies/linking-policy) and [Copyright Request](https://www.heart.org/en/about-us/statements-and-policies/copyright-request-form): text links are encouraged; copying/reusing website materials requires the applicable permission path; links must not suggest AHA endorsement.
- [AHRQ copyright FAQ](https://www.ahrq.gov/faqs/index.html?page=3): government-work public-domain treatment is limited to the U.S.; global electronic republication and embedded copyrighted materials require separate permission review.
- The HRA asset has a separate upstream license trail in [HRA asset review](../../heart_model_reaudit_2026-11-16.md) and [asset attribution](../../../../data/assets/ATTRIBUTION.md). The upstream license does not approve the CardioAtlas coronary mesh-to-entity mappings, which remain `draft`.

## Result and remaining human work

- URL/title access check: **7/7**. This audit records the new check date without changing seed revision metadata.
- License/rights approval: **not passed**. AHA reuse limits and AHRQ international web publication need a rights holder/legal review for the project's distribution model. NIH pages still need page-level third-party notice checks.
- Medical/source-content approval: **not passed**. The records, dependent statements, chunks, relations, scene, topics, and mesh mappings remain `draft`; no reviewer or approval date has been added.
- No content was promoted to `approved`, and this check did not authorize copied source text, images, or AHA/AHRQ materials.
