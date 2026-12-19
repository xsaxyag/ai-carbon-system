<template>
  <div class="butler-page">
    <!-- 顶部介绍 -->
    <div class="butler-hero">
      <div class="hero-left">
        <div class="hero-badge"><span class="pulse"></span> AI 碳管家 · 智能录入</div>
        <h1>说一句话，就能完成碳数据录入</h1>
        <p>不用再逐个填表。描述你的能耗或上传票据，AI 自动识别排放源、用量和范围，你只需确认。</p>
        <div class="hero-tags">
          <el-tag size="small" effect="dark" :type="status.available ? 'success' : 'info'">
            {{ status.available ? '大模型已接入' : '离线智能引擎' }}
          </el-tag>
          <el-tag size="small" effect="plain" type="info">自动核算</el-tag>
          <el-tag size="small" effect="plain" type="info">无需手填单位</el-tag>
        </div>
      </div>
      <div class="hero-orb">
        <div class="orb-ring"></div>
        <div class="orb-core">碳</div>
      </div>
    </div>

    <el-row :gutter="16" class="butler-grid">
      <!-- 左：对话式录入 -->
      <el-col :xs="24" :md="14">
        <el-card class="panel" shadow="hover">
          <template #header>
            <div class="panel-head">
              <span class="panel-title"><span class="dot dot-purple"></span>智能录入台</span>
              <el-select v-model="companyId" placeholder="选择企业" size="small" style="width:180px" filterable>
                <el-option v-for="c in companies" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </div>
          </template>

          <div class="quick-phrases">
            <span class="quick-label">试试这样说：</span>
            <el-button
              v-for="(p, i) in examplePhrases" :key="i"
              size="small" round class="phrase-btn" @click="usePhrase(p)"
            >{{ p }}</el-button>
          </div>

          <el-input
            v-model="inputText"
            type="textarea"
            :rows="3"
            placeholder="例如：本月用电 3200 度 / 昨天加了 200 升柴油 / 上个月出差坐高铁 800 公里"
            class="entry-input"
            :disabled="parsing"
          />

          <div class="entry-actions">
            <el-button type="primary" :icon="MagicStick" :loading="parsing" @click="doParse">
              智能识别
            </el-button>
            <el-button :icon="Camera" @click="goOcr">拍照识别票据</el-button>
            <el-button text :icon="Delete" @click="inputText=''">清空</el-button>
          </div>

          <!-- 解析结果预览 -->
          <transition name="fade">
            <div v-if="candidate" class="parse-result">
              <div class="result-head">
                <span class="result-title">识别结果</span>
                <el-tag :type="candidate.ready_to_save ? 'success' : 'warning'" size="small">
                  {{ candidate.ready_to_save ? '可直接入库' : '需要补充' }} · 置信度 {{ Math.round((candidate.confidence||0)*100) }}%
                </el-tag>
              </div>
              <el-form label-position="top" class="candidate-form">
                <el-row :gutter="10">
                  <el-col :xs="24" :sm="12">
                    <el-form-item label="排放源">
                      <el-select v-model="candidate.parsed.emission_source" size="small" style="width:100%">
                        <el-option v-for="(label,val) in sourceLabels" :key="val" :label="label" :value="val" />
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col :xs="24" :sm="12">
                    <el-form-item label="排放范围">
                      <el-select v-model="candidate.parsed.scope" size="small" style="width:100%">
                        <el-option label="范围1 直接排放" value="scope1" />
                        <el-option label="范围2 外购能源" value="scope2" />
                        <el-option label="范围3 其他间接" value="scope3" />
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col :xs="24" :sm="12">
                    <el-form-item label="用量">
                      <el-input-number v-model="candidate.parsed.quantity" :min="0" :precision="2" size="small" style="width:100%" />
                    </el-form-item>
                  </el-col>
                  <el-col :xs="24" :sm="12">
                    <el-form-item label="单位">
                      <el-select v-model="candidate.parsed.unit" size="small" style="width:100%" allowcreate filterable>
                        <el-option v-for="u in unitOptions" :key="u" :label="u" :value="u" />
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col :xs="24" :sm="12">
                    <el-form-item label="日期">
                      <el-date-picker v-model="candidate.parsed.record_date" type="date" value-format="YYYY-MM-DD" size="small" style="width:100%" />
                    </el-form-item>
                  </el-col>
                  <el-col :xs="24" :sm="12">
                    <el-form-item label="地区">
                      <el-input v-model="candidate.parsed.region" size="small" />
                    </el-form-item>
                  </el-col>
                </el-row>
                <div v-if="candidate.validation && candidate.validation.errors.length" class="validation-warn">
                  <el-alert type="warning" :closable="false" :title="candidate.validation.errors.join('；')" />
                </div>
                <div class="result-actions">
                  <el-button type="success" :icon="Check" :disabled="!candidate.ready_to_save" :loading="saving" @click="doConfirm">
                    确认入库
                  </el-button>
                  <el-button :icon="EditPen" @click="saveDraft">先存为待确认</el-button>
                </div>
              </el-form>
            </div>
          </transition>
        </el-card>
      </el-col>

      <!-- 右：待确认 + 洞察 -->
      <el-col :xs="24" :md="10">
        <el-card class="panel" shadow="hover">
          <template #header>
            <div class="panel-head">
              <span class="panel-title"><span class="dot dot-amber"></span>待确认记录</span>
              <el-badge :value="drafts.length" :hidden="!drafts.length" />
            </div>
          </template>
          <div v-if="!drafts.length" class="empty-small">
            <el-empty description="暂无待确认记录" :image-size="60" />
          </div>
          <div v-for="d in drafts" :key="d.id" class="draft-item">
            <div class="draft-top">
              <span class="draft-source">{{ sourceLabel(d.source) }}</span>
              <span class="draft-time">{{ shortTime(d.created_at) }}</span>
            </div>
            <div class="draft-text">{{ d.raw_text }}</div>
            <div class="draft-footer">
              <el-tag size="small" type="info">{{ labelOf(d.parsed.emission_source) }}</el-tag>
              <span class="draft-qty">{{ d.parsed.quantity }} {{ d.parsed.unit }}</span>
              <el-button link type="primary" size="small" @click="confirmExisting(d)">入库</el-button>
              <el-button link type="danger" size="small" @click="rejectDraft(d)">忽略</el-button>
            </div>
          </div>
        </el-card>

        <el-card class="panel insight-panel" shadow="hover" style="margin-top:16px">
          <template #header>
            <div class="panel-head">
              <span class="panel-title"><span class="dot dot-green"></span>AI 洞察</span>
              <el-button link size="small" :icon="Refresh" @click="loadInsights(true)">刷新</el-button>
            </div>
          </template>
          <div v-if="!insights.length" class="empty-small">
            <el-empty description="还没有洞察，录入数据后自动生成" :image-size="60" />
          </div>
          <div v-for="ins in insights" :key="ins.id" class="insight-item" :class="'sev-'+ins.severity">
            <div class="insight-icon">{{ insightIcon(ins.severity) }}</div>
            <div class="insight-body">
              <div class="insight-title">{{ ins.title }}</div>
              <div class="insight-detail">{{ ins.detail }}</div>
              <el-button link type="primary" size="small" @click="handleInsightAction(ins)">查看建议 →</el-button>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { MagicStick, Camera, Delete, Check, EditPen, Refresh } from '@element-plus/icons-vue'
