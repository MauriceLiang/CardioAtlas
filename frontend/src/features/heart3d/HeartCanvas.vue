<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import modelManifest from '../../../../data/assets/model_asset_manifest.json'
import flowManifest from '../../../../data/assets/hra_heart_flow_manifest.json'
import meshMap from '../../../../data/assets/mesh_map.json'
import { heartChamberMeshNames, heartCoreMeshNames, internalStructureMeshNames, peripheralMeshNames } from './modelViewConfig'
import { referencePhaseIds } from '../../lib/flowReference'
import {
  flowColorFactor,
  flowOpacityFactor,
  flowSpeedFactor,
  getCoronaryScenario,
  hasBlockage,
  isAffectedRoute,
  lesionAnchor,
  nearestRouteFraction,
  visibleParticleCount,
} from '../../lib/coronaryFlow'
import type { CoronaryFlowPass, CoronaryScenario, CoronaryScenarioId } from '../../lib/coronaryFlow'

type LoadState = 'loading' | 'ready' | 'failed'
type ModelMode = 'showcase' | 'reference'
type Selection = { meshName: string; entityId: string | null }
type DebugApi = {
  pickPoint: (meshName: string) => { x: number; y: number } | null
  stats: () => Record<string, unknown>
}
type DebugWindow = Window & {
  __cardioAtlasDebug?: DebugApi
  __cardioAtlasDebugInstances?: Partial<Record<ModelMode, DebugApi>>
}
type HraFlowRoute = {
  routeId: string
  label: string
  waypoints: string[]
  meshNames: string[]
  points: [number, number, number][]
  pathLengthModelUnits: number
  measuredMeshGapSumMm: number
  maxAdjacentMeshGapMm: number
}
type HraFlowPhase = {
  phaseId: string
  mode: 'whole' | 'coronary'
  step: number
  title: string
  summary: string
  oxygenation: string
  color: string
  boundary: string
  routes: HraFlowRoute[]
}
type HraFlowData = {
  schemaVersion: '2.0.0'
  sourceAssetId: string
  sourceAssetSha256: string
  method: string
  flowModel: string
  animationDurationSeconds: number
  phaseCount: number
  routeCount: number
  phases: HraFlowPhase[]
}
type FlowRouteMaterials = {
  tube: THREE.MeshBasicMaterial
  glow: THREE.MeshBasicMaterial
  particle: THREE.MeshBasicMaterial
  halo: THREE.MeshBasicMaterial
}
type FlowRouteVisual = {
  route: HraFlowRoute
  points: [number, number, number][]
  particles: THREE.Object3D[]
  materials: FlowRouteMaterials
}

const props = defineProps<{
  entityId: string | null
  mode: ModelMode
  hideCredit?: boolean
  flowDemo?: boolean
  flowPlaying?: boolean
  flowSpeed?: number
  flowPhaseId?: string
  coronaryScenario?: CoronaryScenarioId
  coronaryCompare?: boolean
}>()
const emit = defineEmits<{
  select: [value: Selection | null]
  internalViewChange: [enabled: boolean]
  assetReady: [value: { mode: ModelMode }]
  assetError: [value: { mode: ModelMode; message: string }]
  flowProgress: [seconds: number]
}>()

const host = ref<HTMLDivElement | null>(null)
const state = ref<LoadState>('loading')
const errorMessage = ref('')
const bytesLoaded = ref(0)
const selectedMeshName = ref('')
const assetBytes = ref(0)
const assetLoadMs = ref(0)

let renderer: THREE.WebGLRenderer | null = null
let scene: THREE.Scene | null = null
let camera: THREE.PerspectiveCamera | null = null
let controls: OrbitControls | null = null
let motionPreference: MediaQueryList | null = null
let modelRoot: THREE.Group | null = null
let debugApi: NonNullable<DebugWindow['__cardioAtlasDebug']> | null = null
let resizeObserver: ResizeObserver | null = null
let abortController: AbortController | null = null
let animationFrame = 0
let frameCount = 0
let fps = 0
let lastFpsSample = performance.now()
let lastFrameCount = 0
let pointerStart: { x: number; y: number } | null = null
let disposed = false
let internalViewEnabled = false
let flowElapsedSeconds = 0
const flowAnimationDurationSeconds = flowManifest.routes.animationDurationSeconds
let lastAnimationTime = 0
let lastFlowProgressEmission = 0
let flowPhases: HraFlowPhase[] = []
let flowPhaseGroups = new Map<string, THREE.Group>()
const flowRouteMaterials = new Map<string, FlowRouteMaterials>()
let activeFlowPhase: HraFlowPhase | null = null
let activeFlowRoutes: FlowRouteVisual[] = []
let flowMeshNames = new Set<string>()
let activeFlowReferenceIds: string[] = []
let lesionGroup: THREE.Group | null = null
let lesionGlowMaterial: THREE.MeshBasicMaterial | null = null
let lesionPhaseActive = false
let activeScenario: CoronaryScenario = getCoronaryScenario(props.coronaryScenario)
let activeLesionFractions = new Map<string, number>()
const FLOW_TUBE_RADIUS = 0.00095
const FLOW_TUBE_GLOW_RADIUS = 0.0023
const FLOW_PARTICLE_RADIUS = 0.0013
const FLOW_PARTICLE_GLOW_RADIUS = 0.0034
const particleUp = new THREE.Vector3(0, 1, 0)
const particleDirection = new THREE.Vector3()
const particleQuaternion = new THREE.Quaternion()
const meshByName = new Map<string, THREE.Mesh>()
const baseMaterials = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>()
const baseMaterialStates = new Map<THREE.Material, { transparent: boolean; opacity: number; depthWrite: boolean }>()
const ownedMaterials = new Set<THREE.Material>()
const ownedGeometries = new Set<THREE.BufferGeometry>()
const raycaster = new THREE.Raycaster()
const pointer = new THREE.Vector2()
const renderSize = new THREE.Vector2()
const viewMetrics: Record<ModelMode, { displayRadius: number; distance: number }> = {
  showcase: { displayRadius: 1.15, distance: 3.795 },
  reference: { displayRadius: 0.62, distance: 2.108 },
}

function styleFlowVessels(meshNames: Iterable<string>) {
  for (const meshName of meshNames) {
    const vessel = meshByName.get(meshName)
    if (!vessel) continue
    const materials = Array.isArray(vessel.material) ? vessel.material : [vessel.material]
    for (const material of materials) {
      material.transparent = true
      material.opacity = 0.62
      material.depthWrite = false
      material.side = THREE.DoubleSide
      material.needsUpdate = true
    }
    vessel.renderOrder = 4
  }
}

function currentAsset() {
  if (props.mode === 'reference') return modelManifest.asset
  return modelManifest.showcase
}

function currentViewMetrics() {
  return viewMetrics[props.mode]
}

const mapByMesh = new Map<string, string>()
for (const mapping of meshMap.mappings) {
  for (const meshName of mapping.meshNames) mapByMesh.set(meshName, mapping.entityId)
}

