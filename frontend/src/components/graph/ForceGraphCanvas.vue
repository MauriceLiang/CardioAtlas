<script setup lang="ts">
import cytoscape from 'cytoscape'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { createForceSimulation } from '../../composables/useForceSimulation'
import { buildGraphStyle, kindFill } from '../../lib/graph/graphStyles'
import type { GraphPalette } from '../../lib/graph/graphStyles'
import { buildSimulationData } from '../../lib/graph/graphPhysics'
import type { GraphResult, SimLink, SimNode } from '../../lib/graph/graphPhysics'
import type { GraphEdge } from '../../api/graph'

const props = defineProps<{
  result: GraphResult | null
  selectedNodeId: string | null
  selectedEdgeId: string | null
  relationLabel: (type: string) => string
}>()

const emit = defineEmits<{
  'node-select': [id: string]
  'edge-select': [id: string]
  'clear-selection': []
  'zoom-change': [level: number]
}>()

const host = ref<HTMLDivElement | null>(null)
const zoomLevel = ref(1)
let cy: cytoscape.Core | null = null
let resizeObserver: ResizeObserver | null = null
let resizeFrame: number | null = null
let destroyed = false
let hasFitted = false
let previousNodeIds = new Set<string>()
let previousLinkKey = ''
let previousMode: GraphResult['mode'] | null = null
let hoveredNodeId: string | null = null
let hoveredEdgeId: string | null = null
let dragCandidateId: string | null = null
let dragStartRendered = { x: 0, y: 0 }
let dragMoved = false
let suppressTapUntil = 0
let reducedMotion = false
let motionQuery: MediaQueryList | null = null
let tickCount = 0
let labelFrame: number | null = null

function readColor(name: string, fallback: string) {
  const value = host.value ? getComputedStyle(host.value).getPropertyValue(name).trim() : ''
  return value || fallback
}

function palette(): GraphPalette {
  return {
    text: readColor('--ca-ink', '#f5f7fb'),
    textMuted: readColor('--ca-ink-3', '#8e9aab'),
    canvas: readColor('--ca-bg-2', '#101722'),
    edge: readColor('--ca-graph-edge', '#7b8aa5'),
    accent: readColor('--ca-accent', '#4266f5'),
    focus: readColor('--ca-focus', '#8fb0ff'),
    kinds: {
      condition: readColor('--ca-graph-condition', '#e29a9a'),
      mechanism: readColor('--ca-graph-mechanism', '#e8b46a'),
      symptom: readColor('--ca-graph-symptom', '#7fb4e8'),
      anatomy: readColor('--ca-graph-anatomy', '#74c9a8'),
      risk_factor: readColor('--ca-graph-risk', '#c39aec'),
      treatment: readColor('--ca-graph-treatment', '#74cfd4'),
    },
  }
}

let colors = palette()

function syncPositions() {
  if (!cy || destroyed) return
  tickCount += 1
  const sim = simulation
  cy.batch(() => {
    for (const node of sim.nodesById.values()) {
      if (sim.draggingId === node.id) continue
      if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) continue
      const element = cy!.getElementById(node.id)
      if (element.length) element.position({ x: node.x!, y: node.y! })
    }
  })
}

function labelRect(node: cytoscape.NodeSingular) {
  const box = node.renderedBoundingBox({ includeLabels: true, includeOverlays: false })
  const pad = 2
  return { x1: box.x1 - pad, x2: box.x2 + pad, y1: box.y1 - pad, y2: box.y2 + pad }
}

function rectsOverlap(a: ReturnType<typeof labelRect>, b: ReturnType<typeof labelRect>) {
  return a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1
}

function updateLabelVisibility() {
  if (!cy) return
  cy.nodes().removeClass('label-hidden')
  const zoom = cy.zoom()
  const priority = (node: cytoscape.NodeSingular) => {
    if (node.id() === props.result?.centerId || node.id() === props.selectedNodeId || node.id() === hoveredNodeId) return 0
    return Number(node.data('degree') || 0) >= 4 ? 1 : 2
  }
  const ordered = [...cy.nodes()].sort((a, b) =>
    priority(a) - priority(b)
    || Number(b.data('degree') || 0) - Number(a.data('degree') || 0)
    || a.id().localeCompare(b.id()))
  const kept: ReturnType<typeof labelRect>[] = []
  for (const node of ordered) {
    const rank = priority(node)
    const degree = Number(node.data('degree') || 0)
    const hideForZoom = zoom < 0.55
      ? rank > 0 && degree < 8
      : zoom < 0.9
        ? rank > 1
        : false
    if (hideForZoom) {
      node.addClass('label-hidden')
      continue
    }
    const rect = labelRect(node)
    if (kept.some((item) => rectsOverlap(item, rect))) node.addClass('label-hidden')
    else kept.push(rect)
  }
}

