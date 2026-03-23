// ==================== 全局状态 ====================
const API_BASE = 'http://localhost:8000';

let allClauses = [];
let categories = [];
let currentCategory = 'all';
let selectedFile = null;
let currentReportData = null;

// ==================== Toast 通知系统 ====================
function showToast(message, type = 'info', duration = 3000) {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease forwards';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// ==================== 进度覆盖层 ====================
function showProgress(text = '加载中...') {
    hideProgress();
    const overlay = document.createElement('div');
    overlay.className = 'progress-overlay';
    overlay.id = 'progress-overlay';
    overlay.innerHTML = `
        <div class="progress-spinner"></div>
        <div class="progress-text">${text}</div>
    `;
    document.body.appendChild(overlay);
}

function hideProgress() {
    const overlay = document.getElementById('progress-overlay');
    if (overlay) overlay.remove();
}

// ==================== 页面切换 ====================
function showPage(page) {
    document.querySelectorAll('.card').forEach(c => c.classList.add('hidden'));
    document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));

    document.getElementById('page-' + page).classList.remove('hidden');
    document.getElementById('nav-' + page).classList.add('active');

    if (page === 'standards') {
        loadClauses();
    } else if (page === 'reports') {
        loadReports();
    }
}

// ==================== 条款数据加载 ====================
async function loadClauses() {
    const container = document.getElementById('clause-list');
    container.innerHTML = `
        <div class="skeleton skeleton-item"></div>
        <div class="skeleton skeleton-item"></div>
        <div class="skeleton skeleton-item"></div>
    `;

    try {
        const [clausesRes, categoriesRes] = await Promise.all([
            fetch(`${API_BASE}/standards`),
            fetch(`${API_BASE}/standards/categories`)
        ]);

        if (!clausesRes.ok) throw new Error('加载条款失败');

        allClauses = await clausesRes.json();

        if (categoriesRes.ok) {
            categories = await categoriesRes.json();
            renderCategoryTabs();
        }

        renderClauses();
    } catch (error) {
        container.innerHTML = `
            <div class="error-msg">
                <strong>加载失败</strong><br>
                ${error.message}<br>
                <small>请确保后端服务已启动 (uvicorn)</small>
            </div>
        `;
        showToast('条款加载失败: ' + error.message, 'error');
    }
}

// ==================== 分类标签渲染 ====================
function renderCategoryTabs() {
    const container = document.getElementById('category-tabs');
    container.innerHTML = '<button class="category-tab active" data-category="all">全部</button>';

    categories.forEach(cat => {
        const btn = document.createElement('button');
        btn.className = 'category-tab';
        btn.dataset.category = cat.id;
        btn.textContent = cat.name;
        btn.onclick = () => selectCategory(cat.id);
        container.appendChild(btn);
    });
}

// ==================== 分类选择 ====================
function selectCategory(categoryId) {
    currentCategory = categoryId;
    document.querySelectorAll('.category-tab').forEach(t => t.classList.remove('active'));
    document.querySelector(`.category-tab[data-category="${categoryId}"]`).classList.add('active');
    renderClauses();
}

// ==================== 条款筛选 ====================
function filterClauses() {
    renderClauses();
}

// ==================== 条款列表渲染 ====================
function renderClauses() {
    const container = document.getElementById('clause-list');
    const searchTerm = document.getElementById('search-input').value.toLowerCase();

    let filtered = allClauses;

    if (currentCategory !== 'all') {
        filtered = filtered.filter(c => c.category === currentCategory);
    }

    if (searchTerm) {
        filtered = filtered.filter(c =>
            c.name.toLowerCase().includes(searchTerm) ||
            c.id.toLowerCase().includes(searchTerm) ||
            (c.keywords && c.keywords.some(k => k.toLowerCase().includes(searchTerm)))
        );
    }

    if (filtered.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">📋</div>未找到匹配的条款</div>';
        return;
    }

    container.innerHTML = filtered.map(clause => `
        <div class="clause-item" onclick="showClauseDetail('${clause.id}')">
            <div class="clause-header">
                <span class="clause-id">${clause.id}</span>
                <span class="clause-level level-${clause.required_level}">要求 ${clause.required_level} 级</span>
            </div>
            <div class="clause-name">${clause.name}</div>
            <div class="clause-keywords">
                ${(clause.keywords || []).map(k => `<span class="keyword-tag">${k}</span>`).join('')}
            </div>
        </div>
    `).join('');
}

