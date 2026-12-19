<template>
  <div class="workspace">
    <!-- 欢迎区 -->
    <div class="ws-hero">
      <div>
        <div class="ws-greeting">{{ greeting }}，{{ username }} 👋</div>
        <div class="ws-sub">这是你的专属工作台。添加任务、设定目标、摆放常用入口，按你的方式工作。</div>
      </div>
      <div class="ws-date">{{ today }}</div>
    </div>

    <!-- 数据概览卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="6">
        <div class="stat-card stat-green">
          <div class="stat-icon">🌍</div>
          <div class="stat-info"><div class="stat-value">{{ summary ? summary.total.toLocaleString() : '—' }}</div>
            <div class="stat-label">累计排放 (kgCO₂)</div></div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card stat-blue">
          <div class="stat-icon">📋</div>
          <div class="stat-info"><div class="stat-value">{{ stats.task_done }}/{{ stats.task_total }}</div>
            <div class="stat-label">已完成任务</div></div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card stat-purple">
          <div class="stat-icon">🎯</div>
          <div class="stat-info"><div class="stat-value">{{ stats.goal_count }}</div>
            <div class="stat-label">进行中目标</div></div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="6">
        <div class="stat-card stat-amber">
          <div class="stat-icon">💡</div>
          <div class="stat-info"><div class="stat-value">{{ stats.insight_count }}</div>
            <div class="stat-label">AI 建议</div></div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <!-- 左列：任务 + 目标 -->
      <el-col :xs="24" :lg="16">
        <el-card class="ws-card" shadow="hover">
          <template #header>
            <div class="card-head">
              <span class="card-title">✅ 我的任务</span>
              <el-button type="primary" size="small" :icon="Plus" @click="openTaskDialog()">新建任务</el-button>
            </div>
          </template>
          <el-tabs v-model="taskTab">
            <el-tab-pane label="待办" name="todo" />
            <el-tab-pane label="已完成" name="done" />
            <el-tab-pane label="全部" name="all" />
          </el-tabs>
          <div v-if="!filteredTasks.length" class="empty-hint">还没有任务，点击右上角新建一个吧。</div>
          <div v-for="t in filteredTasks" :key="t.id" class="task-row" :class="{ 'task-done': t.status === 'done' }">
            <el-checkbox :model-value="t.status === 'done'" @change="v => toggleTask(t, v)" />
            <div class="task-main">
              <div class="task-title">{{ t.title }}</div>
              <div class="task-meta">
                <el-tag :type="priorityType(t.priority)" size="small" effect="plain">{{ priorityLabel(t.priority) }}</el-tag>
                <span v-if="t.due_date">📅 {{ t.due_date }}</span>
                <span v-if="t.notes" class="task-notes">{{ t.notes }}</span>
              </div>
            </div>
            <el-button link type="danger" size="small" :icon="Delete" @click="deleteTask(t)" />
          </div>
        </el-card>

        <el-card class="ws-card" shadow="hover" style="margin-top:16px">
          <template #header>
            <div class="card-head">
              <span class="card-title">🎯 我的目标</span>
              <el-button type="success" size="small" :icon="Plus" @click="openGoalDialog()">新建目标</el-button>
            </div>
          </template>
          <div v-if="!goals.length" class="empty-hint">设定一个减碳目标，追踪你的每一步进展。</div>
          <div v-for="g in goals" :key="g.id" class="goal-row">
            <div class="goal-head">
              <span class="goal-title">{{ g.title }}</span>
              <el-button link type="danger" size="small" :icon="Delete" @click="deleteGoal(g)" />
            </div>
            <div class="goal-progress">
              <el-progress :percentage="goalPercent(g)" :color="goalColor(g)" :stroke-width="10" />
              <div class="goal-numbers">{{ g.current_value }} / {{ g.target_value }} {{ g.unit }}</div>
            </div>
            <div class="goal-actions">
              <el-button link size="small" type="primary" @click="updateGoalProgress(g)">更新进度</el-button>
              <span v-if="g.deadline" class="goal-deadline">截止 {{ g.deadline }}</span>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- 右列：快捷 + 建议 + 动态 -->
      <el-col :xs="24" :lg="8">
        <el-card class="ws-card" shadow="hover">
          <template #header>
            <div class="card-head">
              <span class="card-title">⚡ 常用入口</span>
              <el-button link size="small" :icon="Plus" @click="openShortcutDialog()">添加</el-button>
            </div>
          </template>
          <div class="shortcut-grid">
            <div v-for="s in shortcuts" :key="s.id" class="shortcut" @click="go(s.route)">
              <div class="shortcut-icon" :style="{ background: s.color + '20', color: s.color }">{{ s.label.slice(0,1) }}</div>
              <span class="shortcut-label">{{ s.label }}</span>
              <el-button link class="shortcut-del" @click.stop="deleteShortcut(s)">×</el-button>
            </div>
          </div>
        </el-card>

        <el-card class="ws-card" shadow="hover" style="margin-top:16px">
          <template #header><span class="card-title">💡 AI 为你建议</span></template>
          <div v-if="!insights.length" class="empty-hint">暂无建议</div>
          <div v-for="i in insights" :key="i.id" class="mini-insight" @click="goInsight(i)">
            <span>{{ i.severity === 'warning' ? '⚠️' : '💡' }}</span> {{ i.title }}
          </div>
        </el-card>

        <el-card class="ws-card" shadow="hover" style="margin-top:16px">
          <template #header><span class="card-title">🕐 最近动态</span></template>
          <el-timeline :reverse="false">
            <el-timeline-item v-for="(a, idx) in activities" :key="idx" :timestamp="a.created_at" placement="top" size="small">
              {{ a.detail || a.action }}
            </el-timeline-item>
          </el-timeline>
          <div v-if="!activities.length" class="empty-hint">开始使用后这里会记录你的操作。</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 任务对话框 -->
    <el-dialog v-model="taskDialog" :title="editingTask ? '编辑任务' : '新建任务'" width="480px">
      <el-form label-position="top">
        <el-form-item label="任务名称"><el-input v-model="taskForm.title" placeholder="例如：核对本月电费单据" /></el-form-item>
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="优先级">
            <el-select v-model="taskForm.priority" style="width:100%">
              <el-option label="高" value="high" /><el-option label="普通" value="normal" /><el-option label="低" value="low" />
            </el-select>
          </el-form-item></el-col>
          <el-col :span="12"><el-form-item label="截止日期">
            <el-date-picker v-model="taskForm.due_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
          </el-form-item></el-col>
        </el-row>
        <el-form-item label="备注"><el-input v-model="taskForm.notes" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="taskDialog=false">取消</el-button>
        <el-button type="primary" @click="saveTask">保存</el-button>
      </template>
    </el-dialog>

    <!-- 目标对话框 -->
    <el-dialog v-model="goalDialog" title="新建目标" width="480px">
      <el-form label-position="top">
        <el-form-item label="目标名称"><el-input v-model="goalForm.title" placeholder="例如：年度减排 10%" /></el-form-item>
        <el-row :gutter="12">
          <el-col :span="8"><el-form-item label="目标值"><el-input-number v-model="goalForm.target_value" :min="0" style="width:100%" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="当前值"><el-input-number v-model="goalForm.current_value" :min="0" style="width:100%" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="单位"><el-input v-model="goalForm.unit" placeholder="% / 吨" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="截止日期"><el-date-picker v-model="goalForm.deadline" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="goalDialog=false">取消</el-button>
        <el-button type="primary" @click="saveGoal">保存</el-button>
      </template>
    </el-dialog>

    <!-- 快捷方式对话框 -->
    <el-dialog v-model="shortcutDialog" title="添加常用入口" width="440px">
      <el-form label-position="top">
        <el-form-item label="名称"><el-input v-model="shortcutForm.label" placeholder="例如：碳资产管理" /></el-form-item>
        <el-form-item label="跳转页面">
          <el-select v-model="shortcutForm.route" style="width:100%" filterable>
            <el-option v-for="r in routes" :key="r.path" :label="r.label" :value="r.path" />
          </el-select>
        </el-form-item>
        <el-form-item label="颜色">
          <el-radio-group v-model="shortcutForm.color">
            <el-radio-button v-for="c in colors" :key="c" :value="c">
              <span class="color-dot" :style="{ background: c }"></span>
            </el-radio-button>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="shortcutDialog=false">取消</el-button>
        <el-button type="primary" @click="saveShortcut">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Delete } from '@element-plus/icons-vue'
