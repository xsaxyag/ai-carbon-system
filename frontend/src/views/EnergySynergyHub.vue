<template>
  <div class="energy">
    <div class="topbar">
      <div>
        <h2 class="title">⚡ 源网荷储协同 · 具象能源场景</h2>
        <p class="sub">光伏、风电、电网、储能与负荷的实时流动与协同调度</p>
      </div>
      <div class="top-actions">
        <el-checkbox-group v-model="layers" size="small">
          <el-checkbox-button label="source">源</el-checkbox-button>
          <el-checkbox-button label="grid">网</el-checkbox-button>
          <el-checkbox-button label="load">荷</el-checkbox-button>
          <el-checkbox-button label="storage">储</el-checkbox-button>
        </el-checkbox-group>
        <el-button size="small" @click="toggleFlow">{{ flowing ? '暂停流动' : '能量流动' }}</el-button>
        <el-button size="small" @click="reset">重置视角</el-button>
      </div>
    </div>

    <el-row :gutter="14" class="layout">
      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">实时出力</div>
          <div class="meter" v-for="m in meters" :key="m.label">
            <div class="meter-top"><span>{{ m.label }}</span><b :style="{color:m.color}">{{ m.value }} <small>{{ m.unit }}</small></b></div>
            <div class="meter-track"><i :style="{width:Math.min(m.value/m.max*100,100)+'%',background:m.color}"></i></div>
          </div>
          <div class="total-box"><span>总出力</span><b>{{ totalOutput }} kW</b></div>
        </div>
        <div class="panel">
          <div class="ph">储能 SOC</div>
          <div class="soc" v-for="b in batteries" :key="b.name">
            <div class="soc-top"><span>{{ b.name }}</span><b>{{ b.soc }}%</b></div>
            <div class="soc-track"><i :style="{width:b.soc+'%',background:b.soc>85?'#3fbf7f':b.soc>60?'#4f9de0':'#f0a04b'}"></i></div>
            <div class="soc-sub">{{ b.power }} kW · {{ b.capacity }} kWh</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="14">
        <div class="stage">
          <div ref="container" class="scene"></div>
          <div class="stage-hint">拖拽查看能源场景 · 点击设施查看实时状态</div>
          <div class="zone-labels">
            <span class="z1">源 · 发电侧</span><span class="z2">网 · 电网侧</span>
            <span class="z3">荷 · 负荷侧</span><span class="z4">储 · 储能侧</span>
          </div>
          <div v-if="active" class="float-card">
            <div class="fc-head"><span class="fc-dot" :style="{background:active.color}"></span><b>{{ active.name }}</b><el-tag size="small" type="success">{{ active.state }}</el-tag></div>
            <div class="fc-grid">
              <div><span>实时功率</span><b>{{ active.power }} kW</b></div>
              <div><span>今日发电/耗</span><b>{{ active.today }} kWh</b></div>
              <div><span>效率</span><b>{{ active.efficiency }}%</b></div>
              <div><span>状态</span><b>{{ active.state }}</b></div>
            </div>
            <div class="fc-desc">{{ active.desc }}</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">电网交互</div>
          <div class="grid-row"><span>电网输入</span><b class="blue">1,240 kW</b></div>
          <div class="grid-row"><span>电网输出</span><b class="green">380 kW</b></div>
          <div class="grid-row"><span>自发自用率</span><b>78.6%</b></div>
          <div class="mini-chart">
            <div class="mc-bar" v-for="(v,i) in gridBars" :key="i" :style="{height:v+'%',background:i%3===0?'#3fbf7f':'#4f9de0'}"></div>
          </div>
        </div>
        <div class="panel">
          <div class="ph">AI 优化建议</div>
          <div class="advice" v-for="(a,i) in advices" :key="i">
            <span class="ad-idx">0{{i+1}}</span><div><b>{{ a.title }}</b><p>{{ a.text }}</p></div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import * as THREE from 'three'
import { createSceneKit, makeLabel, makeFlowParticles, updateFlow, makeBuilding } from '../utils/scene-kit'

const layers = ref(['source','grid','load','storage'])
const flowing = ref(true)
const activeIndex = ref(-1)
const container = ref(null)
let kit = null
let groups = []
let flows3d = []
let turbines = []
let panels = []

