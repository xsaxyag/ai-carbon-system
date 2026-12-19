<template>
  <div class="supply">
    <div class="topbar">
      <div>
        <h2 class="title">🔗 供应链碳图谱 · 具象网络</h2>
        <p class="sub">中心企业与上下游供应商的空间关系、运输碳流与风险热点</p>
      </div>
      <div class="top-actions">
        <el-input v-model="keyword" size="small" placeholder="搜索企业" style="width:160px" clearable />
        <el-select v-model="riskFilter" size="small" style="width:130px">
          <el-option label="全部企业" value="all" />
          <el-option label="高风险" value="high" />
          <el-option label="关注企业" value="mid" />
        </el-select>
        <el-button size="small" @click="reset">重置视角</el-button>
      </div>
    </div>

    <el-row :gutter="14" class="layout">
      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">网络统计</div>
          <div class="stat-grid">
            <div><b>{{ nodes.length }}</b><span>企业节点</span></div>
            <div><b>{{ nodes.length-1 }}</b><span>合作关系</span></div>
            <div><b class="warn">{{ highCount }}</b><span>高风险</span></div>
            <div><b class="ok">1.8</b><span>平均碳强度</span></div>
          </div>
        </div>
        <div class="panel">
          <div class="ph">图例说明</div>
          <div class="legend-item"><i style="background:#4f9de0"></i>核心企业</div>
          <div class="legend-item"><i style="background:#3fbf7f"></i>一级供应商</div>
          <div class="legend-item"><i style="background:#f0a04b"></i>二级供应商</div>
          <div class="legend-item"><i style="background:#ef5350"></i>高风险节点</div>
        </div>
        <div class="panel">
          <div class="ph">供应商列表</div>
          <div v-for="(n,i) in filteredNodes" :key="n.name" class="sup-row" @click="focus(i)">
            <span class="sup-dot" :style="{background:n.color}"></span>
            <span class="sup-name">{{ n.name }}</span>
            <el-tag size="small" :type="n.risk==='高'?'danger':n.risk==='中'?'warning':'success'" effect="plain">{{ n.level }}</el-tag>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="14">
        <div class="stage">
          <div ref="container" class="scene"></div>
          <div class="stage-hint">拖拽旋转网络 · 点击企业查看碳排详情</div>
          <div v-if="active" class="float-card">
            <div class="fc-head"><span class="fc-dot" :style="{background:active.color}"></span><b>{{ active.name }}</b><el-tag size="small" :type="active.risk==='高'?'danger':'success'">{{ active.level }}</el-tag></div>
            <div class="fc-grid">
              <div><span>碳排放</span><b>{{ active.carbon }} tCO₂</b></div>
              <div><span>碳强度</span><b>{{ active.intensity }}</b></div>
              <div><span>合作年限</span><b>{{ active.years }} 年</b></div>
              <div><span>运输距离</span><b>{{ active.distance }} km</b></div>
            </div>
            <div class="fc-note" :class="active.risk==='高'?'danger':''">💡 {{ active.note }}</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">减碳潜力推荐</div>
          <div class="potential" v-for="(p,i) in potentials" :key="i">
            <div class="pot-top"><span>{{ p.name }}</span><b>-{{ p.value }}%</b></div>
            <div class="pot-track"><i :style="{width:p.value*2+'%'}"></i></div>
          </div>
        </div>
        <div class="panel">
          <div class="ph">风险馅饼</div>
          <div class="donut-wrap">
            <div class="donut"><div class="donut-in"><b>5</b><span>节点</span></div></div>
          </div>
          <div class="risk-sum">
            <span><i style="background:#ef5350"></i>高 1</span>
            <span><i style="background:#f0a04b"></i>中 2</span>
            <span><i style="background:#3fbf7f"></i>低 2</span>
          </div>
        </div>
        <div class="panel tip"><div class="ph">智能提示</div><p>高风险供应商「远景金属」碳强度超行业均值 40%，建议纳入重点减排协商。</p></div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import * as THREE from 'three'
import { createSceneKit, makeLabel, makeBeam, makeFlowParticles, updateFlow, makeBuilding } from '../utils/scene-kit'

const keyword = ref('')
const riskFilter = ref('all')
const activeIndex = ref(-1)
const container = ref(null)
let kit = null
let groups = []
let flows3d = []