import { authFetch } from '../utils/auth'

const router = useRouter()
const API = `${window.location.origin}/api/v1`

const status = ref({ available: false })
const companies = ref([])
const companyId = ref(null)
const inputText = ref('')
const candidate = ref(null)
const parsing = ref(false)
const saving = ref(false)
const drafts = ref([])
const insights = ref([])

const examplePhrases = [
  '本月用电 3200 度',
  '昨天加了 200 升柴油',
  '出差坐高铁 800 公里',
  '本月天然气用了 1500 立方米'
]

const sourceLabels = {
  natural_gas: '天然气', coal: '煤炭', electricity: '外购电力', gasoline: '汽油',
  diesel: '柴油', renewable: '绿电', business_flight_short: '短途航班',
  business_flight_medium: '中途航班', business_flight_long: '长途航班',
  business_train: '火车/高铁', business_car: '公务车', waste_landfill: '废弃物填埋',
  waste_incineration: '废弃物焚烧', waste_composting: '堆肥',
  purchased_office: '办公用品采购', purchased_equipment: '设备采购'
}
const unitOptions = ['kWh', 'm3', 'L', 'kg', 't', 'km', 'CNY', 'GJ']

const labelOf = (v) => sourceLabels[v] || v || '未识别'
const sourceLabel = (s) => ({ text: '文字', ocr: '票据', history: '历史' })[s] || s
const shortTime = (t) => t ? t.slice(5, 16) : ''
const insightIcon = (s) => ({ warning: '⚠️', success: '✅', info: '💡' })[s] || '💡'