function assignSelection(meshName: string | null) {
  restoreMaterials()
  if (props.flowDemo && activeFlowPhase) {
    styleFlowVessels(activeFlowPhase.routes.flatMap((route) => route.meshNames))
  }
  if (!meshName) {
    selectedMeshName.value = ''
    setInternalView(Boolean(props.flowDemo), false)
    emit('select', null)
    return
  }

  const mesh = meshByName.get(meshName)
  if (!mesh) return
  selectedMeshName.value = meshName
  setInternalView(Boolean(props.flowDemo) || internalStructureMeshNames.has(meshName), false)
  highlightMesh(mesh)

  emit('select', { meshName, entityId: mapByMesh.get(meshName) || null })
}

function highlightMesh(mesh: THREE.Mesh) {
  const highlighted = cloneMaterial(mesh.material)
  if (Array.isArray(highlighted)) {
    for (const material of highlighted) setHighlightColor(material)
  } else {
    setHighlightColor(highlighted)
  }
  mesh.material = highlighted
  if (Array.isArray(highlighted)) highlighted.forEach((material) => ownedMaterials.add(material))
  else ownedMaterials.add(highlighted)
}

function cloneMaterial(material: THREE.Material | THREE.Material[]): THREE.Material | THREE.Material[] {
  if (Array.isArray(material)) return material.map((entry) => entry.clone())
  return material.clone()
}

function setHighlightColor(material: THREE.Material) {
  const colorMaterial = material as THREE.Material & { color?: THREE.Color }
  if (colorMaterial.color) colorMaterial.color.set('#eea72b')
}

function restoreMaterials() {
  for (const [mesh, base] of baseMaterials) {
    const baseList = Array.isArray(base) ? base : [base]
    const currentList = Array.isArray(mesh.material) ? mesh.material : [mesh.material]
    for (const material of currentList) {
      if (baseList.includes(material)) continue
      material.dispose()
      ownedMaterials.delete(material)
    }
    mesh.material = base
  }
}

function focusEntity(id: string | null) {
  if (!id || props.mode !== 'reference') return
  const mapping = meshMap.mappings.find((item) => item.entityId === id)
  if (mapping?.meshNames[0]) {
    assignSelection(mapping.meshNames[0])
    focusMesh(mapping.meshNames[0])
  }
}

function compareActive() {
  return Boolean(props.flowDemo)
    && Boolean(props.coronaryCompare)
    && hasBlockage(activeScenario)
    && state.value === 'ready'
}

function updateCanvasAriaLabel() {
  if (!renderer) return
  const base = props.flowDemo
    ? 'HRA 心脏模型全心循环与冠脉路径动画，可拖动旋转和滚轮缩放'
    : props.mode === 'showcase'
      ? '写实心脏外观模型，可拖动旋转和滚轮缩放；细部定位请切换到 HRA 结构参考模式'
      : '3D 解剖参考模型，可拖动旋转、滚轮缩放并点击网格'
  const affectedLocation = activeScenario.branch === 'lad' ? '左前降支' : '右冠状动脉'
  const lesionDescription = activeScenario.degree === 'complete'
    ? `金色路径止于${affectedLocation}示意闭塞点，灰色下游路径中血流粒子止于此处`
    : `金色路径止于${affectedLocation}示意狭窄处，灰色下游路径表示血流减少`
  renderer.domElement.setAttribute(
    'aria-label',
    props.flowDemo && props.coronaryCompare && hasBlockage(activeScenario)
      ? `${base}；左半幅为正常血流，右半幅为${activeScenario.label}；${lesionDescription}`
      : props.flowDemo && hasBlockage(activeScenario)
        ? `${base}；当前显示${activeScenario.label}；${lesionDescription}`
        : base,
  )
}

function applyFlowPass(pass: CoronaryFlowPass) {
  if (!props.flowDemo) return
  for (const visual of activeFlowRoutes) {
    const affected = isAffectedRoute(visual.route.routeId, activeScenario)
    const completeObstruction = pass === 'obstructed' && affected && activeScenario.degree === 'complete'
    const factor = flowOpacityFactor(pass, affected, activeScenario.degree)
    const colorFactor = flowColorFactor(pass, affected, activeScenario.degree)
    visual.materials.tube.opacity = (visual.materials.tube.userData.baseOpacity as number) * factor
    visual.materials.glow.opacity = (visual.materials.glow.userData.baseOpacity as number) * (completeObstruction ? 0.08 : factor)
    visual.materials.particle.opacity = (visual.materials.particle.userData.baseOpacity as number) * (completeObstruction ? 0.98 : factor)
    visual.materials.halo.opacity = (visual.materials.halo.userData.baseOpacity as number) * (completeObstruction ? 0.62 : factor)
    for (const material of [visual.materials.tube, visual.materials.glow, visual.materials.halo]) {
      const baseColor = material.userData.baseColor as THREE.Color | undefined
      if (baseColor) material.color.copy(baseColor).multiplyScalar(colorFactor)
    }
    const visibleCount = visibleParticleCount(
      visual.particles.length,
      pass,
      affected,
      activeScenario.degree,
    )
    visual.particles.forEach((particle, index) => {
      particle.visible = index < visibleCount
    })
  }
  positionFlowParticles(pass)
  if (lesionGroup) lesionGroup.visible = pass === 'obstructed' && lesionPhaseActive
}

function handlePointerDown(event: PointerEvent) {
  pointerStart = { x: event.clientX, y: event.clientY }
}

function handlePointerUp(event: PointerEvent) {
  if (props.mode !== 'reference' || !renderer || !camera || !modelRoot || !pointerStart) return
  const moved = Math.hypot(event.clientX - pointerStart.x, event.clientY - pointerStart.y)
  pointerStart = null
  if (moved > 6 || compareActive()) return

  const rect = renderer.domElement.getBoundingClientRect()
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1
  raycaster.setFromCamera(pointer, camera)
  const hit = raycaster.intersectObject(modelRoot, true).find((item) => {
    const mesh = item.object as THREE.Mesh
    return mesh.isMesh && mesh.visible && meshByName.has(mesh.name)
  })
  if (!hit) {
    assignSelection(null)
    return
  }
  assignSelection((hit.object as THREE.Mesh).name)
}

function findVisiblePoint(meshName: string) {
  const mesh = meshByName.get(meshName)
  if (!mesh || !renderer || !camera || !modelRoot) return null

  camera.updateMatrixWorld()
  mesh.updateWorldMatrix(true, false)
  const positions = mesh.geometry.getAttribute('position')
  const stride = Math.max(1, Math.floor(positions.count / 1600))
  const rect = renderer.domElement.getBoundingClientRect()

  for (let i = 0; i < positions.count; i += stride) {
    const world = new THREE.Vector3().fromBufferAttribute(positions, i)
    mesh.localToWorld(world)
    const projected = world.clone().project(camera)
    if (projected.z < -1 || projected.z > 1 || Math.abs(projected.x) > 0.94 || Math.abs(projected.y) > 0.94) continue

    raycaster.setFromCamera(new THREE.Vector2(projected.x, projected.y), camera)
    const first = raycaster.intersectObject(modelRoot, true).find((item) => {
      const candidate = item.object as THREE.Mesh
      return candidate.isMesh && candidate.visible && meshByName.has(candidate.name)
    })
    if (first?.object !== mesh) continue
    return {
      x: rect.left + ((projected.x + 1) * rect.width) / 2,
      y: rect.top + ((1 - projected.y) * rect.height) / 2,
    }
  }
  return null
}

