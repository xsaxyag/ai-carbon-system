<template>
  <el-container class="app-container">
    <!-- 侧边栏 - 仅在非公共页面显示 -->
    <el-aside v-if="!isPublicPage" width="224px">
      <div class="logo">
        <el-icon :size="24"><DataBoard /></el-icon>
        <span>AI碳枢算</span>
      </div>
      <el-menu
        :default-active="$route.path"
        router
        text-color="#fff"
        active-text-color="#409eff"
      >
        <el-menu-item index="/dashboard">
          <el-icon><DataBoard /></el-icon>
          <span>Dashboard</span>
        </el-menu-item>
        <el-menu-item index="/ai-butler">
          <el-icon><MagicStick /></el-icon>
          <span>AI碳管家</span>
        </el-menu-item>
        <el-menu-item index="/workspace">
          <el-icon><SetUp /></el-icon>
          <span>我的工作台</span>
        </el-menu-item>
        <el-menu-item index="/carbon">
          <el-icon><Coin /></el-icon>
          <span>碳数据录入</span>
        </el-menu-item>
        <el-menu-item index="/ocr">
          <el-icon><Camera /></el-icon>
          <span>OCR识别</span>
        </el-menu-item>
        <el-menu-item index="/company">
          <el-icon><OfficeBuilding /></el-icon>
          <span>企业管理</span>
        </el-menu-item>
        <el-menu-item index="/report">
          <el-icon><Document /></el-icon>
          <span>碳排报告</span>
        </el-menu-item>
        <el-menu-item index="/compare">
          <el-icon><ScaleToOriginal /></el-icon>
          <span>企业对比</span>
        </el-menu-item>
        <el-menu-item index="/price-alert">
          <el-icon><Bell /></el-icon>
          <span>碳价预警</span>
        </el-menu-item>
        <el-menu-item index="/optimization">
          <el-icon><TrendCharts /></el-icon>
          <span>降碳优化</span>
        </el-menu-item>
        <el-menu-item index="/carbon-asset">
          <el-icon><Wallet /></el-icon>
          <span>碳资产</span>
        </el-menu-item>
        <el-menu-item index="/carbon-trace">
          <el-icon><Box /></el-icon>
          <span>碳足迹</span>
        </el-menu-item>
        <el-menu-item index="/wizard">
          <el-icon><Guide /></el-icon>
          <span>智能填报</span>
        </el-menu-item>
        <el-menu-item index="/backup">
          <el-icon><FolderOpened /></el-icon>
          <span>数据备份</span>
        </el-menu-item>
        <el-menu-item index="/ai-carbon-advisor">
          <el-icon><Promotion /></el-icon>
          <span>AI智能顾问</span>
        </el-menu-item>

        <div class="menu-divider"></div>

        <div class="menu-title">3D可视化大屏</div>
        
        <el-menu-item index="/3d-dashboard">
          <el-icon><DataAnalysis /></el-icon>
          <span>碳全景3D</span>
        </el-menu-item>
        <el-menu-item index="/foot-print-3d">
          <el-icon><ScaleToOriginal /></el-icon>
          <span>碳足迹3D</span>
        </el-menu-item>
        <el-menu-item index="/digital-twin">
          <el-icon><OfficeBuilding /></el-icon>
          <span>数字孪生工厂</span>
        </el-menu-item>
        <el-menu-item index="/supply-chain">
          <el-icon><Share /></el-icon>
          <span>供应链碳图谱</span>
        </el-menu-item>
        <el-menu-item index="/energy-synergy">
          <el-icon><Lightning /></el-icon>
          <span>源网荷储协同</span>
        </el-menu-item>
        <el-menu-item index="/site-map-3d">
          <el-icon><MapLocation /></el-icon>
          <span>园区数字孪生</span>
        </el-menu-item>
      </el-menu>

      <div class="sidebar-user" v-if="currentUser">
        <div class="menu-divider"></div>
        <div class="user-info">
          <el-icon><User /></el-icon>
          <span class="user-name">{{ currentUser.username }}</span>
        </div>
        <div class="user-company">{{ currentUser.company_name }}</div>
        <el-button type="danger" text size="small" @click="handleLogout" style="margin-top:6px; width:100%;">
          <el-icon><SwitchButton /></el-icon>
          退出登录
        </el-button>
      </div>
    </el-aside>

    <!-- 主内容区 -->
    <el-container :class="{ 'full-width': isPublicPage }">
      <!-- 顶部栏 - 仅在非公共页面显示 -->
      <el-header v-if="!isPublicPage">
        <div class="header-title">碳中和智能管理系统</div>
        <div class="header-right">
          <el-tag v-if="currentUser" type="success" size="small">{{ currentUser.role === 'admin' ? '管理员' : '普通用户' }}</el-tag>
          <el-button text>{{ currentDate }}</el-button>
        </div>
      </el-header>
      
      <!-- 主内容 -->
      <el-main :class="{ 'no-padding': isPublicPage }">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getUser, clearAuth } from './utils/auth'
