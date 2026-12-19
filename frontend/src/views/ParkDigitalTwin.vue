<template>
  <div class="park-twin">
    <div class="twin-topline">
      <div>
        <h2 class="page-title">园区碳排数字孪生</h2>
        <p class="page-sub">看得见的园区：建筑、道路、绿化与碳流实时映射</p>
      </div>
      <div class="topline-actions">
        <el-button size="small" @click="goLegacy"><el-icon><Upload /></el-icon> 导入我的园区</el-button>
        <el-button size="small" @click="toggleRotation">{{ rotating ? '停止巡航' : '自动巡航' }}</el-button>
        <el-button size="small" @click="toggleDayNight">{{ night ? '☀️ 白天' : '🌙 夜晚' }}</el-button>
        <el-button size="small" @click="resetCamera">重置视角</el-button>
      </div>
    </div>

    <el-row :gutter="14" class="twin-layout">
      <!-- 左：园区概览与图例 -->
      <el-col :xs="24" :md="5">
        <div class="twin-panel">
          <div class="panel-h">园区总览</div>
          <div class="kpi-block">
            <div class="kpi-num">{{ totalEmission.toFixed(1) }}<small> tCO₂</small></div>
            <div class="kpi-label">今日总排放</div>
          </div>
          <div class="mini-stats">
            <div><span class="mini-v">{{ parkBuildings.length }}</span><span class="mini-l">建筑</span></div>
            <div><span class="mini-v">{{ totalEnergy.toFixed(0) }}</span><span class="mini-l">能耗 kWh</span></div>
            <div><span class="mini-v green">-{{ reduction.toFixed(1) }}%</span><span class="mini-l">较昨日</span></div>
          </div>
        </div>

        <div class="twin-panel">
          <div class="panel-h">排放强度图例</div>
          <div class="legend"><i class="lg green"></i>低碳 &lt; 300 t</div>
          <div class="legend"><i class="lg amber"></i>中碳 300-800 t</div>
          <div class="legend"><i class="lg red"></i>高碳 &gt; 800 t</div>
          <div class="legend-hint">建筑颜色与光柱高度映射实时排放强度</div>
        </div>

        <div class="twin-panel list-panel">
          <div class="panel-h">建筑列表 <span class="h-sub">点击定位</span></div>
          <div
            v-for="(b, i) in parkBuildings" :key="b.id"
            class="b-item" :class="{ active: selectedIndex === i }"
            @click="focusBuilding(i)"
          >
            <i class="b-dot" :style="{ background: levelColor(b.emission) }"></i>
            <span class="b-name">{{ b.name }}</span>
            <span class="b-val">{{ b.emission }}t</span>
          </div>
        </div>
      </el-col>

      <!-- 中：3D 场景 -->
      <el-col :xs="24" :md="14">
        <div class="stage-wrap">
          <div ref="threeContainer" class="three-container"></div>
          <div class="stage-tip">拖拽旋转 · 滚轮缩放 · 点击建筑查看详情</div>
          <div class="stage-modes">
            <el-radio-group v-model="mode" size="small" @change="onModeChange">
              <el-radio-button label="carbon">碳排放</el-radio-button>
              <el-radio-button label="energy">能耗</el-radio-button>
              <el-radio-button label="green">碳汇</el-radio-button>
            </el-radio-group>
          </div>
          <div v-if="selected" class="stage-card">
            <div class="sc-head">
              <span class="sc-title">{{ selected.name }}</span>
              <el-tag :type="levelTag(selected.emission)" size="small" effect="dark">{{ levelText(selected.emission) }}</el-tag>
            </div>
            <div class="sc-grid">
              <div><span>排放</span><b>{{ selected.emission }} tCO₂</b></div>
              <div><span>能耗</span><b>{{ selected.energy }} kWh</b></div>
              <div><span>类型</span><b>{{ typeName(selected.type) }}</b></div>
              <div><span>状态</span><b>{{ selected.status }}</b></div>
            </div>
            <div class="sc-desc">{{ selected.desc }}</div>
          </div>
        </div>
      </el-col>

      <!-- 右：细节与建议 -->
      <el-col :xs="24" :md="5">
        <div class="twin-panel">
          <div class="panel-h">实时碳流</div>
          <div class="flow-item" v-for="f in flows" :key="f.label">
            <div class="flow-row"><span>{{ f.label }}</span><b :style="{ color: f.color }">{{ f.value }} t/h</b></div>
            <div class="flow-bar"><i :style="{ width: f.pct + '%', background: f.color }"></i></div>
          </div>
        </div>

        <div class="twin-panel">
          <div class="panel-h">智能提示</div>
          <div class="tip-card" v-for="(t,i) in tips" :key="i">
            <span class="tip-idx">0{{ i+1 }}</span>
            <div><b>{{ t.title }}</b><p>{{ t.text }}</p></div>
          </div>
        </div>

        <div class="twin-panel compact">
          <div class="panel-h">场景元素</div>
          <div class="element-grid">
            <span><i class="el-dot b1"></i>生产厂房</span>
            <span><i class="el-dot b2"></i>办公研发</span>
            <span><i class="el-dot b3"></i>仓储物流</span>
            <span><i class="el-dot b4"></i>数据中心</span>
            <span><i class="el-dot b5"></i>光伏板</span>
            <span><i class="el-dot b6"></i>绿化碳汇</span>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Upload } from '@element-plus/icons-vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