function updateStatusAttributes() {
  if (!host.value || !renderer) return
  host.value.dataset.state = state.value
  host.value.dataset.fps = String(fps)
  host.value.dataset.geometries = String(renderer.info.memory.geometries)
  host.value.dataset.textures = String(renderer.info.memory.textures)
  host.value.dataset.triangles = String(renderer.info.render.triangles)
  host.value.dataset.assetBytes = String(assetBytes.value)
  host.value.dataset.assetLoadMs = String(Math.round(assetLoadMs.value))
  host.value.dataset.flowPhase = activeFlowPhase?.phaseId ?? ''
  host.value.dataset.flowRoutes = String(activeFlowRoutes.length)
  host.value.dataset.flowRouteMeshes = activeFlowRoutes.flatMap((route) => route.route.meshNames).join(',')
  host.value.dataset.flowPathPoints = String(activeFlowRoutes.reduce((sum, route) => sum + route.points.length, 0))
  host.value.dataset.flowReference = activeFlowReferenceIds.length ? 'true' : 'false'
  host.value.dataset.flowReferencePhases = activeFlowReferenceIds.join(',')
  host.value.dataset.flowTime = flowElapsedSeconds.toFixed(3)
  host.value.dataset.coronaryScenario = activeScenario.id
  host.value.dataset.coronaryDegree = activeScenario.degree ?? 'none'
  host.value.dataset.coronaryCompare = compareActive() ? 'true' : 'false'
  host.value.dataset.coronaryLesionPhase = lesionPhaseActive ? 'true' : 'false'
  host.value.dataset.coronaryLesionVisible = lesionGroup?.visible ? 'true' : 'false'
  host.value.dataset.flowPasses = compareActive() ? '2' : '1'
}

function applyReducedMotion(enabled: boolean) {
  if (!controls || !renderer) return
  controls.enableDamping = !enabled
  renderer.domElement.dataset.reducedMotion = String(enabled)
  controls.update()
}

function handleMotionPreferenceChange(event: MediaQueryListEvent) {
  applyReducedMotion(event.matches)
}

function renderFrame() {
  if (!renderer || !scene || !camera) return
  const size = renderer.getSize(renderSize)
  if (size.x < 1 || size.y < 1) return
  const baseAspect = size.x / size.y
  if (compareActive()) {
    const halfWidth = size.x / 2
    camera.aspect = baseAspect / 2
    camera.updateProjectionMatrix()
    renderer.setScissorTest(true)
    applyFlowPass('normal')
    renderer.setViewport(0, 0, halfWidth, size.y)
    renderer.setScissor(0, 0, halfWidth, size.y)
    renderer.render(scene, camera)
    applyFlowPass('obstructed')
    renderer.setViewport(halfWidth, 0, halfWidth, size.y)
    renderer.setScissor(halfWidth, 0, halfWidth, size.y)
    renderer.render(scene, camera)
    renderer.setScissorTest(false)
    renderer.setViewport(0, 0, size.x, size.y)
    camera.aspect = baseAspect
    camera.updateProjectionMatrix()
    return
  }
  applyFlowPass(hasBlockage(activeScenario) ? 'obstructed' : 'normal')
  renderer.render(scene, camera)
}

function captureFrame(): Promise<string | null> {
  if (state.value !== 'ready' || !renderer || !scene || !camera) return Promise.resolve(null)
  try {
    renderFrame()
    const canvas = renderer.domElement
    return new Promise((resolve) => {
      canvas.toBlob((blob) => {
        resolve(blob ? URL.createObjectURL(blob) : null)
      }, 'image/webp', 0.88)
    })
  } catch {
    return Promise.resolve(null)
  }
}

function animate(now: number) {  if (!renderer || !scene || !camera || disposed) return
  animationFrame = requestAnimationFrame(animate)
  // Some headless GPU/software renderers update matchMedia.matches before they
  // dispatch its change event. Keep the actual controls state in sync.
  if (motionPreference && controls && controls.enableDamping === motionPreference.matches) {
    applyReducedMotion(motionPreference.matches)
  }
  controls?.update()
  if (lesionGlowMaterial) {
    lesionGlowMaterial.opacity = motionPreference?.matches ? 0.24 : 0.18 + 0.08 * (0.5 + 0.5 * Math.sin(now / 520))
  }
  updateFlowAnimation(now)
  renderFrame()
  frameCount += 1
  if (now - lastFpsSample >= 1000) {
    fps = Math.round(((frameCount - lastFrameCount) * 1000) / (now - lastFpsSample))
    lastFrameCount = frameCount
    lastFpsSample = now
    updateStatusAttributes()
  }
}

function updateFlowAnimation(now: number) {
  if (!props.flowDemo || !activeFlowRoutes.length) {
    lastAnimationTime = now
    return
  }
  const elapsedMs = lastAnimationTime ? Math.min(now - lastAnimationTime, 100) : 0
  lastAnimationTime = now
  const playing = props.flowPlaying !== false && !(motionPreference?.matches ?? false)
  if (playing) {
    flowElapsedSeconds = (flowElapsedSeconds + (elapsedMs / 1000) * (props.flowSpeed || 1)) % flowAnimationDurationSeconds
  }
  if (now - lastFlowProgressEmission >= 100) {
    emit('flowProgress', flowElapsedSeconds)
    lastFlowProgressEmission = now
  }
}

function positionFlowParticles(pass: CoronaryFlowPass) {
  for (const route of activeFlowRoutes) {
    const pointCount = route.points.length
    if (pointCount < 2 || !route.particles.length) continue
    const affected = isAffectedRoute(route.route.routeId, activeScenario)
    const elapsed = flowElapsedSeconds * flowSpeedFactor(pass, affected, activeScenario.degree)
    const cutoff = pass === 'obstructed'
      && affected
      && activeScenario.degree === 'complete'
      ? activeLesionFractions.get(route.route.routeId) ?? activeScenario.lesionFraction
      : null
    for (let index = 0; index < route.particles.length; index += 1) {
      const progress = (elapsed / flowAnimationDurationSeconds + index / route.particles.length) % 1
      const particle = route.particles[index]
      if (cutoff !== null && progress > cutoff) {
        particle.visible = false
        continue
      }
      if (cutoff !== null) particle.visible = true
      const samplePosition = progress * (pointCount - 1)
      const before = Math.floor(samplePosition)
      const after = Math.min(before + 1, pointCount - 1)
      const fraction = samplePosition - before
      const from = route.points[before]
      const to = route.points[after]
      particle.position.set(
        from[0] + (to[0] - from[0]) * fraction,
        from[1] + (to[1] - from[1]) * fraction,
        from[2] + (to[2] - from[2]) * fraction,
      )
      particleDirection.set(to[0] - from[0], to[1] - from[1], to[2] - from[2])
      if (particleDirection.lengthSq() > 1e-12) {
        particleDirection.normalize()
        particleQuaternion.setFromUnitVectors(particleUp, particleDirection)
        particle.quaternion.copy(particleQuaternion)
      }
    }
  }
}

