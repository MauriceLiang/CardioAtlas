<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import modelManifest from '../../../../data/assets/model_asset_manifest.json'
import cfdManifest from '../../../../data/assets/coronary_cfd_asset_manifest.json'
import meshMap from '../../../../data/assets/mesh_map.json'
import { heartChamberMeshNames, heartCoreMeshNames, internalStructureMeshNames, peripheralMeshNames } from './modelViewConfig'

type LoadState = 'loading' | 'ready' | 'failed'
type ModelMode = 'showcase' | 'previous' | 'reference'
type Selection = { meshName: string; entityId: string | null }
type DebugApi = {
  pickPoint: (meshName: string) => { x: number; y: number } | null
  stats: () => Record<string, unknown>
}
type DebugWindow = Window & {
  __cardioAtlasDebug?: DebugApi
  __cardioAtlasDebugInstances?: Partial<Record<ModelMode, DebugApi>>
}
type CfdTrajectory = {
  emissionPhaseSeconds: number
  durationSeconds: number
  points: [number, number, number][]
}
type CfdFlowData = {
  schemaVersion: string
  sourceCase: string
  sourceDataSha256: string
  cycleDurationSeconds: number
  integrationStepSeconds: number
  trajectoryCount: number
  trajectories: CfdTrajectory[]
}