function usePhrase(p) { inputText.value = p }

async function fetchJSON(path, opts) {
  const res = await authFetch(API + path, opts)
  return res.json()
}

async function doParse() {
  if (!inputText.value.trim()) { ElMessage.warning('请先输入内容'); return }
  if (!companyId.value) { ElMessage.warning('请先选择企业'); return }
  parsing.value = true
  candidate.value = null
  try {
    const data = await fetchJSON('/butler/parse', {
      method: 'POST',
      body: JSON.stringify({ text: inputText.value, company_id: companyId.value })
    })
    if (data.success) {
      candidate.value = data
      if (data.parsed) candidate.value.parsed = data.parsed
    } else {
      ElMessage.error('识别失败')
    }
  } catch (e) { ElMessage.error('识别失败：' + e.message) }
  finally { parsing.value = false }
}

async function doConfirm() {
  saving.value = true
  try {
    const p = candidate.value.parsed
    const data = await fetchJSON('/butler/confirm', {
      method: 'POST',
      body: JSON.stringify({
        company_id: companyId.value,
        emission_source: p.emission_source, scope: p.scope,
        quantity: p.quantity, unit: p.unit,
        record_date: p.record_date, region: p.region, notes: p.notes
      })
    })
    if (data.success) {
      ElMessage.success(`已入库，排放 ${data.co2_emission} kgCO₂`)
      candidate.value = null
      inputText.value = ''
      loadDrafts(); loadInsights(true)
    } else { ElMessage.error('入库失败') }
  } catch (e) { ElMessage.error('入库失败：' + e.message) }
  finally { saving.value = false }
}

async function saveDraft() {
  try {
    const data = await fetchJSON('/butler/save-candidate', {
      method: 'POST',
      body: JSON.stringify({ text: inputText.value, company_id: companyId.value })
    })
    if (data.success) {
      ElMessage.success('已保存到待确认队列'); candidate.value = null; inputText.value = ''; loadDrafts()
    }
  } catch (e) { ElMessage.error(e.message) }
}

async function confirmExisting(d) {
  try {
    const p = d.parsed
    const data = await fetchJSON('/butler/confirm', {
      method: 'POST',
      body: JSON.stringify({
        draft_id: d.id, company_id: d.company_id || companyId.value,
        emission_source: p.emission_source, scope: p.scope,
        quantity: p.quantity, unit: p.unit,
        record_date: p.record_date, region: p.region, notes: p.notes
      })
    })
    if (data.success) { ElMessage.success('已入库'); loadDrafts(); loadInsights(true) }
  } catch (e) { ElMessage.error(e.message) }
}

async function rejectDraft(d) {
  try {
    await fetchJSON(`/butler/drafts/${d.id}`, { method: 'DELETE' })
    ElMessage.success('已忽略'); loadDrafts()
  } catch (e) { ElMessage.error(e.message) }
}

async function loadDrafts() {
  try {
    const data = await fetchJSON('/butler/drafts')
    if (data.success) drafts.value = data.items
  } catch (e) { /* ignore */ }
}

async function loadInsights(refresh = false) {
  try {
    const q = refresh ? '?refresh=true' : ''
    const data = await fetchJSON('/butler/insights' + q)
    if (data.success) insights.value = data.items
  } catch (e) { /* ignore */ }
}

function handleInsightAction(ins) {
  const routes = {
    open_butler: '', view_analysis: '/optimization', open_optimization: '/optimization',
    view_report: '/report', create_goal: '/workspace'
  }
  const r = routes[ins.action]
  if (r === '') { inputText.value = ''; return }
  if (r) router.push(r)
  else ElMessage.info(ins.detail)
}

function goOcr() { router.push('/ocr') }

onMounted(async () => {
  try {
    const s = await fetchJSON('/butler/status'); if (s.success) status.value = s
    const c = await fetchJSON('/carbon/company/'); if (Array.isArray(c)) companies.value = c
    if (companies.value.length) companyId.value = companies.value[0].id
  } catch (e) { /* ignore */ }
  loadDrafts(); loadInsights()
})
</script>