const router = useRouter()

/* ---------------- 园区数据 ---------------- */
const parkBuildings = ref([
  { id: 1, name: '一号生产厂房', type: 'factory', x: -46, z: -30, w: 34, d: 22, floors: 1, emission: 1280, energy: 4200, status: '满负荷运行', desc: '三条装配线全天运转，为主要排放源，建议优化峰谷用电。' },
  { id: 2, name: '研发办公楼', type: 'office', x: 16, z: -38, w: 26, d: 18, floors: 5, emission: 420, energy: 1800, status: '正常运行', desc: '研发与行政办公，屋顶光伏发电可覆盖部分照明用电。' },
  { id: 3, name: '智能仓储中心', type: 'warehouse', x: 52, z: 6, w: 30, d: 22, floors: 1, emission: 260, energy: 950, status: '低碳运行', desc: '自动化立体仓库，LED 照明与智能调度降低单位能耗。' },
  { id: 4, name: '数据中心机房', type: 'datacenter', x: -44, z: 28, w: 24, d: 20, floors: 3, emission: 980, energy: 3600, status: '高负载', desc: '服务器与冷却系统能耗集中，建议提升 PUE 优化效率。' },
  { id: 5, name: '二号生产厂房', type: 'factory', x: 2, z: 34, w: 30, d: 20, floors: 1, emission: 760, energy: 3100, status: '正常运行', desc: '精密加工车间，已接入余热回收系统。' },
  { id: 6, name: '综合服务中心', type: 'office', x: -2, z: -2, w: 18, d: 16, floors: 2, emission: 180, energy: 720, status: '低碳运行', desc: '员工食堂与活动中心，食堂油烟已安装净化装置。' }
])

const totalEmission = computed(() => parkBuildings.value.reduce((s, b) => s + b.emission, 0))
const totalEnergy = computed(() => parkBuildings.value.reduce((s, b) => s + b.energy, 0))
const reduction = computed(() => 8.6)
const flows = ref([
  { label: '生产排放', value: '1.82', pct: 78, color: '#ef5350' },
  { label: '建筑用能', value: '0.96', pct: 52, color: '#f0a04b' },
  { label: '交通物流', value: '0.41', pct: 28, color: '#5b8def' },
  { label: '绿化碳汇', value: '-0.23', pct: 16, color: '#3fbf7f' }
])
const tips = ref([
  { title: '屋顶光伏潜力', text: '办公楼与仓库屋顶可铺设约 2,400㎡ 光伏，预计年减碳 310 吨。' },
  { title: '峰谷用电优化', text: '将 20% 高耗能工序转移至谷时，可降低用能成本与间接排放。' },
  { title: '数据中心 PUE', text: '当前 PUE 约 1.42，优化冷却后有望降至 1.25。' }
])

const selectedIndex = ref(-1)
const selected = computed(() => selectedIndex.value >= 0 ? parkBuildings.value[selectedIndex.value] : null)
const mode = ref('carbon')
const night = ref(false)
const rotating = ref(false)

const levelColor = (v) => v > 800 ? '#ef5350' : v >= 300 ? '#f0a04b' : '#3fbf7f'
const levelTag = (v) => v > 800 ? 'danger' : v >= 300 ? 'warning' : 'success'
const levelText = (v) => v > 800 ? '高碳' : v >= 300 ? '中碳' : '低碳'
const typeName = (t) => ({ factory: '生产厂房', office: '办公建筑', warehouse: '仓储物流', datacenter: '数据中心' }[t] || '其他')