function collectRouteVisuals(phase: HraFlowPhase): FlowRouteVisual[] {
  const group = flowPhaseGroups.get(phase.phaseId)
  return phase.routes.flatMap((route) => {
    const materials = flowRouteMaterials.get(route.routeId)
    if (!materials) return []
    const particles: THREE.Object3D[] = []
    if (group) {
      for (const child of group.children) {
        if (child.name.startsWith(`animated flow particle · ${route.routeId} ·`)) particles.push(child)
      }
    }
    return [{
      route,
      points: route.points,
      particles,
      materials,
    }]
  })
}

function setGroupEmphasis(group: THREE.Group, emphasized: boolean) {
  group.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return
    const materials = Array.isArray(object.material) ? object.material : [object.material]
    for (const material of materials) {
      const base = material.userData.baseOpacity
      if (typeof base === 'number') {
        material.opacity = emphasized ? base : base * 0.45
        material.needsUpdate = true
      }
    }
  })
}

function disposeLesionMarker() {
  if (!lesionGroup) return
  lesionGroup.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return
    object.geometry.dispose()
    ownedGeometries.delete(object.geometry)
    const materials = Array.isArray(object.material) ? object.material : [object.material]
    for (const material of materials) {
      material.dispose()
      ownedMaterials.delete(material)
    }
  })
  lesionGroup.removeFromParent()
  lesionGroup = null
  lesionGlowMaterial = null
}

function syncLesionMarker() {
  disposeLesionMarker()
  activeScenario = getCoronaryScenario(props.coronaryScenario)
  activeLesionFractions = new Map()
  if (!modelRoot || !hasBlockage(activeScenario) || !activeScenario.lesionRouteId) return

  const arterialPhase = flowPhases.find((phase) => phase.phaseId === 'coronary-arterial-supply')
  const primary = arterialPhase?.routes.find((item) => item.routeId === activeScenario.lesionRouteId)
  const anchor = primary ? lesionAnchor(primary.points, activeScenario.lesionFraction) : null
  if (!anchor) return

  for (const routeId of activeScenario.routeIds) {
    const route = arterialPhase?.routes.find((item) => item.routeId === routeId)
    if (route) activeLesionFractions.set(routeId, nearestRouteFraction(route.points, anchor.point))
  }

  const complete = activeScenario.degree === 'complete'
  const group = new THREE.Group()
  group.name = `coronary lesion marker · ${activeScenario.id}`
  group.position.set(...anchor.point)
  group.visible = false

  const ringGeometry = new THREE.TorusGeometry(complete ? 0.0095 : 0.0078, complete ? 0.0028 : 0.0024, 8, 32)
  const ringMaterial = new THREE.MeshBasicMaterial({
    color: '#ffd166',
    transparent: true,
    opacity: 0.96,
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
  })
  const ring = new THREE.Mesh(ringGeometry, ringMaterial)
  ring.renderOrder = 12
  ring.quaternion.setFromUnitVectors(
    new THREE.Vector3(0, 0, 1),
    new THREE.Vector3(...anchor.tangent),
  )

  const glowGeometry = new THREE.SphereGeometry(complete ? 0.014 : 0.011, 12, 10)
  const glowMaterial = new THREE.MeshBasicMaterial({
    color: '#ffbb52',
    transparent: true,
    opacity: 0.24,
    depthTest: false,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    toneMapped: false,
  })
  const glow = new THREE.Mesh(glowGeometry, glowMaterial)
  glow.renderOrder = 11

  const plaqueGeometry = new THREE.SphereGeometry(complete ? 0.0038 : 0.0032, 10, 8)
  const plaqueMaterial = new THREE.MeshBasicMaterial({
    color: complete ? '#ff8350' : '#a94832',
    transparent: true,
    opacity: 0.92,
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
  })
  const plaque = new THREE.Mesh(plaqueGeometry, plaqueMaterial)
  plaque.renderOrder = 13

  group.add(ring, glow, plaque)
  if (complete) {
    const clotGeometry = new THREE.SphereGeometry(0.0034, 10, 8)
    const clotMaterial = new THREE.MeshBasicMaterial({
      color: '#6e241d',
      transparent: true,
      opacity: 0.96,
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
    })
    const clot = new THREE.Mesh(clotGeometry, clotMaterial)
    clot.renderOrder = 14
    group.add(clot)
    ownedGeometries.add(clotGeometry)
    ownedMaterials.add(clotMaterial)

    for (let index = 1; index <= 3; index += 1) {
      const upstreamOffset = -0.010 * index
      const position = new THREE.Vector3(
        anchor.tangent[0] * upstreamOffset,
        anchor.tangent[1] * upstreamOffset,
        anchor.tangent[2] * upstreamOffset,
      )
      const particleGeometry = new THREE.SphereGeometry(0.0023, 10, 8)
      const particleMaterial = new THREE.MeshBasicMaterial({
        color: '#fff6d8',
        transparent: true,
        opacity: 0.98,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
      })
      const particle = new THREE.Mesh(particleGeometry, particleMaterial)
      particle.position.copy(position)
      particle.renderOrder = 15
      group.add(particle)
      ownedGeometries.add(particleGeometry)
      ownedMaterials.add(particleMaterial)
    }

  }

  for (const routeId of activeScenario.routeIds) {
    const route = arterialPhase?.routes.find((item) => item.routeId === routeId)
    const fraction = activeLesionFractions.get(routeId)
    if (!route || fraction === undefined || fraction <= 0) continue
    const cursor = fraction * (route.points.length - 1)
    const before = Math.floor(cursor)
    const after = Math.min(before + 1, route.points.length - 1)
    const t = cursor - before
    const points = route.points.slice(0, before + 1).map((point) => new THREE.Vector3(
      point[0] - anchor.point[0],
      point[1] - anchor.point[1],
      point[2] - anchor.point[2],
    ))
    const from = route.points[before]
    const to = route.points[after]
    const endpoint = new THREE.Vector3(
      from[0] + (to[0] - from[0]) * t - anchor.point[0],
      from[1] + (to[1] - from[1]) * t - anchor.point[1],
      from[2] + (to[2] - from[2]) * t - anchor.point[2],
    )
    if (!points.length || points[points.length - 1].distanceToSquared(endpoint) > 1e-10) points.push(endpoint)
    if (points.length < 2) continue
    const curve = new THREE.CatmullRomCurve3(points, false, 'centripetal')
    const highlightGeometry = new THREE.TubeGeometry(curve, Math.max(12, Math.min(128, (points.length - 1) * 6)), FLOW_TUBE_RADIUS * 1.3, 8, false)
    const highlightMaterial = new THREE.MeshBasicMaterial({
      color: complete ? '#ffad57' : '#ffd166',
      transparent: true,
      opacity: 0.9,
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
    })
    const highlight = new THREE.Mesh(highlightGeometry, highlightMaterial)
    highlight.name = `flow reaches coronary lesion · ${routeId}`
    highlight.renderOrder = 14
    group.add(highlight)
    ownedGeometries.add(highlightGeometry)
    ownedMaterials.add(highlightMaterial)

    const downstreamPoints = [
      endpoint,
      ...route.points.slice(after).map((point) => new THREE.Vector3(
        point[0] - anchor.point[0],
        point[1] - anchor.point[1],
        point[2] - anchor.point[2],
      )),
    ]
    if (downstreamPoints.length >= 2) {
      const downstreamCurve = new THREE.CatmullRomCurve3(downstreamPoints, false, 'centripetal')
      const downstreamGeometry = new THREE.TubeGeometry(downstreamCurve, Math.max(12, Math.min(128, (downstreamPoints.length - 1) * 6)), FLOW_TUBE_RADIUS * 1.15, 8, false)
      const downstreamMaterial = new THREE.MeshBasicMaterial({
        color: complete ? '#657387' : '#939aa6',
        transparent: true,
        opacity: complete ? 0.9 : 0.86,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
      })
      const downstream = new THREE.Mesh(downstreamGeometry, downstreamMaterial)
      downstream.name = `reduced downstream flow · ${routeId}`
      downstream.renderOrder = 13
      group.add(downstream)
      ownedGeometries.add(downstreamGeometry)
      ownedMaterials.add(downstreamMaterial)
    }
  }

  modelRoot.add(group)
  lesionGroup = group
  lesionGlowMaterial = glowMaterial
  ownedGeometries.add(ringGeometry)
  ownedGeometries.add(glowGeometry)
  ownedGeometries.add(plaqueGeometry)
  ownedMaterials.add(ringMaterial)
  ownedMaterials.add(glowMaterial)
  ownedMaterials.add(plaqueMaterial)
}

