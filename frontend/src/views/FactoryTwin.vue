<template>
  <div class="factory">
    <div class="topbar">
      <div>
        <h2 class="title">🏭 数字孪生工厂 · 实时能耗</h2>
        <p class="sub">具象车间映射设备、产线与能耗热点，点击区域查看实时数据</p>
      </div>
      <div class="top-actions">
        <el-radio-group v-model="mode" size="small">
          <el-radio-button label="overview">全景</el-radio-button>
          <el-radio-button label="energy">能耗</el-radio-button>
          <el-radio-button label="carbon">碳排</el-radio-button>
        </el-radio-group>
        <el-button size="small" @click="toggleRoof">{{ showRoof ? '隐藏屋顶' : '显示屋顶' }}</el-button>
        <el-button size="small" @click="reset">重置视角</el-button>
      </div>
    </div>

    <el-row :gutter="14" class="layout">
      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">厂区区域</div>
          <div v-for="(a,i) in areas" :key="a.name" class="area-row" :class="{active:activeIndex===i}" @click="select(i)">
            <span class="a-dot" :style="{background:a.color}"></span>
            <span class="a-name">{{ a.name }}</span>
            <el-tag size="small" :type="a.status==='预警'?'danger':a.status==='注意'?'warning':'success'" effect="plain">{{ a.status }}</el-tag>
          </div>
        </div>
        <div class="panel">
          <div class="ph">实时数据</div>
          <div class="metric" v-for="m in metrics" :key="m.label">
            <div class="metric-top"><span>{{ m.label }}</span><b :style="{color:m.color}">{{ m.value }} <small>{{ m.unit }}</small></b></div>
            <div class="metric-track"><i :style="{width:m.pct+'%',background:m.color}"></i></div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="14">
        <div class="stage">
          <div ref="container" class="scene"></div>
          <div class="stage-hint">拖拽查看车间 · 点击设备查看区域详情</div>
          <div class="legend">
            <span><i style="background:#3fbf7f"></i>正常</span>
            <span><i style="background:#f0a04b"></i>注意</span>
            <span><i style="background:#ef5350"></i>预警</span>
          </div>
          <div v-if="active" class="float-card">
            <div class="fc-head"><span class="fc-dot" :style="{background:active.color}"></span><b>{{ active.name }}</b><el-tag size="small" :type="active.status==='预警'?'danger':'success'">{{ active.status }}</el-tag></div>
            <div class="fc-grid">
              <div><span>实时功率</span><b>{{ active.power }} kW</b></div>
              <div><span>单位能耗</span><b>{{ active.intensity }} kWh/㎡</b></div>
              <div><span>今日排放</span><b>{{ active.carbon }} kg</b></div>
              <div><span>设备数量</span><b>{{ active.devices }} 台</b></div>
            </div>
            <div class="fc-desc">{{ active.desc }}</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="5">
        <div class="panel">
          <div class="ph">能耗趋势</div>
          <div class="spark">
            <div class="spark-bar" v-for="(v,i) in spark" :key="i" :style="{height:v+'%',background:i>spark.length-4?'#ef5350':'#4f9de0'}"></div>
          </div>
          <div class="spark-x"><span>08:00</span><span>14:00</span><span>20:00</span></div>
        </div>
        <div class="panel">
          <div class="ph">优化建议</div>
          <div class="suggest" v-for="(s,i) in suggests" :key="i">
            <span class="sg-idx">0{{i+1}}</span><div><b>{{ s.title }}</b><p>{{ s.text }}</p></div>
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

const mode = ref('overview')
const showRoof = ref(false)
const activeIndex = ref(-1)
const container = ref(null)
let kit = null
let groups = []
let roofs = []
let agvs = []
let flows3d = []

