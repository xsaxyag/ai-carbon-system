/**
 * 具象 3D 场景工具库
 * 统一封装场景初始化、中文标签、光柱、流线粒子、地面网格等能力，
 * 供碳全景 / 碳足迹 / 数字孪生工厂 / 供应链图谱 / 源网荷储页面复用。
 */
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

/** 创建场景骨架（scene/camera/renderer/controls + 灯光 + 动画循环） */
export function createSceneKit(container, options = {}) {
  const {
    background = 0x0f1830,
    cameraPos = [110, 90, 130],
    target = [0, 4, 0],
    minDistance = 40,
    maxDistance = 420,
    fov = 45
  } = options

  const w = Math.max(container.clientWidth, 1)
  const h = Math.max(container.clientHeight, 1)

  const scene = new THREE.Scene()
  scene.background = new THREE.Color(background)
  scene.fog = new THREE.Fog(background, 260, 520)

  const camera = new THREE.PerspectiveCamera(fov, w / h, 0.1, 2000)
  camera.position.set(...cameraPos)
  camera.lookAt(...target)

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' })
  renderer.setSize(w, h)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  container.appendChild(renderer.domElement)

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.06
  controls.minDistance = minDistance
  controls.maxDistance = maxDistance
  controls.maxPolarAngle = Math.PI / 2.12
  controls.target.set(...target)

  // 灯光
  const ambient = new THREE.AmbientLight(0xffffff, 1.35)
  scene.add(ambient)
  const key = new THREE.DirectionalLight(0xfff4e6, 2.0)
  key.position.set(90, 150, 80)
  key.castShadow = true
  key.shadow.mapSize.set(2048, 2048)
  key.shadow.camera.left = -200; key.shadow.camera.right = 200
  key.shadow.camera.top = 200; key.shadow.camera.bottom = -200
  scene.add(key)
  const fill = new THREE.DirectionalLight(0x9fc4ff, 0.55)
  fill.position.set(-90, 70, -70)
  scene.add(fill)

  const handlers = []
  let animId = null
  let destroyed = false

  function animate() {
    if (destroyed) return
    animId = requestAnimationFrame(animate)
    controls.update()
    handlers.forEach(fn => fn())
    renderer.render(scene, camera)
  }

  const resizeObs = new ResizeObserver(() => {
    const nw = Math.max(container.clientWidth, 1)
    const nh = Math.max(container.clientHeight, 1)
    camera.aspect = nw / nh
    camera.updateProjectionMatrix()
    renderer.setSize(nw, nh)
  })
  resizeObs.observe(container)

  animate()

  return {
    scene, camera, renderer, controls,
    addHandler: (fn) => handlers.push(fn),
    resize: () => resizeObs,
    destroy: () => {
      destroyed = true
      cancelAnimationFrame(animId)
      resizeObs.disconnect()
      renderer.dispose()
      scene.traverse(o => {
        if (o.geometry) o.geometry.dispose()
        if (o.material) {
          const ms = Array.isArray(o.material) ? o.material : [o.material]
          ms.forEach(m => { m.map?.dispose(); m.dispose() })
        }
      })
    }
  }
}

/** 圆角矩形路径 */
export function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath()
  ctx.moveTo(x + r, y)
  ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r)
  ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h)
  ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r)
  ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y)
  ctx.closePath()
}

/** 中文悬浮标签（Sprite，永远面向相机） */
export function makeLabel(name, value, color = '#4dd4c0', opts = {}) {
  const { width = 440, height = 150, nameSize = 42, valueSize = 36 } = opts
  const c = document.createElement('canvas')
  c.width = width; c.height = height
  const ctx = c.getContext('2d')
  ctx.fillStyle = 'rgba(12, 24, 44, 0.92)'
  roundRect(ctx, 6, 6, width - 12, height - 12, 16); ctx.fill()
  ctx.strokeStyle = color; ctx.lineWidth = 4
  roundRect(ctx, 6, 6, width - 12, height - 12, 16); ctx.stroke()
  ctx.font = `bold ${nameSize}px "Microsoft YaHei", sans-serif`
  ctx.fillStyle = '#ffffff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
  ctx.fillText(name, width / 2, value ? height * 0.36 : height / 2)
  if (value) {
    ctx.font = `bold ${valueSize}px "Microsoft YaHei", sans-serif`
    ctx.fillStyle = color
    ctx.fillText(value, width / 2, height * 0.72)
  }
  const tex = new THREE.CanvasTexture(c)
  tex.minFilter = THREE.LinearFilter
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }))
  sprite.scale.set(width / 15, height / 15, 1)
  return sprite
}