function addHraFlowOverlay(root: THREE.Group, flowData: HraFlowData) {
  flowPhases = flowData.phases
  flowMeshNames = new Set(flowPhases.flatMap((phase) => phase.routes.flatMap((route) => route.meshNames)))
  for (const phase of flowPhases) {
    const phaseGroup = new THREE.Group()
    phaseGroup.name = `HRA flow phase · ${phase.phaseId}`
    phaseGroup.visible = false
    for (const route of phase.routes) {
      const points = route.points
      const curve = new THREE.CatmullRomCurve3(points.map((point) => new THREE.Vector3(...point)), false, 'centripetal')

      const glowGeometry = new THREE.TubeGeometry(curve, points.length * 2, FLOW_TUBE_GLOW_RADIUS, 8, false)
      const glowMaterial = new THREE.MeshBasicMaterial({
        color: phase.color,
        transparent: true,
        opacity: 0.18,
        depthTest: false,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      })
      glowMaterial.userData.baseOpacity = 0.18
      glowMaterial.userData.baseColor = glowMaterial.color.clone()
      const glowLine = new THREE.Mesh(glowGeometry, glowMaterial)
      glowLine.name = `HRA flow glow · ${route.routeId}`
      glowLine.renderOrder = 5
      phaseGroup.add(glowLine)
      ownedGeometries.add(glowGeometry)
      ownedMaterials.add(glowMaterial)

      const tubeGeometry = new THREE.TubeGeometry(curve, points.length * 2, FLOW_TUBE_RADIUS, 8, false)
      const tubeMaterial = new THREE.MeshBasicMaterial({
        color: phase.color,
        transparent: true,
        opacity: 0.95,
        depthTest: false,
        depthWrite: false,
        blending: THREE.NormalBlending,
        toneMapped: false,
      })
      tubeMaterial.userData.baseOpacity = 0.95
      tubeMaterial.userData.baseColor = tubeMaterial.color.clone()
      const flowLine = new THREE.Mesh(tubeGeometry, tubeMaterial)
      flowLine.name = `HRA flow route · ${route.routeId}`
      flowLine.renderOrder = 6
      phaseGroup.add(flowLine)
      ownedGeometries.add(tubeGeometry)
      ownedMaterials.add(tubeMaterial)

      const particleGeometry = new THREE.ConeGeometry(FLOW_PARTICLE_RADIUS, FLOW_PARTICLE_RADIUS * 3, 8)
      const haloGeometry = new THREE.SphereGeometry(FLOW_PARTICLE_GLOW_RADIUS, 10, 8)
      const particleMaterial = new THREE.MeshBasicMaterial({
        color: '#fff6cf',
        transparent: true,
        opacity: 0.98,
        depthTest: false,
        depthWrite: false,
        blending: THREE.NormalBlending,
        toneMapped: false,
      })
      particleMaterial.userData.baseOpacity = 0.98
      const haloMaterial = new THREE.MeshBasicMaterial({
        color: phase.color,
        transparent: true,
        opacity: 0.2,
        depthTest: false,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      })
      haloMaterial.userData.baseOpacity = 0.2
      haloMaterial.userData.baseColor = haloMaterial.color.clone()
      ownedGeometries.add(particleGeometry)
      ownedGeometries.add(haloGeometry)
      ownedMaterials.add(particleMaterial)
      ownedMaterials.add(haloMaterial)
      flowRouteMaterials.set(route.routeId, {
        tube: tubeMaterial,
        glow: glowMaterial,
        particle: particleMaterial,
        halo: haloMaterial,
      })
      const particleCount = Math.max(2, Math.min(6, Math.ceil(route.pathLengthModelUnits / 0.075)))
      const particles = Array.from({ length: particleCount }, (_, index) => {
        const particle = new THREE.Group()
        particle.name = `animated flow particle · ${route.routeId} · ${index + 1}`
        const core = new THREE.Mesh(particleGeometry, particleMaterial)
        core.renderOrder = 9
        const halo = new THREE.Mesh(haloGeometry, haloMaterial)
        halo.renderOrder = 8
        particle.add(core, halo)
        phaseGroup.add(particle)
        return particle
      })
    }
    flowPhaseGroups.set(phase.phaseId, phaseGroup)
    root.add(phaseGroup)
  }
  syncLesionMarker()
  setFlowPhase(props.flowPhaseId || flowPhases[0]?.phaseId)
}

function setFlowPhase(phaseId?: string) {
  const phase = flowPhases.find((item) => item.phaseId === phaseId) || flowPhases[0]
  if (!phase) return
  const referenceIds = phase.routes.length
    ? []
    : referencePhaseIds(phase.phaseId).filter((id) => flowPhaseGroups.has(id))
  activeFlowReferenceIds = [...referenceIds]
  const visibleIds = new Set([phase.phaseId, ...referenceIds])
  for (const [id, group] of flowPhaseGroups) {
    group.visible = visibleIds.has(id)
    setGroupEmphasis(group, id === phase.phaseId)
  }
  activeFlowPhase = phase
  const phasesToShow = [
    phase,
    ...referenceIds
      .map((id) => flowPhases.find((item) => item.phaseId === id))
      .filter((item): item is HraFlowPhase => Boolean(item)),
  ]
  activeFlowRoutes = phasesToShow.flatMap(collectRouteVisuals)
  lesionPhaseActive = activeFlowRoutes.some((visual) => isAffectedRoute(visual.route.routeId, activeScenario))
  restoreMaterials()
  styleFlowVessels(phasesToShow.flatMap((item) => item.routes.flatMap((route) => route.meshNames)))
  setInternalView(true, false)
  flowElapsedSeconds = 0
  emit('flowProgress', flowElapsedSeconds)
  updateStatusAttributes()
}

function setView(view: 'front' | 'back' | 'left') {
  if (!camera || !controls) return
  const { displayRadius, distance } = currentViewMetrics()
  controls.target.set(0, 0, 0)
  if (view === 'front') camera.position.set(0, displayRadius * 0.18, distance)
  else if (view === 'back') camera.position.set(0, displayRadius * 0.18, -distance)
  else camera.position.set(-distance, displayRadius * 0.18, 0)
  camera.lookAt(0, 0, 0)
  controls.update()
}