import { authFetch, getUser } from '../utils/auth'

const router = useRouter()
const API = `${window.location.origin}/api/v1`

const stats = ref({ task_total: 0, task_done: 0, goal_count: 0, insight_count: 0 })
const tasks = ref([])
const goals = ref([])
const shortcuts = ref([])
const insights = ref([])
const activities = ref([])
const summary = ref(null)
const taskTab = ref('todo')

const user = getUser()
const username = computed(() => user?.username || '朋友')
const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 6 ? '夜深了' : h < 11 ? '早上好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好'
})
const today = computed(() => new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' }))

const routes = [
  { path: '/dashboard', label: '数据总览' }, { path: '/carbon', label: '碳数据录入' },
  { path: '/ai-butler', label: 'AI 碳管家' }, { path: '/ocr', label: '票据识别' },
  { path: '/report', label: '碳排报告' }, { path: '/optimization', label: '降碳优化' },
  { path: '/carbon-asset', label: '碳资产' }, { path: '/wizard', label: '智能填报' },
  { path: '/3d-dashboard', label: '碳全景3D' }, { path: '/backup', label: '数据备份' }
]
const colors = ['#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444', '#06b6d4']

const filteredTasks = computed(() => {
  if (taskTab.value === 'all') return tasks.value
  return tasks.value.filter(t => taskTab.value === 'done' ? t.status === 'done' : t.status !== 'done')
})

const priorityType = (p) => ({ high: 'danger', normal: 'primary', low: 'info' })[p] || 'info'
const priorityLabel = (p) => ({ high: '高', normal: '普通', low: '低' })[p] || p
const goalPercent = (g) => g.target_value > 0 ? Math.min(100, Math.round(g.current_value / g.target_value * 100)) : 0
const goalColor = (g) => goalPercent(g) >= 100 ? '#10b981' : goalPercent(g) >= 60 ? '#3b82f6' : '#f59e0b'

async function fetchJSON(path, opts) {
  const res = await authFetch(API + path, opts)
  return res.json()
}

async function loadOverview() {
  try {
    const data = await fetchJSON('/workspace/overview')
    if (data.success) {
      stats.value = data.stats || stats.value
      tasks.value = data.tasks || []
      goals.value = data.goals || []
      shortcuts.value = data.shortcuts || []
      insights.value = data.insights || []
      activities.value = data.activities || []
      summary.value = data.carbon_summary
    }
  } catch (e) { ElMessage.error('加载工作台失败：' + e.message) }
}

// ---- 任务 ----
const taskDialog = ref(false)
const editingTask = ref(null)
const taskForm = ref({ title: '', priority: 'normal', due_date: null, notes: '' })
function openTaskDialog(t = null) {
  editingTask.value = t
  taskForm.value = t ? { title: t.title, priority: t.priority, due_date: t.due_date, notes: t.notes } : { title: '', priority: 'normal', due_date: null, notes: '' }
  taskDialog.value = true
}
async function saveTask() {
  if (!taskForm.value.title.trim()) { ElMessage.warning('请输入任务名称'); return }
  const t = editingTask.value
  const body = {
    title: taskForm.value.title, priority: taskForm.value.priority,
    due_date: taskForm.value.due_date, notes: taskForm.value.notes
  }
  try {
    if (t) await fetchJSON(`/workspace/tasks/${t.id}`, { method: 'PUT', body: JSON.stringify(body) })
    else await fetchJSON('/workspace/tasks', { method: 'POST', body: JSON.stringify(body) })
    ElMessage.success('已保存'); taskDialog.value = false; loadOverview()
  } catch (e) { ElMessage.error(e.message) }
}
async function toggleTask(t, checked) {
  try {
    await fetchJSON(`/workspace/tasks/${t.id}`, { method: 'PUT', body: JSON.stringify({ status: checked ? 'done' : 'todo' }) })
    loadOverview()
  } catch (e) { ElMessage.error(e.message) }
}
async function deleteTask(t) {
  try {
    await ElMessageBox.confirm(`删除任务「${t.title}」？`, '提示', { type: 'warning' })
    await fetchJSON(`/workspace/tasks/${t.id}`, { method: 'DELETE' })
    ElMessage.success('已删除'); loadOverview()
  } catch (e) { if (e !== 'cancel') ElMessage.error(e.message) }
}

// ---- 目标 ----
const goalDialog = ref(false)
const goalForm = ref({ title: '', target_value: 0, current_value: 0, unit: '', deadline: null })
function openGoalDialog() {
  goalForm.value = { title: '', target_value: 0, current_value: 0, unit: '', deadline: null }
  goalDialog.value = true
}
async function saveGoal() {
  if (!goalForm.value.title.trim()) { ElMessage.warning('请输入目标名称'); return }
  try {
    await fetchJSON('/workspace/goals', { method: 'POST', body: JSON.stringify(goalForm.value) })
    ElMessage.success('目标已创建'); goalDialog.value = false; loadOverview()
  } catch (e) { ElMessage.error(e.message) }
}
async function updateGoalProgress(g) {
  try {
    const { value } = await ElMessageBox.prompt('输入当前进度值', '更新进度', {
      inputValue: String(g.current_value), inputPattern: /^\d+(\.\d+)?$/, inputErrorMessage: '请输入数字'
    })
    await fetchJSON(`/workspace/goals/${g.id}`, { method: 'PUT', body: JSON.stringify({ current_value: Number(value) }) })
    ElMessage.success('进度已更新'); loadOverview()
  } catch (e) { if (e !== 'cancel') ElMessage.error(e.message) }
}
async function deleteGoal(g) {
  try {
    await ElMessageBox.confirm(`删除目标「${g.title}」？`, '提示', { type: 'warning' })
    await fetchJSON(`/workspace/goals/${g.id}`, { method: 'DELETE' })
    ElMessage.success('已删除'); loadOverview()
  } catch (e) { if (e !== 'cancel') ElMessage.error(e.message) }
}

// ---- 快捷方式 ----
const shortcutDialog = ref(false)
const shortcutForm = ref({ label: '', route: '/dashboard', color: '#3b82f6' })
function openShortcutDialog() {
  shortcutForm.value = { label: '', route: '/dashboard', color: '#3b82f6' }
  shortcutDialog.value = true
}
async function saveShortcut() {
  if (!shortcutForm.value.label.trim()) { ElMessage.warning('请输入名称'); return }
  try {
    await fetchJSON('/workspace/shortcuts', { method: 'POST', body: JSON.stringify(shortcutForm.value) })
    ElMessage.success('已添加'); shortcutDialog.value = false; loadOverview()
  } catch (e) { ElMessage.error(e.message) }
}
async function deleteShortcut(s) {
  try {
    await fetchJSON(`/workspace/shortcuts/${s.id}`, { method: 'DELETE' })
    ElMessage.success('已移除'); loadOverview()
  } catch (e) { ElMessage.error(e.message) }
}

function go(route) { if (route) router.push(route) }
function goInsight(i) {
  const map = { open_butler: '/ai-butler', view_analysis: '/optimization', open_optimization: '/optimization', view_report: '/report', create_goal: '' }
  const r = map[i.action]
  if (r) router.push(r)
}

onMounted(loadOverview)
</script>

<style scoped>
.workspace { padding: 4px; }
.ws-hero {
  background: linear-gradient(110deg, #ecfdf5, #f5f3ff 60%, #eff6ff);
  border: 1px solid #e0e7ff; border-radius: 16px; padding: 22px 26px;
  display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px;
}
.ws-greeting { font-size: 22px; font-weight: 700; color: #1e293b; }
.ws-sub { font-size: 13px; color: #64748b; margin-top: 6px; }
.ws-date { font-size: 13px; color: #94a3b8; white-space: nowrap; }
.stat-row { margin-bottom: 4px; }
.stat-card { display: flex; align-items: center; gap: 14px; padding: 18px; border-radius: 14px;
  color: #fff; margin-bottom: 16px; box-shadow: 0 6px 18px rgba(0,0,0,.08); }
.stat-green { background: linear-gradient(135deg, #059669, #34d399); }
.stat-blue { background: linear-gradient(135deg, #2563eb, #60a5fa); }
.stat-purple { background: linear-gradient(135deg, #7c3aed, #a78bfa); }
.stat-amber { background: linear-gradient(135deg, #d97706, #fbbf24); }
.stat-icon { font-size: 30px; opacity: .9; }
.stat-value { font-size: 24px; font-weight: 700; line-height: 1.1; }
.stat-label { font-size: 12px; opacity: .9; margin-top: 4px; }
.ws-card { border-radius: 14px; }
.card-head { display: flex; justify-content: space-between; align-items: center; }
.card-title { font-weight: 600; font-size: 15px; }
.empty-hint { color: #94a3b8; font-size: 13px; padding: 14px 4px; text-align: center; }
.task-row { display: flex; align-items: center; gap: 12px; padding: 10px 4px; border-bottom: 1px solid #f1f5f9; }
.task-row:last-child { border-bottom: none; }
.task-main { flex: 1; min-width: 0; }
.task-title { font-weight: 500; color: #1e293b; }
.task-done .task-title { text-decoration: line-through; color: #94a3b8; }
.task-meta { display: flex; gap: 10px; align-items: center; margin-top: 4px; font-size: 12px; color: #94a3b8; }
.task-notes { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 260px; }
.goal-row { padding: 12px 4px; border-bottom: 1px solid #f1f5f9; }
.goal-head { display: flex; justify-content: space-between; align-items: center; }
.goal-title { font-weight: 600; color: #1e293b; }
.goal-progress { display: flex; align-items: center; gap: 12px; margin-top: 8px; }
.goal-progress :deep(.el-progress) { flex: 1; }
.goal-numbers { font-size: 12px; color: #64748b; white-space: nowrap; }
.goal-actions { display: flex; justify-content: space-between; align-items: center; margin-top: 4px; }
.goal-deadline { font-size: 12px; color: #94a3b8; }
.shortcut-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.shortcut { position: relative; display: flex; flex-direction: column; align-items: center; gap: 6px;
  padding: 12px 4px; border-radius: 10px; cursor: pointer; transition: transform .15s, background .15s; }
.shortcut:hover { transform: translateY(-3px); background: #f8fafc; }
.shortcut-icon { width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center;
  font-size: 18px; font-weight: 700; }
.shortcut-label { font-size: 12px; color: #475569; text-align: center; }
.shortcut-del { position: absolute; top: 2px; right: 2px; font-size: 16px; color: #cbd5e1; }
.mini-insight { font-size: 13px; padding: 8px 6px; cursor: pointer; border-radius: 8px; color: #475569; }
.mini-insight:hover { background: #f8fafc; }
.color-dot { display: inline-block; width: 18px; height: 18px; border-radius: 50%; }
@media (max-width: 768px) { .ws-date { display: none; } .shortcut-grid { grid-template-columns: repeat(4, 1fr); } }
</style>
