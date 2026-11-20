import { createRouter, createWebHistory } from 'vue-router'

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
      component: () => import('./views/ExploreView.vue'),
    },
    {
      path: '/symptoms',
      name: 'symptoms',
      component: () => import('./views/SymptomsView.vue'),
    },
    {
      path: '/mechanism',
      name: 'mechanism',
      redirect: (to) => ({
        path: '/explore',
        query: {
          ...to.query,
          mode: 'previous',
          demo: 'coronary_stenosis',
          sceneId: typeof to.query.sceneId === 'string' ? to.query.sceneId : 'scene.coronary_stenosis',
        },
      }),
    },
    {
      path: '/atlas',
      name: 'atlas',
      component: () => import('./views/AtlasView.vue'),
    },
    {
      path: '/graph',
      name: 'graph',
      component: () => import('./views/GraphView.vue'),
    },
    {
      path: '/assistant',
      name: 'assistant',
      component: () => import('./views/AssistantView.vue'),
    },
    {
      path: '/present',
      name: 'present',
      component: () => import('./views/PresentationView.vue'),
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

export default router