import {
  DataBoard, Coin, Camera, OfficeBuilding, Document,
  ScaleToOriginal, Bell, TrendCharts, Wallet, Box, Guide,
  FolderOpened, Promotion, Share, Lightning, MapLocation,
  User, SwitchButton, MagicStick, SetUp, DataAnalysis
} from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const currentDate = ref('')
const currentUser = computed(() => getUser())

// 判断是否为公共页面（不显示侧边栏和顶部栏）
const isPublicPage = computed(() => {
  return route.meta?.public === true || route.path === '/'
})

onMounted(() => {
  const now = new Date()
  currentDate.value = now.toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  })
})

function handleLogout() {
  ElMessageBox.confirm('确定退出登录？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    clearAuth()
    ElMessage.success('已退出登录')
    router.push('/login')
  }).catch(() => {})
}
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

#app {
  height: 100vh;
}

.app-container {
  height: 100vh;
  background: #f5f7fa;
}

.el-aside {
  background: #15152b;
  color: #fff;
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(255,255,255,0.04);
}

.logo {
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: .5px;
  color: #e8f3ff;
  background: linear-gradient(135deg, rgba(64,158,255,.18), rgba(64,158,255,.02));
  border-bottom: 1px solid rgba(255,255,255,.06);
  flex-shrink: 0;
}
.logo .el-icon { color: #409eff; }

.menu-divider {
  height: 1px;
  background: rgba(255,255,255,.07);
  margin: 10px 14px !important;
  border: none;
}

.menu-title {
  padding: 16px 14px 6px;
  color: rgba(180,195,220,.48);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 1.4px;
  user-select: none;
}

.el-menu {
  border-right: none;
  flex: 1;
  background: transparent !important;
  padding: 10px 10px 16px;
  overflow-y: auto;
}
.el-menu::-webkit-scrollbar { width: 4px; }
.el-menu::-webkit-scrollbar-thumb { background: rgba(255,255,255,.12); border-radius: 2px; }

.el-menu-item {
  height: 42px;
  line-height: 42px;
  margin: 3px 0;
  padding: 0 14px !important;
  border-radius: 8px !important;
  color: rgba(235,240,250,.70) !important;
  background: transparent !important;
  border-bottom: none !important;
  font-size: 13.5px;
  transition: background .18s ease, color .18s ease, transform .18s ease;
  position: relative;
  user-select: none;
}
.el-menu-item .el-icon {
  font-size: 17px;
  margin-right: 10px;
  color: rgba(160,180,210,.65);
  transition: color .18s ease, transform .18s ease;
}
.el-menu-item:hover {
  background: rgba(255,255,255,.06) !important;
  color: #fff !important;
}
.el-menu-item:hover .el-icon { color: #9fcbff; transform: scale(1.08); }
.el-menu-item:active { transform: scale(.98); }
.el-menu-item.is-active {
  background: linear-gradient(90deg, rgba(64,158,255,.22), rgba(64,158,255,.05)) !important;
  color: #8ecbff !important;
  font-weight: 600;
  border-bottom: none !important;
}
.el-menu-item.is-active::before {
  content: '';
  position: absolute;
  left: -10px;
  top: 9px;
  bottom: 9px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: #409eff;
  box-shadow: 0 0 8px rgba(64,158,255,.6);
}
.el-menu-item.is-active .el-icon { color: #8ecbff; }

.sidebar-user {
  padding: 12px 18px 18px;
  flex-shrink: 0;
  background: rgba(0,0,0,.12);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #fff;
  font-size: 14px;
}

.user-info .el-icon { color: rgba(160,180,210,.75); }

.user-name {
  font-weight: 600;
}

.user-company {
  color: rgba(180,195,220,.48);
  font-size: 12px;
  margin-top: 2px;
  padding-left: 24px;
}

.el-header {
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.08);
}

.header-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.el-main {
  padding: 20px;
  overflow-y: auto;
}

.el-main.no-padding {
  padding: 0;
  overflow-y: auto;
  overflow-x: hidden;
}

.full-width {
  width: 100%;
}
</style>