function scheduleLabelUpdate() {
  if (labelFrame !== null) return
  labelFrame = requestAnimationFrame(() => {
    labelFrame = null
    updateLabelVisibility()
  })
}

const simulation = createForceSimulation({
  onTick: syncPositions,
  onEnd: () => {
    syncPositions()
    scheduleLabelUpdate()
  },
})

function setCursor(value: string) {
  const container = cy?.container()
  if (container) container.style.cursor = value
}

function emitZoom() {
  if (!cy) return
  zoomLevel.value = cy.zoom()
  emit('zoom-change', zoomLevel.value)
}

function connectedIds(nodeId: string) {
  if (!cy) return { nodes: new Set<string>(), edges: new Set<string>() }
  const node = cy.getElementById(nodeId)
  const edges = node.connectedEdges()
  const nodes = edges.connectedNodes().union(node)
  return {
    nodes: new Set(nodes.map((item) => item.id())),
    edges: new Set(edges.map((item) => item.id())),
  }
}

function paint() {
  if (!cy) return
  cy.elements().removeClass('is-selected is-hovered is-related is-dimmed')
  let focusNodes = new Set<string>()
  let focusEdges = new Set<string>()
  let active = false

  if (hoveredNodeId) {
    const related = connectedIds(hoveredNodeId)
    focusNodes = related.nodes
    focusEdges = related.edges
    active = true
  } else if (hoveredEdgeId) {
    const edge = cy.getElementById(hoveredEdgeId)
    if (edge.length) {
      focusEdges = new Set([hoveredEdgeId])
      focusNodes = new Set([edge.data('source'), edge.data('target')])
      active = true
    }
  } else if (props.selectedNodeId) {
    const related = connectedIds(props.selectedNodeId)
    focusNodes = related.nodes
    focusEdges = related.edges
    active = true
  } else if (props.selectedEdgeId) {
    const edge = cy.getElementById(props.selectedEdgeId)
    if (edge.length) {
      focusEdges = new Set([props.selectedEdgeId])
      focusNodes = new Set([edge.data('source'), edge.data('target')])
      active = true
    }
  }

  if (active) {
    cy.nodes().forEach((node) => {
      if (!focusNodes.has(node.id())) node.addClass('is-dimmed')
      else node.addClass('is-related')
    })
    cy.edges().forEach((edge) => {
      if (!focusEdges.has(edge.id())) edge.addClass('is-dimmed')
      else edge.addClass('is-related')
    })
  }
  if (props.selectedNodeId) cy.getElementById(props.selectedNodeId).addClass('is-selected')
  if (props.selectedEdgeId) cy.getElementById(props.selectedEdgeId).addClass('is-selected')
  if (hoveredNodeId) cy.getElementById(hoveredNodeId).addClass('is-hovered')
  if (hoveredEdgeId) cy.getElementById(hoveredEdgeId).addClass('is-hovered')
  scheduleLabelUpdate()
}