function reset() {
  setInternalView(Boolean(props.flowDemo))
  for (const [meshName, mesh] of meshByName) {
    mesh.visible = props.mode !== 'reference' || !peripheralMeshNames.has(meshName)
  }
  setView('front')
  assignSelection(null)
}

function setMeshVisible(meshName: string, visible: boolean) {
  const mesh = meshByName.get(meshName)
  if (!mesh) return
  mesh.visible = visible
  if (!visible && selectedMeshName.value === meshName) assignSelection(null)
}

function setAllMeshesVisible(visible: boolean) {
  for (const mesh of meshByName.values()) mesh.visible = visible
  if (!visible) assignSelection(null)
}

function isolateMesh(meshName: string) {
  if (!meshByName.has(meshName)) return
  for (const [name, mesh] of meshByName) mesh.visible = name === meshName
  assignSelection(meshName)
  focusMesh(meshName)
}

function focusMesh(meshName: string) {
  const mesh = meshByName.get(meshName)
  if (!mesh || !mesh.visible || !camera || !controls) return
  const center = new THREE.Box3().setFromObject(mesh).getCenter(new THREE.Vector3())
  const cameraOffset = camera.position.clone().sub(controls.target)
  controls.target.copy(center)
  camera.position.copy(center).add(cameraOffset)
  camera.lookAt(center)
  controls.update()
}

function showWholeModel() {
  if (!modelRoot || !camera || !controls) return
  setAllMeshesVisible(true)
  const bounds = new THREE.Box3().setFromObject(modelRoot)
  const sphere = bounds.getBoundingSphere(new THREE.Sphere())
  const center = sphere.center
  const distance = sphere.radius / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.16
  controls.target.copy(center)
  camera.position.copy(center).add(new THREE.Vector3(0, 0, distance))
  camera.lookAt(center)
  controls.update()
}

function resetFlow() {
  flowElapsedSeconds = 0
  emit('flowProgress', flowElapsedSeconds)
}

function setInternalView(enabled: boolean, refreshSelection = true) {
  if (props.mode !== 'reference') return
  const changed = internalViewEnabled !== enabled
  internalViewEnabled = enabled
  for (const meshName of heartChamberMeshNames) {
    const mesh = meshByName.get(meshName)
    if (!mesh) continue
    const base = baseMaterials.get(mesh)
    if (!base) continue
    const materials = Array.isArray(base) ? base : [base]
    for (const entry of materials) {
      const original = baseMaterialStates.get(entry)
      if (!original) continue
      entry.transparent = enabled || original.transparent
      entry.opacity = enabled ? 0.2 : original.opacity
      entry.depthWrite = enabled ? false : original.depthWrite
      entry.needsUpdate = true
    }
  }
  if (refreshSelection && selectedMeshName.value) {
    restoreMaterials()
    const selectedMesh = meshByName.get(selectedMeshName.value)
    if (selectedMesh) highlightMesh(selectedMesh)
  }
  if (changed) emit('internalViewChange', enabled)
}

