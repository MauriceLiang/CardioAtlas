<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ElSelect, ElOption } from 'element-plus'
import 'element-plus/theme-chalk/el-select.css'
import 'element-plus/theme-chalk/el-option.css'
import './catalog-calibration.css'
import SourceList from '../../components/SourceList.vue'
import { getEntity, getVisualManifest, listEntities } from '../../api/graph'
import type { Entity, EntityKind } from '../../api/graph'
import { createMeshEntityIds } from '../../lib/visualTargets.mjs'

const route = useRoute()
const router = useRouter()
const searchInputElement = ref<HTMLInputElement | null>(null)
const searchInput = ref('')
const submittedQuery = ref('')
const kind = ref<EntityKind | ''>('')
const page = ref(1)
const pageSize = 20
const items = ref<Entity[]>([])
const total = ref(0)
const selected = ref<Entity | null>(null)
const sourceIds = ref<string[]>([])
const mappedMeshIds = ref(new Set<string>())
const loading = ref(false)
const detailLoading = ref(false)
const error = ref('')
let listController: AbortController | null = null
let detailController: AbortController | null = null
let listGeneration = 0
let detailGeneration = 0

const kindLabels: Record<EntityKind, string> = {
  anatomy: '解剖结构',
  condition: '疾病主题',
  mechanism: '病理机制',
  symptom: '常见表现',
}

function readQueryString(value: unknown) {
  return typeof value === 'string' ? value : ''
}

function readKind(value: unknown): EntityKind | '' {
  return value === 'anatomy' || value === 'condition' || value === 'mechanism' || value === 'symptom' ? value : ''
}

function readPage(value: unknown) {
  const parsed = Number(readQueryString(value))
  return Number.isInteger(parsed) && parsed > 0 ? parsed : 1
}

async function loadEntities() {
  listController?.abort()
  const controller = new AbortController()
  listController = controller
  const generation = ++listGeneration
  loading.value = true
  error.value = ''
  const [entityResult, visualResult] = await Promise.allSettled([
    listEntities({ q: submittedQuery.value, kind: kind.value, page: page.value, size: pageSize }, controller.signal),
    getVisualManifest(controller.signal),
  ])
  if (generation !== listGeneration) return
  if (entityResult.status === 'fulfilled') {
    items.value = entityResult.value.data.items
    total.value = entityResult.value.data.total
    const entityId = typeof route.query.entityId === 'string' ? route.query.entityId : ''
    if (entityId) {
      void loadEntityDetail(entityId)
    } else {
      selected.value = null
      sourceIds.value = []
    }
  } else if (!(entityResult.reason instanceof DOMException && entityResult.reason.name === 'AbortError')) {
    error.value = entityResult.reason instanceof Error ? entityResult.reason.message : '知识目录暂不可用'
  }
  if (visualResult.status === 'fulfilled') {
    mappedMeshIds.value = createMeshEntityIds(visualResult.value.data.meshMappings)
  }
  loading.value = false
}

function search() {
  const query = {
    ...(searchInput.value.trim() ? { q: searchInput.value.trim().slice(0, 100) } : {}),
    ...(kind.value ? { kind: kind.value } : {}),
  }
  void router.push({ path: '/atlas', query })
}

function changePage(nextPage: number) {
  const query = {
    ...(submittedQuery.value ? { q: submittedQuery.value } : {}),
    ...(kind.value ? { kind: kind.value } : {}),
    ...(nextPage > 1 ? { page: String(nextPage) } : {}),
    ...(typeof route.query.entityId === 'string' ? { entityId: route.query.entityId } : {}),
  }
  void router.push({ path: '/atlas', query })
}

function clearFilters() {
  searchInput.value = ''
  kind.value = ''
  void router.push({ path: '/atlas' })
}

async function loadEntityDetail(entityId: string) {
  detailController?.abort()
  const controller = new AbortController()
  detailController = controller
  const generation = ++detailGeneration
  detailLoading.value = true
  error.value = ''
  try {
    const response = await getEntity(entityId, controller.signal)
    if (generation !== detailGeneration) return
    selected.value = response.data.entity
    sourceIds.value = response.data.sourceIds
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (generation === detailGeneration) error.value = cause instanceof Error ? cause.message : '实体详情暂不可用'
  } finally {
    if (generation === detailGeneration) detailLoading.value = false
  }
}

async function selectEntity(entity: Entity) {
  if (route.query.entityId === entity.id) {
    void loadEntityDetail(entity.id)
    return
  }
  await router.push({ path: '/atlas', query: { ...route.query, entityId: entity.id } })
}

function retry() {
  if (typeof route.query.entityId === 'string') void loadEntityDetail(route.query.entityId)
  else void loadEntities()
}