// ==================== 条款详情弹窗 ====================
async function showClauseDetail(clauseId) {
    try {
        showProgress('加载条款详情...');
        const res = await fetch(`${API_BASE}/standards/${clauseId}`);
        hideProgress();

        if (!res.ok) throw new Error('加载条款详情失败');

        const clause = await res.json();
        const categoryName = categories.find(c => c.id === clause.category)?.name || clause.category;

        document.getElementById('modal-clause-title').textContent = `${clause.id} - ${clause.name}`;
        document.getElementById('modal-clause-content').innerHTML = `
            <p><strong>类别：</strong>${categoryName}</p>
            <p><strong>要求等级：</strong><span class="clause-level level-${clause.required_level}">${clause.required_level} 级</span></p>
            <p style="margin-top: 12px;"><strong>关键词：</strong></p>
            <div class="clause-keywords">
                ${(clause.keywords || []).map(k => `<span class="keyword-tag">${k}</span>`).join('')}
            </div>
            <p style="margin-top: 16px;"><strong>检查要点：</strong></p>
            <ul class="check-points">
                ${(clause.check_points || []).map(p => `<li>${p}</li>`).join('')}
            </ul>
        `;

        document.getElementById('clause-modal').classList.remove('hidden');
    } catch (error) {
        hideProgress();
        showToast('加载条款详情失败: ' + error.message, 'error');
    }
}

function closeModal() {
    document.getElementById('clause-modal').classList.add('hidden');
}

// 点击弹窗背景关闭
document.getElementById('clause-modal')?.addEventListener('click', function(e) {
    if (e.target === this) closeModal();
});

// ESC 键关闭弹窗
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
});

// ==================== 文件上传处理 ====================
function handleFileSelect(event) {
    const file = event.target.files[0];
    if (file) {
        if (!file.name.endsWith('.csv')) {
            showToast('请上传 CSV 格式文件', 'error');
            return;
        }
        selectedFile = file;
        document.getElementById('file-name').textContent = `已选择: ${file.name}`;
        document.getElementById('analyze-btn').disabled = false;
        showToast('文件已选择: ' + file.name, 'success');
    }
}

// 拖拽上传
const uploadArea = document.getElementById('upload-area');

uploadArea?.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('dragover');
});

uploadArea?.addEventListener('dragleave', () => {
    uploadArea.classList.remove('dragover');
});

uploadArea?.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file) {
        if (!file.name.endsWith('.csv')) {
            showToast('请上传 CSV 格式文件', 'error');
            return;
        }
        selectedFile = file;
        document.getElementById('file-name').textContent = `已选择: ${file.name}`;
        document.getElementById('analyze-btn').disabled = false;
        showToast('文件已选择: ' + file.name, 'success');
    }
});

// ==================== 开始分析 ====================
async function startAnalysis() {
    if (!selectedFile) {
        showToast('请先选择文件', 'error');
        return;
    }

    const btn = document.getElementById('analyze-btn');
    const errorDiv = document.getElementById('analyze-error');
    const successDiv = document.getElementById('analyze-success');

    btn.disabled = true;
    btn.textContent = '分析中...';
    errorDiv.classList.add('hidden');
    successDiv.classList.add('hidden');

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('department', document.getElementById('department-name').value || '科室自评');
    formData.append('use_llm', document.getElementById('use-llm').checked);

    try {
        showProgress('正在进行差距分析...');

        const res = await fetch(`${API_BASE}/analyze`, {
            method: 'POST',
            body: formData
        });

        hideProgress();

        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || '分析失败');
        }

        successDiv.textContent = `分析完成！报告ID: ${data.report_id}，发现 ${data.summary.non_compliant} 条差距`;
        successDiv.classList.remove('hidden');
        showToast('分析完成！发现 ' + data.summary.non_compliant + ' 条差距', 'success');

        // 跳转到报告页面查看
        setTimeout(() => {
            viewReport(data.report_id);
        }, 1500);

    } catch (error) {
        hideProgress();
        errorDiv.textContent = error.message;
        errorDiv.classList.remove('hidden');
        showToast('分析失败: ' + error.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = '开始分析';
    }
}