const meters = ref([
  { label: '光伏发电', value: 2450, unit: 'kW', color: '#3fbf7f', max: 5000 },
  { label: '风电发电', value: 1820, unit: 'kW', color: '#4f9de0', max: 5000 },
  { label: '总负荷', value: 3280, unit: 'kW', color: '#f0a04b', max: 6000 }
])
const totalOutput = computed(() => meters.value[0].value + meters.value[1].value)
const batteries = ref([
  { name: '储能 A', soc: 78, power: 500, capacity: 2000 },
  { name: '储能 B', soc: 65, power: 300, capacity: 1500 },
  { name: '储能 C', soc: 92, power: 800, capacity: 3000 }
])
const gridBars = ref([35,42,48,55,62,70,78,85,80,72,65,58,52,60,68,75,82,88,80,70,62,55,48,42])
const advices = ref([
  { title: '储能充电窗口', text: '未来2小时光伏出力增加30%，建议提前充电至90%。' },
  { title: '参与需求响应', text: '明日14-16点电价较高，建议削减非必要负荷200kW。' },
  { title: '优化充放电策略', text: '调整削峰填谷策略，预计节约电费12%。' }
])

const facilities = [
  { name: '光伏电站', layer: 'source', color: '#3fbf7f', power: 2450, today: 18600, efficiency: 21, state: '满发', desc: '屋顶与地面光伏阵列，当前辐照良好。', x: -62, z: -34 },
  { name: '风电场', layer: 'source', color: '#4f9de0', power: 1820, today: 14200, efficiency: 38, state: '正常', desc: '3台风机运行，风速 8.2 m/s。', x: -60, z: 24 },
  { name: '电网接入站', layer: 'grid', color: '#9b7ede', power: 1240, today: 28400, efficiency: 96, state: '并网', desc: '连接外部电网，余电上网 380 kW。', x: 0, z: 0 },
  { name: '生产负荷', layer: 'load', color: '#f0a04b', power: 3280, today: 52400, efficiency: 82, state: '运行', desc: '厂区生产线与办公负荷，功率平稳。', x: 56, z: -30 },
  { name: '储能电站', layer: 'storage', color: '#5fe0d0', power: 800, today: 6200, efficiency: 94, state: '充电', desc: '3组储能柜，当前 SOC 78%。', x: 52, z: 30 }
]
const active = computed(() => activeIndex.value >= 0 ? facilities[activeIndex.value] : null)

function buildFacility(f, i) {
  const g = new THREE.Group()
  if (f.layer === 'source' && i === 0) {
    // 光伏阵列
    const panelMat = new THREE.MeshStandardMaterial({ color: 0x1e3a6e, metalness: 0.6, roughness: 0.3, emissive: 0x0d1b3a, emissiveIntensity: 0.3 })
    for (let r=0;r<4;r++) for (let c=0;c<5;c++) {
      const p = new THREE.Mesh(new THREE.BoxGeometry(7, 0.25, 4.5), panelMat)
      p.position.set(-14+c*7, 2.4, -7+r*5); p.rotation.x = -0.28
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.3,2,0.3), new THREE.MeshStandardMaterial({ color:0x8c9bab }))
      leg.position.set(p.position.x,1,p.position.z); g.add(leg,p); panels.push(p)
    }
  } else if (f.layer === 'source') {
    // 风机
    ;[-12,0,12].forEach((x,k) => {
      const tower = new THREE.Mesh(new THREE.CylinderGeometry(0.7,1.1,20,12), new THREE.MeshStandardMaterial({ color:0xe8edf5, roughness:0.6 }))
      tower.position.set(x,10,0); tower.castShadow=true; g.add(tower)
      const hub = new THREE.Group(); hub.position.set(x,20,0)
      const nacelle = new THREE.Mesh(new THREE.BoxGeometry(2.2,1.8,3.4), new THREE.MeshStandardMaterial({ color:0xf5f7fa }))
      hub.add(nacelle)
      for(let b=0;b<3;b++){
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.5,9,0.25), new THREE.MeshStandardMaterial({ color:0xf5f7fa }))
        blade.position.y=4.5; blade.rotation.z=b*Math.PI*2/3
        const pivot = new THREE.Group(); pivot.rotation.z=b*Math.PI*2/3; pivot.add(blade); hub.add(pivot)
      }
      g.add(hub); turbines.push(hub)
    })
  } else if (f.layer === 'grid') {
    // 电网铁塔
    const towerMat = new THREE.MeshStandardMaterial({ color:0xaab5c4, metalness:0.5, roughness:0.5 })
    const base = new THREE.Mesh(new THREE.CylinderGeometry(1.4,2,16,4), towerMat); base.position.y=8; g.add(base)
    const cross = new THREE.Mesh(new THREE.BoxGeometry(16,0.6,0.6), towerMat); cross.position.y=14; g.add(cross)
    const cross2 = new THREE.Mesh(new THREE.BoxGeometry(11,0.6,0.6), towerMat); cross2.position.y=11; g.add(cross2)
    ;[-7,0,7].forEach(x => { const ins = new THREE.Mesh(new THREE.CylinderGeometry(0.3,0.3,1.2,8), new THREE.MeshStandardMaterial({color:0x5fe0d0})); ins.position.set(x,13.4,0); g.add(ins) })
  } else if (f.layer === 'load') {
    // 厂房负荷
    const b = makeBuilding(28, 14, 20, 0xdfe5ee, 0xf0a04b, 2, 6); g.add(b)
    const roof = new THREE.Mesh(new THREE.BoxGeometry(29,0.6,21), new THREE.MeshStandardMaterial({ color:0x9aa7b8 })); roof.position.y=14.3; g.add(roof)
  } else {
    // 储能集装箱
    ;[-8,0,8].forEach((x,k) => {
      const box = new THREE.Mesh(new THREE.BoxGeometry(7,4,4), new THREE.MeshStandardMaterial({ color: k===1?0x5fe0d0:0x3f9e8f, metalness:0.3, roughness:0.5 }))
      box.position.set(x,2,0); box.castShadow=true; g.add(box)
      const led = new THREE.Mesh(new THREE.BoxGeometry(5,0.3,0.2), new THREE.MeshBasicMaterial({ color:0x7fffd4 }))
      led.position.set(x,3.2,2.1); g.add(led)
    })
  }
  return g
}