watch(
  () => [route.query.q, route.query.kind, route.query.page, route.query.entityId, route.query.focusSearch] as const,
  async ([query, requestedKind, requestedPage, entityId, focusSearch], previous) => {
    const filtersChanged = !previous
      || query !== previous[0]
      || requestedKind !== previous[1]
      || requestedPage !== previous[2]
    searchInput.value = readQueryString(query).slice(0, 100)
    submittedQuery.value = searchInput.value
    kind.value = readKind(requestedKind)
    page.value = readPage(requestedPage)

    if (focusSearch === '1' && previous?.[4] !== '1') {
      await nextTick()
      searchInputElement.value?.focus()
    }

    if (filtersChanged) {
      void loadEntities()
      return
    }
    if (typeof entityId === 'string' && entityId) void loadEntityDetail(entityId)
    else {
      detailController?.abort()
      selected.value = null
      sourceIds.value = []
    }
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  listController?.abort()
  detailController?.abort()
})
</script>

<template>
  <section class="atlas-view">
    <div class="catalog-context">
      <p>浏览冠心病通用教育知识及其来源。这里不是症状自测入口。</p>
      <RouterLink class="secondary-link" to="/explore">打开 3D 参考模型</RouterLink>
    </div>

    <div class="atlas-layout">
      <section class="catalog-panel" aria-label="知识实体目录">
        <form class="catalog-filters" @submit.prevent="search">
          <label class="search-field">
            <span>按知识名称搜索</span>
            <input ref="searchInputElement" v-model="searchInput" maxlength="100" placeholder="例如：冠状动脉" autocomplete="off" />
          </label>
          <div class="kind-field">
            <span id="catalog-kind-label">内容类型</span>
            <ElSelect v-model="kind" aria-label="内容类型" placeholder="全部类型" popper-class="catalog-kind-popper" @change="search">
              <ElOption label="全部类型" value="" />
              <ElOption v-for="(label, value) in kindLabels" :key="value" :label="label" :value="value" />
            </ElSelect>
          </div>
          <button class="primary-button catalog-submit" type="submit" :disabled="loading">{{ loading ? '查询中…' : '查询' }}</button>
        </form>

        <p v-if="error" class="inline-error" role="alert">{{ error }} <button class="text-action" type="button" @click="retry">重试</button></p>
        <button v-if="submittedQuery || kind" class="text-action catalog-clear-filters" type="button" @click="clearFilters">清除筛选</button>
        <p class="result-count">{{ total }} 条知识条目</p>

        <div v-if="loading && !items.length" class="catalog-empty">正在加载知识目录…</div>
        <div v-else-if="!items.length" class="catalog-empty" data-testid="catalog-empty">
          <span class="empty-icon" aria-hidden="true">i</span>
          <strong>当前没有可查询的知识条目</strong>
          <p>课程演示条目通过来源 ID 关联公开机构资料。若列表为空，请检查课程数据服务和来源索引。</p>
        </div>
        <ul v-else class="entity-list">
          <li v-for="entity in items" :key="entity.id">
            <button class="entity-row" :class="{ selected: selected?.id === entity.id }" type="button" :aria-pressed="selected?.id === entity.id" @click="selectEntity(entity)">
              <span class="entity-row-main">
                <strong>{{ entity.zhName }}</strong>
              </span>
              <span class="entity-kind-tag">{{ kindLabels[entity.kind] }}</span>
            </button>
          </li>
        </ul>

        <div class="catalog-pagination" aria-label="分页">
          <span>第 {{ page }} 页</span>
          <div>
            <button type="button" :disabled="page <= 1 || loading" @click="changePage(page - 1)">上一页</button>
            <button type="button" :disabled="page * pageSize >= total || loading" @click="changePage(page + 1)">下一页</button>
          </div>
        </div>
      </section>

      <aside class="entity-detail-panel" aria-label="实体详情">
        <template v-if="selected">
          <h2>{{ selected.zhName }}</h2>
          <p class="entity-kind-meta">{{ kindLabels[selected.kind] }}</p>
          <p v-if="selected.enName" class="english-name">{{ selected.enName }}</p>
          <p class="entity-description">{{ selected.summary }}</p>
          <dl class="entity-meta">
          <div><dt>关联来源</dt><dd>{{ sourceIds.length }} 项</dd></div>
          </dl>
          <div class="detail-links">
            <RouterLink :to="{ path: '/graph', query: { entityId: selected.id } }">查看关系邻域</RouterLink>
            <RouterLink v-if="selected.kind === 'anatomy' && mappedMeshIds.has(selected.id)" :to="{ path: '/explore', query: { entityId: selected.id } }">在 3D 模型中定位</RouterLink>
            <span v-else-if="selected.kind === 'anatomy'" class="not-modeled-note">暂不支持在三维模型中定位</span>
          </div>
          <SourceList :source-ids="sourceIds" label="查看来源资料" />
        </template>
        <div v-else class="detail-placeholder">
          <strong>{{ detailLoading ? '正在读取实体…' : '选择一个知识条目' }}</strong>
          <p>选择左侧条目，查看介绍和来源。</p>
        </div>
      </aside>
    </div>
  </section>
</template>
