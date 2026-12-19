<template>
  <div class="journey">
    <div class="topbar">
      <div>
        <h2 class="title">🚚 碳足迹 · 产品全生命周期</h2>
        <p class="sub">从原料到回收，具象呈现每一环节的碳排放与减碳机会</p>
      </div>
      <div class="top-actions">
        <el-select v-model="product" size="small" style="width:170px">
          <el-option label="Product_001 · 智能终端" value="p1" />
          <el-option label="Product_002 · 组件模块" value="p2" />
        </el-select>
        <el-button size="small" @click="playTour">{{ playing ? '暂停巡览' : '巡览全流程' }}</el-button>
        <el-button size="small" @click="reset">重置视角</el-button>
      </div>
    </div>

    <el-row :gutter="14" class="layout">
      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">LCA 阶段结构</div>
          <div v-for="(s,i) in stages" :key="s.name" class="stage-row" :class="{active:activeIndex===i}" @click="select(i)">
            <span class="s-dot" :style="{background:s.color}"></span>
            <span class="s-name">{{ s.name }}</span>
            <span class="s-val">{{ s.value }}</span>
          </div>
          <div class="total-row"><span>合计</span><b>{{ total }} kgCO₂e</b></div>
        </div>
        <div class="panel">
          <div class="ph">产品信息</div>
          <div class="info-row"><span>产品名称</span><b>智能终端 X1</b></div>
          <div class="info-row"><span>功能单位</span><b>1 件</b></div>
          <div class="info-row"><span>系统边界</span><b>摇篮到坟墓</b></div>
          <div class="info-row"><span>核算标准</span><b>ISO 14067</b></div>
        </div>
      </el-col>

      <el-col :xs="24" :md="14">
        <div class="stage">
          <div ref="container" class="scene"></div>
          <div class="stage-hint">点击场景中的设施查看环节详情</div>
          <div v-if="active" class="float-card">
            <div class="fc-head"><span class="fc-dot" :style="{background:active.color}"></span><b>{{ active.name }}</b><el-tag size="small" :type="active.value>30?'danger':'success'">{{ active.pct }}%</el-tag></div>
            <div class="fc-big" :style="{color:active.color}">{{ active.value }} <small>kgCO₂e</small></div>
            <div class="fc-desc">{{ active.desc }}</div>
            <div class="fc-tip">💡 {{ active.tip }}</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">排放占比</div>
          <div class="bar-item" v-for="s in stages" :key="s.name">
            <div class="bar-top"><span>{{ s.name }}</span><b>{{ s.pct }}%</b></div>
            <div class="bar-track"><i :style="{width:s.pct+'%',background:s.color}"></i></div>
          </div>
        </div>
        <div class="panel">
          <div class="ph">减碳机会</div>
          <div class="opp" v-for="(o,i) in opps" :key="i">
            <span class="opp-idx">0{{i+1}}</span>
            <div><b>{{ o.title }}</b><p>{{ o.text }}</p></div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import * as THREE from 'three'
import { createSceneKit, makeLabel, makeBeam, makeFlowParticles, updateFlow, makeBuilding } from '../utils/scene-kit'

const product = ref('p1')
const playing = ref(false)
const activeIndex = ref(-1)
const container = ref(null)
let kit = null
let nodes = []
let flows3d = []
let trucks = []
let tourIndex = 0
let tourTimer = null

const stages = ref([
  { name: '原材料采购', value: 45.2, pct: 22.3, color: '#ef5350', desc: '金属、塑料与电子元件的开采与初加工排放。', tip: '优先采购再生材料，可降低该环节约 18% 排放。' },
  { name: '零部件加工', value: 38.4, pct: 18.9, color: '#f0a04b', desc: '精密加工与表面处理工序产生的直接排放。', tip: '引入绿电与余热回收，减少工序能耗。' },
  { name: '产品组装', value: 25.1, pct: 12.4, color: '#f5c542', desc: '装配线与厂房用能产生的排放。', tip: '产线自动化与照明改造可节约 12% 用能。' },
  { name: '质量包装', value: 12.6, pct: 6.2, color: '#3fbf7f', desc: '检测设备与包装材料相关排放。', tip: '采用可降解包装减少一次性塑料使用。' },
  { name: '成品运输', value: 18.3, pct: 9.0, color: '#4f9de0', desc: '干线运输与仓储物流的化石燃料排放。', tip: '切换新能源车队，降低运输碳强度。' },
  { name: '产品使用', value: 45.8, pct: 22.6, color: '#9b7ede', desc: '用户使用阶段的电力消耗排放。', tip: '提升能效等级，延长产品生命周期。' },
  { name: '废旧回收', value: 6.2, pct: 3.1, color: '#5fe0d0', desc: '回收拆解与材料再生的排放。', tip: '完善回收网络，提升材料闭环率。' }
])
const total = computed(() => stages.value.reduce((s, x) => s + x.value, 0).toFixed(1))
const active = computed(() => activeIndex.value >= 0 ? stages.value[activeIndex.value] : null)
const opps = ref([
  { title: '再生材料替代', text: '原材料阶段使用 30% 再生金属，预计减碳 8.4 kg。' },
  { title: '绿电采购', text: '加工与组装环节采购绿电，减碳约 12.6 kg。' },
  { title: '物流电动化', text: '干线运输切换电动车队，减碳约 5.2 kg。' }
])

