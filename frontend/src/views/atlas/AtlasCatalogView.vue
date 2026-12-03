<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import SourceList from '../../components/SourceList.vue'
import EntityGraphDrawer from '../../components/atlas/EntityGraphDrawer.vue'
import { getEntity, getNeighborhood, getVisualManifest, listEntities } from '../../api/graph'
import type { EncyclopediaArticle, Entity, EntityKind, GraphView as GraphViewData } from '../../api/graph'
import { createMeshEntityIds } from '../../lib/visualTargets.mjs'

const route = useRoute()
const router = useRouter()
const searchInputElement = ref<HTMLInputElement | null>(null)
const searchInput = ref('')
const submittedQuery = ref('')
const kind = ref<EntityKind | ''>('')
const pageSize = 100
const nextPage = ref(2)
const items = ref<Entity[]>([])
const total = ref(0)
const selected = ref<Entity | null>(null)
const sourceIds = ref<string[]>([])
const encyclopediaArticle = ref<EncyclopediaArticle | null>(null)
const mappedMeshIds = ref(new Set<string>())
const neighborhood = ref<GraphViewData | null>(null)
const loading = ref(false)
const loadingMore = ref(false)
const detailLoading = ref(false)
const relationshipsLoading = ref(false)
const error = ref('')
const detailError = ref('')
const relationshipsError = ref('')
const mobileDetailOpen = ref(false)
const graphDrawerOpen = ref(false)
let listController: AbortController | null = null
let detailController: AbortController | null = null
let listGeneration = 0
let detailGeneration = 0
let searchTimer: ReturnType<typeof setTimeout> | null = null
let mobileQuery: MediaQueryList | null = null

const kindLabels: Record<EntityKind, string> = {
  anatomy: '解剖结构',
  condition: '疾病主题',
  mechanism: '病理机制',
  symptom: '常见表现',
  risk_factor: '危险因素',
  treatment: '治疗方式',
}

const relationLabels: Record<string, string> = {
  PART_OF: '属于',
  SUPPLIES: '供血至',
  AFFECTS: '影响',
  MAY_CONTRIBUTE_TO: '可能促成',
  MAY_PRESENT_WITH: '可能伴随',
  ILLUSTRATED_BY: '示意图',
  SUPPORTED_BY: '来源支持',
  ABOUT: '关于',
}

const relatedEntities = computed(() => {
  if (!selected.value || !neighborhood.value) return []
  const labels = new Map(neighborhood.value.nodes.map((node) => [node.id, node.label]))
  const kinds = new Map(neighborhood.value.nodes.map((node) => [node.id, node.kind]))
  return neighborhood.value.edges.flatMap((edge) => {
    const isSource = edge.fromId === selected.value?.id
    const isTarget = edge.toId === selected.value?.id
    if (!isSource && !isTarget) return []
    const entityId = isSource ? edge.toId : edge.fromId
    const label = labels.get(entityId)
    if (!label) return []
    return [{
      id: edge.id,
      entityId,
      label,
      kind: kinds.get(entityId),
      type: edge.type,
      relation: relationLabels[edge.type] || '相关',
      direction: isSource ? '→' : '←',
    }]
  })
})

const symptomLinks = computed(() => selected.value?.kind === 'symptom'
  ? []
  : relatedEntities.value.filter((item) => item.type === 'MAY_PRESENT_WITH' && item.kind === 'symptom'))

const conditionLinks = computed(() => selected.value?.kind === 'symptom'
  ? relatedEntities.value.filter((item) => item.type === 'MAY_PRESENT_WITH' && item.kind === 'condition')
  : [])

const otherRelatedEntities = computed(() => relatedEntities.value.filter(
  (item) => !symptomLinks.value.includes(item) && !conditionLinks.value.includes(item),
))

function readQueryString(value: unknown) {
  return typeof value === 'string' ? value : ''
}

function readKind(value: unknown): EntityKind | '' {
  return value === 'anatomy' || value === 'condition' || value === 'mechanism' || value === 'symptom' || value === 'risk_factor' || value === 'treatment' ? value : ''
}

function makeCatalogQuery(query = submittedQuery.value, selectedId = readQueryString(route.query.entityId), selectedKind = kind.value) {
  return {
    ...(query ? { q: query } : {}),
    ...(selectedKind ? { kind: selectedKind } : {}),
    ...(selectedId ? { entityId: selectedId } : {}),
  }
}

