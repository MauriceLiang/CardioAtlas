<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { getEntity, listEntities } from '../api/graph'
import type { Entity, EntityKind } from '../api/graph'

const searchInput = ref('')
const submittedQuery = ref('')
const kind = ref<EntityKind | ''>('')
const page = ref(1)
const pageSize = 20
const items = ref<Entity[]>([])
const total = ref(0)
const selected = ref<Entity | null>(null)
const sourceIds = ref<string[]>([])
const loading = ref(false)
const detailLoading = ref(false)
const error = ref('')
const controller = new AbortController()

const kindLabels: Record<EntityKind, string> = {
  anatomy: '解剖结构',
  condition: '疾病主题',
  mechanism: '病理机制',
  symptom: '常见表现',
}

async function loadEntities() {
  loading.value = true
  error.value = ''
  try {
    const response = await listEntities({ q: submittedQuery.value, kind: kind.value, page: page.value, size: pageSize }, controller.signal)
    items.value = response.data.items
    total.value = response.data.total
    selected.value = null
    sourceIds.value = []
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    error.value = cause instanceof Error ? cause.message : '知识目录暂不可用'
  } finally {
    loading.value = false
  }
}

function search() {
  submittedQuery.value = searchInput.value.trim().slice(0, 100)
  page.value = 1
  void loadEntities()
}

async function selectEntity(entity: Entity) {
  detailLoading.value = true
  error.value = ''
  try {
    const response = await getEntity(entity.id, controller.signal)
    selected.value = response.data.entity
    sourceIds.value = response.data.sourceIds
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') return
    error.value = cause instanceof Error ? cause.message : '实体详情暂不可用'
  } finally {
    detailLoading.value = false
  }
}

onMounted(loadEntities)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="atlas-view">
    <div class="page-heading atlas-heading">
      <div>
        <h1>知识目录</h1>
        <p class="page-lead">浏览已审核的冠心病通用教育实体与资料。这里不是症状自测入口。</p>
      </div>
      <RouterLink class="secondary-link" to="/explore">打开 3D 参考模型</RouterLink>
    </div>

    <div class="atlas-layout">
      <section class="catalog-panel" aria-label="知识实体目录">
        <form class="catalog-filters" @submit.prevent="search">
          <label class="search-field">
            <span>按知识名称搜索</span>
            <input v-model="searchInput" maxlength="100" placeholder="例如：冠状动脉" autocomplete="off" />
          </label>
          <label class="kind-field">
            <span>内容类型</span>
            <select v-model="kind" @change="search">
              <option value="">全部类型</option>
              <option v-for="(label, value) in kindLabels" :key="value" :value="value">{{ label }}</option>
            </select>
          </label>
          <button class="primary-button" type="submit" :disabled="loading">{{ loading ? '查询中…' : '查询' }}</button>
        </form>

        <p v-if="error" class="inline-error" role="alert">{{ error }}</p>
        <p class="result-count">{{ total }} 条已审核内容</p>

        <div v-if="loading && !items.length" class="catalog-empty">正在加载知识目录…</div>
        <div v-else-if="!items.length" class="catalog-empty" data-testid="catalog-empty">
          <span class="empty-icon" aria-hidden="true">i</span>
          <strong>当前没有已审核发布的条目</strong>
          <p>知识关系、来源和医学表述完成审核后会显示在这里。目录不会用示例数据填充。</p>
        </div>
        <ul v-else class="entity-list">
          <li v-for="entity in items" :key="entity.id">
            <button class="entity-row" :class="{ selected: selected?.id === entity.id }" type="button" @click="selectEntity(entity)">
              <span class="entity-row-main">
                <strong>{{ entity.zhName }}</strong>
                <small>{{ entity.id }}</small>
              </span>
              <span class="entity-kind-tag">{{ kindLabels[entity.kind] }}</span>
            </button>
          </li>
        </ul>

        <div class="catalog-pagination" aria-label="分页">
          <span>第 {{ page }} 页</span>
          <div>
            <button type="button" :disabled="page <= 1 || loading" @click="page--; loadEntities()">上一页</button>
            <button type="button" :disabled="page * pageSize >= total || loading" @click="page++; loadEntities()">下一页</button>
          </div>
        </div>
      </section>

      <aside class="entity-detail-panel" aria-label="实体详情">
        <template v-if="selected">
          <p class="eyebrow">{{ kindLabels[selected.kind] }} · 已审核</p>
          <h2>{{ selected.zhName }}</h2>
          <p v-if="selected.enName" class="english-name">{{ selected.enName }}</p>
          <p class="entity-description">{{ selected.summary }}</p>
          <dl class="entity-meta">
            <div><dt>实体 ID</dt><dd>{{ selected.id }}</dd></div>
            <div><dt>关联来源</dt><dd>{{ sourceIds.length }} 项</dd></div>
          </dl>
          <div class="detail-links">
            <RouterLink :to="{ path: '/graph', query: { entityId: selected.id } }">查看关系邻域</RouterLink>
            <RouterLink v-if="selected.kind === 'anatomy' && selected.renderMode === 'mesh'" :to="{ path: '/explore', query: { entityId: selected.id } }">在 3D 模型中定位</RouterLink>
          </div>
          <p class="detail-sources">来源 ID：{{ sourceIds.join('、') }}</p>
        </template>
        <div v-else class="detail-placeholder">
          <strong>{{ detailLoading ? '正在读取实体…' : '选择一个知识条目' }}</strong>
          <p>详情只会展示通过审核的实体、定义和来源。</p>
        </div>
      </aside>
    </div>
  </section>
</template>