// 场景中的具象设施节点
const nodes3d = [
  { type: 'yard',  label: '原料堆场', x: -78, z: -6 },
  { type: 'factory', label: '加工中心', x: -48, z: -6 },
  { type: 'factory', label: '组装车间', x: -18, z: -6 },
  { type: 'warehouse', label: '质检包装', x: 14, z: -6 },
  { type: 'truck', label: '干线运输', x: 46, z: -6 },
  { type: 'shop', label: '产品使用', x: 76, z: -6 },
  { type: 'recycle', label: '回收中心', x: 76, z: 34 }
]

function buildNode(type, color) {
  const g = new THREE.Group()
  if (type === 'yard') {
    // 原料堆场：货堆 + 龙门吊
    const mat = new THREE.MeshStandardMaterial({ color: 0x9aa7b8, roughness: 0.9 })
    for (let i = 0; i < 3; i++) {
      const pile = new THREE.Mesh(new THREE.BoxGeometry(6, 3 + i, 6), mat)
      pile.position.set(-6 + i * 7, (3 + i) / 2, 0)
      pile.castShadow = true
      g.add(pile)
    }
    const crane = new THREE.Mesh(new THREE.BoxGeometry(20, 0.8, 0.8), new THREE.MeshStandardMaterial({ color: 0xf0a04b }))
    crane.position.y = 9
    g.add(crane)
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.8, 9, 0.8), new THREE.MeshStandardMaterial({ color: 0xf0a04b }))
    leg.position.set(-9, 4.5, 0); g.add(leg)
    const leg2 = leg.clone(); leg2.position.x = 9; g.add(leg2)
  } else if (type === 'factory') {
    const b = makeBuilding(18, 10, 14, 0xd9dee6, 0x4a90d9, 2, 4)
    g.add(b)
    const roof = new THREE.Mesh(new THREE.ConeGeometry(6, 3, 4), new THREE.MeshStandardMaterial({ color: 0x8c9bab }))
    roof.position.y = 11.5; roof.rotation.y = Math.PI/4; g.add(roof)
    const chimney = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1.1, 12, 10), new THREE.MeshStandardMaterial({ color: 0xb05548 }))
    chimney.position.set(6, 16, -4); g.add(chimney)
    addSmoke(g, 6, 22, -4)
  } else if (type === 'warehouse') {
    const b = makeBuilding(16, 8, 14, 0xe2e6ec, 0x5aa7e6, 1, 3)
    g.add(b)
    const roof = new THREE.Mesh(new THREE.BoxGeometry(17, 0.8, 15), new THREE.MeshStandardMaterial({ color: 0x8b98a8 }))
    roof.position.y = 8.4; g.add(roof)
  } else if (type === 'truck') {
    const body = new THREE.Mesh(new THREE.BoxGeometry(9, 3.2, 3.6), new THREE.MeshStandardMaterial({ color: 0x4f9de0 }))
    body.position.y = 2.4; body.castShadow = true; g.add(body)
    const cab = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2.6, 3.4), new THREE.MeshStandardMaterial({ color: 0x2f6f9e }))
    cab.position.set(5.6, 2.1, 0); g.add(cab)
    const wheelMat = new THREE.MeshStandardMaterial({ color: 0x222831 })
    ;[-3,-1,3].forEach(x => [-1.9,1.9].forEach(z => {
      const w = new THREE.Mesh(new THREE.CylinderGeometry(0.8,0.8,0.4,12), wheelMat)
      w.rotation.x = Math.PI/2; w.position.set(x, 0.8, z); g.add(w)
    }))
  } else if (type === 'shop') {
    const b = makeBuilding(14, 12, 12, 0xcfd9e8, 0x5aa7e6, 3, 3)
    g.add(b)
    const sign = new THREE.Mesh(new THREE.BoxGeometry(10, 1.6, 0.4), new THREE.MeshBasicMaterial({ color: 0x9b7ede }))
    sign.position.set(0, 6, 6.3); g.add(sign)
  } else if (type === 'recycle') {
    const base = new THREE.Mesh(new THREE.CylinderGeometry(8, 8, 0.6, 24), new THREE.MeshStandardMaterial({ color: 0x2f6b4f }))
    g.add(base)
    ;[0x3fbf7f, 0x5fe0d0, 0xf5c542].forEach((c,i) => {
      const bin = new THREE.Mesh(new THREE.BoxGeometry(3, 3.5, 3), new THREE.MeshStandardMaterial({ color: c }))
      bin.position.set(-4 + i*4, 2, 0); g.add(bin)
    })
  }
  return g
}
function addSmoke(g, x, y, z) {
  const geo = new THREE.BufferGeometry()
  const pos = new Float32Array(24*3)
  for (let i=0;i<24;i++){ pos[i*3]=(Math.random()-.5)*1.5; pos[i*3+1]=Math.random()*10; pos[i*3+2]=(Math.random()-.5)*1.5 }
  geo.setAttribute('position', new THREE.BufferAttribute(pos,3))
  const p = new THREE.Points(geo, new THREE.PointsMaterial({ color:0xd7dde6, size:1.3, transparent:true, opacity:.5, depthWrite:false }))
  p.position.set(x,y,z); g.add(p)
  g.userData.smoke = p
}