const nodes = ref([
  { name: '核心企业', level: '核心', risk: '低', color: '#4f9de0', carbon: 1820, intensity: '1.2', years: 0, distance: 0, x: 0, z: 0, core: true, note: '链主企业，统筹全链减碳目标。' },
  { name: '华远钢铁', level: '一级', risk: '中', color: '#3fbf7f', carbon: 980, intensity: '1.6', years: 5, distance: 320, x: -55, z: -34, note: '原料供应稳定，建议提升废钢比例。' },
  { name: '远景金属', level: '一级', risk: '高', color: '#ef5350', carbon: 1240, intensity: '2.8', years: 2, distance: 580, x: 50, z: -38, note: '碳强度超行业均值 40%，建议现场审核。' },
  { name: '绿源塑业', level: '一级', risk: '低', color: '#3fbf7f', carbon: 420, intensity: '0.9', years: 6, distance: 180, x: -62, z: 30, note: '已使用再生塑料，表现良好。' },
  { name: '中远物流', level: '二级', risk: '中', color: '#f0a04b', carbon: 680, intensity: '1.9', years: 3, distance: 450, x: 46, z: 34, note: '运输环节，建议切换新能源车队。' },
  { name: '恒信电子', level: '二级', risk: '低', color: '#f0a04b', carbon: 360, intensity: '1.1', years: 4, distance: 260, x: 8, z: 58, note: '元件供应，绿电使用占比提升中。' }
])
const highCount = computed(() => nodes.value.filter(n => n.risk === '高').length)
const filteredNodes = computed(() => nodes.value.filter(n =>
  (!keyword.value || n.name.includes(keyword.value)) &&
  (riskFilter.value === 'all' || (riskFilter.value === 'high' && n.risk === '高') || (riskFilter.value === 'mid' && n.risk !== '低'))
))
const active = computed(() => activeIndex.value >= 0 ? nodes.value[activeIndex.value] : null)
const potentials = ref([
  { name: '远景金属', value: 34 }, { name: '华远钢铁', value: 22 },
  { name: '中远物流', value: 18 }, { name: '恒信电子', value: 12 }
])

function buildNode(n) {
  const g = new THREE.Group()
  if (n.core) {
    // 核心企业：总部大楼
    const b = makeBuilding(22, 30, 18, 0xd7e2f0, 0x4f9de0, 7, 5)
    g.add(b)
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(3, 3, 5, 16), new THREE.MeshStandardMaterial({ color: 0x4f9de0, metalness: 0.6 }))
    crown.position.y = 32; g.add(crown)
  } else {
    // 供应商：厂房/仓库
    const b = makeBuilding(16, 11, 13, 0xdfe5ee, n.color, 2, 4)
    g.add(b)
    const roof = new THREE.Mesh(new THREE.ConeGeometry(7, 3, 4), new THREE.MeshStandardMaterial({ color: 0x8c9bab }))
    roof.position.y = 12.5; roof.rotation.y = Math.PI/4; g.add(roof)
    if (n.risk === '高') {
      const warning = new THREE.Mesh(new THREE.OctahedronGeometry(2.2), new THREE.MeshBasicMaterial({ color: 0xef5350 }))
      warning.position.y = 18; g.add(warning)
      g.userData.warning = warning
    }
  }
  return g
}

function initScene() {
  if (!container.value) return
  kit = createSceneKit(container.value, { background: 0x0c1a2f, cameraPos: [0, 100, 155], target: [0, 2, 0] })
  const { scene } = kit

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(240, 200), new THREE.MeshStandardMaterial({ color: 0x36584a, roughness: 0.95 }))
  ground.rotation.x = -Math.PI/2; ground.receiveShadow = true; scene.add(ground)

  nodes.value.forEach((n,i) => {
    const g = buildNode(n)
    g.position.set(n.x, 0, n.z)
    g.userData.index = i
    scene.add(g); groups.push(g)

    const beam = makeBeam(n.color, 14 + n.carbon/100, 1, 0.3)
    beam.position.set(n.x, 0, n.z + 12)
    scene.add(beam)

    const label = makeLabel(n.name, `${n.carbon} t`, n.color, { width:360, height:120, nameSize:38, valueSize:30 })
    label.position.set(n.x, n.core ? 42 : 24, n.z)
    label.scale.set(16, 5.4, 1)
    scene.add(label)
  })

  // 运输路网（核心到各供应商）
  for (let i=1;i<nodes.value.length;i++) {
    const n = nodes.value[i]
    const p1 = new THREE.Vector3(0, 5, 0)
    const mid = new THREE.Vector3(n.x*0.5, 14 + (i%3)*4, n.z*0.5)
    const p2 = new THREE.Vector3(n.x, 5, n.z)
    const flow = makeFlowParticles([p1, mid, p2], i===2 ? 0xef5350 : 0x5fe0d0, 30, 1.4)
    scene.add(flow); flows3d.push(flow)
  }

  kit.addHandler(() => {
    flows3d.forEach(f => updateFlow(f, 0.0022))
    groups.forEach(g => { if (g.userData.warning) g.userData.warning.rotation.y += 0.02 })
  })
  kit.renderer.domElement.addEventListener('click', onCanvasClick)
}