async function loadEntities() {
  listController?.abort()
  detailController?.abort()
  detailGeneration += 1
  const controller = new AbortController()
  listController = controller
  const generation = ++listGeneration
  loading.value = true
  loadingMore.value = false
  error.value = ''
  items.value = []
  total.value = 0
  nextPage.value = 2

  try {
    const response = await listEntities({
      q: submittedQuery.value,
      kind: kind.value,
      page: 1,
      size: pageSize,
    }, controller.signal)
    if (generation !== listGeneration) return
    items.value = response.data.items
    total.value = response.data.total

    const requestedId = readQueryString(route.query.entityId)
    const previousId = selected.value?.id || ''
    const current = items.value.find((item) => item.id === requestedId)
      || items.value.find((item) => item.id === previousId)
      || items.value[0]
      || null

    if (!current) {
      selected.value = null
      sourceIds.value = []
      encyclopediaArticle.value = null
      neighborhood.value = null
      detailLoading.value = false
      mobileDetailOpen.value = false
      return
    }

    selected.value = current
    mobileDetailOpen.value = Boolean(mobileQuery?.matches)
    if (current.id !== requestedId) {
      void router.replace({ path: '/atlas', query: makeCatalogQuery(submittedQuery.value, current.id, kind.value) })
    } else {
      void loadEntityDetail(current.id)
    }
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    if (generation === listGeneration) {
      error.value = cause instanceof Error ? cause.message : '知识目录暂不可用'
      selected.value = null
      sourceIds.value = []
      encyclopediaArticle.value = null
      neighborhood.value = null
    }
  } finally {
    if (generation === listGeneration) loading.value = false
  }
}

async function loadMoreEntities() {
  if (loading.value || loadingMore.value || items.value.length >= total.value) return
  const controller = listController
  const generation = listGeneration
  const requestedPage = nextPage.value
  loadingMore.value = true
  try {
    const response = await listEntities({
      q: submittedQuery.value,
      kind: kind.value,
      page: requestedPage,
      size: pageSize,
    }, controller?.signal)
    if (generation !== listGeneration) return
    const existingIds = new Set(items.value.map((item) => item.id))
    items.value.push(...response.data.items.filter((item) => !existingIds.has(item.id)))
    total.value = response.data.total
    nextPage.value += 1
  } catch (cause) {
    if (!(cause instanceof DOMException && cause.name === 'AbortError') && generation === listGeneration) {
      error.value = cause instanceof Error ? cause.message : '更多知识条目暂不可用'
    }
  } finally {
    if (generation === listGeneration) loadingMore.value = false
  }
}

function handleListScroll(event: Event) {
  const list = event.currentTarget as HTMLUListElement
  if (list.scrollTop + list.clientHeight >= list.scrollHeight - 96) void loadMoreEntities()
}

function clearSearchTimer() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = null
}

function applySearch(immediate = false) {
  clearSearchTimer()
  submittedQuery.value = searchInput.value.trim().slice(0, 100)
  const nextQuery = makeCatalogQuery(submittedQuery.value)
  if (immediate) void router.push({ path: '/atlas', query: nextQuery })
  else void router.replace({ path: '/atlas', query: nextQuery })
}

function search() {
  applySearch(true)
}

function changeKind() {
  applySearch(false)
}

function clearFilters() {
  clearSearchTimer()
  searchInput.value = ''
  submittedQuery.value = ''
  kind.value = ''
  void router.replace({
    path: '/atlas',
    query: makeCatalogQuery('', readQueryString(route.query.entityId), ''),
  })
}

function focusSearch() {
  void nextTick(() => searchInputElement.value?.focus())
}

