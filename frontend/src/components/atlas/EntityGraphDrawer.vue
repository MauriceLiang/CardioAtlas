<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import ChatSubgraph from '../assistant/ChatSubgraph.vue'
import type { Entity, GraphView } from '../../api/graph'

const props = defineProps<{
  open: boolean
  entity: Entity | null
  graph: GraphView | null
  loading: boolean
  error: string
  relationLabel: (type: string) => string
}>()

const emit = defineEmits<{ close: []; retry: [] }>()
const panel = ref<HTMLElement | null>(null)
const closeButton = ref<HTMLButtonElement | null>(null)
let previousActive: HTMLElement | null = null
let previousOverflow = ''

function focusableElements() {
  if (!panel.value) return []
  return [...panel.value.querySelectorAll<HTMLElement>(
    'button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
  )]
}

function onKeydown(event: KeyboardEvent) {
  if (!props.open) return
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('close')
    return
  }
  if (event.key !== 'Tab') return
  const items = focusableElements()
  if (!items.length) return
  const first = items[0]
  const last = items[items.length - 1]
  const active = document.activeElement
  if (event.shiftKey && (active === first || active === panel.value)) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && active === last) {
    event.preventDefault()
    first.focus()
  }
}

function restore() {
  document.removeEventListener('keydown', onKeydown, true)
  document.body.style.overflow = previousOverflow
  const target = previousActive
  previousActive = null
  nextTick(() => target?.focus())
}

watch(() => props.open, async (open) => {
  if (open) {
    previousActive = document.activeElement instanceof HTMLElement ? document.activeElement : null
    previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    document.addEventListener('keydown', onKeydown, true)
    await nextTick()
    closeButton.value?.focus()
  } else {
    restore()
  }
})

onBeforeUnmount(restore)
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="graph-drawer">
      <div class="graph-drawer-backdrop" aria-hidden="true" @click="emit('close')"></div>
      <aside
        ref="panel"
        class="graph-drawer-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="graph-drawer-title"
        tabindex="-1"
      >
        <header class="graph-drawer-header">
          <div>
            <p class="graph-drawer-eyebrow">知识关系</p>
            <h2 id="graph-drawer-title">{{ entity?.zhName || '关系图谱' }}</h2>
          </div>
          <button ref="closeButton" class="graph-drawer-close" type="button" aria-label="关闭图谱" @click="emit('close')">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4 4 8 8M12 4l-8 8" /></svg>
          </button>
        </header>

        <div class="graph-drawer-body">
          <p v-if="loading" class="graph-drawer-state" role="status">正在读取关联…</p>
          <p v-else-if="error" class="graph-drawer-state graph-drawer-error" role="alert">
            {{ error }} <button class="text-action" type="button" @click="emit('retry')">重试</button>
          </p>
          <template v-else-if="graph && entity">
            <p class="graph-drawer-counts">{{ graph.nodes.length }} 个实体 · {{ graph.edges.length }} 条关系</p>
            <ChatSubgraph :graph="graph" :relation-label="relationLabel" link-to="atlas" />
            <p class="graph-drawer-note">这里只显示当前条目的一跳直接关联；点击实体可回到知识目录继续阅读。</p>
          </template>
          <p v-else class="graph-drawer-state">当前条目没有可展示的直接关联。</p>
        </div>

        <footer class="graph-drawer-footer">
          <RouterLink
            v-if="entity"
            class="graph-drawer-open"
            :to="{ path: '/graph', query: { entityId: entity.id } }"
          >在知识图谱中打开</RouterLink>
          <button class="secondary-button" type="button" @click="emit('close')">关闭</button>
        </footer>
      </aside>
    </div>
  </Teleport>
</template>

<style scoped>
.graph-drawer { position: fixed; inset: 0; z-index: 80; display: flex; justify-content: flex-end; }
.graph-drawer-backdrop { position: absolute; inset: 0; background: rgba(4, 8, 12, .58); }
.graph-drawer-panel {
  position: relative;
  width: min(560px, 100vw);
  height: 100%;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--ca-line-strong);
  background: var(--ca-bg-2);
  box-shadow: -24px 0 60px rgba(0, 0, 0, .34);
  outline: none;
  animation: graph-drawer-in 180ms ease-out;
}
.graph-drawer-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 22px 16px;
  border-bottom: 1px solid var(--ca-line);
}
.graph-drawer-eyebrow { margin: 0 0 5px; color: var(--ca-accent-soft); font-size: 11px; letter-spacing: .08em; }
.graph-drawer-header h2 { margin: 0; color: var(--ca-ink); font-size: 22px; line-height: 1.25; }
.graph-drawer-close {
  width: 34px;
  height: 34px;
  flex: none;
  display: grid;
  place-items: center;
  border: 1px solid var(--ca-line);
  border-radius: 8px;
  color: var(--ca-ink-2);
  background: transparent;
  cursor: pointer;
}
.graph-drawer-close:hover { border-color: var(--ca-line-strong); color: var(--ca-ink); background: var(--ca-surface-hover); }
.graph-drawer-close svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; }
.graph-drawer-body { flex: 1 1 auto; min-height: 0; overflow: auto; padding: 18px 22px 24px; }
.graph-drawer-counts { margin: 0 0 12px; color: var(--ca-ink-3); font-size: 11px; }
.graph-drawer-state { margin: 0; color: var(--ca-ink-2); font-size: 13px; line-height: 1.7; }
.graph-drawer-error { color: #e4b4ad; }
.graph-drawer-note { margin: 14px 0 0; color: var(--ca-ink-3); font-size: 11px; line-height: 1.65; }
.graph-drawer-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 22px;
  border-top: 1px solid var(--ca-line);
  background: var(--ca-bg-2);
}
.graph-drawer-open { color: var(--ca-accent-soft); font-size: 12px; text-underline-offset: 3px; }
@keyframes graph-drawer-in { from { transform: translateX(24px); opacity: .6; } to { transform: none; opacity: 1; } }
@media (max-width: 760px) {
  .graph-drawer-panel { width: 100%; border-left: 0; }
  .graph-drawer-header, .graph-drawer-body, .graph-drawer-footer { padding-inline: 16px; }
}
@media (prefers-reduced-motion: reduce) {
  .graph-drawer-panel { animation: none; }
}
</style>