// ==================== 报告列表加载 ====================
async function loadReports() {
    const container = document.getElementById('report-list');

    container.innerHTML = '<div class="loading">加载中</div>';

    try {
        const res = await fetch(`${API_BASE}/reports?limit=20`);

        if (!res.ok) throw new Error('加载报告失败');

        const reports = await res.json();

        if (reports.length === 0) {
            container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">📊</div>暂无分析报告<br><small>请先进行差距分析</small></div>';
            return;
        }

        container.innerHTML = reports.map(r => {
            const meta = r.metadata || {};
            const rate = meta.compliance_rate || '0%';
            return `
                <div class="gap-item" onclick="viewReport('${r.report_id}')" style="cursor: pointer;">
                    <div class="gap-header">
                        <strong>${r.department}</strong>
                        <span style="color: #999; font-size: 12px;">${new Date(r.created_at).toLocaleString()}</span>
                    </div>
                    <div style="color: #666; font-size: 14px;">
                        达标率: ${rate} | 总条款: ${meta.total_clauses || 0} | 差距: ${meta.non_compliant_count || 0}
                    </div>
                </div>
            `;
        }).join('');

    } catch (error) {
        container.innerHTML = `<div class="error-msg">加载失败: ${error.message}<br><small>请确保后端服务已启动</small></div>`;
        showToast('报告加载失败: ' + error.message, 'error');
    }
}

// ==================== 查看报告详情 ====================
async function viewReport(reportId) {
    const listContainer = document.getElementById('report-container');
    const detailContainer = document.getElementById('report-detail');

    listContainer.classList.add('hidden');
    detailContainer.classList.remove('hidden');

    try {
        showProgress('加载报告详情...');
        const res = await fetch(`${API_BASE}/reports/${reportId}`);
        hideProgress();

        if (!res.ok) throw new Error('加载报告失败');

        const report = await res.json();
        currentReportData = report;
        renderReportDetail(report);

    } catch (error) {
        hideProgress();
        detailContainer.innerHTML = `<div class="error-msg">加载报告失败: ${error.message}</div>`;
        showToast('报告加载失败: ' + error.message, 'error');
    }
}

// ==================== 返回报告列表 ====================
function backToReportList() {
    const listContainer = document.getElementById('report-container');
    const detailContainer = document.getElementById('report-detail');

    listContainer.classList.remove('hidden');
    detailContainer.classList.add('hidden');
    currentReportData = null;
}