async function init() {
  cleanup()
  disposed = false
  state.value = 'loading'
  errorMessage.value = ''
  bytesLoaded.value = 0
  assetBytes.value = 0
  assetLoadMs.value = 0
  internalViewEnabled = false
  flowPhases = []
  flowPhaseGroups = new Map()
  flowRouteMaterials.clear()
  activeFlowPhase = null
  activeFlowRoutes = []
  flowMeshNames = new Set()
  activeScenario = getCoronaryScenario(props.coronaryScenario)
  activeLesionFractions = new Map()
  lesionPhaseActive = false
  flowElapsedSeconds = 0
  lastAnimationTime = 0
  lastFlowProgressEmission = 0
  if (!host.value) return
  const asset = currentAsset()
  const { displayRadius, distance } = currentViewMetrics()
  const isDisplayModel = props.mode !== 'reference'
  const transparentShowcase = props.mode === 'showcase'

  try {
    scene = new THREE.Scene()
    scene.background = transparentShowcase ? null : new THREE.Color('#0a0d13')
    camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100)
    camera.position.set(0, 0, distance)

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: transparentShowcase, powerPreference: 'high-performance' })
    if (transparentShowcase) renderer.setClearColor(0x000000, 0)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(host.value.clientWidth, host.value.clientHeight)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = isDisplayModel ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping
    renderer.toneMappingExposure = isDisplayModel ? 1.04 : 1
    renderer.domElement.tabIndex = 0
    updateCanvasAriaLabel()
    renderer.domElement.dataset.testid = 'heart-canvas'
    host.value.appendChild(renderer.domElement)

    scene.add(new THREE.HemisphereLight(0xffffff, 0x6f7680, isDisplayModel ? 1.55 : 2))
    const keyLight = new THREE.DirectionalLight(0xffffff, isDisplayModel ? 1.3 : 2.2)
    keyLight.position.set(2.5, 3.5, 4)
    scene.add(keyLight)
    const fillLight = new THREE.DirectionalLight(0xffffff, isDisplayModel ? 0.85 : 1.1)
    fillLight.position.set(-3, 0.5, 3)
    scene.add(fillLight)
    if (isDisplayModel) {
      const rimLight = new THREE.DirectionalLight(0xffe6df, 0.3)
      rimLight.position.set(-1.5, 1.5, -4)
      scene.add(rimLight)
    }

    controls = new OrbitControls(camera, renderer.domElement)
    motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)')
    motionPreference.addEventListener('change', handleMotionPreferenceChange)
    applyReducedMotion(motionPreference.matches)
    controls.dampingFactor = 0.08
    controls.minDistance = displayRadius * 1.8
    controls.target.set(0, 0, 0)
    renderer.domElement.addEventListener('pointerdown', handlePointerDown)
    renderer.domElement.addEventListener('pointerup', handlePointerUp)

    resizeObserver = new ResizeObserver(() => {
      if (!renderer || !camera || !host.value) return
      const width = Math.max(host.value.clientWidth, 1)
      const height = Math.max(host.value.clientHeight, 1)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
      renderer.setSize(width, height)
    })
    resizeObserver.observe(host.value)

    if (!crypto.subtle) throw new Error('当前浏览器无法执行模型完整性校验')
    abortController = new AbortController()
    const startedAt = performance.now()
    const [response, flowResponse] = await Promise.all([
      fetch(asset.file, { signal: abortController.signal }),
      props.flowDemo ? fetch(flowManifest.routes.file, { signal: abortController.signal }) : Promise.resolve(null),
    ])
    if (!response.ok) throw new Error('模型请求失败：' + response.status)
    if (flowResponse && !flowResponse.ok) throw new Error('心脏血流路径文件请求失败：' + flowResponse.status)
    const buffer = await response.arrayBuffer()
    const flowBuffer = flowResponse ? await flowResponse.arrayBuffer() : null
    bytesLoaded.value = buffer.byteLength + (flowBuffer?.byteLength ?? 0)
    assetBytes.value = bytesLoaded.value
    const digest = await crypto.subtle.digest('SHA-256', buffer)
    const actualHash = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('')
    if (actualHash !== asset.sha256) throw new Error('模型 SHA-256 与审核清单不匹配')
    let hraFlowData: HraFlowData | null = null
    if (flowBuffer) {
      const flowDigest = await crypto.subtle.digest('SHA-256', flowBuffer)
      const actualFlowHash = Array.from(new Uint8Array(flowDigest), (byte) => byte.toString(16).padStart(2, '0')).join('')
      if (actualFlowHash !== flowManifest.routes.sha256) throw new Error('心脏血流路径 SHA-256 与审核清单不匹配')
      const parsedFlow = JSON.parse(new TextDecoder().decode(flowBuffer)) as HraFlowData
      if (
        parsedFlow.schemaVersion !== '2.0.0'
        || parsedFlow.sourceAssetId !== flowManifest.sourceAsset.assetId
        || parsedFlow.sourceAssetSha256 !== actualHash
        || parsedFlow.method !== flowManifest.routes.method
        || parsedFlow.flowModel !== flowManifest.routes.flowModel
        || parsedFlow.animationDurationSeconds !== flowManifest.routes.animationDurationSeconds
        || parsedFlow.routeCount !== flowManifest.routes.count
        || parsedFlow.phaseCount !== flowManifest.routes.phaseCount
        || parsedFlow.phases.length !== flowManifest.routes.phaseCount
      ) {
        throw new Error('心脏血流路径数据与当前 HRA 模型清单不匹配')
      }
      const expectedPhases = flowManifest.routes.phases
      const routeIds = new Set<string>()
      for (const phase of parsedFlow.phases) {
        const expected = expectedPhases.find((item) => item.phaseId === phase.phaseId)
        if (!expected || expected.mode !== phase.mode || expected.routes.length !== phase.routes.length) {
          throw new Error(`血流阶段 ${phase.phaseId} 与审核清单不匹配`)
        }
        if (phase.routes.some((flowRoute, index) => {
          const expectedRoute = expected.routes[index]
          routeIds.add(flowRoute.routeId)
          return flowRoute.routeId !== expectedRoute.routeId
            || flowRoute.meshNames.length < 2
            || flowRoute.meshNames.some((name) => !asset.meshNames.includes(name))
            || flowRoute.points.length < 2
            || flowRoute.points.some((point) => point.length !== 3 || point.some((coordinate) => !Number.isFinite(coordinate)))
        })) {
          throw new Error(`血流阶段 ${phase.phaseId} 中的网格路径校验失败`)
        }
      }
      if (routeIds.size !== parsedFlow.routeCount) throw new Error('心脏血流路径数量与清单不匹配')
      flowMeshNames = new Set(parsedFlow.phases.flatMap((phase) => phase.routes.flatMap((route) => route.meshNames)))
      hraFlowData = parsedFlow
    }

    const loader = new GLTFLoader()
    const gltf = await loader.parseAsync(buffer, '/assets/')
    modelRoot = gltf.scene
    modelRoot.traverse((object) => {
      if (!(object as THREE.Mesh).isMesh) return
      const mesh = object as THREE.Mesh
      ownedGeometries.add(mesh.geometry)
      const original = mesh.material
      if (Array.isArray(original)) {
        original.forEach((material) => ownedMaterials.add(material))
      } else {
        ownedMaterials.add(original)
      }
      const base = cloneMaterial(original)
      const baseList = Array.isArray(base) ? base : [base]
      for (const material of baseList) {
        ownedMaterials.add(material)
        baseMaterialStates.set(material, {
          transparent: material.transparent,
          opacity: material.opacity,
          depthWrite: material.depthWrite,
        })
      }
      baseMaterials.set(mesh, base)
      mesh.material = base
      meshByName.set(mesh.name, mesh)
    })
    scene.add(modelRoot)
    const focusBounds = new THREE.Box3()
    for (const [meshName, mesh] of meshByName) {
      if (!isDisplayModel && heartCoreMeshNames.has(meshName)) {
        focusBounds.union(new THREE.Box3().setFromObject(mesh))
      }
      mesh.visible = isDisplayModel || !peripheralMeshNames.has(meshName) || flowMeshNames.has(meshName)
    }
    const bounds = isDisplayModel ? new THREE.Box3().setFromObject(modelRoot) : focusBounds
    const center = bounds.getCenter(new THREE.Vector3())
    const sphere = bounds.getBoundingSphere(new THREE.Sphere())
    const displayScale = displayRadius / Math.max(sphere.radius, 0.0001)
    modelRoot.scale.setScalar(displayScale)
    modelRoot.position.copy(center).multiplyScalar(-displayScale)
    controls.minDistance = displayRadius * 1.8
    const fullBounds = new THREE.Box3().setFromObject(modelRoot)
    const fullSphere = fullBounds.getBoundingSphere(new THREE.Sphere())
    controls.maxDistance = Math.max(displayRadius * 8, fullSphere.radius * 4.5)
    if (props.flowDemo && hraFlowData) {
      addHraFlowOverlay(modelRoot, hraFlowData)
      setInternalView(true, false)
    }
    camera.position.set(0, displayRadius * 0.18, distance)
    controls.target.set(0, 0, 0)
    camera.lookAt(0, 0, 0)
    controls.update()
    state.value = 'ready'
    assetLoadMs.value = performance.now() - startedAt
    updateStatusAttributes()
    if (props.flowDemo) emit('flowProgress', flowElapsedSeconds)
    emit('assetReady', { mode: props.mode })
    focusEntity(props.entityId)
    if (import.meta.env.DEV) {
      const debugWindow = window as DebugWindow
      debugApi = {
        pickPoint: findVisiblePoint,
        stats: () => ({
          state: state.value,
          fps,
          frames: frameCount,
          geometries: renderer?.info.memory.geometries ?? 0,
          textures: renderer?.info.memory.textures ?? 0,
          triangles: renderer?.info.render.triangles ?? 0,
          webglRenderer: (() => {
            const gl = renderer?.getContext()
            const extension = gl?.getExtension('WEBGL_debug_renderer_info')
            return gl
              ? gl.getParameter(extension?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER)
              : ''
          })(),
          ownedGeometryCount: ownedGeometries.size,
          visibleMeshCount: Array.from(meshByName.values()).filter((mesh) => mesh.visible).length,
          cameraPosition: camera?.position.toArray() ?? [],
          ownedMaterials: ownedMaterials.size,
          assetBytes: assetBytes.value,
          assetLoadMs: Math.round(assetLoadMs.value),
          mode: props.mode,
          flowDemo: Boolean(props.flowDemo),
          flowPhaseId: activeFlowPhase?.phaseId ?? null,
          flowPhaseTitle: activeFlowPhase?.title ?? null,
          flowRouteIds: activeFlowRoutes.map((route) => route.route.routeId),
          flowPathCount: activeFlowRoutes.length,
          flowReferencePhaseIds: activeFlowReferenceIds,
          flowReferenceActive: activeFlowReferenceIds.length > 0,
          coronaryScenarioId: activeScenario.id,
          coronaryDegree: activeScenario.degree,
          coronaryCompare: compareActive(),
          coronaryLesionRouteId: activeScenario.lesionRouteId,
          coronaryLesionPhaseActive: lesionPhaseActive,
          coronaryLesionVisible: lesionGroup?.visible ?? false,
          coronaryLesionFractions: Object.fromEntries(activeLesionFractions),
          coronaryAffectedRouteIds: activeFlowRoutes
            .filter((visual) => isAffectedRoute(visual.route.routeId, activeScenario))
            .map((visual) => visual.route.routeId),
          flowParticleVisibleCount: activeFlowRoutes.reduce(
            (sum, visual) => sum + visual.particles.filter((particle) => particle.visible).length,
            0,
          ),
          flowParticleHiddenCount: activeFlowRoutes.reduce(
            (sum, visual) => sum + visual.particles.filter((particle) => !particle.visible).length,
            0,
          ),
          flowPathPointCount: activeFlowRoutes.reduce((sum, route) => sum + route.points.length, 0),
          flowParticleCount: activeFlowRoutes.reduce((sum, route) => sum + route.particles.length, 0),
          flowMeshNames: Array.from(flowMeshNames),
          flowTimeSeconds: Number(flowElapsedSeconds.toFixed(3)),
          reducedMotion: motionPreference?.matches ?? false,
          dampingEnabled: controls?.enableDamping ?? false,
          meshNames: Array.from(meshByName.keys()),
          selectedMeshName: selectedMeshName.value,
          internalViewEnabled,
          chamberMaterialStates: Array.from(heartChamberMeshNames, (meshName) => {
            const mesh = meshByName.get(meshName)
            const materials = mesh ? (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) : []
            return {
              meshName,
              materials: materials.map((material) => ({
                transparent: material.transparent,
                opacity: material.opacity,
                depthWrite: material.depthWrite,
              })),
            }
          }),
        }),
      }
      debugWindow.__cardioAtlasDebug = debugApi
      const instances = debugWindow.__cardioAtlasDebugInstances || {}
      instances[props.mode] = debugApi
      debugWindow.__cardioAtlasDebugInstances = instances
    }
    animationFrame = requestAnimationFrame(animate)
  } catch (cause) {
    if (disposed) return
    cleanup()
    state.value = 'failed'
    errorMessage.value = cause instanceof Error ? cause.message : '模型加载失败'
    emit('assetError', { mode: props.mode, message: errorMessage.value })
  }
}

