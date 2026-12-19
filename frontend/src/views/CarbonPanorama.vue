<template>
  <div class="panorama">
    <div class="topbar">
      <div>
        <h2 class="title">🌐 碳全景 · 全球排放视图</h2>
        <p class="sub">以具象地球映射区域排放、能源结构与碳流走向</p>
      </div>
      <div class="top-actions">
        <el-radio-group v-model="view" size="small">
          <el-radio-button label="emission">排放</el-radio-button>
          <el-radio-button label="energy">能源</el-radio-button>
          <el-radio-button label="asset">碳资产</el-radio-button>
        </el-radio-group>
        <el-button size="small" @click="toggleRotation">{{ rotating ? '停止巡航' : '自动巡航' }}</el-button>
        <el-button size="small" @click="reset">重置视角</el-button>
      </div>
    </div>

    <el-row :gutter="14" class="layout">
      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">全球概览</div>
          <div class="big-kpi"><span class="n">42.6</span><span class="u">亿吨 CO₂</span></div>
          <div class="kpi-sub">年累计排放 · 同比 <b class="down">-3.2%</b></div>
          <div class="kv-list">
            <div><span>减排率</span><b>12.5%</b></div>
            <div><span>绿电占比</span><b>35.2%</b></div>
            <div><span>碳资产</span><b>¥18.5亿</b></div>
          </div>
        </div>
        <div class="panel">
          <div class="ph">Scope 排放构成</div>
          <div v-for="s in scopes" :key="s.name" class="scope-row">
            <div class="scope-head"><span><i :style="{background:s.color}"></i>{{ s.name }}</span><b>{{ s.value }}%</b></div>
            <div class="track"><i :style="{width:s.value+'%',background:s.color}"></i></div>
          </div>
        </div>
        <div class="panel">
          <div class="ph">碳中和进程</div>
          <div class="progress-ring">
            <div class="ring-inner"><b>68</b><span>% 已完成</span></div>
          </div>
          <div class="kpi-sub center">距 2030 目标还有 4 年</div>
        </div>
      </el-col>

      <el-col :xs="24" :md="14">
        <div class="stage">
          <div ref="container" class="scene"></div>
          <div class="stage-hint">拖拽旋转地球 · 点击光柱查看区域详情</div>
          <div v-if="selected" class="float-card">
            <div class="fc-head"><span class="fc-dot" :style="{background:selected.color}"></span><b>{{ selected.name }}</b></div>
            <div class="fc-row"><span>排放量</span><b>{{ selected.emission }} 亿吨</b></div>
            <div class="fc-row"><span>主要来源</span><b>{{ selected.source }}</b></div>
            <div class="fc-row"><span>减排进度</span><b>{{ selected.progress }}%</b></div>
            <div class="fc-bar"><i :style="{width:selected.progress+'%',background:selected.color}"></i></div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">区域排放排行</div>
          <div v-for="(r,i) in regions" :key="r.name" class="rank-row" @click="focus(i)">
            <span class="rank-no" :class="{top:i<3}">{{ i+1 }}</span>
            <span class="rank-name">{{ r.name }}</span>
            <span class="rank-val">{{ r.emission }}</span>
          </div>
        </div>
        <div class="panel">
          <div class="ph">碳流航向</div>
          <div class="flow-item" v-for="f in flows" :key="f.label">
            <div class="flow-top"><span>{{ f.label }}</span><b>{{ f.value }}</b></div>
            <div class="flow-track"><i :style="{width:f.pct+'%',background:f.color}"></i></div>
          </div>
        </div>
        <div class="panel tip">
          <div class="ph">智能洞察</div>
          <p>亚太区域绿电占比提升 8%，建议在制造业集群推广 rooftop 光伏。</p>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import * as THREE from 'three'
import { createSceneKit, makeLabel, updateLabel, makeBeam, makeFlowParticles, updateFlow } from '../utils/scene-kit'

const view = ref('emission')
const rotating = ref(false)
const selected = ref(null)
const container = ref(null)
let kit = null
let beams = []
let labels = []
let flows3d = []