/* ---------------- Three.js 场景 ---------------- */
const threeContainer = ref(null)
let scene, camera, renderer, controls, raycaster, mouse
let animId = null
let resizeObs = null
const buildingGroups = []
const lightBeams = []
const smokeParticles = []
const labelSprites = []
const solarPanels = []
let selectedGroup = null

function initScene() {
  if (!threeContainer.value) return
  const el = threeContainer.value
  const w = Math.max(el.clientWidth, 1)
  const h = Math.max(el.clientHeight, 1)

  scene = new THREE.Scene()
  scene.background = new THREE.Color(0xeaf4fb)
  scene.fog = new THREE.Fog(0xeaf4fb, 220, 420)

  camera = new THREE.PerspectiveCamera(42, w / h, 0.1, 2000)
  camera.position.set(118, 96, 132)
  camera.lookAt(0, 0, 0)

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' })
  renderer.setSize(w, h)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  el.appendChild(renderer.domElement)

  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.06
  controls.minDistance = 60
  controls.maxDistance = 400
  controls.maxPolarAngle = Math.PI / 2.15
  controls.target.set(0, 4, 0)

  raycaster = new THREE.Raycaster()
  mouse = new THREE.Vector2()

  // 灯光
  const amb = new THREE.AmbientLight(0xffffff, 1.5)
  scene.add(amb)
  const sun = new THREE.DirectionalLight(0xfff4e0, 2.2)
  sun.position.set(90, 160, 70)
  sun.castShadow = true
  sun.shadow.mapSize.set(2048, 2048)
  sun.shadow.camera.left = -160; sun.shadow.camera.right = 160
  sun.shadow.camera.top = 160; sun.shadow.camera.bottom = -160
  scene.add(sun)
  const fill = new THREE.DirectionalLight(0xa9c8ff, 0.6)
  fill.position.set(-80, 60, -60)
  scene.add(fill)

  buildGround()
  buildRoads()
  buildGreenbelt()
  buildParking()
  parkBuildings.value.forEach((b, i) => buildBuilding(b, i))
  buildBoundary()

  renderer.domElement.addEventListener('click', onCanvasClick)
  renderer.domElement.addEventListener('mousemove', onCanvasMove)
  resizeObs = new ResizeObserver(() => onResize())
  resizeObs.observe(el)

  animate()
}

/* 地面 */
function buildGround() {
  const g = new THREE.Mesh(
    new THREE.PlaneGeometry(320, 320),
    new THREE.MeshStandardMaterial({ color: 0x9fc98a, roughness: 0.96 })
  )
  g.rotation.x = -Math.PI / 2
  g.receiveShadow = true
  scene.add(g)

  // 园区草坪基底
  const base = new THREE.Mesh(
    new THREE.BoxGeometry(210, 1.2, 190),
    new THREE.MeshStandardMaterial({ color: 0xb7d6a2, roughness: 0.9 })
  )
  base.position.y = -0.6
  base.receiveShadow = true
  scene.add(base)
}

/* 道路 + 车道线 */
function buildRoads() {
  const roadMat = new THREE.MeshStandardMaterial({ color: 0x5a6472, roughness: 0.9 })
  const lineMat = new THREE.MeshBasicMaterial({ color: 0xf5f7fa })

  const roads = [
    { w: 16, d: 190, x: 0, z: 0 },
    { w: 210, d: 16, x: 0, z: -18 },
    { w: 210, d: 14, x: 0, z: 52 }
  ]
  roads.forEach(r => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(r.w, 0.3, r.d), roadMat)
    m.position.set(r.x, 0.15, r.z)
    m.receiveShadow = true
    scene.add(m)
  })

  // 主路中心线
  for (let z = -90; z < 90; z += 14) {
    const line = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.05, 7), lineMat)
    line.position.set(0, 0.32, z)
    scene.add(line)
  }
  for (let x = -100; x < 100; x += 14) {
    const line = new THREE.Mesh(new THREE.BoxGeometry(7, 0.05, 0.5), lineMat)
    line.position.set(x, 0.32, -18)
    scene.add(line)
  }
}