/** 更新标签文本（重绘纹理） */
export function updateLabel(sprite, name, value, color = '#4dd4c0') {
  if (!sprite?.material?.map?.image) return
  const c = sprite.material.map.image
  const ctx = c.getContext('2d')
  const w = c.width, h = c.height
  ctx.clearRect(0, 0, w, h)
  ctx.fillStyle = 'rgba(12, 24, 44, 0.92)'
  roundRect(ctx, 6, 6, w - 12, h - 12, 16); ctx.fill()
  ctx.strokeStyle = color; ctx.lineWidth = 4
  roundRect(ctx, 6, 6, w - 12, h - 12, 16); ctx.stroke()
  ctx.font = 'bold 42px "Microsoft YaHei", sans-serif'
  ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
  ctx.fillText(name, w / 2, value ? h * 0.36 : h / 2)
  if (value) {
    ctx.font = 'bold 36px "Microsoft YaHei", sans-serif'
    ctx.fillStyle = color
    ctx.fillText(value, w / 2, h * 0.72)
  }
  sprite.material.map.needsUpdate = true
}

/** 排放光柱（半透明发光圆柱） */
export function makeBeam(color, height, radius = 1.1, opacity = 0.32) {
  const beam = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, 1, 12, 1, true),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity, side: THREE.DoubleSide, depthWrite: false })
  )
  beam.scale.y = height
  beam.position.y = height / 2
  return beam
}

/** 地面网格（科技感） */
export function makeGroundGrid(size = 320, color = 0x1c3a5e, opacity = 0.5) {
  const g = new THREE.GridHelper(size, 40, color, color)
  g.material.transparent = true
  g.material.opacity = opacity
  return g
}

/** 沿路径流动的粒子（贝塞尔曲线） */
export function makeFlowParticles(points, color = 0x4dd4c0, count = 40, size = 1.4) {
  const curve = new THREE.CatmullRomCurve3(points)
  const geo = new THREE.BufferGeometry()
  const pos = new Float32Array(count * 3)
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  const mat = new THREE.PointsMaterial({ color, size, transparent: true, opacity: 0.9, depthWrite: false })
  const particles = new THREE.Points(geo, mat)
  particles.userData = { curve, count, t: 0 }
  return particles
}

/** 更新流线粒子位置 */
export function updateFlow(particles, speed = 0.003) {
  const { curve, count } = particles.userData
  particles.userData.t = (particles.userData.t + speed) % 1
  const arr = particles.geometry.attributes.position.array
  for (let i = 0; i < count; i++) {
    const t = (particles.userData.t + i / count) % 1
    const p = curve.getPoint(t)
    arr[i * 3] = p.x; arr[i * 3 + 1] = p.y; arr[i * 3 + 2] = p.z
  }
  particles.geometry.attributes.position.needsUpdate = true
}

/** 建筑通用构件：带窗户的楼体 */
export function makeBuilding(w, h, d, bodyColor = 0xd9dee6, windowColor = 0x4a90d9, rows = 3, cols = 4) {
  const g = new THREE.Group()
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(w, h, d),
    new THREE.MeshStandardMaterial({ color: bodyColor, roughness: 0.75, metalness: 0.1 })
  )
  body.position.y = h / 2
  body.castShadow = true; body.receiveShadow = true
  g.add(body)
  const winMat = new THREE.MeshStandardMaterial({ color: windowColor, emissive: windowColor, emissiveIntensity: 0.25, roughness: 0.3, metalness: 0.3 })
  for (let r = 0; r < rows; r++) {
    for (let col = 0; col < cols; col++) {
      const win = new THREE.Mesh(new THREE.BoxGeometry(w / (cols * 2), h / (rows * 2.6), 0.3), winMat)
      win.position.set(-w / 2 + (col + 0.5) * (w / cols), h / 2 + (r - (rows - 1) / 2) * (h / rows), d / 2 + 0.16)
      g.add(win)
    }
  }
  return g
}

export default {
  createSceneKit, makeLabel, updateLabel, makeBeam, makeGroundGrid,
  makeFlowParticles, updateFlow, makeBuilding, roundRect
}