const scopes = ref([
  { name: 'Scope 1 直接排放', value: 45, color: '#ef5350' },
  { name: 'Scope 2 能源间接', value: 38, color: '#f0a04b' },
  { name: 'Scope 3 其他间接', value: 17, color: '#3fbf7f' }
])
const regions = ref([
  { name: '亚太地区', emission: '18.6 亿吨', color: '#ef5350' },
  { name: '北美地区', emission: '9.8 亿吨', color: '#f0a04b' },
  { name: '欧洲地区', emission: '7.2 亿吨', color: '#3fbf7f' },
  { name: '南美地区', emission: '4.1 亿吨', color: '#4f9de0' },
  { name: '非洲地区', emission: '2.9 亿吨', color: '#9b7ede' }
])
const flows = ref([
  { label: '清洁能源替代', value: '+12.4%', pct: 76, color: '#3fbf7f' },
  { label: '工业能效提升', value: '+8.1%', pct: 58, color: '#4f9de0' },
  { label: '碳汇建设', value: '+5.3%', pct: 40, color: '#9b7ede' }
])

// 城市点（经纬度近似 → 球面坐标）
const cities = [
  { name: '亚太地区', emission: 18.6, source: '制造业 / 电力', progress: 62, lat: 25, lon: 110, color: '#ef5350' },
  { name: '北美地区', emission: 9.8, source: '交通 / 建筑', progress: 71, lat: 40, lon: -100, color: '#f0a04b' },
  { name: '欧洲地区', emission: 7.2, source: '工业 / 供暖', progress: 78, lat: 50, lon: 15, color: '#3fbf7f' },
  { name: '南美地区', emission: 4.1, source: '林业 / 农业', progress: 45, lat: -15, lon: -60, color: '#4f9de0' },
  { name: '非洲地区', emission: 2.9, source: '电力 / 民生', progress: 38, lat: 2, lon: 25, color: '#9b7ede' }
]

function latLonToVec(lat, lon, r = 52) {
  const phi = (90 - lat) * Math.PI / 180
  const theta = (lon + 180) * Math.PI / 180
  return new THREE.Vector3(
    -r * Math.sin(phi) * Math.cos(theta),
    r * Math.cos(phi),
    r * Math.sin(phi) * Math.sin(theta)
  )
}

function makeEarthTexture() {
  const c = document.createElement('canvas')
  c.width = 1024; c.height = 512
  const ctx = c.getContext('2d')
  // 海洋
  const grd = ctx.createLinearGradient(0, 0, 0, 512)
  grd.addColorStop(0, '#123a63'); grd.addColorStop(0.5, '#0d2e52'); grd.addColorStop(1, '#0a2442')
  ctx.fillStyle = grd; ctx.fillRect(0, 0, 1024, 512)
  // 经纬网
  ctx.strokeStyle = 'rgba(120,190,240,0.10)'; ctx.lineWidth = 1
  for (let x = 0; x <= 1024; x += 64) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 512); ctx.stroke() }
  for (let y = 0; y <= 512; y += 64) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1024, y); ctx.stroke() }
  // 简化大陆色块（具象轮廓）
  ctx.fillStyle = '#2e7d5b'
  const lands = [
    [[120,120],[210,90],[300,110],[340,180],[300,240],[220,260],[150,210]], // 北美
    [[250,270],[310,290],[340,360],[300,450],[270,400],[255,330]],           // 南美
    [[470,120],[560,90],[650,110],[700,170],[640,200],[560,190],[500,160]], // 欧亚
    [[520,230],[600,250],[620,340],[560,400],[520,330]],                     // 非洲
    [[720,260],[820,250],[880,300],[850,370],[760,360],[710,310]]            // 大洋洲
  ]
  lands.forEach(poly => {
    ctx.beginPath()
    poly.forEach(([x,y],i) => i ? ctx.lineTo(x,y) : ctx.moveTo(x,y))
    ctx.closePath(); ctx.fill()
  })
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