/* 绿化带：树木 + 灌木 */
function buildGreenbelt() {
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x7b5a3a, roughness: 1 })
  const leafMats = [0x4f9e5c, 0x5db06a, 0x3f8f54].map(c => new THREE.MeshStandardMaterial({ color: c, roughness: 1 }))
  const positions = []
  for (let x = -92; x <= 92; x += 13) {
    positions.push([x, -74], [x, 74])
  }
  for (let z = -60; z <= 70; z += 13) {
    positions.push([-96, z], [96, z])
  }
  // 建筑间点缀
  positions.push([-22, -20], [30, -20], [-20, 12], [30, 12], [-24, 52], [24, 52])

  positions.forEach(([x, z], i) => {
    const g = new THREE.Group()
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.8, 3.2, 7), trunkMat)
    trunk.position.y = 1.6
    const crown = new THREE.Mesh(new THREE.ConeGeometry(3.2 + (i % 3) * 0.4, 6.5, 8), leafMats[i % 3])
    crown.position.y = 5.4
    crown.castShadow = true
    g.add(trunk, crown)
    g.position.set(x, 0, z)
    scene.add(g)
  })
}

/* 停车场 */
function buildParking() {
  const px = 68, pz = 44
  const lot = new THREE.Mesh(
    new THREE.BoxGeometry(46, 0.3, 30),
    new THREE.MeshStandardMaterial({ color: 0x6b7280, roughness: 0.95 })
  )
  lot.position.set(px, 0.15, pz)
  lot.receiveShadow = true
  scene.add(lot)
  const lineMat = new THREE.MeshBasicMaterial({ color: 0xe8edf5 })
  for (let i = 0; i < 5; i++) {
    const line = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.05, 26), lineMat)
    line.position.set(px - 18 + i * 9, 0.32, pz)
    scene.add(line)
  }
}

/* 园区边界 */
function buildBoundary() {
  const pts = [
    new THREE.Vector3(-100, 0.4, -88), new THREE.Vector3(100, 0.4, -88),
    new THREE.Vector3(100, 0.4, 84), new THREE.Vector3(-100, 0.4, 84),
    new THREE.Vector3(-100, 0.4, -88)
  ]
  const geo = new THREE.BufferGeometry().setFromPoints(pts)
  const mat = new THREE.LineBasicMaterial({ color: 0x37d6c0, transparent: true, opacity: 0.85 })
  scene.add(new THREE.Line(geo, mat))
}