function fitGraph(animate = true) {
  if (!cy || !cy.elements().length) return
  const padding = cy.width() < 640 ? 28 : 48
  const duration = animate && !reducedMotion ? 220 : 0
  const capZoom = () => {
    if (!cy || cy.zoom() <= 1.4) return
    cy.zoom({ level: 1.4, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  }
  if (duration) {
    cy.animate({ fit: { eles: cy.elements(), padding } }, { duration, complete: capZoom })
  } else {
    cy.fit(cy.elements(), padding)
    capZoom()
  }
  emitZoom()
}

function zoomBy(factor: number) {
  if (!cy) return
  const level = Math.min(cy.maxZoom(), Math.max(cy.minZoom(), cy.zoom() * factor))
  cy.zoom({ level, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  emitZoom()
}

function focusNode(nodeId: string) {
  if (!cy) return
  const node = cy.getElementById(nodeId)
  if (!node.length) return
  cy.animate(
    { center: { eles: node }, zoom: Math.max(cy.zoom(), 0.9) },
    { duration: reducedMotion ? 0 : 220 },
  )
}

function syncElements(result: GraphResult, nodes: SimNode[], links: SimLink[]) {
  if (!cy) return
  const nodeIds = new Set(nodes.map((node) => node.id))
  const edgeIds = new Set(result.edges.map((edge) => edge.id))
  const degreeById = new Map(nodes.map((node) => [node.id, node.degree]))
  cy.batch(() => {
    cy!.edges().forEach((edge) => {
      if (!edgeIds.has(edge.id())) edge.remove()
    })
    cy!.nodes().forEach((node) => {
      if (!nodeIds.has(node.id())) node.remove()
    })

    for (const node of nodes) {
      const classes = [
        node.degree >= 4 ? 'label-priority' : '',
        node.id === result.centerId ? 'label-always' : '',
      ].filter(Boolean).join(' ')
      let element = cy!.getElementById(node.id)
      const data = {
        id: node.id,
        label: node.label,
        kind: node.kind,
        fill: kindFill(node.kind, colors),
        diameter: node.radius * 2,
        degree: node.degree,
      }
      if (!element.length) {
        element = cy!.add({
          group: 'nodes',
          data,
          position: { x: node.x || 0, y: node.y || 0 },
          classes,
        })
      } else {
        element.data(data)
        element.toggleClass('label-priority', node.degree >= 4)
        element.toggleClass('label-always', node.id === result.centerId)
      }
    }

    for (const edge of result.edges) {
      const isPath = result.mode === 'path'
      const isLeaf = degreeById.get(edge.fromId) === 1 || degreeById.get(edge.toId) === 1
      let element = cy!.getElementById(edge.id)
      if (!element.length) {
        cy!.add({
          group: 'edges',
          data: {
            id: edge.id,
            source: edge.fromId,
            target: edge.toId,
            label: props.relationLabel(edge.type),
            relation: edge,
          },
          classes: [isPath ? 'is-path' : '', isLeaf ? 'is-leaf' : ''].filter(Boolean).join(' '),
        })
      } else {
        element.data({ label: props.relationLabel(edge.type), relation: edge })
        element.toggleClass('is-path', isPath)
        element.toggleClass('is-leaf', isLeaf)
      }
    }
  })
  syncPositions()
  paint()
  scheduleLabelUpdate()
}

function clearCanvas() {
  if (!cy) return
  cy.batch(() => cy!.elements().remove())
  simulation.stop()
  setCursor('')
  previousNodeIds = new Set()
  previousLinkKey = ''
  previousMode = null
  hasFitted = false
  emitZoom()
}

function applyResult(result: GraphResult | null) {
  if (!cy || destroyed) return
  if (!result || !result.nodes.length) {
    clearCanvas()
    return
  }
  const data = buildSimulationData(result)
  if (data.errors.length) console.warn('[graph] data issues', data.errors)
  const nextIds = new Set(data.nodes.map((node) => node.id))
  const linkKey = data.links.map((link) => link.id).sort().join('|')
  const common = [...nextIds].some((id) => previousNodeIds.has(id))
  const hasPrevious = previousNodeIds.size > 0
  const topologyChanged = !hasPrevious || linkKey !== previousLinkKey || nextIds.size !== previousNodeIds.size
  const modeChanged = previousMode !== null && previousMode !== result.mode

  simulation.setData(data.nodes, data.links, { hasPrevious, topologyChanged })
  syncElements(result, data.nodes, data.links)
  if (!hasFitted || (hasPrevious && !common) || modeChanged) {
    fitGraph(hasFitted)
    hasFitted = true
  }
  previousNodeIds = nextIds
  previousLinkKey = linkKey
  previousMode = result.mode
  emitZoom()
  scheduleLabelUpdate()
}

function releaseDragState() {
  if (dragCandidateId) simulation.cancelDrag()
  dragCandidateId = null
  dragMoved = false
  setCursor('')
}

function handleResize() {
  if (!cy || resizeFrame !== null) return
  resizeFrame = requestAnimationFrame(() => {
    resizeFrame = null
    if (!cy) return
    const zoom = cy.zoom()
    const pan = cy.pan()
    const worldCenter = {
      x: (cy.width() / 2 - pan.x) / zoom,
      y: (cy.height() / 2 - pan.y) / zoom,
    }
    cy.resize()
    cy.pan({
      x: cy.width() / 2 - worldCenter.x * zoom,
      y: cy.height() / 2 - worldCenter.y * zoom,
    })
    scheduleLabelUpdate()
  })
}

function handleVisibility() {
  if (document.visibilityState === 'hidden') simulation.suspend()
  else simulation.resume()
}

function handleMotionChange(event: MediaQueryListEvent) {
  reducedMotion = event.matches
}

function bindEvents() {
  if (!cy) return
  cy.on('tap', 'node', (event) => {
    if (Date.now() < suppressTapUntil) return
    emit('node-select', event.target.id())
  })
  cy.on('tap', 'edge', (event) => {
    if (Date.now() < suppressTapUntil) return
    emit('edge-select', event.target.id())
  })
  cy.on('tap', (event) => {
    if (event.target === cy) emit('clear-selection')
  })
  cy.on('dbltap', 'node', (event) => {
    focusNode(event.target.id())
  })
  cy.on('mouseover', 'node', (event) => {
    setCursor('grab')
    hoveredNodeId = event.target.id()
    hoveredEdgeId = null
    paint()
  })
  cy.on('mouseout', 'node', () => {
    setCursor('')
    hoveredNodeId = null
    paint()
  })
  cy.on('mouseover', 'edge', (event) => {
    hoveredEdgeId = event.target.id()
    hoveredNodeId = null
    paint()
  })
  cy.on('mouseout', 'edge', () => {
    hoveredEdgeId = null
    paint()
  })
  cy.on('grab', 'node', (event) => {
    setCursor('grabbing')
    dragCandidateId = event.target.id()
    dragStartRendered = event.target.renderedPosition()
    dragMoved = false
  })
  cy.on('drag', 'node', (event) => {
    const id = event.target.id()
    if (dragCandidateId !== id) return
    const rendered = event.target.renderedPosition()
    if (!dragMoved) {
      const distance = Math.hypot(rendered.x - dragStartRendered.x, rendered.y - dragStartRendered.y)
      if (distance < 5) return
      dragMoved = true
      const position = event.target.position()
      simulation.startDrag(id, position.x, position.y)
    }
    const position = event.target.position()
    simulation.dragTo(id, position.x, position.y)
  })
  cy.on('free', 'node', (event) => {
    setCursor('grab')
    const id = event.target.id()
    if (dragCandidateId !== id) return
    if (dragMoved) {
      simulation.releaseDrag(id)
      suppressTapUntil = Date.now() + 320
    }
    dragCandidateId = null
    dragMoved = false
  })
  cy.on('zoom', () => {
    emitZoom()
    scheduleLabelUpdate()
  })
}

onMounted(() => {
  if (!host.value) return
  colors = palette()
  reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  motionQuery.addEventListener('change', handleMotionChange)
  cy = cytoscape({
    container: host.value,
    elements: [],
    minZoom: 0.15,
    maxZoom: 3,
    boxSelectionEnabled: false,
    layout: { name: 'preset', fit: false },
    style: buildGraphStyle(colors),
  })
  bindEvents()
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(host.value)
  }
  document.addEventListener('visibilitychange', handleVisibility)
  window.addEventListener('blur', releaseDragState)
  document.addEventListener('pointercancel', releaseDragState)
  applyResult(props.result)
  emitZoom()
  if (import.meta.env.DEV) {
    ;(window as unknown as Record<string, unknown>).__cardioGraphDebug = {
      snapshot: () => ({
        nodes: [...simulation.nodesById.values()].map((node) => ({
          id: node.id,
          label: node.label,
          x: node.x,
          y: node.y,
          degree: node.degree,
          radius: node.radius,
          fx: node.fx,
          fy: node.fy,
          rendered: cy?.getElementById(node.id).renderedPosition(),
        })),
        edges: cy ? [...cy.edges()].map((edge) => ({ id: edge.id(), source: edge.data('source'), target: edge.data('target') })) : [],
        selectedNodeId: props.selectedNodeId,
        mode: props.result?.mode ?? null,
        alpha: simulation.alpha(),
        alphaTarget: simulation.simulation.alphaTarget(),
        draggingId: simulation.draggingId,
        pan: cy?.pan(),
        zoom: cy?.zoom(),
        tickCount,
        hiddenLabels: cy ? [...cy.nodes()].filter((node) => node.hasClass('label-hidden')).map((node) => node.id()) : [],
      }),
    }
  }
})

watch(() => props.result, applyResult, { flush: 'post' })
watch([() => props.selectedNodeId, () => props.selectedEdgeId], paint, { flush: 'post' })

onBeforeUnmount(() => {
  destroyed = true
  if (import.meta.env.DEV) delete (window as unknown as Record<string, unknown>).__cardioGraphDebug
  document.removeEventListener('visibilitychange', handleVisibility)
  window.removeEventListener('blur', releaseDragState)
  document.removeEventListener('pointercancel', releaseDragState)
  motionQuery?.removeEventListener('change', handleMotionChange)
  motionQuery = null
  if (resizeFrame !== null) cancelAnimationFrame(resizeFrame)
  resizeFrame = null
  if (labelFrame !== null) cancelAnimationFrame(labelFrame)
  labelFrame = null
  resizeObserver?.disconnect()
  resizeObserver = null
  simulation.destroy()
  cy?.destroy()
  cy = null
})

defineExpose({ zoomBy, fitGraph, focusNode })
</script>

<template>
  <div class="force-graph-canvas">
    <div ref="host" class="cytoscape-canvas" data-testid="graph-canvas"></div>
    <div class="graph-canvas-toolbar" role="group" aria-label="画布视图控制">
      <button type="button" class="graph-tool-button" aria-label="缩小" @click="zoomBy(0.8)">−</button>
      <span class="graph-zoom-value" aria-live="polite">{{ Math.round(zoomLevel * 100) }}%</span>
      <button type="button" class="graph-tool-button" aria-label="放大" @click="zoomBy(1.25)">+</button>
      <button type="button" class="graph-fit-button" @click="fitGraph(true)">适配</button>
    </div>
  </div>
</template>