function initScene() {
  if (!container.value) return
  kit = createSceneKit(container.value, { background: 0x0a1730, cameraPos: [0, 40, 165], target: [0, 0, 0] })
  const { scene, camera, renderer } = kit

  // 地球
  const earth = new THREE.Mesh(
    new THREE.SphereGeometry(50, 64, 64),
    new THREE.MeshStandardMaterial({ map: makeEarthTexture(), roughness: 0.85, metalness: 0.05 })
  )
  earth.rotation.y = -0.3
  scene.add(earth)

  // 大气光晕
  const atmo = new THREE.Mesh(
    new THREE.SphereGeometry(54, 48, 48),
    new THREE.MeshBasicMaterial({ color: 0x4da3ff, transparent: true, opacity: 0.10, side: THREE.BackSide })
  )
  scene.add(atmo)

  // 城市光柱 + 标签
  cities.forEach((c, i) => {
    const dir = latLonToVec(c.lat, c.lon, 50).normalize()
    const base = dir.clone().multiplyScalar(50)
    const h = 10 + (c.emission / 18.6) * 26
    const beam = makeBeam(c.color, h, 1.3, 0.4)
    beam.position.copy(base)
    beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir)
    scene.add(beam)
    beams.push(beam)

    const tip = base.clone().add(dir.clone().multiplyScalar(h + 6))
    const label = makeLabel(c.name, `${c.emission} 亿吨`, c.color, { width: 380, height: 130, nameSize: 38, valueSize: 32 })
    label.position.copy(tip)
    label.scale.set(19, 6.5, 1)
    scene.add(label)
    labels.push(label)

    // 城市点
    const dot = new THREE.Mesh(
      new THREE.SphereGeometry(1.1, 12, 12),
      new THREE.MeshBasicMaterial({ color: c.color })
    )
    dot.position.copy(base)
    scene.add(dot)
  })

  // 碳流航线（区域间弧线）
  const arcs = [[0,1],[0,2],[1,3],[2,4],[0,4]]
  arcs.forEach(([a,b], i) => {
    const p1 = latLonToVec(cities[a].lat, cities[a].lon, 52)
    const p2 = latLonToVec(cities[b].lat, cities[b].lon, 52)
    const mid = p1.clone().add(p2).multiplyScalar(0.5).normalize().multiplyScalar(70)
    const flow = makeFlowParticles([p1, mid, p2], 0x5fe0d0, 30, 1.2)
    scene.add(flow)
    flows3d.push(flow)
  })

  // 星空背景
  const starGeo = new THREE.BufferGeometry()
  const stars = new Float32Array(600 * 3)
  for (let i = 0; i < 600; i++) {
    const r = 300 + Math.random() * 200
    const th = Math.random() * Math.PI * 2
    const ph = Math.acos(2 * Math.random() - 1)
    stars[i*3] = r * Math.sin(ph) * Math.cos(th)
    stars[i*3+1] = r * Math.cos(ph)
    stars[i*3+2] = r * Math.sin(ph) * Math.sin(th)
  }
  starGeo.setAttribute('position', new THREE.BufferAttribute(stars, 3))
  scene.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0x8fbfff, size: 1.1, transparent: true, opacity: 0.7 })))

  kit.addHandler(() => {
    earth.rotation.y += 0.00035
    atmo.rotation.y += 0.0002
    beams.forEach((b, i) => { if (b.material) b.material.opacity = 0.3 + Math.sin(performance.now()*0.0015 + i)*0.1 })
    flows3d.forEach(f => updateFlow(f, 0.0025))
  })

  renderer.domElement.addEventListener('click', onCanvasClick)
}

function onCanvasClick(e) {
  const { camera, renderer } = kit
  const rect = renderer.domElement.getBoundingClientRect()
  const m = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  )
  const ray = new THREE.Raycaster()
  ray.setFromCamera(m, camera)
  const hits = ray.intersectObjects(beams, false)
  if (hits.length) {
    const idx = beams.indexOf(hits[0].object)
    if (idx >= 0) select(idx)
  }
}
function select(i) {
  const c = cities[i]
  selected.value = { name: c.name, emission: c.emission, source: c.source, progress: c.progress, color: c.color }
}
function focus(i) {
  select(i)
  const c = cities[i]
  const dir = latLonToVec(c.lat, c.lon, 1).normalize()
  const pos = dir.multiplyScalar(150)
  kit.camera.position.copy(pos)
  kit.camera.lookAt(0, 0, 0)
  kit.controls.update()
}
function toggleRotation() {
  rotating.value = !rotating.value
  kit.controls.autoRotate = rotating.value
  kit.controls.autoRotateSpeed = 0.5
}
function reset() {
  kit.camera.position.set(0, 40, 165)
  kit.controls.target.set(0, 0, 0)
  kit.controls.update()
  selected.value = null
}

onMounted(() => setTimeout(initScene, 60))
onBeforeUnmount(() => { if (kit) { kit.renderer.domElement.removeEventListener('click', onCanvasClick); kit.destroy() } })
</script>