async function loadEntityDetail(entityId: string) {
  detailController?.abort()
  const controller = new AbortController()
  detailController = controller
  const generation = ++detailGeneration
  const listEntity = items.value.find((item) => item.id === entityId)
  if (listEntity) selected.value = listEntity
  detailLoading.value = true
  detailError.value = ''
  relationshipsError.value = ''
  relationshipsLoading.value = true
  sourceIds.value = []
  encyclopediaArticle.value = null
  neighborhood.value = null

  const [entityResult, neighborhoodResult] = await Promise.allSettled([
    getEntity(entityId, controller.signal),
    getNeighborhood(entityId, 1, controller.signal),
  ])
  if (generation !== detailGeneration) return

  if (entityResult.status === 'fulfilled') {
    selected.value = entityResult.value.data.entity
    encyclopediaArticle.value = entityResult.value.data.encyclopediaArticle || null
    sourceIds.value = [...new Set([
      ...entityResult.value.data.sourceIds,
      ...(encyclopediaArticle.value?.sourceIds || []),
    ])]
  } else if (!(entityResult.reason instanceof DOMException && entityResult.reason.name === 'AbortError')) {
    detailError.value = entityResult.reason instanceof Error ? entityResult.reason.message : '实体详情暂不可用'
    if (!listEntity && items.value.length) {
      const fallback = items.value[0]
      selected.value = fallback
      void router.replace({ path: '/atlas', query: makeCatalogQuery(submittedQuery.value, fallback.id, kind.value) })
      return
    }
  }

  if (neighborhoodResult.status === 'fulfilled') neighborhood.value = neighborhoodResult.value.data
  else if (!(neighborhoodResult.reason instanceof DOMException && neighborhoodResult.reason.name === 'AbortError')) {
    relationshipsError.value = neighborhoodResult.reason instanceof Error ? neighborhoodResult.reason.message : '知识关联暂不可用'
  }
  detailLoading.value = false
  relationshipsLoading.value = false
}

function retryDetail() {
  const entityId = readQueryString(route.query.entityId)
  if (entityId) void loadEntityDetail(entityId)
}

function retryRelationships() {
  const entityId = readQueryString(route.query.entityId)
  if (!entityId) return
  void loadEntityDetail(entityId)
}

async function selectEntity(entity: Entity) {
  clearSearchTimer()
  submittedQuery.value = searchInput.value.trim().slice(0, 100)
  mobileDetailOpen.value = Boolean(mobileQuery?.matches)
  if (route.query.entityId === entity.id && submittedQuery.value === readQueryString(route.query.q) && kind.value === readKind(route.query.kind)) {
    void loadEntityDetail(entity.id)
    return
  }
  await router.push({
    path: '/atlas',
    query: makeCatalogQuery(submittedQuery.value, entity.id, kind.value),
  })
}

function openRelatedEntity(entityId: string) {
  clearSearchTimer()
  submittedQuery.value = ''
  searchInput.value = ''
  kind.value = ''
  mobileDetailOpen.value = Boolean(mobileQuery?.matches)
  void router.push({ path: '/atlas', query: { entityId } })
}

function relationTargetLabel(item: (typeof relatedEntities.value)[number]) {
  return `${item.label} · ${item.relation} ${item.direction}`
}

function relationLabel(type: string) {
  return relationLabels[type] || '相关'
}

function updateMobileQuery() {
  mobileDetailOpen.value = Boolean(mobileQuery?.matches && selected.value)
}

watch(searchInput, (value) => {
  const normalized = value.trim().slice(0, 100)
  if (normalized === submittedQuery.value) return
  clearSearchTimer()
  searchTimer = setTimeout(() => applySearch(false), 300)
})

watch(
  () => [route.query.q, route.query.kind, route.query.entityId, route.query.focusSearch] as const,
  async ([query, requestedKind, entityId, focusSearch], previous) => {
    const filtersChanged = !previous || query !== previous[0] || requestedKind !== previous[1]
    searchInput.value = readQueryString(query).slice(0, 100)
    submittedQuery.value = searchInput.value
    kind.value = readKind(requestedKind)

    if (focusSearch === '1' && previous?.[3] !== '1') {
      await nextTick()
      searchInputElement.value?.focus()
    }

    if (filtersChanged) {
      void loadEntities()
      return
    }
    if (typeof entityId === 'string' && entityId) {
      const entity = items.value.find((item) => item.id === entityId)
      if (entity) selected.value = entity
      mobileDetailOpen.value = Boolean(mobileQuery?.matches)
      void loadEntityDetail(entityId)
    }
  },
  { immediate: true },
)

onMounted(() => {
  mobileQuery = window.matchMedia('(max-width: 767px)')
  mobileQuery.addEventListener('change', updateMobileQuery)
  updateMobileQuery()
  void getVisualManifest()
    .then((response) => { mappedMeshIds.value = createMeshEntityIds(response.data.meshMappings) })
    .catch(() => { /* The catalog remains usable when visual mappings are unavailable. */ })
})

onBeforeUnmount(() => {
  clearSearchTimer()
  listController?.abort()
  detailController?.abort()
  mobileQuery?.removeEventListener('change', updateMobileQuery)
})
</script>