const areas = ref([
  { name: '生产车间 A区', status: '正常', color: '#3fbf7f', power: 1280, intensity: 0.42, carbon: 860, devices: 24, desc: '装配主线运行平稳，设备综合效率 86%。' },
  { name: '生产车间 B区', status: '正常', color: '#3fbf7f', power: 960, intensity: 0.38, carbon: 640, devices: 18, desc: '精密加工区，余热回收系统正常运行。' },
  { name: '仓储物流区', status: '正常', color: '#3fbf7f', power: 320, intensity: 0.15, carbon: 210, devices: 6, desc: '自动化立体仓库，LED 照明全覆盖。' },
  { name: '办公区', status: '注意', color: '#f0a04b', power: 480, intensity: 0.52, carbon: 320, devices: 12, desc: '空调负荷偏高，建议优化温度设定。' },
  { name: '能源站', status: '注意', color: '#f0a04b', power: 1600, intensity: 0.61, carbon: 1080, devices: 8, desc: '空压机组效率下降，建议检修维护。' },
  { name: '污水处理站', status: '预警', color: '#ef5350', power: 720, intensity: 0.78, carbon: 480, devices: 10, desc: '曝气系统能耗异常，超出基准值 18%。' }
])
const active = computed(() => activeIndex.value >= 0 ? areas.value[activeIndex.value] : null)
const metrics = ref([
  { label: '总排放', value: '1820', unit: 'kgCO₂/h', color: '#ef5350', pct: 76 },
  { label: '光伏发电', value: '450', unit: 'kW', color: '#3fbf7f', pct: 45 },
  { label: '风电发电', value: '320', unit: 'kW', color: '#4f9de0', pct: 32 },
  { label: '总负荷', value: '1280', unit: 'kW', color: '#f0a04b', pct: 64 }
])
const spark = ref([42,48,55,61,68,72,78,85,88,82,76,72,68,70,75,80,84,88,92,95,90,85,80,76])
const suggests = ref([
  { title: '空压机检修', text: '能源站机组效率下降，检修后预计节电 15%。' },
  { title: '曝气系统优化', text: '污水站能耗异常，优化曝气可减碳 120 kg/日。' },
  { title: '屋顶光伏扩容', text: '车间屋顶可增设 1800㎡ 光伏，年减碳 240 吨。' }
])

function buildArea(i) {
  const a = areas.value[i]
  const g = new THREE.Group()
  if (i === 0 || i === 1) {
    // 生产车间：厂房 + 生产线设备
    const b = makeBuilding(30, 10, 20, 0xdfe5ee, 0x4a90d9, 2, 6)
    g.add(b)
    // 屋顶（可隐藏）
    const roof = new THREE.Mesh(new THREE.BoxGeometry(31, 0.6, 21), new THREE.MeshStandardMaterial({ color: 0x9aa7b8, transparent: true, opacity: 0.9 }))
    roof.position.y = 10.3; g.add(roof); roofs.push(roof)
    // 生产线机床
    for (let r=0;r<2;r++) for (let c=0;c<4;c++) {
      const machine = new THREE.Mesh(new THREE.BoxGeometry(3.4, 2.4, 3), new THREE.MeshStandardMaterial({ color: 0x5b7a99, metalness: 0.5, roughness: 0.4 }))
      machine.position.set(-11+c*7, 1.2, -4+r*8); machine.castShadow = true; g.add(machine)
    }
  } else if (i === 2) {
    // 仓储：货架
    const b = makeBuilding(26, 9, 18, 0xe2e6ec, 0x5aa7e6, 1, 4); g.add(b)
    const roof = new THREE.Mesh(new THREE.BoxGeometry(27, 0.6, 19), new THREE.MeshStandardMaterial({ color: 0x8b98a8, transparent:true, opacity:0.9 }))
    roof.position.y = 9.3; g.add(roof); roofs.push(roof)
  } else if (i === 3) {
    // 办公楼：玻璃幕墙
    const b = makeBuilding(20, 20, 14, 0xcfd9e8, 0x5aa7e6, 5, 4); g.add(b)
    const solar = new THREE.Mesh(new THREE.BoxGeometry(16, 0.3, 10), new THREE.MeshStandardMaterial({ color: 0x1e3a6e, metalness: 0.6, roughness: 0.3 }))
    solar.position.y = 20.3; solar.rotation.x = -0.1; g.add(solar)
  } else if (i === 4) {
    // 能源站：储罐 + 冷却塔
    const b = makeBuilding(16, 8, 14, 0xd9dee6, 0x4a90d9, 1, 3); g.add(b)
    ;[0,1].forEach(k => {
      const tank = new THREE.Mesh(new THREE.CylinderGeometry(2.4,2.8,10,16), new THREE.MeshStandardMaterial({ color: 0x9aa7b8, roughness:0.7 }))
      tank.position.set(-4+k*8, 13, 0); tank.castShadow=true; g.add(tank)
    })
  } else {
    // 污水处理：圆形池
    const pool = new THREE.Mesh(new THREE.CylinderGeometry(8,8,1.2,24), new THREE.MeshStandardMaterial({ color: 0x3a7a8c, roughness:0.5 }))
    pool.position.y=0.6; g.add(pool)
    const water = new THREE.Mesh(new THREE.CylinderGeometry(7.4,7.4,0.2,24), new THREE.MeshStandardMaterial({ color: 0x4da3c4, transparent:true, opacity:0.85 }))
    water.position.y=1.3; g.add(water)
  }
  return g
}