<style scoped>
.panorama { padding: 2px; }
.topbar { display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; gap:12px; flex-wrap:wrap; }
.title { margin:0 0 3px; font-size:22px; font-weight:800; color:#1f2d3d; }
.sub { margin:0; font-size:12px; color:#8492a6; }
.top-actions { display:flex; gap:8px; }
.layout { align-items:stretch; }
.panel { background:#fff; border-radius:10px; padding:14px 16px; margin-bottom:14px; box-shadow:0 2px 12px rgba(31,45,61,.06); }
.ph { font-size:14px; font-weight:700; color:#2c3e50; margin-bottom:12px; }
.big-kpi { display:flex; align-items:baseline; gap:6px; }
.big-kpi .n { font-size:34px; font-weight:800; color:#ef5350; }
.big-kpi .u { font-size:12px; color:#8492a6; }
.kpi-sub { font-size:11px; color:#9aa7b8; margin-top:4px; }
.kpi-sub.center { text-align:center; }
.kpi-sub .down { color:#3fbf7f; }
.kv-list { margin-top:14px; border-top:1px solid #eef1f5; padding-top:10px; }
.kv-list > div { display:flex; justify-content:space-between; font-size:12px; padding:5px 0; color:#5b6b80; }
.kv-list b { color:#33445c; }
.scope-row { margin-bottom:12px; }
.scope-head { display:flex; justify-content:space-between; font-size:12px; color:#5b6b80; margin-bottom:5px; }
.scope-head i { display:inline-block; width:9px; height:9px; border-radius:2px; margin-right:6px; }
.scope-head b { color:#33445c; }
.track, .flow-track { height:6px; background:#eef1f5; border-radius:3px; overflow:hidden; }
.track i, .flow-track i { display:block; height:100%; border-radius:3px; }
.progress-ring { width:120px; height:120px; border-radius:50%; margin:6px auto 10px; background:conic-gradient(#3fbf7f 0 68%, #eef1f5 68% 100%); display:flex; align-items:center; justify-content:center; }
.ring-inner { width:92px; height:92px; border-radius:50%; background:#fff; display:flex; flex-direction:column; align-items:center; justify-content:center; }
.ring-inner b { font-size:28px; color:#3fbf7f; }
.ring-inner span { font-size:11px; color:#9aa7b8; }
.rank-row { display:flex; align-items:center; gap:8px; padding:7px 4px; border-radius:6px; cursor:pointer; font-size:12px; }
.rank-row:hover { background:#f2f6fc; }
.rank-no { width:20px; height:20px; border-radius:50%; background:#eef1f5; color:#8492a6; font-weight:700; display:flex; align-items:center; justify-content:center; font-size:11px; }
.rank-no.top { background:#f0a04b; color:#fff; }
.rank-name { flex:1; color:#41546d; }
.rank-val { color:#8492a6; }
.flow-item { margin-bottom:11px; }
.flow-top { display:flex; justify-content:space-between; font-size:12px; color:#5b6b80; margin-bottom:5px; }
.flow-top b { color:#3fbf7f; }
.tip p { font-size:11px; line-height:1.7; color:#7b8a9e; margin:0; }
.stage { position:relative; height:660px; border-radius:12px; overflow:hidden; background:#0a1730; box-shadow:0 2px 16px rgba(31,45,61,.1); }
.scene { width:100%; height:100%; }
.stage-hint { position:absolute; left:14px; bottom:14px; background:rgba(10,25,50,.75); color:#cfe0f5; font-size:11px; padding:6px 12px; border-radius:16px; pointer-events:none; }
.float-card { position:absolute; right:14px; top:14px; width:230px; background:rgba(255,255,255,.96); border-radius:10px; padding:12px 14px; box-shadow:0 4px 20px rgba(0,0,0,.2); }
.fc-head { display:flex; align-items:center; gap:6px; margin-bottom:10px; }
.fc-dot { width:10px; height:10px; border-radius:50%; }
.fc-head b { font-size:14px; color:#223043; }
.fc-row { display:flex; justify-content:space-between; font-size:12px; padding:4px 0; color:#5b6b80; }
.fc-row b { color:#33445c; }
.fc-bar { height:6px; background:#eef1f5; border-radius:3px; margin-top:8px; overflow:hidden; }
.fc-bar i { display:block; height:100%; border-radius:3px; }
@media (max-width:1199px){ .stage{height:500px;} }
</style>