// ==================== 报告详情渲染 ====================
function renderReportDetail(report) {
    const meta = report.metadata || {};
    const gaps = report.categorized_gaps || [];
    const categorySum = report.category_summary || {};

    // 渲染摘要
    document.getElementById('report-title').textContent = `${report.department} - 差距分析报告`;
    document.getElementById('report-summary').innerHTML = `
        <div class="summary-card">
            <div class="summary-number">${meta.compliance_rate || '0%'}</div>
            <div class="summary-label">达标率</div>
        </div>
        <div class="summary-card">
            <div class="summary-number">${meta.total_clauses || 0}</div>
            <div class="summary-label">总条款数</div>
        </div>
        <div class="summary-card success">
            <div class="summary-number">${meta.compliant_count || 0}</div>
            <div class="summary-label">达标数</div>
        </div>
        <div class="summary-card severe">
            <div class="summary-number">${meta.non_compliant_count || 0}</div>
            <div class="summary-label">差距数</div>
        </div>
    `;

    // 渲染导出按钮
    let exportActions = document.querySelector('.export-actions');
    if (!exportActions) {
        exportActions = document.createElement('div');
        exportActions.className = 'export-actions';
        const titleEl = document.getElementById('report-title');
        titleEl.parentNode.insertBefore(exportActions, titleEl.nextSibling);
    }
    exportActions.innerHTML = `
        <button class="export-btn" onclick="exportReport('json')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                <polyline points="14 2 14 8 20 8"></polyline>
            </svg>
            导出 JSON
        </button>
        <button class="export-btn" onclick="exportReport('csv')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                <polyline points="14 2 14 8 20 8"></polyline>
                <line x1="16" y1="13" x2="8" y2="13"></line>
                <line x1="16" y1="17" x2="8" y2="17"></line>
            </svg>
            导出 CSV
        </button>
        <button class="export-btn" onclick="exportReport('markdown')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                <polyline points="14 2 14 8 20 8"></polyline>
            </svg>
            导出 Markdown
        </button>
    `;

    // 渲染差距明细
    const gapList = document.getElementById('gap-list');
    if (gaps.length === 0) {
        gapList.innerHTML = '<div class="empty-state"><div class="empty-state-icon">🎉</div>恭喜！暂无差距项</div>';
    } else {
        gapList.innerHTML = gaps.map(gap => `
            <div class="gap-item ${gap.severity === '严重' ? 'severe' : gap.severity === '中等' ? 'moderate' : 'slight'}">
                <div class="gap-header">
                    <div>
                        <strong>${gap.clause_id}</strong> - ${gap.clause_name}
                    </div>
                    <span class="severity-badge severity-${gap.severity === '严重' ? 'severe' : gap.severity === '中等' ? 'moderate' : 'slight'}">
                        ${gap.severity}
                    </span>
                </div>
                <div class="gap-comparison">
                    <span class="gap-level required-level">要求: ${gap.required_level}级</span>
                    <span class="gap-level current-level">当前: ${gap.current_level}级</span>
                    <span>优先级: ${gap.priority_score?.toFixed(1) || '0'}</span>
                </div>
                <p style="color: #666; font-size: 14px; margin: 8px 0;">${gap.gap_description || ''}</p>
                ${gap.detailed_description ? `<p style="color: #444; font-size: 14px; margin: 8px 0;">${gap.detailed_description}</p>` : ''}
                ${gap.repair_steps?.length ? `
                    <p style="margin-top: 8px;"><strong>修复步骤：</strong></p>
                    <ol class="repair-steps">
                        ${gap.repair_steps.map(s => `<li>${s}</li>`).join('')}
                    </ol>
                ` : ''}
            </div>
        `).join('');
    }

    // 渲染分类汇总
    const catSumContainer = document.getElementById('category-summary');
    const catNames = {
        'medical_quality': '医疗质量',
        'nursing_management': '护理管理',
        'infection_control': '院感控制',
        'medical_affairs': '医政管理'
    };

    let catHtml = '';
    for (const [catId, sum] of Object.entries(categorySum)) {
        catHtml += `
            <div style="padding: 12px; border: 1px solid #e8e8e8; border-radius: 8px; margin-bottom: 8px;">
                <strong>${catNames[catId] || catId}</strong>
                <div style="display: flex; gap: 16px; margin-top: 8px; font-size: 14px;">
                    <span>总计: ${sum.total || 0}</span>
                    <span style="color: #389e0d;">达标: ${sum.compliant || 0}</span>
                    <span style="color: #cf1322;">差距: ${sum.non_compliant || 0}</span>
                    ${sum.severe ? `<span style="color: #cf1322;">严重: ${sum.severe}</span>` : ''}
                    ${sum.moderate ? `<span style="color: #d46b08;">中等: ${sum.moderate}</span>` : ''}
                </div>
            </div>
        `;
    }

    catSumContainer.innerHTML = catHtml || '<div class="empty-state">暂无分类数据</div>';
}

// ==================== 报告导出功能 ====================
function exportReport(format) {
    if (!currentReportData) {
        showToast('暂无报告数据可导出', 'error');
        return;
    }

    let content, filename, mimeType;

    const department = currentReportData.department || 'report';
    const timestamp = new Date().toISOString().slice(0, 10);

    if (format === 'json') {
        content = JSON.stringify(currentReportData, null, 2);
        filename = `差距分析报告_${department}_${timestamp}.json`;
        mimeType = 'application/json';
    } else if (format === 'csv') {
        content = generateCSV(currentReportData);
        filename = `差距分析报告_${department}_${timestamp}.csv`;
        mimeType = 'text/csv;charset=utf-8';
    } else if (format === 'markdown') {
        content = generateMarkdown(currentReportData);
        filename = `差距分析报告_${department}_${timestamp}.md`;
        mimeType = 'text/markdown;charset=utf-8';
    }

    downloadFile(content, filename, mimeType);
    showToast(`报告已导出为 ${format.toUpperCase()}`, 'success');
}

