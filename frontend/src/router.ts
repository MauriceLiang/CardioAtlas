import { createRouter, createWebHistory } from 'vue-router'
import {
  legacyExploreFlowTarget,
  legacyFlowTarget,
  legacySymptomsTarget,
  legacyTopicsTarget,
  resolveFlowRoute,
} from './lib/workspaceRoutes.mjs'
import flowManifest from '../../data/assets/hra_heart_flow_manifest.json'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('./views/HomeView.vue'),
    },
    {
      path: '/explore',
      name: 'explore',
      meta: { workspace: 'explore' },
      component: () => import('./views/ExploreView.vue'),
    },
    {
      path: '/flow',
      name: 'flow',
      meta: { workspace: 'flow' },
      component: () => import('./views/FlowView.vue'),
      beforeEnter: (to) => {
        const state = resolveFlowRoute(to.query.mode, to.query.phase, flowManifest.routes.phases)
        if (to.query.mode === state.mode && to.query.phase === state.phaseId) return true
        return { path: '/flow', query: { mode: state.mode, phase: state.phaseId }, replace: true }
      },
    },
    {
      path: '/atlas',
      name: 'atlas',
      component: () => import('./views/atlas/AtlasLayout.vue'),
      meta: { workspace: 'atlas' },
      children: [
        {
          path: '',
          name: 'atlas-catalog',
          component: () => import('./views/atlas/AtlasCatalogView.vue'),
        },
        {
          path: 'symptoms',
          name: 'atlas-symptoms',
          component: () => import('./views/atlas/AtlasSymptomsView.vue'),
        },
        {
          path: 'topics',
          name: 'atlas-topics',
          component: () => import('./views/atlas/AtlasTopicsView.vue'),
        },
      ],
    },
    {
      path: '/graph',
      name: 'graph',
      meta: { workspace: 'graph' },
      component: () => import('./views/GraphView.vue'),
    },
    {
      path: '/assistant',
      name: 'assistant',
      meta: { workspace: 'assistant' },
      component: () => import('./views/AssistantView.vue'),
    },
    {
      path: '/symptoms',
      name: 'legacy-symptoms',
      redirect: (to) => ({ ...legacySymptomsTarget(to.query), replace: true }),
    },
    {
      path: '/present',
      name: 'legacy-presentation',
      redirect: (to) => ({ ...legacyTopicsTarget(to.query), replace: true }),
    },
    {
      path: '/mechanism',
      name: 'legacy-mechanism',
      redirect: (to) => ({ ...legacyFlowTarget(to.query), replace: true }),
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach((to) => {
  if (to.path === '/explore') {
    const flowTarget = legacyExploreFlowTarget(to.query)
    if (flowTarget) return { ...flowTarget, replace: true }
  }
})

export default router