function initScene() {
  if (!container.value) return
  kit = createSceneKit(container.value, { background: 0x0e1a2d, cameraPos: [0, 95, 150], target: [0, 0, 0] })
  const { scene } = kit

  const layout = [
    { x: -58, z: -30 }, { x: -20, z: -30 }, { x: 26, z: -34 },
    { x: 44, z: 16 }, { x: -50, z: 26 }, { x: -8, z: 32 }
  ]
  areas.value.forEach((a,i) => {
    const g = buildArea(i)
    g.position.set(layout[i].x, 0, layout[i].z)
    g.userData.index = i
    scene.add(g); groups.push(g)

    const beam = makeBeam(a.color, 12 + a.power/150, 1, 0.3)
    beam.position.set(layout[i].x, 0, layout[i].z + 18)
    scene.add(beam)

    const label = makeLabel(a.name, `${a.power} kW`, a.color, { width:380, height:120, nameSize:38, valueSize:30 })
    label.position.set(layout[i].x, 30, layout[i].z)
    label.scale.set(17, 5.4, 1)
    scene.add(label)
  })

  // 地面 + 道路
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(220, 160), new THREE.MeshStandardMaterial({ color: 0x4a6b52, roughness:0.95 }))
  ground.rotation.x=-Math.PI/2; ground.receiveShadow=true; scene.add(ground)
  const roadMat = new THREE.MeshStandardMaterial({ color:0x5a6472, roughness:0.9 })
  const r1 = new THREE.Mesh(new THREE.BoxGeometry(200,0.3,10), roadMat); r1.position.set(0,0.15,0); scene.add(r1)
  const r2 = new THREE.Mesh(new THREE.BoxGeometry(10,0.3,140), roadMat); r2.position.set(0,0.15,0); scene.add(r2)

  // AGV 小车沿道路流动
  for (let i=0;i<4;i++) {
    const agv = new THREE.Mesh(new THREE.BoxGeometry(2.4,1.2,1.6), new THREE.MeshStandardMaterial({ color:0xf0a04b, metalness:0.3 }))
    agv.position.y=0.9; scene.add(agv); agvs.push({ mesh:agv, t:i/4, radius: 34+ i*8 })
  }

  // 能量流线
  const p1 = new THREE.Vector3(-50,6,26), mid = new THREE.Vector3(0,14,0), p2 = new THREE.Vector3(44,6,16)
  const flow = makeFlowParticles([p1,mid,p2], 0x5fe0d0, 34, 1.3); scene.add(flow); flows3d.push(flow)

  kit.addHandler(() => {
    flows3d.forEach(f => updateFlow(f, 0.0025))
    agvs.forEach(a => { a.t=(a.t+0.0012)%1; const ang=a.t*Math.PI*2; a.mesh.position.set(Math.cos(ang)*a.radius,0.9,Math.sin(ang)*a.radius); a.mesh.rotation.y=-ang })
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
function select(i){activeIndex.value=i;groups.forEach((g,k)=>g.scale.setScalar(k===i?1.06:1))}
function toggleRoof(){showRoof.value=!showRoof.value;roofs.forEach(r=>r.visible=showRoof.value)}
function reset(){kit.camera.position.set(0,95,150);kit.controls.target.set(0,0,0);kit.controls.update();activeIndex.value=-1;groups.forEach(g=>g.scale.setScalar(1))}

onMounted(()=>setTimeout(initScene,60))
onBeforeUnmount(()=>{if(kit){kit.renderer.domElement.removeEventListener('click',onCanvasClick);kit.destroy()}})
</script>

<style scoped>
.factory{padding:2px}.topbar{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;gap:12px;flex-wrap:wrap}
.title{margin:0 0 3px;font-size:22px;font-weight:800;color:#1f2d3d}.sub{margin:0;font-size:12px;color:#8492a6}
.top-actions{display:flex;gap:8px}.layout{align-items:stretch}
.panel{background:#fff;border-radius:10px;padding:14px 16px;margin-bottom:14px;box-shadow:0 2px 12px rgba(31,45,61,.06)}
.ph{font-size:14px;font-weight:700;color:#2c3e50;margin-bottom:12px}
.area-row{display:flex;align-items:center;gap:8px;padding:7px 8px;border-radius:6px;cursor:pointer;font-size:12px}
.area-row:hover{background:#f2f6fc}.area-row.active{background:#eaf2ff}
.a-dot{width:9px;height:9px;border-radius:50%;flex-shrink:0}.a-name{flex:1;color:#41546d}
.metric{margin-bottom:12px}.metric-top{display:flex;justify-content:space-between;font-size:12px;color:#5b6b80;margin-bottom:5px}.metric-top b{font-variant-numeric:tabular-nums}.metric-top small{font-size:10px;font-weight:500}
.metric-track{height:6px;background:#eef1f5;border-radius:3px;overflow:hidden}.metric-track i{display:block;height:100%;border-radius:3px}
.spark{display:flex;align-items:flex-end;gap:3px;height:80px;padding-top:6px}
.spark-bar{flex:1;background:#4f9de0;border-radius:2px 2px 0 0;min-height:4px}
.spark-x{display:flex;justify-content:space-between;font-size:10px;color:#9aa7b8;margin-top:5px}
.suggest{display:flex;gap:9px;padding:8px 0;border-bottom:1px dashed #e8ecf2}.suggest:last-child{border:none}
.sg-idx{font-size:12px;font-weight:800;color:#f0a04b}.suggest b{font-size:12px;color:#33445c}.suggest p{font-size:11px;color:#8492a6;margin:3px 0 0;line-height:1.5}
.stage{position:relative;height:640px;border-radius:12px;overflow:hidden;background:#0e1a2d;box-shadow:0 2px 16px rgba(31,45,61,.1)}
.scene{width:100%;height:100%}
.stage-hint{position:absolute;left:14px;bottom:14px;background:rgba(10,25,50,.75);color:#cfe0f5;font-size:11px;padding:6px 12px;border-radius:16px;pointer-events:none}
.legend{position:absolute;left:14px;top:14px;display:flex;gap:12px;background:rgba(10,25,50,.7);padding:6px 12px;border-radius:16px}
.legend span{display:flex;align-items:center;gap:4px;font-size:11px;color:#cfe0f5}.legend i{width:8px;height:8px;border-radius:50%}
.float-card{position:absolute;right:14px;top:14px;width:250px;background:rgba(255,255,255,.97);border-radius:10px;padding:12px 14px;box-shadow:0 4px 20px rgba(0,0,0,.2)}
.fc-head{display:flex;align-items:center;gap:6px;margin-bottom:10px}.fc-dot{width:10px;height:10px;border-radius:50%}.fc-head b{font-size:13px;color:#223043;flex:1}
.fc-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.fc-grid>div{display:flex;flex-direction:column}.fc-grid span{font-size:11px;color:#9aa7b8}.fc-grid b{font-size:13px;color:#33445c}
.fc-desc{font-size:11px;color:#7b8a9e;line-height:1.6;margin:10px 0 0;padding-top:8px;border-top:1px dashed #e5e9f0}
@media(max-width:1199px){.stage{height:480px}}
</style>
