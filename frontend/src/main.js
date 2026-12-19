import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import Workspace from './views/Workspace.vue'
import SmartButler from './views/SmartButler.vue'
import CarbonEntry from './views/CarbonEntry.vue'
import OCRUpload from './views/OCRUpload.vue'
import CompanyManage from './views/CompanyManage.vue'
import CarbonReport from './views/CarbonReport.vue'
import AIAdvisor from './views/AIAdvisor.vue'
import AICarbonAdvisor from './views/AICarbonAdvisor.vue'
import CarbonAsset from './views/CarbonAsset.vue'
import Optimization from './views/Optimization.vue'
import CarbonTrace from './views/CarbonTrace.vue'
import Backup from './views/Backup.vue'
import CarbonWizard from './views/CarbonWizard.vue'
import CompanyCompare from './views/CompanyCompare.vue'
import PriceAlert from './views/PriceAlert.vue'
import Login from './views/Login.vue'
import LandingPage from './views/LandingPage.vue'
import { isAuthenticated } from './utils/auth'

// 路由配置
const routes = [
  { path: '/login', name: 'Login', component: Login, meta: { public: true } },
  { path: '/', name: 'LandingPage', component: LandingPage, meta: { public: true } },
  { path: '/dashboard', name: 'Dashboard', component: Dashboard },
  { path: '/workspace', name: 'Workspace', component: Workspace },
  { path: '/ai-butler', name: 'SmartButler', component: SmartButler },
  { path: '/carbon', name: 'CarbonEntry', component: CarbonEntry },
  { path: '/ocr', name: 'OCRUpload', component: OCRUpload },
  { path: '/company', name: 'CompanyManage', component: CompanyManage },
  { path: '/report', name: 'CarbonReport', component: CarbonReport },
  { path: '/ai-carbon-advisor', name: 'AICarbonAdvisor', component: AICarbonAdvisor },
  { path: '/carbon-asset', name: 'CarbonAsset', component: CarbonAsset },
  { path: '/optimization', name: 'Optimization', component: Optimization },
  { path: '/carbon-trace', name: 'CarbonTrace', component: CarbonTrace },
  { path: '/backup', name: 'Backup', component: Backup },
  { path: '/wizard', name: 'CarbonWizard', component: CarbonWizard },
  { path: '/compare', name: 'CompanyCompare', component: CompanyCompare },
  { path: '/price-alert', name: 'PriceAlert', component: PriceAlert },
  // 3D可视化组件 - 具象数字孪生（懒加载）
  { path: '/3d-dashboard', name: 'CarbonPanorama', component: () => import('./views/CarbonPanorama.vue') },
  { path: '/foot-print-3d', name: 'FootprintJourney', component: () => import('./views/FootprintJourney.vue') },
  { path: '/digital-twin', name: 'FactoryTwin', component: () => import('./views/FactoryTwin.vue') },
  { path: '/supply-chain', name: 'SupplyChainNetwork', component: () => import('./views/SupplyChainNetwork.vue') },
  { path: '/energy-synergy', name: 'EnergySynergyHub', component: () => import('./views/EnergySynergyHub.vue') },
  // 旧版3D页面保留（如需回溯）
  { path: '/3d-dashboard-legacy', component: () => import('./views/Carbon3DDashboard.vue') },
  { path: '/foot-print-3d-legacy', component: () => import('./views/CarbonFootprint3D.vue') },
  { path: '/digital-twin-legacy', component: () => import('./views/DigitalTwinFactory.vue') },
  { path: '/supply-chain-legacy', component: () => import('./views/SupplyChainGraph.vue') },
  { path: '/energy-synergy-legacy', component: () => import('./views/EnergySynergy.vue') },
  { path: '/site-map-3d', name: 'ParkDigitalTwin', component: () => import('./views/ParkDigitalTwin.vue') },
  { path: '/site-map-legacy', name: 'SiteMap3DLegacy', component: () => import('./views/SiteMap3D.vue') },
  // 静态内容页面（Footer 链接）
  { path: '/static/:slug', name: 'StaticPage', component: () => import('./views/StaticPage.vue'), meta: { public: true } }
]

const router = createRouter({
  history: createWebHashHistory('/ai-carbon-system/'),
  routes
})

// 路由守卫 - 未登录跳转登录页
router.beforeEach((to, from, next) => {
  if (to.meta.public || isAuthenticated()) {
    next()
  } else {
    next('/login')
  }
})

// 创建应用
const app = createApp(App)

// 注册Element Plus
app.use(ElementPlus)
app.use(router)

// 注册图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.mount('#app')