function initScene() {
  if (!container.value) return
  kit = createSceneKit(container.value, { background: 0x0b1930, cameraPos: [0, 96, 165], target: [0, 2, 0] })
  const { scene } = kit

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(320, 260), new THREE.MeshStandardMaterial({ color: 0x35564a, roughness:0.95 }))
  ground.rotation.x=-Math.PI/2; ground.receiveShadow=true; scene.add(ground)

  facilities.forEach((f,i) => {
    const g = buildFacility(f,i)
    g.position.set(f.x,0,f.z); g.userData.index=i; scene.add(g); groups.push(g)
    const label = makeLabel(f.name, `${f.power} kW`, f.color, { width:360, height:120, nameSize:38, valueSize:30 })
    label.position.set(f.x, f.layer==='source'?32:26, f.z); label.scale.set(16,5.4,1); scene.add(label)
  })

  // 能量流线：源→网→荷、源→储、网↔荷
  const F = (i) => new THREE.Vector3(facilities[i].x, 6, facilities[i].z)
  const link = (a,b,color) => { const mid=new THREE.Vector3((facilities[a].x+facilities[b].x)/2, 18, (facilities[a].z+facilities[b].z)/2); const fl=makeFlowParticles([F(a),mid,F(b)],color,32,1.5); scene.add(fl); flows3d.push(fl) }
  link(0,2,0x3fbf7f); link(1,2,0x4f9de0); link(2,3,0xf0a04b); link(0,4,0x5fe0d0)

  kit.addHandler(() => {
    if (flowing.value) flows3d.forEach(f => updateFlow(f, 0.0025))
    turbines.forEach(t => t.children.forEach(c => { if (c.type==='Group') c.rotation.z += 0.02 }))
  })
  kit.renderer.domElement.addEventListener('click', onCanvasClick)
  applyLayers()
}
function applyLayers() {
  groups.forEach((g,i) => { g.visible = layers.value.includes(facilities[i].layer) })
}
function onCanvasClick(e) {
  const rect=kit.renderer.domElement.getBoundingClientRect()
  const m=new THREE.Vector2(((e.clientX-rect.left)/rect.width)*2-1,-((e.clientY-rect.top)/rect.height)*2+1)
  const ray=new THREE.Raycaster(); ray.setFromCamera(m,kit.camera)
  const meshes=[]; groups.forEach((g,idx)=>{if(g.visible)g.traverse(o=>{if(o.isMesh)meshes.push(o)})})
  const hits=ray.intersectObjects(meshes,false)
  if(hits.length){let o=hits[0].object;while(o&&o.userData.index===undefined)o=o.parent;if(o)select(o.userData.index)}
}
function select(i){activeIndex.value=i;groups.forEach((g,k)=>g.scale.setScalar(k===i?1.06:1))}
function toggleFlow(){flowing.value=!flowing.value}
function reset(){kit.camera.position.set(0,96,165);kit.controls.target.set(0,2,0);kit.controls.update();activeIndex.value=-1;groups.forEach(g=>g.scale.setScalar(1))}