function initScene() {
  if (!container.value) return
  kit = createSceneKit(container.value, { background: 0x0d1a2e, cameraPos: [0, 78, 158], target: [-4, 0, 0] })
  const { scene } = kit

  // 地面
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(300, 260), new THREE.MeshStandardMaterial({ color: 0x3a5f4a, roughness: 0.95 }))
  ground.rotation.x = -Math.PI/2; ground.receiveShadow = true; scene.add(ground)
  // 道路
  const road = new THREE.Mesh(new THREE.BoxGeometry(190, 0.3, 8), new THREE.MeshStandardMaterial({ color: 0x5a6472, roughness: 0.9 }))
  road.position.set(0, 0.15, -2); scene.add(road)
  const lineMat = new THREE.MeshBasicMaterial({ color: 0xf5f7fa })
  for (let x=-90;x<90;x+=12) { const l = new THREE.Mesh(new THREE.BoxGeometry(6,0.05,0.3), lineMat); l.position.set(x,0.32,-2); scene.add(l) }

  // 设施节点
  nodes3d.forEach((n, i) => {
    const g = buildNode(n.type, stages.value[i]?.color)
    g.position.set(n.x, 0, n.z)
    g.userData.index = i
    scene.add(g)
    nodes.push(g)

    const beam = makeBeam(stages.value[i]?.color || 0x4dd4c0, 8 + (stages.value[i]?.value||10)/3, 0.9, 0.32)
    beam.position.set(n.x, 0, n.z - 10)
    scene.add(beam)

    const label = makeLabel(n.label, `${stages.value[i]?.value||0} kg`, stages.value[i]?.color || '#4dd4c0', { width: 360, height: 120, nameSize: 38, valueSize: 30 })
    label.position.set(n.x, 24, n.z)
    label.scale.set(16, 5.3, 1)
    scene.add(label)
  })

  // 流向粒子
  for (let i=0;i<nodes3d.length-1;i++) {
    const a = nodes3d[i], b = nodes3d[i+1]
    const p1 = new THREE.Vector3(a.x+8, 2, a.z)
    const mid = new THREE.Vector3((a.x+b.x)/2, 8, (a.z+b.z)/2)
    const p2 = new THREE.Vector3(b.x-8, 2, b.z)
    const flow = makeFlowParticles([p1, mid, p2], 0x5fe0d0, 26, 1.2)
    scene.add(flow); flows3d.push(flow)
  }
  // 末段到回收
  const last = nodes3d[nodes3d.length-1]
  const flow = makeFlowParticles([new THREE.Vector3(last.x, 3, last.z-8), new THREE.Vector3(last.x, 6, last.z+16), new THREE.Vector3(last.x, 3, last.z+30)], 0x3fbf7f, 20, 1.2)
  scene.add(flow); flows3d.push(flow)

  kit.addHandler(() => {
    flows3d.forEach(f => updateFlow(f, 0.002))
    nodes.forEach(n => { if (n.userData.smoke) { const arr=n.userData.smoke.geometry.attributes.position.array; for(let i=1;i<arr.length;i+=3){arr[i]+=0.04; if(arr[i]>10)arr[i]=0} n.userData.smoke.geometry.attributes.position.needsUpdate=true } })
  })
  kit.renderer.domElement.addEventListener('click', onCanvasClick)
}

