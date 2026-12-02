<script setup lang="ts">
import cytoscape from 'cytoscape'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import type { GraphView } from '../../api/graph'

const props = defineProps<{
  graph: GraphView
  relationLabel: (type: string) => string
  linkTo?: 'graph' | 'atlas'
}>()

function entityLink(id: string) {
  return props.linkTo === 'atlas'
    ? { path: '/atlas', query: { entityId: id } }
    : { path: '/graph', query: { entityId: id } }
}

const host = ref<HTMLDivElement | null>(null)
const nodes = computed(() => props.graph.nodes)
const edges = computed(() => props.graph.edges)
let cy: cytoscape.Core | null = null
let resizeObserver: ResizeObserver | undefined

function readColor(token: string, fallback: string) {
  const value = host.value ? getComputedStyle(host.value).getPropertyValue(token).trim() : ''
  return value || fallback
}

function render() {
  if (!cy) return
  cy.elements().remove()
  const elements: cytoscape.ElementDefinition[] = [
    ...nodes.value.map((node) => ({ data: { id: node.id, label: node.label } })),
    ...edges.value.map((edge) => ({
      data: { id: edge.id, source: edge.fromId, target: edge.toId, label: props.relationLabel(edge.type) },
    })),
  ]
  if (!elements.length) return
  cy.add(elements)
  cy.resize()
  cy.layout({
    name: nodes.value.length <= 2 ? 'circle' : 'breadthfirst',
    directed: true,
    fit: true,
    padding: 28,
    spacingFactor: 1.05,
    nodeDimensionsIncludeLabels: true,
  }).run()
  cy.fit(cy.elements(), 28)
}

onMounted(() => {
  if (!host.value) return
  const text = readColor('--ca-ink', '#e8edf6')
  const node = readColor('--ca-surface', '#202a38')
  const border = readColor('--ca-line-strong', '#47566d')
  const edge = readColor('--ca-graph-edge', '#8799b6')
  const canvas = readColor('--ca-bg-2', '#111924')
  cy = cytoscape({
    container: host.value,
    elements: [],
    minZoom: 0.4,
    maxZoom: 2,
    style: [
      { selector: 'node', style: { label: 'data(label)', 'text-wrap': 'wrap', 'text-max-width': '120px', 'font-size': '12px', color: text, 'text-valign': 'center', 'text-halign': 'center', width: '140px', height: '52px', shape: 'round-rectangle', 'background-color': node, 'border-width': '1px', 'border-color': border } },
      { selector: 'edge', style: { label: 'data(label)', width: '1.5px', 'line-color': edge, 'target-arrow-color': edge, 'target-arrow-shape': 'triangle', 'curve-style': 'bezier', 'font-size': '10px', color: text, 'text-background-color': canvas, 'text-background-opacity': 0.94, 'text-background-padding': '3px' } },
    ],
    layout: { name: 'breadthfirst', directed: true, fit: true, padding: 28, spacingFactor: 1.05, nodeDimensionsIncludeLabels: true },
  })
  render()
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => cy?.resize())
    resizeObserver.observe(host.value)
  }
})

watch(() => props.graph, render, { deep: true, flush: 'post' })

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  cy?.destroy()
  cy = null
})
</script>

<template>
  <div class="chat-subgraph">
    <div ref="host" class="chat-subgraph-canvas" role="img" :aria-label="`本轮知识图谱，${nodes.length} 个实体、${edges.length} 条有来源和陈述支持的关系；下方提供文字列表`" />
    <section class="chat-subgraph-relations" aria-label="图谱关系文字列表">
      <h3>关系与证据</h3>
      <ul>
        <li v-for="edge in edges" :key="edge.id">
          <RouterLink :to="entityLink(edge.fromId)">{{ nodes.find((node) => node.id === edge.fromId)?.label || edge.fromId }}</RouterLink>
          <span>{{ relationLabel(edge.type) }}</span>
          <RouterLink :to="entityLink(edge.toId)">{{ nodes.find((node) => node.id === edge.toId)?.label || edge.toId }}</RouterLink>
        </li>
      </ul>
    </section>
    <ul class="sr-only" aria-label="本轮图谱实体">
      <li v-for="node in nodes" :key="node.id">
        <RouterLink :to="entityLink(node.id)">{{ node.label }}</RouterLink>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.chat-subgraph { display: grid; gap: 14px; min-width: 0; }
.chat-subgraph-canvas { min-width: 0; height: clamp(180px, 26dvh, 280px); overflow: hidden; border-radius: 8px; background: var(--ca-bg-2); }
.chat-subgraph-relations h3 { margin: 0 0 7px; color: var(--ca-ink-2); font-size: .8125rem; }
.chat-subgraph-relations ul { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.chat-subgraph-relations li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 8px; min-width: 0; font-size: .8125rem; }
.chat-subgraph-relations span { color: var(--ca-ink-3); }
.chat-subgraph a { color: var(--ca-accent-soft); text-underline-offset: 3px; overflow-wrap: anywhere; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; } }
</style>