const props = defineProps<{
  entityId: string | null
  mode: ModelMode
  flowDemo?: boolean
  flowPlaying?: boolean
  flowSpeed?: number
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
let flowElapsedSeconds = cfdManifest.simulation.cycleDurationSeconds / 2
let lastAnimationTime = 0
let lastFlowProgressEmission = 0
let flowTrajectories: CfdTrajectory[] = []
let flowParticleAttribute: THREE.BufferAttribute | null = null
const meshByName = new Map<string, THREE.Mesh>()
const baseMaterials = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>()
const baseMaterialStates = new Map<THREE.Material, { transparent: boolean; opacity: number; depthWrite: boolean }>()
const ownedMaterials = new Set<THREE.Material>()
const ownedGeometries = new Set<THREE.BufferGeometry>()
const raycaster = new THREE.Raycaster()
const pointer = new THREE.Vector2()
const viewMetrics: Record<ModelMode, { displayRadius: number; distance: number }> = {
  showcase: { displayRadius: 1.15, distance: 3.795 },
  previous: { displayRadius: 1.15, distance: 3.795 },
  reference: { displayRadius: 0.62, distance: 2.108 },
}

function currentAsset() {
  if (props.flowDemo) return cfdManifest.boundarySurface
  if (props.mode === 'reference') return modelManifest.asset
  return props.mode === 'previous' ? modelManifest.previousShowcase : modelManifest.showcase
}

function currentViewMetrics() {
  return props.flowDemo ? { displayRadius: 1.15, distance: 2.85 } : viewMetrics[props.mode]
}

const mapByMesh = new Map<string, string>()
for (const mapping of meshMap.mappings) {
  for (const meshName of mapping.meshNames) mapByMesh.set(meshName, mapping.entityId)
}

function assignSelection(meshName: string | null) {
  restoreMaterials()
  if (!meshName) {
    selectedMeshName.value = ''
    setInternalView(false, false)
    emit('select', null)
    return
  }

  const mesh = meshByName.get(meshName)
  if (!mesh) return
  selectedMeshName.value = meshName
  setInternalView(internalStructureMeshNames.has(meshName), false)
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

function handlePointerDown(event: PointerEvent) {
  pointerStart = { x: event.clientX, y: event.clientY }
}

function handlePointerUp(event: PointerEvent) {
  if (props.mode !== 'reference' || !renderer || !camera || !modelRoot || !pointerStart) return
  const moved = Math.hypot(event.clientX - pointerStart.x, event.clientY - pointerStart.y)
  pointerStart = null
  if (moved > 6) return

  const rect = renderer.domElement.getBoundingClientRect()
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1
  raycaster.setFromCamera(pointer, camera)
  const hit = raycaster.intersectObject(modelRoot, true).find((item) => {
    const mesh = item.object as THREE.Mesh
    return mesh.isMesh && mesh.visible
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
      return candidate.isMesh && candidate.visible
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
  host.value.dataset.cfdTrajectories = String(flowTrajectories.length)
  host.value.dataset.flowTime = flowElapsedSeconds.toFixed(3)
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

function animate(now: number) {
  if (!renderer || !scene || !camera || disposed) return
  animationFrame = requestAnimationFrame(animate)
  // Some headless GPU/software renderers update matchMedia.matches before they
  // dispatch its change event. Keep the actual controls state in sync.
  if (motionPreference && controls && controls.enableDamping === motionPreference.matches) {
    applyReducedMotion(motionPreference.matches)
  }
  controls?.update()
  updateFlowAnimation(now)
  renderer.render(scene, camera)
  frameCount += 1
  if (now - lastFpsSample >= 1000) {
    fps = Math.round(((frameCount - lastFrameCount) * 1000) / (now - lastFpsSample))
    lastFrameCount = frameCount
    lastFpsSample = now
    updateStatusAttributes()
  }
}

function updateFlowAnimation(now: number) {
  if (!props.flowDemo || !flowParticleAttribute) {
    lastAnimationTime = now
    return
  }
  const elapsedMs = lastAnimationTime ? Math.min(now - lastAnimationTime, 100) : 0
  lastAnimationTime = now
  const playing = props.flowPlaying !== false && !(motionPreference?.matches ?? false)
  if (playing) {
    const cycleSeconds = cfdManifest.simulation.cycleDurationSeconds
    flowElapsedSeconds = (flowElapsedSeconds + (elapsedMs / 1000) * (props.flowSpeed || 1)) % cycleSeconds
    positionFlowParticles()
  }
  if (now - lastFlowProgressEmission >= 100) {
    emit('flowProgress', flowElapsedSeconds)
    lastFlowProgressEmission = now
  }
}

function positionFlowParticles() {
  if (!flowParticleAttribute) return
  const cycleSeconds = cfdManifest.simulation.cycleDurationSeconds
  const stepSeconds = cfdManifest.pathlines.integrationStepSeconds
  const positions = flowParticleAttribute.array as Float32Array
  for (let index = 0; index < flowTrajectories.length; index += 1) {
    const trajectory = flowTrajectories[index]
    const age = (flowElapsedSeconds - trajectory.emissionPhaseSeconds + cycleSeconds) % cycleSeconds
    const targetOffset = index * 3
    if (age > trajectory.durationSeconds || trajectory.points.length < 2) {
      positions[targetOffset] = 10000
      positions[targetOffset + 1] = 10000
      positions[targetOffset + 2] = 10000
      continue
    }
    const positionIndex = Math.min(age / stepSeconds, trajectory.points.length - 1.000001)
    const before = Math.floor(positionIndex)
    const after = Math.min(before + 1, trajectory.points.length - 1)
    const fraction = positionIndex - before
    const from = trajectory.points[before]
    const to = trajectory.points[after]
    positions[targetOffset] = from[0] + (to[0] - from[0]) * fraction
    positions[targetOffset + 1] = from[1] + (to[1] - from[1]) * fraction
    positions[targetOffset + 2] = from[2] + (to[2] - from[2]) * fraction
  }
  flowParticleAttribute.needsUpdate = true
}

function addCfdFlowOverlay(root: THREE.Group, flowData: CfdFlowData) {
  flowTrajectories = flowData.trajectories
  const flowGroup = new THREE.Group()
  flowGroup.name = 'VMR CFD particle pathlines'

  const linePositions: number[] = []
  for (const trajectory of flowTrajectories) {
    for (let index = 1; index < trajectory.points.length; index += 1) {
      linePositions.push(...trajectory.points[index - 1], ...trajectory.points[index])
    }
  }
  const lineGeometry = new THREE.BufferGeometry()
  lineGeometry.setAttribute('position', new THREE.Float32BufferAttribute(linePositions, 3))
  const lineMaterial = new THREE.LineBasicMaterial({
    color: '#ff675c',
    transparent: true,
    opacity: 0.72,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  })
  const flowLines = new THREE.LineSegments(lineGeometry, lineMaterial)
  flowLines.name = 'time-integrated CFD pathlines'
  flowLines.renderOrder = 2
  flowGroup.add(flowLines)
  ownedGeometries.add(lineGeometry)
  ownedMaterials.add(lineMaterial)

  const particleGeometry = new THREE.BufferGeometry()
  const particlePositions = new Float32Array(flowTrajectories.length * 3)
  flowParticleAttribute = new THREE.BufferAttribute(particlePositions, 3)
  flowParticleAttribute.setUsage(THREE.DynamicDrawUsage)
  particleGeometry.setAttribute('position', flowParticleAttribute)
  const spriteCanvas = document.createElement('canvas')
  spriteCanvas.width = 32
  spriteCanvas.height = 32
  const spriteContext = spriteCanvas.getContext('2d')
  if (!spriteContext) throw new Error('当前浏览器无法生成血流粒子材质')
  const glow = spriteContext.createRadialGradient(16, 16, 0, 16, 16, 16)
  glow.addColorStop(0, 'rgba(255,255,255,1)')
  glow.addColorStop(0.22, 'rgba(255,232,158,1)')
  glow.addColorStop(0.58, 'rgba(255,122,78,0.72)')
  glow.addColorStop(1, 'rgba(255,90,64,0)')
  spriteContext.fillStyle = glow
  spriteContext.fillRect(0, 0, 32, 32)
  const particleSprite = new THREE.CanvasTexture(spriteCanvas)
  particleSprite.colorSpace = THREE.SRGBColorSpace
  const particleMaterial = new THREE.PointsMaterial({
    color: '#ffffff',
    map: particleSprite,
    alphaTest: 0.02,
    size: 0.085,
    sizeAttenuation: true,
    transparent: true,
    opacity: 1,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  })
  const particles = new THREE.Points(particleGeometry, particleMaterial)
  particles.name = 'CFD blood flow particles'
  particles.renderOrder = 3
  flowGroup.add(particles)
  ownedGeometries.add(particleGeometry)
  ownedMaterials.add(particleMaterial)

  root.add(flowGroup)
  positionFlowParticles()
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
  setInternalView(false)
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
  positionFlowParticles()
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
  flowTrajectories = []
  flowParticleAttribute = null
  flowElapsedSeconds = cfdManifest.simulation.cycleDurationSeconds / 2
  lastAnimationTime = 0
  lastFlowProgressEmission = 0
  if (!host.value) return
  const asset = currentAsset()
  const { displayRadius, distance } = currentViewMetrics()
  const isDisplayModel = props.mode !== 'reference'

  try {
    scene = new THREE.Scene()
    scene.background = new THREE.Color('#0a0d13')
    camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100)
    camera.position.set(0, 0, distance)

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(host.value.clientWidth, host.value.clientHeight)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = isDisplayModel ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping
    renderer.toneMappingExposure = 1
    renderer.domElement.tabIndex = 0
    renderer.domElement.setAttribute(
      'aria-label',
      props.flowDemo
        ? '公开冠脉 CFD 血流模型，可拖动旋转和滚轮缩放'
        : isDisplayModel
        ? '心脏外观展示模型，可拖动旋转和滚轮缩放；解剖定位请切换到结构参考模式'
        : '3D 解剖参考模型，可拖动旋转、滚轮缩放并点击网格',
    )
    renderer.domElement.dataset.testid = 'heart-canvas'
    host.value.appendChild(renderer.domElement)

    scene.add(new THREE.HemisphereLight(0xffffff, 0x6f7680, isDisplayModel ? 1.35 : 2))
    const keyLight = new THREE.DirectionalLight(0xffffff, isDisplayModel ? 1.2 : 2.2)
    keyLight.position.set(2.5, 3.5, 4)
    scene.add(keyLight)
    const fillLight = new THREE.DirectionalLight(0xffffff, isDisplayModel ? 0.55 : 1.1)
    fillLight.position.set(-3, 1, -2)
    scene.add(fillLight)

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
      props.flowDemo ? fetch(cfdManifest.pathlines.file, { signal: abortController.signal }) : Promise.resolve(null),
    ])
    if (!response.ok) throw new Error('模型请求失败：' + response.status)
    if (flowResponse && !flowResponse.ok) throw new Error('CFD 粒子轨迹请求失败：' + flowResponse.status)
    const buffer = await response.arrayBuffer()
    const flowBuffer = flowResponse ? await flowResponse.arrayBuffer() : null
    bytesLoaded.value = buffer.byteLength + (flowBuffer?.byteLength ?? 0)
    assetBytes.value = bytesLoaded.value
    const digest = await crypto.subtle.digest('SHA-256', buffer)
    const actualHash = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('')
    if (actualHash !== asset.sha256) throw new Error('模型 SHA-256 与审核清单不匹配')
    let cfdFlowData: CfdFlowData | null = null
    if (flowBuffer) {
      const flowDigest = await crypto.subtle.digest('SHA-256', flowBuffer)
      const actualFlowHash = Array.from(new Uint8Array(flowDigest), (byte) => byte.toString(16).padStart(2, '0')).join('')
      if (actualFlowHash !== cfdManifest.pathlines.sha256) throw new Error('CFD 轨迹 SHA-256 与审核清单不匹配')
      const parsedFlow = JSON.parse(new TextDecoder().decode(flowBuffer)) as CfdFlowData
      if (
        parsedFlow.schemaVersion !== '1.0.0'
        || parsedFlow.sourceCase !== cfdManifest.caseId
        || parsedFlow.sourceDataSha256 !== cfdManifest.source.sourceDataSha256
        || parsedFlow.cycleDurationSeconds !== cfdManifest.simulation.cycleDurationSeconds
        || parsedFlow.trajectories.length !== cfdManifest.pathlines.trajectoryCount
        || parsedFlow.trajectories.some((trajectory) => trajectory.points.length < 2 || !Number.isFinite(trajectory.durationSeconds))
      ) {
        throw new Error('CFD 轨迹数据与案例清单不匹配')
      }
      cfdFlowData = parsedFlow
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
        if (props.flowDemo) {
          const shellMaterial = material as THREE.MeshStandardMaterial
          shellMaterial.color.set('#b6cbd5')
          shellMaterial.emissive.set('#254656')
          shellMaterial.emissiveIntensity = 0.16
          shellMaterial.transparent = true
          shellMaterial.opacity = 0.18
          shellMaterial.depthWrite = false
          shellMaterial.side = THREE.DoubleSide
          shellMaterial.roughness = 0.28
          shellMaterial.needsUpdate = true
          mesh.renderOrder = 1
        }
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
      mesh.visible = isDisplayModel || !peripheralMeshNames.has(meshName)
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
    if (props.flowDemo && cfdFlowData) addCfdFlowOverlay(modelRoot, cfdFlowData)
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
          flowTrajectoryCount: flowTrajectories.length,
          flowParticleCount: flowParticleAttribute?.count ?? 0,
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
  flowTrajectories = []
  flowParticleAttribute = null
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
    debugWindow.__cardioAtlasDebug = instances?.reference || instances?.showcase || instances?.previous
  }
  debugApi = null
}

watch(() => props.entityId, (id) => {
  if (state.value === 'ready' && props.mode === 'reference') focusEntity(id)
})
watch(() => [props.mode, props.flowDemo] as const, ([mode, flowDemo], [previousMode, previousFlowDemo]) => {
  if (mode !== previousMode || flowDemo !== previousFlowDemo) void init()
})

onMounted(init)
onBeforeUnmount(cleanup)

defineExpose({
  retry: init,
  reset,
  setView,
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
      <span v-if="state === 'ready'" class="canvas-credit">
        {{ props.flowDemo ? `VMR ${cfdManifest.caseId} · CFD/FSI · 冠脉流体域` : props.mode === 'showcase' ? 'neshallads · CC BY 4.0 · 整体外观' : props.mode === 'previous' ? 'BodyParts3D · CC BY 4.0 · 房室分区' : 'HRA · CC BY 4.0 · 静态细部定位' }}
      </span>
    </div>
  </div>
</template>