function onCanvasClick(e) {
  const rect=kit.renderer.domElement.getBoundingClientRect()
  const m=new THREE.Vector2(((e.clientX-rect.left)/rect.width)*2-1,-((e.clientY-rect.top)/rect.height)*2+1)
  const ray=new THREE.Raycaster(); ray.setFromCamera(m,kit.camera)
  const meshes=[]; groups.forEach(g=>g.traverse(o=>{if(o.isMesh)meshes.push(o)}))
  const hits=ray.intersectObjects(meshes,false)
  if(hits.length){let o=hits[0].object;while(o&&o.userData.index===undefined)o=o.parent;if(o)select(o.userData.index)}
}
function select(i){activeIndex.value=i;groups.forEach((g,k)=>g.scale.setScalar(k===i?1.08:1))}
function focus(i){const real=nodes.value.findIndex(n=>n.name===filteredNodes.value[i]?.name);if(real<0)return;select(real);const n=nodes.value[real];kit.camera.position.set(n.x+50,58,n.z+60);kit.controls.target.set(n.x,4,n.z);kit.controls.update()}
function reset(){kit.camera.position.set(0,100,155);kit.controls.target.set(0,2,0);kit.controls.update();activeIndex.value=-1;groups.forEach(g=>g.scale.setScalar(1))}

onMounted(()=>setTimeout(initScene,60))
onBeforeUnmount(()=>{if(kit){kit.renderer.domElement.removeEventListener('click',onCanvasClick);kit.destroy()}})
</script>

<style scoped>
.supply{padding:2px}.topbar{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;gap:12px;flex-wrap:wrap}
.title{margin:0 0 3px;font-size:22px;font-weight:800;color:#1f2d3d}.sub{margin:0;font-size:12px;color:#8492a6}
.top-actions{display:flex;gap:8px}.layout{align-items:stretch}
.panel{background:#fff;border-radius:10px;padding:14px 16px;margin-bottom:14px;box-shadow:0 2px 12px rgba(31,45,61,.06)}
.ph{font-size:14px;font-weight:700;color:#2c3e50;margin-bottom:12px}
.stat-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.stat-grid>div{background:#f7f9fc;border-radius:8px;padding:10px;display:flex;flex-direction:column;text-align:center}
.stat-grid b{font-size:20px;color:#33445c}.stat-grid b.warn{color:#ef5350}.stat-grid b.ok{color:#3fbf7f}.stat-grid span{font-size:11px;color:#9aa7b8;margin-top:2px}
.legend-item{display:flex;align-items:center;gap:8px;font-size:12px;color:#5b6b80;margin-bottom:7px}.legend-item i{width:10px;height:10px;border-radius:50%}
.sup-row{display:flex;align-items:center;gap:8px;padding:7px 4px;border-radius:6px;cursor:pointer;font-size:12px}.sup-row:hover{background:#f2f6fc}
.sup-dot{width:9px;height:9px;border-radius:50%;flex-shrink:0}.sup-name{flex:1;color:#41546d}
.potential{margin-bottom:12px}.pot-top{display:flex;justify-content:space-between;font-size:12px;color:#5b6b80;margin-bottom:5px}.pot-top b{color:#3fbf7f}
.pot-track{height:6px;background:#eef1f5;border-radius:3px;overflow:hidden}.pot-track i{display:block;height:100%;background:linear-gradient(90deg,#3fbf7f,#5fe0d0);border-radius:3px}
.donut-wrap{display:flex;justify-content:center;margin:6px 0 12px}.donut{width:110px;height:110px;border-radius:50%;background:conic-gradient(#ef5350 0 20%,#f0a04b 20% 60%,#3fbf7f 60% 100%);display:flex;align-items:center;justify-content:center}
.donut-in{width:84px;height:84px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center}.donut-in b{font-size:24px;color:#33445c}.donut-in span{font-size:11px;color:#9aa7b8}
.risk-sum{display:flex;justify-content:space-around;font-size:11px;color:#5b6b80}.risk-sum span{display:flex;align-items:center;gap:4px}.risk-sum i{width:8px;height:8px;border-radius:50%}
.tip p{font-size:11px;line-height:1.7;color:#7b8a9e;margin:0}
.stage{position:relative;height:640px;border-radius:12px;overflow:hidden;background:#0c1a2f;box-shadow:0 2px 16px rgba(31,45,61,.1)}
.scene{width:100%;height:100%}.stage-hint{position:absolute;left:14px;bottom:14px;background:rgba(10,25,50,.75);color:#cfe0f5;font-size:11px;padding:6px 12px;border-radius:16px;pointer-events:none}
.float-card{position:absolute;right:14px;top:14px;width:250px;background:rgba(255,255,255,.97);border-radius:10px;padding:12px 14px;box-shadow:0 4px 20px rgba(0,0,0,.2)}
.fc-head{display:flex;align-items:center;gap:6px;margin-bottom:10px}.fc-dot{width:10px;height:10px;border-radius:50%}.fc-head b{font-size:13px;color:#223043;flex:1}
.fc-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.fc-grid>div{display:flex;flex-direction:column}.fc-grid span{font-size:11px;color:#9aa7b8}.fc-grid b{font-size:13px;color:#33445c}
.fc-note{font-size:11px;color:#3fbf7f;background:#eefaf3;padding:7px 9px;border-radius:6px;margin-top:10px;line-height:1.5}.fc-note.danger{color:#ef5350;background:#fef0f0}
@media(max-width:1199px){.stage{height:480px}}
</style>