function onCanvasClick(e) {
  const rect = kit.renderer.domElement.getBoundingClientRect()
  const m = new THREE.Vector2(((e.clientX-rect.left)/rect.width)*2-1, -((e.clientY-rect.top)/rect.height)*2+1)
  const ray = new THREE.Raycaster(); ray.setFromCamera(m, kit.camera)
  const meshes = []; nodes.forEach(g => g.traverse(o => { if (o.isMesh) meshes.push(o) }))
  const hits = ray.intersectObjects(meshes, false)
  if (hits.length) {
    let o = hits[0].object
    while (o && o.userData.index === undefined) o = o.parent
    if (o) select(o.userData.index)
  }
}
function select(i) {
  activeIndex.value = i
  nodes.forEach((n,k) => n.scale.setScalar(k===i ? 1.1 : 1))
}
function playTour() {
  playing.value = !playing.value
  clearInterval(tourTimer)
  if (playing.value) tourTimer = setInterval(() => { tourIndex = (tourIndex+1)%stages.value.length; select(tourIndex) }, 1600)
}
function reset() {
  kit.camera.position.set(0,78,158); kit.controls.target.set(-4,0,0); kit.controls.update()
  activeIndex.value = -1; nodes.forEach(n => n.scale.setScalar(1))
  playing.value = false; clearInterval(tourTimer)
}

onMounted(() => setTimeout(initScene, 60))
onBeforeUnmount(() => { clearInterval(tourTimer); if (kit) { kit.renderer.domElement.removeEventListener('click', onCanvasClick); kit.destroy() } })
</script>

<style scoped>
.journey{padding:2px}.topbar{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;gap:12px;flex-wrap:wrap}
.title{margin:0 0 3px;font-size:22px;font-weight:800;color:#1f2d3d}.sub{margin:0;font-size:12px;color:#8492a6}
.top-actions{display:flex;gap:8px}.layout{align-items:stretch}
.panel{background:#fff;border-radius:10px;padding:14px 16px;margin-bottom:14px;box-shadow:0 2px 12px rgba(31,45,61,.06)}
.ph{font-size:14px;font-weight:700;color:#2c3e50;margin-bottom:12px}
.stage-row{display:flex;align-items:center;gap:8px;padding:7px 8px;border-radius:6px;cursor:pointer;font-size:12px;transition:background .15s}
.stage-row:hover{background:#f2f6fc}.stage-row.active{background:#eaf2ff}
.s-dot{width:9px;height:9px;border-radius:50%;flex-shrink:0}.s-name{flex:1;color:#41546d}.s-val{color:#8492a6;font-variant-numeric:tabular-nums}
.total-row{display:flex;justify-content:space-between;margin-top:10px;padding-top:10px;border-top:1px solid #eef1f5;font-size:12px;color:#5b6b80}
.total-row b{color:#ef5350;font-size:14px}
.info-row{display:flex;justify-content:space-between;font-size:12px;padding:5px 0;color:#5b6b80}.info-row b{color:#33445c}
.bar-item{margin-bottom:10px}.bar-top{display:flex;justify-content:space-between;font-size:11px;color:#5b6b80;margin-bottom:4px}.bar-top b{color:#33445c}
.bar-track{height:6px;background:#eef1f5;border-radius:3px;overflow:hidden}.bar-track i{display:block;height:100%;border-radius:3px}
.opp{display:flex;gap:9px;padding:8px 0;border-bottom:1px dashed #e8ecf2}.opp:last-child{border:none}
.opp-idx{font-size:12px;font-weight:800;color:#4f9de0}.opp b{font-size:12px;color:#33445c}.opp p{font-size:11px;color:#8492a6;margin:3px 0 0;line-height:1.5}
.stage{position:relative;height:640px;border-radius:12px;overflow:hidden;background:#0d1a2e;box-shadow:0 2px 16px rgba(31,45,61,.1)}
.scene{width:100%;height:100%}
.stage-hint{position:absolute;left:14px;bottom:14px;background:rgba(10,25,50,.75);color:#cfe0f5;font-size:11px;padding:6px 12px;border-radius:16px;pointer-events:none}
.float-card{position:absolute;right:14px;top:14px;width:250px;background:rgba(255,255,255,.97);border-radius:10px;padding:12px 14px;box-shadow:0 4px 20px rgba(0,0,0,.2)}
.fc-head{display:flex;align-items:center;gap:6px;margin-bottom:8px}.fc-dot{width:10px;height:10px;border-radius:50%}.fc-head b{font-size:13px;color:#223043;flex:1}
.fc-big{font-size:26px;font-weight:800}.fc-big small{font-size:11px;color:#9aa7b8;font-weight:500}
.fc-desc{font-size:11px;color:#7b8a9e;line-height:1.6;margin:8px 0;padding-top:8px;border-top:1px dashed #e5e9f0}
.fc-tip{font-size:11px;color:#3fbf7f;background:#eefaf3;padding:7px 9px;border-radius:6px;line-height:1.5}
@media(max-width:1199px){.stage{height:480px}}
</style>