/* 建筑构建：分类型具象化 */
function buildBuilding(b, index) {
  const group = new THREE.Group()
  const color = levelColor(b.emission)
  const height = b.type === 'factory' || b.type === 'warehouse' ? 14 : 8 * b.floors
  const mainColor = {
    factory: 0xd9dee6, office: 0xcfd9e8, warehouse: 0xe2e6ec, datacenter: 0xc7d2e0
  }[b.type] || 0xd9dee6

  // 主体
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(b.w, height, b.d),
    new THREE.MeshStandardMaterial({ color: mainColor, roughness: 0.72, metalness: 0.08 })
  )
  body.position.y = height / 2
  body.castShadow = true
  body.receiveShadow = true
  group.add(body)

  // 屋顶（按类型）
  if (b.type === 'factory') {
    // 锯齿屋顶
    const roofMat = new THREE.MeshStandardMaterial({ color: 0x8c9bab, roughness: 0.8 })
    for (let i = 0; i < 4; i++) {
      const saw = new THREE.Mesh(new THREE.ConeGeometry(b.d / 4, 4, 4), roofMat)
      saw.position.set(-b.w / 2 + (i + 0.5) * (b.w / 4), height + 2, 0)
      saw.rotation.y = Math.PI / 4
      saw.scale.z = 1.1
      group.add(saw)
    }
    // 窗户带
    const winMat = new THREE.MeshStandardMaterial({ color: 0x4a90d9, emissive: 0x1b4a7a, emissiveIntensity: 0.35, roughness: 0.25, metalness: 0.4 })
    for (let i = 0; i < 6; i++) {
      const win = new THREE.Mesh(new THREE.BoxGeometry(3.2, 4.2, 0.3), winMat)
      win.position.set(-b.w / 2 + 4 + i * (b.w - 8) / 5, height * 0.55, b.d / 2 + 0.15)
      group.add(win)
    }
    // 烟囱 + 烟
    const chimney = new THREE.Mesh(
      new THREE.CylinderGeometry(1.5, 1.8, 20, 12),
      new THREE.MeshStandardMaterial({ color: 0xb05548, roughness: 0.9 })
    )
    chimney.position.set(b.w / 2 - 5, height + 10, -b.d / 2 + 4)
    chimney.castShadow = true
    group.add(chimney)
    addSmoke(group, b.w / 2 - 5, height + 20, -b.d / 2 + 4, color)
  } else if (b.type === 'office') {
    // 玻璃幕墙
    const glass = new THREE.MeshStandardMaterial({ color: 0x5aa7e6, transparent: true, opacity: 0.62, roughness: 0.15, metalness: 0.5 })
    const facade = new THREE.Mesh(new THREE.BoxGeometry(b.w + 0.2, height - 1.5, b.d + 0.2), glass)
    facade.position.y = height / 2
    group.add(facade)
    // 楼层线
    const lineMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.6 })
    for (let f = 1; f < b.floors; f++) {
      const y = f * 8
      const l1 = new THREE.Mesh(new THREE.BoxGeometry(b.w + 0.5, 0.25, 0.4), lineMat)
      l1.position.set(0, y, b.d / 2 + 0.3)
      const l2 = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.25, b.d + 0.5), lineMat)
      l2.position.set(b.w / 2 + 0.3, y, 0)
      group.add(l1, l2)
    }
    // 屋顶光伏
    addSolarPanels(group, b.w, height, b.d)
  } else if (b.type === 'warehouse') {
    const roof = new THREE.Mesh(
      new THREE.BoxGeometry(b.w + 1, 1.2, b.d + 1),
      new THREE.MeshStandardMaterial({ color: 0x8b98a8, roughness: 0.85 })
    )
    roof.position.y = height + 0.6
    group.add(roof)
    // 卷帘门
    const door = new THREE.Mesh(
      new THREE.BoxGeometry(8, 8, 0.3),
      new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.6, metalness: 0.3 })
    )
    door.position.set(0, 4, b.d / 2 + 0.2)
    group.add(door)
    addSolarPanels(group, b.w, height + 1.2, b.d)
  } else if (b.type === 'datacenter') {
    // 冷却塔
    const coolMat = new THREE.MeshStandardMaterial({ color: 0x9aa7b8, roughness: 0.8 })
    for (let i = 0; i < 2; i++) {
      const tower = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 3.2, 9, 16), coolMat)
      tower.position.set(-b.w / 2 + 6 + i * 8, height + 4.5, -b.d / 2 + 6)
      tower.castShadow = true
      group.add(tower)
    }
    const winMat = new THREE.MeshStandardMaterial({ color: 0x2f6f9e, emissive: 0x123a5c, emissiveIntensity: 0.3 })
    for (let i = 0; i < 5; i++) {
      const win = new THREE.Mesh(new THREE.BoxGeometry(2.4, 3, 0.3), winMat)
      win.position.set(-b.w / 2 + 4 + i * (b.w - 8) / 4, height * 0.6, b.d / 2 + 0.15)
      group.add(win)
    }
  }

  // 排放光柱（具象数据表达）
  const beam = new THREE.Mesh(
    new THREE.CylinderGeometry(1.1, 1.1, 1, 10, 1, true),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.32, side: THREE.DoubleSide, depthWrite: false })
  )
  const beamH = 8 + (b.emission / 1280) * 26
  beam.scale.y = beamH
  beam.position.set(b.w / 2 + 3, beamH / 2, b.d / 2 + 3)
  group.add(beam)
  lightBeams.push(beam)

  // 悬浮标签
  const label = makeLabel(b.name, `${b.emission} tCO₂`, color)
  label.position.set(0, height + 16, 0)
  group.add(label)
  labelSprites.push(label)

  group.position.set(b.x, 0, b.z)
  group.userData = { buildingIndex: index, height }
  scene.add(group)
  buildingGroups[index] = group
}

/* 屋顶光伏板 */
function addSolarPanels(group, w, y, d) {
  const panelMat = new THREE.MeshStandardMaterial({ color: 0x1e3a6e, roughness: 0.3, metalness: 0.6, emissive: 0x0d1b3a, emissiveIntensity: 0.3 })
  for (let i = 0; i < 3; i++) {
    const p = new THREE.Mesh(new THREE.BoxGeometry(w * 0.24, 0.25, d * 0.45), panelMat)
    p.position.set(-w / 3 + i * (w / 3), y + 0.8, 0)
    p.rotation.x = -0.22
    group.add(p)
    solarPanels.push(p)
  }
}