function cleanup() {
  disposed = true
  cancelAnimationFrame(animationFrame)
  motionPreference?.removeEventListener('change', handleMotionPreferenceChange)
  motionPreference = null
  abortController?.abort()
  abortController = null
  resizeObserver?.disconnect()
  resizeObserver = null
  if (renderer) {
    renderer.domElement.removeEventListener('pointerdown', handlePointerDown)
    renderer.domElement.removeEventListener('pointerup', handlePointerUp)
  }
  controls?.dispose()
  controls = null
  lesionGroup?.removeFromParent()
  lesionGroup = null
  lesionGlowMaterial = null
  lesionPhaseActive = false
  activeLesionFractions = new Map()
  if (modelRoot) {
    const geometries = new Set<THREE.BufferGeometry>()
    modelRoot.traverse((object) => {
      const renderable = object as THREE.Mesh | THREE.LineSegments | THREE.Points
      if ('geometry' in renderable && renderable.geometry?.isBufferGeometry) geometries.add(renderable.geometry)
    })
    geometries.forEach((geometry) => geometry.dispose())
  }
  ownedGeometries.clear()
  const textures = new Set<THREE.Texture>()
  for (const material of ownedMaterials) {
    for (const value of Object.values(material)) {
      if ((value as THREE.Texture | undefined)?.isTexture) textures.add(value as THREE.Texture)
    }
    material.dispose()
  }
  for (const texture of textures) texture.dispose()
  ownedMaterials.clear()
  baseMaterials.clear()
  baseMaterialStates.clear()
  meshByName.clear()
  internalViewEnabled = false
  flowPhases = []
  flowPhaseGroups.clear()
  flowRouteMaterials.clear()
  activeFlowPhase = null
  activeFlowRoutes = []
  flowMeshNames = new Set()
  if (host.value && renderer?.domElement.parentElement === host.value) {
    host.value.removeChild(renderer.domElement)
  }
  renderer?.dispose()
  renderer?.forceContextLoss()
  renderer = null
  scene = null
  camera = null
  modelRoot = null
  const debugWindow = window as DebugWindow
  const instances = debugWindow.__cardioAtlasDebugInstances
  if (debugApi && instances?.[props.mode] === debugApi) delete instances[props.mode]
  if (debugApi && debugWindow.__cardioAtlasDebug === debugApi) {
    debugWindow.__cardioAtlasDebug = instances?.reference || instances?.showcase
  }
  debugApi = null
}

watch(() => props.entityId, (id) => {
  if (state.value === 'ready' && props.mode === 'reference') focusEntity(id)
})
watch(() => [props.mode, props.flowDemo] as const, ([mode, flowDemo], [previousMode, previousFlowDemo]) => {
  if (mode !== previousMode || flowDemo !== previousFlowDemo) void init()
})
watch(() => props.flowPhaseId, (phaseId) => {
  if (state.value === 'ready' && props.flowDemo) setFlowPhase(phaseId)
})
watch(() => props.coronaryScenario, () => {
  syncLesionMarker()
  lesionPhaseActive = activeFlowRoutes.some((visual) => isAffectedRoute(visual.route.routeId, activeScenario))
  updateCanvasAriaLabel()
  if (state.value === 'ready') updateStatusAttributes()
})
watch(() => props.coronaryCompare, () => {
  updateCanvasAriaLabel()
  if (state.value === 'ready') updateStatusAttributes()
})

onMounted(init)
onBeforeUnmount(cleanup)

defineExpose({
  retry: init,
  reset,
  setView,
  captureFrame,
  clearSelection: () => assignSelection(null),
  selectEntity: (id: string) => focusEntity(id),
  selectMesh: (name: string) => {
    assignSelection(name)
    focusMesh(name)
  },
  focusMesh,
  showWholeModel,
  setInternalView,
  resetFlow,
  setFlowPhase,
  setMeshVisible,
  setAllMeshesVisible,
  isolateMesh,
})
</script>

<template>
  <div class="heart-canvas-wrap">
    <div
      ref="host"
      class="heart-canvas-host"
      data-testid="asset-loading"
      :data-model-mode="props.mode"
      :data-state="state"
      :aria-busy="state === 'loading'"
    >
      <div v-if="state === 'loading'" class="canvas-overlay" role="status">
        <strong>正在验证并载入模型</strong>
        <span>{{ bytesLoaded ? bytesLoaded.toLocaleString() + ' bytes' : '等待模型文件' }}</span>
      </div>
      <div v-else-if="state === 'failed'" class="canvas-overlay canvas-error" role="alert">
        <strong>3D 模型暂不可用</strong>
        <span>{{ errorMessage }}</span>
        <el-button size="small" @click="init">重试</el-button>
      </div>
      <span v-if="state === 'ready' && !props.hideCredit" class="canvas-credit">
        {{ props.flowDemo ? 'Human Reference Atlas · 同一 HRA 心脏模型叠加冠脉路径' : props.mode === 'showcase' ? 'neshallads · Sketchfab · CC BY 4.0 · 整体外观' : 'HRA · CC BY 4.0 · 静态细部定位' }}
      </span>
    </div>
  </div>
</template>