onMounted(()=>setTimeout(initScene,60))
onBeforeUnmount(()=>{if(kit){kit.renderer.domElement.removeEventListener('click',onCanvasClick);kit.destroy()}})
</script>

<style scoped>
.energy{padding:2px}.topbar{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;gap:12px;flex-wrap:wrap}
.title{margin:0 0 3px;font-size:22px;font-weight:800;color:#1f2d3d}.sub{margin:0;font-size:12px;color:#8492a6}
.top-actions{display:flex;gap:8px}.layout{align-items:stretch}
.panel{background:#fff;border-radius:10px;padding:14px 16px;margin-bottom:14px;box-shadow:0 2px 12px rgba(31,45,61,.06)}
.ph{font-size:14px;font-weight:700;color:#2c3e50;margin-bottom:12px}
.meter{margin-bottom:12px}.meter-top{display:flex;justify-content:space-between;font-size:12px;color:#5b6b80;margin-bottom:5px}.meter-top b{font-variant-numeric:tabular-nums}.meter-top small{font-size:10px;font-weight:500}
.meter-track{height:6px;background:#eef1f5;border-radius:3px;overflow:hidden}.meter-track i{display:block;height:100%;border-radius:3px}
.total-box{display:flex;justify-content:space-between;align-items:center;background:#eefaf3;border-radius:8px;padding:10px 12px;margin-top:4px;font-size:12px;color:#3fbf7f}.total-box b{font-size:18px}
.soc{margin-bottom:12px}.soc-top{display:flex;justify-content:space-between;font-size:12px;color:#5b6b80;margin-bottom:5px}.soc-track{height:6px;background:#eef1f5;border-radius:3px;overflow:hidden}.soc-track i{display:block;height:100%;border-radius:3px}.soc-sub{font-size:10px;color:#9aa7b8;margin-top:3px}
.grid-row{display:flex;justify-content:space-between;font-size:12px;padding:5px 0;color:#5b6b80}.grid-row b.blue{color:#4f9de0}.grid-row b.green{color:#3fbf7f}
.mini-chart{display:flex;align-items:flex-end;gap:2px;height:60px;margin-top:10px}.mc-bar{flex:1;border-radius:2px 2px 0 0;min-height:3px}
.advice{display:flex;gap:9px;padding:8px 0;border-bottom:1px dashed #e8ecf2}.advice:last-child{border:none}.ad-idx{font-size:12px;font-weight:800;color:#3fbf7f}.advice b{font-size:12px;color:#33445c}.advice p{font-size:11px;color:#8492a6;margin:3px 0 0;line-height:1.5}
.stage{position:relative;height:640px;border-radius:12px;overflow:hidden;background:#0b1930;box-shadow:0 2px 16px rgba(31,45,61,.1)}
.scene{width:100%;height:100%}.stage-hint{position:absolute;left:14px;bottom:14px;background:rgba(10,25,50,.75);color:#cfe0f5;font-size:11px;padding:6px 12px;border-radius:16px;pointer-events:none}
.zone-labels{position:absolute;top:14px;left:14px;right:14px;display:flex;justify-content:space-between;pointer-events:none}
.zone-labels span{background:rgba(10,25,50,.7);color:#cfe0f5;font-size:11px;padding:5px 10px;border-radius:12px}
.float-card{position:absolute;right:14px;bottom:14px;width:250px;background:rgba(255,255,255,.97);border-radius:10px;padding:12px 14px;box-shadow:0 4px 20px rgba(0,0,0,.2)}
.fc-head{display:flex;align-items:center;gap:6px;margin-bottom:10px}.fc-dot{width:10px;height:10px;border-radius:50%}.fc-head b{font-size:13px;color:#223043;flex:1}
.fc-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.fc-grid>div{display:flex;flex-direction:column}.fc-grid span{font-size:11px;color:#9aa7b8}.fc-grid b{font-size:13px;color:#33445c}
.fc-desc{font-size:11px;color:#7b8a9e;line-height:1.6;margin:10px 0 0;padding-top:8px;border-top:1px dashed #e5e9f0}
@media(max-width:1199px){.stage{height:480px}}
</style>