/* 烟囱烟雾粒子 */
function addSmoke(group, x, y, z, color) {
  const count = 26
  const geo = new THREE.BufferGeometry()
  const pos = new Float32Array(count * 3)
  for (let i = 0; i < count; i++) {
    pos[i*3] = (Math.random() - 0.5) * 2
    pos[i*3+1] = Math.random() * 16
    pos[i*3+2] = (Math.random() - 0.5) * 2
  }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  const mat = new THREE.PointsMaterial({ color: 0xd7dde6, size: 1.8, transparent: true, opacity: 0.55, depthWrite: false })
  const pts = new THREE.Points(geo, mat)
  pts.position.set(x, y, z)
  group.add(pts)
  smokeParticles.push(pts)
}

/* Canvas 文字标签 */
function makeLabel(name, value, color) {
  const c = document.createElement('canvas')
  c.width = 420; c.height = 150
  const ctx = c.getContext('2d')
  // 圆角背景
  ctx.fillStyle = 'rgba(16, 28, 48, 0.9)'
  roundRect(ctx, 6, 6, 408, 138, 18); ctx.fill()
  ctx.strokeStyle = color; ctx.lineWidth = 5
  roundRect(ctx, 6, 6, 408, 138, 18); ctx.stroke()
  // 名称
  ctx.font = 'bold 42px "Microsoft YaHei", sans-serif'
  ctx.fillStyle = '#ffffff'; ctx.textAlign = 'center'
  ctx.fillText(name, 210, 64)
  // 数值
  ctx.font = 'bold 38px "Microsoft YaHei", sans-serif'
  ctx.fillStyle = color
  ctx.fillText(value, 210, 118)
  const tex = new THREE.CanvasTexture(c)
  tex.minFilter = THREE.LinearFilter
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }))
  sprite.scale.set(30, 10.7, 1)
  return sprite
}
function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath()
  ctx.moveTo(x + r, y)
  ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r)
  ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h)
  ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r)
  ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y)
  ctx.closePath()
}

/* 交互 */
function onCanvasClick(e) {
  const hit = pickBuilding(e)
  if (hit >= 0) selectBuilding(hit)
}
function onCanvasMove(e) {
  const hit = pickBuilding(e)
  renderer.domElement.style.cursor = hit >= 0 ? 'pointer' : 'grab'
}
function pickBuilding(e) {
  if (!renderer || !camera) return -1
  const rect = renderer.domElement.getBoundingClientRect()
  mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
  mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1
  raycaster.setFromCamera(mouse, camera)
  const meshes = []
  buildingGroups.forEach(g => { if (g) g.traverse(o => { if (o.isMesh) meshes.push(o) }) })
  const hits = raycaster.intersectObjects(meshes, false)
  if (!hits.length) return -1
  let obj = hits[0].object
  while (obj && obj.userData.buildingIndex === undefined) obj = obj.parent
  return obj ? obj.userData.buildingIndex : -1
}
function selectBuilding(i) {
  selectedIndex.value = i
  if (selectedGroup) selectedGroup.scale.set(1, 1, 1)
  selectedGroup = buildingGroups[i]
  if (selectedGroup) selectedGroup.scale.set(1.04, 1.04, 1.04)
}
function focusBuilding(i) {
  selectBuilding(i)
  const b = parkBuildings.value[i]
  controls.target.set(b.x, 6, b.z)
  camera.position.set(b.x + 46, 52, b.z + 54)
  controls.update()
}

/* 模式切换：改变光柱与标签颜色语义 */
function onModeChange() {
  buildingGroups.forEach((g, i) => {
    if (!g) return
    const b = parkBuildings.value[i]
    let color, value
    if (mode.value === 'carbon') { color = levelColor(b.emission); value = `${b.emission} tCO₂` }
    else if (mode.value === 'energy') { color = b.energy > 3000 ? '#e05252' : b.energy > 1500 ? '#f0a04b' : '#4f9de0'; value = `${b.energy} kWh` }
    else { color = '#3fbf7f'; value = `${Math.round(b.emission * 0.12)} t汇` }
    g.children.forEach(o => {
      if (o.isSprite && o.material.map) {
        // 重建标签纹理
        const idx = labelSprites.indexOf(o)
        if (idx >= 0) {
          const nl = makeLabel(b.name, value, color)
          o.material.map.dispose(); o.material.map = nl.material.map
          o.material.needsUpdate = true
        }
      }
      if (o.isMesh && o.geometry?.type === 'CylinderGeometry' && o.material.opacity === 0.32) {
        o.material.color.set(color)
      }
    })
  })
  ElMessage.success(`已切换到${mode.value === 'carbon' ? '碳排放' : mode.value === 'energy' ? '能耗' : '碳汇'}视图`)
}