<template>
  <section class="atlas-view atlas-catalog-view" :class="{ 'mobile-detail-open': mobileDetailOpen }">
    <div class="atlas-layout">
      <section class="catalog-panel" aria-label="知识实体目录">
        <h1 class="visually-hidden">知识目录</h1>
        <div class="catalog-toolbar">
          <form class="catalog-filters" role="search" @submit.prevent="search">
            <label class="catalog-search-field">
              <span class="visually-hidden">搜索本目录中的知识条目</span>
              <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.75" /><path d="m12.75 12.75 4 4" /></svg>
              <input
                ref="searchInputElement"
                v-model="searchInput"
                maxlength="100"
                placeholder="搜索本目录中的知识条目"
                autocomplete="off"
                aria-label="搜索本目录中的知识条目"
              />
              <button v-if="searchInput" class="catalog-clear-search" type="button" aria-label="清除搜索文字" @click="searchInput = ''; focusSearch()">
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d="m4 4 8 8M12 4l-8 8" /></svg>
              </button>
            </label>
            <label class="catalog-kind-field">
              <span class="visually-hidden">按类型筛选知识条目</span>
              <el-select
                v-model="kind"
                class="catalog-kind-select"
                aria-label="按类型筛选知识条目"
                placeholder="全部类型"
                popper-class="catalog-kind-popper"
                @change="changeKind"
              >
                <el-option label="全部类型" value="" />
                <el-option v-for="(label, value) in kindLabels" :key="value" :label="label" :value="value" />
              </el-select>
            </label>
          </form>
          <div class="catalog-summary-row">
            <p class="result-count"><strong>{{ total }}</strong> 个条目</p>
            <p class="catalog-purpose-note" role="note">一般知识教育 · 非自测或诊断</p>
            <button v-if="submittedQuery || kind" class="catalog-clear-filters" type="button" @click="clearFilters">清除筛选</button>
          </div>
        </div>

        <p v-if="error" class="inline-error" role="alert">{{ error }} <button class="text-action" type="button" @click="loadEntities">重试</button></p>
        <div v-if="loading && !items.length" class="catalog-state" role="status">正在加载知识目录…</div>
        <div v-else-if="!items.length" class="catalog-state catalog-empty" data-testid="catalog-empty">
          <strong>{{ submittedQuery || kind ? '没有符合条件的条目' : '当前没有可用的知识条目' }}</strong>
          <p v-if="!error">{{ submittedQuery || kind ? '调整关键词或类型筛选后再试。' : '知识目录暂时没有可展示的条目。' }}</p>
          <button v-if="submittedQuery || kind" class="text-action" type="button" @click="clearFilters">清除筛选</button>
        </div>
        <ul
          v-else
          class="entity-list"
          aria-label="知识条目"
          :aria-busy="loadingMore"
          @scroll.passive="handleListScroll"
        >
          <li v-for="entity in items" :key="entity.id">
            <button
              class="entity-row"
              :class="{ selected: selected?.id === entity.id }"
              type="button"
              :aria-pressed="selected?.id === entity.id"
              @click="selectEntity(entity)"
            >
              <span class="entity-row-main"><strong>{{ entity.zhName }}</strong></span>
              <span class="entity-kind-tag">{{ kindLabels[entity.kind] }}</span>
            </button>
          </li>
          <li v-if="loadingMore" class="catalog-load-more" role="status">正在加载更多条目…</li>
        </ul>
      </section>

      <aside class="entity-detail-panel" aria-label="知识条目详情" :aria-busy="detailLoading">
        <button class="catalog-back-button" type="button" @click="mobileDetailOpen = false">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="m10 3-5 5 5 5" /></svg>
          返回知识目录
        </button>
        <p v-if="detailLoading" class="catalog-state" role="status">正在读取条目详情…</p>
        <p v-else-if="detailError" class="inline-error" role="alert">
          {{ detailError }} <button class="text-action" type="button" @click="retryDetail">重试</button>
        </p>
        <template v-else-if="selected">
          <header class="entity-detail-heading">
            <h1>{{ selected.zhName }}</h1>
            <div class="entity-detail-meta">
              <p class="entity-kind-meta">{{ kindLabels[selected.kind] }}</p>
              <span v-if="selected.enName" aria-hidden="true">·</span>
              <p v-if="selected.enName" class="english-name">{{ selected.enName }}</p>
            </div>
          </header>
          <p class="entity-description">{{ selected.summary || '该知识条目暂未提供说明。' }}</p>

          <section v-if="symptomLinks.length" class="entity-relations entity-symptoms" aria-labelledby="entity-symptoms-title">
            <div class="catalog-section-heading">
              <h2 id="entity-symptoms-title">常见表现</h2>
              <RouterLink :to="{ path: '/atlas', query: { kind: 'symptom' } }">全部表现</RouterLink>
            </div>
            <ul class="related-entity-list symptom-entity-list">
              <li v-for="item in symptomLinks" :key="item.id">
                <button type="button" @click="openRelatedEntity(item.entityId)">{{ item.label }}</button>
              </li>
            </ul>
            <p class="catalog-subtle-state">这些表现也可能由其他情况引起，仅用于一般知识学习，不能判断个人是否患病。若症状正在发生且严重，请联系当地急救服务。</p>
          </section>

          <section v-if="conditionLinks.length" class="entity-relations entity-symptoms" aria-labelledby="entity-conditions-title">
            <div class="catalog-section-heading">
              <h2 id="entity-conditions-title">相关疾病主题</h2>
            </div>
            <ul class="related-entity-list symptom-entity-list">
              <li v-for="item in conditionLinks" :key="item.id">
                <button type="button" @click="openRelatedEntity(item.entityId)">{{ item.label }}</button>
              </li>
            </ul>
            <p class="catalog-subtle-state">关联表示一般知识上的“可能伴随”，不代表该表现可以诊断个人疾病。</p>
          </section>

          <section v-if="selected" class="entity-relations" aria-labelledby="entity-relations-title">
            <div class="catalog-section-heading">
              <h2 id="entity-relations-title">知识关联</h2>
              <button class="catalog-graph-trigger" type="button" @click="graphDrawerOpen = true">查看图谱</button>
            </div>
            <p v-if="relationshipsLoading" class="catalog-subtle-state" role="status">正在读取关联…</p>
            <p v-else-if="relationshipsError" class="catalog-subtle-state" role="alert">
              {{ relationshipsError }} <button class="text-action" type="button" @click="retryRelationships">重试</button>
            </p>
            <ul v-else-if="otherRelatedEntities.length" class="related-entity-list">
              <li v-for="item in otherRelatedEntities" :key="item.id">
                <button type="button" @click="openRelatedEntity(item.entityId)">{{ relationTargetLabel(item) }}</button>
              </li>
            </ul>
            <p v-else class="catalog-subtle-state">当前条目没有其他直接关联。</p>
          </section>

          <section v-if="encyclopediaArticle" class="catalog-article" aria-label="医学知识介绍">
            <article v-for="section in encyclopediaArticle.sections" :key="section.heading" class="catalog-article-section">
              <h2>{{ section.heading }}</h2>
              <p v-for="(paragraph, index) in section.paragraphs" :key="`${section.heading}-${index}`">{{ paragraph }}</p>
            </article>
          </section>

          <div class="catalog-detail-links">
            <RouterLink v-if="selected.kind === 'anatomy' && mappedMeshIds.has(selected.id)" :to="{ path: '/explore', query: { entityId: selected.id } }">在 3D 模型中定位</RouterLink>
            <span v-else-if="selected.kind === 'anatomy'" class="not-modeled-note">暂无独立三维映射</span>
          </div>

          <section class="entity-sources" aria-label="来源资料">
            <h2>来源资料</h2>
            <SourceList :source-ids="sourceIds" label="查看引用与原始链接" />
          </section>
        </template>
        <div v-else class="catalog-state catalog-empty-detail">
          <strong>{{ error ? '目录暂不可用' : '没有可显示的详情' }}</strong>
          <p v-if="error">确认知识服务后重试。</p>
          <button v-if="error" class="text-action" type="button" @click="loadEntities">重试</button>
          <p v-else-if="!loading">选择一条知识，查看说明、关联和来源。</p>
        </div>
      </aside>
    </div>

    <EntityGraphDrawer
      :open="graphDrawerOpen"
      :entity="selected"
      :graph="neighborhood"
      :loading="relationshipsLoading"
      :error="relationshipsError"
      :relation-label="relationLabel"
      @close="graphDrawerOpen = false"
      @retry="retryRelationships"
    />
  </section>
</template>