<style scoped>
.butler-page { padding: 4px; }
.butler-hero {
  background: linear-gradient(120deg, #1e1b4b 0%, #312e81 45%, #0f766e 100%);
  border-radius: 18px; padding: 28px 32px; color: #fff;
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 18px; position: relative; overflow: hidden;
}
.butler-hero::after {
  content: ''; position: absolute; width: 320px; height: 320px; right: -60px; top: -120px;
  background: radial-gradient(circle, rgba(52,211,153,.35), transparent 70%); border-radius: 50%;
}
.hero-left { position: relative; z-index: 2; max-width: 620px; }
.hero-badge { display: inline-flex; align-items: center; gap: 8px; font-size: 12px;
  background: rgba(255,255,255,.14); padding: 5px 12px; border-radius: 20px; margin-bottom: 12px; }
.pulse { width: 8px; height: 8px; background: #34d399; border-radius: 50%; box-shadow: 0 0 0 0 rgba(52,211,153,.7); animation: pulse 2s infinite; }
@keyframes pulse { 70% { box-shadow: 0 0 0 10px rgba(52,211,153,0); } 100% { box-shadow: 0 0 0 0 rgba(52,211,153,0); } }
.hero-left h1 { font-size: 26px; margin: 0 0 8px; font-weight: 700; }
.hero-left p { font-size: 14px; opacity: .85; line-height: 1.6; margin: 0 0 14px; }
.hero-tags { display: flex; gap: 8px; }
.hero-orb { position: relative; width: 120px; height: 120px; display: grid; place-items: center; z-index: 2; }
.orb-core { width: 76px; height: 76px; border-radius: 50%; display: grid; place-items: center;
  font-size: 30px; font-weight: 700; background: linear-gradient(135deg, #34d399, #6ee7b7);
  color: #064e3b; box-shadow: 0 0 40px rgba(52,211,153,.6); }
.orb-ring { position: absolute; width: 110px; height: 110px; border: 2px dashed rgba(167,243,208,.5);
  border-radius: 50%; animation: spin 14s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.panel { border-radius: 14px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; }
.panel-title { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; }
.dot { width: 8px; height: 8px; border-radius: 50%; }
.dot-purple { background: #8b5cf6; } .dot-amber { background: #f59e0b; } .dot-green { background: #10b981; }
.quick-phrases { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
.quick-label { font-size: 13px; color: #909399; }
.phrase-btn { border-color: #d9d0f5; color: #6d28d9; }
.entry-input :deep(textarea) { font-size: 15px; }
.entry-actions { display: flex; gap: 8px; margin-top: 12px; }
.parse-result { margin-top: 18px; padding: 16px; border-radius: 12px;
  background: linear-gradient(135deg, #f5f3ff, #ecfdf5); border: 1px solid #e0e7ff; }
.result-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.result-title { font-weight: 600; font-size: 15px; }
.candidate-form :deep(.el-form-item) { margin-bottom: 8px; }
.result-actions { display: flex; gap: 10px; margin-top: 6px; }
.validation-warn { margin-bottom: 10px; }
.empty-small { padding: 10px 0; }
.draft-item { padding: 12px; border-radius: 10px; background: #f8fafc; margin-bottom: 10px; border-left: 3px solid #f59e0b; }
.draft-top { display: flex; justify-content: space-between; font-size: 12px; color: #94a3b8; }
.draft-text { font-size: 13px; margin: 6px 0; color: #334155; }
.draft-footer { display: flex; align-items: center; gap: 8px; }
.draft-qty { font-size: 13px; font-weight: 600; color: #0f172a; margin-right: auto; }
.insight-item { display: flex; gap: 10px; padding: 10px 0; border-bottom: 1px dashed #eef2f7; }
.insight-item:last-child { border-bottom: none; }
.insight-icon { font-size: 20px; flex-shrink: 0; }
.insight-title { font-weight: 600; font-size: 14px; }
.insight-detail { font-size: 12.5px; color: #64748b; line-height: 1.5; margin: 3px 0; }
.fade-enter-active, .fade-leave-active { transition: opacity .25s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
@media (max-width: 768px) { .hero-orb { display: none; } .hero-left h1 { font-size: 20px; } }
</style>