/* 控制 */
function toggleRotation() {
  rotating.value = !rotating.value
  controls.autoRotate = rotating.value
  controls.autoRotateSpeed = 0.6
}
function toggleDayNight() {
  night.value = !night.value
  scene.background = new THREE.Color(night.value ? 0x101a30 : 0xeaf4fb)
  scene.fog = new THREE.Color(night.value ? 0x101a30 : 0xeaf4fb)
  scene.traverse(o => {
    if (o.isLight) {
      if (o.isAmbientLight) o.intensity = night.value ? 0.75 : 1.5
      if (o.isDirectionalLight) o.intensity = night.value ? 0.9 : 2.2
    }
  })
}
function resetCamera() {
  camera.position.set(118, 96, 132)
  controls.target.set(0, 4, 0)
  controls.update()
  selectedIndex.value = -1
  if (selectedGroup) selectedGroup.scale.set(1, 1, 1)
  selectedGroup = null
}
function goLegacy() { router.push('/site-map-legacy') }

/* 动画 & 生命周期 */
function animate() {
  animId = requestAnimationFrame(animate)
  controls.update()
  const t = performance.now() * 0.001
  // 光柱呼吸
  lightBeams.forEach((b, i) => {
    if (b.material) b.material.opacity = 0.24 + Math.sin(t * 1.6 + i) * 0.09
  })
  // 标签轻微浮动
  labelSprites.forEach((s, i) => { s.position.y += Math.sin(t * 1.4 + i) * 0.008 })
  // 烟雾上升
  smokeParticles.forEach(p => {
    const arr = p.geometry.attributes.position.array
    for (let i = 1; i < arr.length; i += 3) {
      arr[i] += 0.05
      if (arr[i] > 18) arr[i] = 0
    }
    p.geometry.attributes.position.needsUpdate = true
  })
  renderer.render(scene, camera)
}
function onResize() {
  if (!renderer || !threeContainer.value) return
  const w = Math.max(threeContainer.value.clientWidth, 1)
  const h = Math.max(threeContainer.value.clientHeight, 1)
  camera.aspect = w / h
  camera.updateProjectionMatrix()
  renderer.setSize(w, h)
}

onMounted(() => { setTimeout(initScene, 60) })
onBeforeUnmount(() => {
  cancelAnimationFrame(animId)
  resizeObs?.disconnect()
  if (renderer) {
    renderer.domElement.removeEventListener('click', onCanvasClick)
    renderer.domElement.removeEventListener('mousemove', onCanvasMove)
    renderer.dispose()
  }
  scene?.traverse(o => {
    if (o.geometry) o.geometry.dispose()
    if (o.material) {
      const mats = Array.isArray(o.material) ? o.material : [o.material]
      mats.forEach(m => { m.map?.dispose(); m.dispose() })
    }
  })
})
</script>