function generateCSV(report) {
    const meta = report.metadata || {};
    const gaps = report.categorized_gaps || [];

    const headers = ['条款ID', '条款名称', '要求等级', '当前等级', '严重程度', '优先级', '差距描述', '详细描述', '修复步骤'];
    const rows = gaps.map(gap => [
        gap.clause_id || '',
        `"${(gap.clause_name || '').replace(/"/g, '""')}"`,
        gap.required_level || '',
        gap.current_level || '',
        gap.severity || '',
        gap.priority_score?.toFixed(1) || '0',
        `"${(gap.gap_description || '').replace(/"/g, '""')}"`,
        `"${(gap.detailed_description || '').replace(/"/g, '""')}"`,
        `"${(gap.repair_steps || []).join('; ').replace(/"/g, '""')}"`
    ]);

    return [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
}

function generateMarkdown(report) {
    const meta = report.metadata || {};
    const gaps = report.categorized_gaps || [];
    const categorySum = report.category_summary || {};

    const catNames = {
        'medical_quality': '医疗质量',
        'nursing_management': '护理管理',
        'infection_control': '院感控制',
        'medical_affairs': '医政管理'
    };

    let md = `# ${report.department} - 差距分析报告\n\n`;
    md += `生成时间: ${new Date().toLocaleString()}\n\n`;

    md += `## 摘要统计\n\n`;
    md += `| 指标 | 数值 |\n|------|------|\n`;
    md += `| 达标率 | ${meta.compliance_rate || '0%'} |\n`;
    md += `| 总条款数 | ${meta.total_clauses || 0} |\n`;
    md += `| 达标数 | ${meta.compliant_count || 0} |\n`;
    md += `| 差距数 | ${meta.non_compliant_count || 0} |\n\n`;

    md += `## 差距明细\n\n`;
    md += `| 条款ID | 条款名称 | 要求等级 | 当前等级 | 严重程度 | 优先级 |\n`;
    md += `|--------|----------|----------|----------|----------|--------|\n`;

    gaps.forEach(gap => {
        md += `| ${gap.clause_id || ''} | ${gap.clause_name || ''} | ${gap.required_level || ''}级 | ${gap.current_level || ''}级 | ${gap.severity || ''} | ${gap.priority_score?.toFixed(1) || '0'} |\n`;
    });

    md += `\n## 差距详情\n\n`;

    gaps.forEach((gap, idx) => {
        md += `### ${idx + 1}. ${gap.clause_id} - ${gap.clause_name}\n\n`;
        md += `- **严重程度**: ${gap.severity || ''}\n`;
        md += `- **要求等级**: ${gap.required_level}级\n`;
        md += `- **当前等级**: ${gap.current_level}级\n`;
        md += `- **优先级**: ${gap.priority_score?.toFixed(1) || '0'}\n\n`;
        md += `**差距描述**: ${gap.gap_description || '无'}\n\n`;
        if (gap.detailed_description) {
            md += `**详细描述**: ${gap.detailed_description}\n\n`;
        }
        if (gap.repair_steps?.length) {
            md += `**修复步骤**:\n`;
            gap.repair_steps.forEach((step, i) => {
                md += `${i + 1}. ${step}\n`;
            });
            md += `\n`;
        }
        md += `---\n\n`;
    });

    md += `## 分类汇总\n\n`;
    md += `| 类别 | 总计 | 达标 | 差距 | 严重 | 中等 |\n`;
    md += `|------|------|------|------|------|------|\n`;

    for (const [catId, sum] of Object.entries(categorySum)) {
        md += `| ${catNames[catId] || catId} | ${sum.total || 0} | ${sum.compliant || 0} | ${sum.non_compliant || 0} | ${sum.severe || 0} | ${sum.moderate || 0} |\n`;
    }

    return md;
}

function downloadFile(content, filename, mimeType) {
    const blob = new Blob(['\ufeff' + content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
}

// ==================== 初始化 ====================
document.addEventListener('DOMContentLoaded', () => {
    loadClauses();

    // 添加返回按钮事件
    const backBtn = document.querySelector('.back-btn');
    if (backBtn) {
        backBtn.addEventListener('click', backToReportList);
    }
});