<style scoped>
.park-twin { padding: 4px 2px; }
.twin-topline { display:flex; align-items:center; justify-content:space-between; margin-bottom:14px; gap:12px; flex-wrap:wrap; }
.page-title { font-size:22px; font-weight:700; color:#1f2d3d; margin:0 0 4px; }
.page-sub { font-size:13px; color:#8492a6; margin:0; }
.topline-actions { display:flex; gap:8px; flex-wrap:wrap; }
.twin-layout { align-items:stretch; }
.twin-panel { background:#fff; border-radius:10px; padding:14px 16px; margin-bottom:14px; box-shadow:0 2px 12px rgba(31,45,61,.06); }
.twin-panel.compact { padding-bottom:8px; }
.panel-h { font-size:14px; font-weight:700; color:#2c3e50; margin-bottom:12px; display:flex; justify-content:space-between; align-items:center; }
.h-sub { font-size:11px; color:#9aa7b8; font-weight:400; }
.kpi-block { text-align:center; padding:6px 0 12px; border-bottom:1px solid #eef1f5; margin-bottom:12px; }
.kpi-num { font-size:30px; font-weight:800; color:#e05252; line-height:1.1; }
.kpi-num small { font-size:13px; font-weight:500; color:#8492a6; }
.kpi-label { font-size:12px; color:#8492a6; margin-top:4px; }
.mini-stats { display:flex; justify-content:space-between; }
.mini-stats > div { display:flex; flex-direction:column; align-items:center; }
.mini-v { font-size:17px; font-weight:700; color:#33445c; }
.mini-v.green { color:#3fbf7f; }
.mini-l { font-size:11px; color:#9aa7b8; margin-top:2px; }
.legend { display:flex; align-items:center; gap:8px; font-size:12px; color:#5b6b80; margin-bottom:7px; }
.lg { width:12px; height:12px; border-radius:3px; display:inline-block; }
.lg.green { background:#3fbf7f; } .lg.amber { background:#f0a04b; } .lg.red { background:#ef5350; }
.legend-hint { font-size:11px; color:#a8b3c2; line-height:1.5; margin-top:8px; padding-top:8px; border-top:1px dashed #e5e9f0; }
.list-panel { max-height:290px; overflow:auto; }
.b-item { display:flex; align-items:center; gap:8px; padding:7px 8px; border-radius:6px; cursor:pointer; transition:background .15s; font-size:12px; }
.b-item:hover { background:#f2f6fc; }
.b-item.active { background:#eaf2ff; }
.b-dot { width:8px; height:8px; border-radius:50%; flex-shrink:0; }
.b-name { flex:1; color:#41546d; }
.b-val { color:#8492a6; font-variant-numeric:tabular-nums; }
.stage-wrap { position:relative; height:640px; border-radius:12px; overflow:hidden; background:#dceaf5; box-shadow:0 2px 16px rgba(31,45,61,.1); }
.three-container { width:100%; height:100%; }
.three-container canvas { display:block; }
.stage-tip { position:absolute; left:14px; bottom:14px; background:rgba(16,28,48,.72); color:#dce8f5; font-size:11px; padding:6px 12px; border-radius:16px; pointer-events:none; }
.stage-modes { position:absolute; right:14px; top:14px; }
.stage-card { position:absolute; left:14px; top:14px; width:252px; background:rgba(255,255,255,.96); border-radius:10px; padding:12px 14px; box-shadow:0 4px 20px rgba(16,28,48,.16); }
.sc-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
.sc-title { font-size:14px; font-weight:700; color:#223043; }
.sc-grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:8px; }
.sc-grid > div { display:flex; flex-direction:column; }
.sc-grid span { font-size:11px; color:#9aa7b8; }
.sc-grid b { font-size:13px; color:#33445c; }
.sc-desc { font-size:11px; color:#7b8a9e; line-height:1.6; border-top:1px dashed #e5e9f0; padding-top:8px; }
.flow-item { margin-bottom:11px; }
.flow-row { display:flex; justify-content:space-between; font-size:12px; color:#5b6b80; margin-bottom:5px; }
.flow-row b { font-variant-numeric:tabular-nums; }
.flow-bar { height:6px; background:#eef1f5; border-radius:3px; overflow:hidden; }
.flow-bar i { display:block; height:100%; border-radius:3px; transition:width .4s; }
.tip-card { display:flex; gap:10px; padding:9px 0; border-bottom:1px dashed #e8ecf2; }
.tip-card:last-child { border:none; }
.tip-idx { font-size:12px; font-weight:800; color:#4f9de0; }
.tip-card b { font-size:12px; color:#33445c; }
.tip-card p { font-size:11px; color:#8492a6; margin:3px 0 0; line-height:1.5; }
.element-grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; font-size:11px; color:#5b6b80; padding-bottom:6px; }
.element-grid span { display:flex; align-items:center; gap:5px; }
.el-dot { width:9px; height:9px; border-radius:2px; }
.b1{background:#d9dee6}.b2{background:#5aa7e6}.b3{background:#8b98a8}.b4{background:#9aa7b8}.b5{background:#1e3a6e}.b6{background:#4f9e5c}
@media (max-width: 1199px) { .stage-wrap { height:500px; } }
</style>
