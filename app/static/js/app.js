const API_BASE = '/api';
let currentPage = 'overview';
let cache = {};

async function apiCall(url, method = 'GET', data = null) {
    const options = { method, headers: { 'Content-Type': 'application/json' } };
    if (data) options.body = JSON.stringify(data);
    try {
        const res = await fetch(API_BASE + url, options);
        if (!res.ok) {
            const err = await res.json().catch(() => ({ detail: '请求失败' }));
            alert(err.detail || '操作失败');
            return null;
        }
        return await res.json().catch(() => ({}));
    } catch (e) {
        alert('网络错误，请检查后端服务是否启动');
        return null;
    }
}

function getStatusClass(status) {
    const map = {
        '正常': 'status-normal', '检修中': 'status-maintenance',
        '停用': 'status-stopped', '已报废': 'status-scrapped',
        '待确认': 'status-pending', '已完成': 'status-completed',
        '已取消': 'status-scrapped'
    };
    return map[status] || '';
}

function getPriorityClass(p) {
    return p === '紧急' ? 'priority-high' : p === '高' ? 'priority-high' :
           p === '中' ? 'priority-medium' : 'priority-low';
}

function formatDate(d) {
    if (!d) return '-';
    return d.split('T')[0];
}

function formatMoney(v) {
    if (v === null || v === undefined) return '-';
    return '¥' + Number(v).toFixed(2);
}

function openModal(title, bodyHtml, footerHtml) {
    document.getElementById('modalTitle').textContent = title;
    document.getElementById('modalBody').innerHTML = bodyHtml;
    document.getElementById('modalFooter').innerHTML = footerHtml;
    document.getElementById('modal').classList.add('active');
}

function closeModal() {
    document.getElementById('modal').classList.remove('active');
}

document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', () => {
        document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
        item.classList.add('active');
        currentPage = item.dataset.page;
        renderPage();
    });
});

async function renderPage() {
    const main = document.getElementById('mainContent');
    const renderFuncs = {
        overview: renderOverview,
        points: renderPoints,
        equipments: renderEquipments,
        history: renderHistoryList,
        maintenance: renderMaintenance,
        transfers: renderTransfers,
        dispatch: renderDispatch,
        providers: renderProviders,
        reports: renderReports,
        alerts: renderAlerts,
        statistics: renderStatistics,
        export: renderExportPage
    };
    main.innerHTML = '<div style="text-align:center;padding:40px;">加载中...</div>';
    if (renderFuncs[currentPage]) {
        await renderFuncs[currentPage]();
    }
}

async function renderOverview() {
    const main = document.getElementById('mainContent');
    const overview = await apiCall('/statistics/overview');
    const lifecycle = await apiCall('/statistics/equipment-lifecycle');
    const cost = await apiCall('/statistics/maintenance-cost');
    const transfer = await apiCall('/statistics/transfer-stats');

    if (!overview) {
        main.innerHTML = '<div class="alert alert-danger">数据加载失败，请确保后端服务已启动</div>';
        return;
    }

    main.innerHTML = `
        <div class="page-title">📊 全市总览</div>
        <div class="stats-grid">
            <div class="stat-card"><div class="label">烘干点总数</div><div class="value">${overview.total_points}</div></div>
            <div class="stat-card"><div class="label">设备总数</div><div class="value">${overview.total_equipments}</div>
                <div class="trend">在用 ${lifecycle?.active_count || 0} | 已报废 ${lifecycle?.scrapped_count || 0}</div></div>
            <div class="stat-card"><div class="label">额定日烘干能力</div><div class="value">${overview.total_rated_daily_capacity_ton} 吨</div></div>
            <div class="stat-card"><div class="label">设备完好率</div><div class="value">${overview.equipment_integrity_rate_percent}%</div></div>
            <div class="stat-card"><div class="label">利用率</div><div class="value">${overview.utilization_rate_percent}%</div></div>
            <div class="stat-card"><div class="label">累计维护成本</div><div class="value" style="color:#e6a23c;">${formatMoney(cost?.total_maintenance_cost || 0)}</div></div>
            <div class="stat-card"><div class="label">累计调拨次数</div><div class="value">${transfer?.completed || 0}</div></div>
        </div>

        <div class="page-title" style="margin-top:20px;">🔔 成本预警设备</div>
        <div id="costWarningList"></div>

        <div class="page-title" style="margin-top:20px;">📋 近期调拨</div>
        <div id="recentTransfers"></div>
    `;

    const costSummary = await apiCall('/maintenance/cost/summary');
    if (costSummary) {
        const warnings = costSummary.filter(x => x.exceeds_threshold).slice(0, 5);
        document.getElementById('costWarningList').innerHTML = warnings.length ? `
            <table>
                <tr><th>设备ID</th><th>资产编号</th><th>型号</th><th>累计成本</th><th>阈值</th><th>建议</th></tr>
                ${warnings.map(w => `
                <tr>
                    <td>${w.equipment_id}</td>
                    <td>${w.asset_no || '-'}</td>
                    <td>${w.equipment_model}</td>
                    <td style="color:#f56c6c;">${formatMoney(w.total_cost)}</td>
                    <td>${formatMoney(w.threshold)}</td>
                    <td>${w.suggestion}</td>
                </tr>`).join('')}
            </table>
        ` : '<div class="empty">暂无超成本预警设备</div>';
    }

    const recentTransfers = await apiCall('/transfers?limit=5');
    if (recentTransfers) {
        document.getElementById('recentTransfers').innerHTML = recentTransfers.length ? `
            <table>
                <tr><th>设备</th><th>调出</th><th>调入</th><th>日期</th><th>状态</th></tr>
                ${recentTransfers.map(t => `
                <tr>
                    <td>${t.equipment_model}</td>
                    <td>${t.from_point_name}</td>
                    <td>${t.to_point_name}</td>
                    <td>${formatDate(t.transfer_date)}</td>
                    <td><span class="status-badge ${getStatusClass(t.status)}">${t.status}</span></td>
                </tr>`).join('')}
            </table>
        ` : '<div class="empty">暂无调拨记录</div>';
    }
}

async function renderPoints() {
    const main = document.getElementById('mainContent');
    const points = await apiCall('/points');
    if (!points) return;

    main.innerHTML = `
        <div class="page-title">🏭 烘干点管理</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="showPointForm()">+ 新增烘干点</button>
            <select id="filterTownship" onchange="filterPoints()">
                <option value="">全部乡镇</option>
                ${[...new Set(points.map(p => p.township))].map(t => `<option value="${t}">${t}</option>`).join('')}
            </select>
            <select id="filterIdle" onchange="filterPoints()">
                <option value="">全部状态</option>
                <option value="false">正常运营</option>
                <option value="true">已停用</option>
            </select>
        </div>
        <table>
            <tr><th>ID</th><th>名称</th><th>乡镇</th><th>主体类型</th><th>主体名称</th><th>占地(亩)</th><th>仓容(吨)</th><th>状态</th><th>操作</th></tr>
            <tbody id="pointsTableBody">
                ${renderPointsRows(points)}
            </tbody>
        </table>
    `;
    cache.points = points;
}

function renderPointsRows(points) {
    return points.map(p => `
        <tr>
            <td>${p.id}</td>
            <td>${p.name}</td>
            <td>${p.township}</td>
            <td>${p.entity_type}</td>
            <td>${p.entity_name}</td>
            <td>${p.area_mu}</td>
            <td>${p.storage_capacity_ton}</td>
            <td><span class="status-badge ${p.idle_flag ? 'status-stopped' : 'status-normal'}">${p.idle_flag ? '已停用' : '正常'}</span></td>
            <td class="action-btns">
                <button class="btn btn-default btn-sm" onclick="showPointForm(${p.id})">编辑</button>
                <button class="btn btn-danger btn-sm" onclick="deletePoint(${p.id})">删除</button>
            </td>
        </tr>
    `).join('');
}

async function filterPoints() {
    const township = document.getElementById('filterTownship').value;
    const idle = document.getElementById('filterIdle').value;
    let url = '/points?';
    if (township) url += `township=${encodeURIComponent(township)}&`;
    if (idle) url += `idle_flag=${idle}`;
    const points = await apiCall(url);
    if (points) {
        document.getElementById('pointsTableBody').innerHTML = renderPointsRows(points);
    }
}

async function showPointForm(id = null) {
    let data = {};
    if (id) {
        data = await apiCall(`/points/${id}`);
        if (!data) return;
    }
    openModal(id ? '编辑烘干点' : '新增烘干点', `
        <div class="form-row">
            <div class="form-group"><label>名称</label><input id="f_name" value="${data.name || ''}"></div>
            <div class="form-group"><label>乡镇</label><input id="f_township" value="${data.township || ''}"></div>
        </div>
        <div class="form-row">
            <div class="form-group">
                <label>主体类型</label>
                <select id="f_entity_type">
                    <option value="合作社" ${data.entity_type === '合作社' ? 'selected' : ''}>合作社</option>
                    <option value="种粮大户" ${data.entity_type === '种粮大户' ? 'selected' : ''}>种粮大户</option>
                    <option value="企业" ${data.entity_type === '企业' ? 'selected' : ''}>企业</option>
                </select>
            </div>
            <div class="form-group"><label>主体名称</label><input id="f_entity_name" value="${data.entity_name || ''}"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>占地(亩)</label><input type="number" id="f_area_mu" value="${data.area_mu || 0}" min="0" step="0.1"></div>
            <div class="form-group"><label>仓容(吨)</label><input type="number" id="f_storage_capacity_ton" value="${data.storage_capacity_ton || 0}" min="0" step="0.1"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>投用日期</label><input type="date" id="f_commissioning_date" value="${data.commissioning_date || ''}"></div>
            <div class="form-group">
                <label>停用标记</label>
                <select id="f_idle_flag">
                    <option value="false" ${!data.idle_flag ? 'selected' : ''}>否</option>
                    <option value="true" ${data.idle_flag ? 'selected' : ''}>是</option>
                </select>
            </div>
        </div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="savePoint(${id})">保存</button>
    `);
}

async function savePoint(id) {
    const data = {
        name: document.getElementById('f_name').value,
        township: document.getElementById('f_township').value,
        entity_type: document.getElementById('f_entity_type').value,
        entity_name: document.getElementById('f_entity_name').value,
        area_mu: parseFloat(document.getElementById('f_area_mu').value),
        storage_capacity_ton: parseFloat(document.getElementById('f_storage_capacity_ton').value),
        commissioning_date: document.getElementById('f_commissioning_date').value || null,
        idle_flag: document.getElementById('f_idle_flag').value === 'true'
    };
    const result = id ? await apiCall(`/points/${id}`, 'PUT', data) : await apiCall('/points', 'POST', data);
    if (result) {
        closeModal();
        renderPage();
    }
}

async function deletePoint(id) {
    if (!confirm('确定删除该烘干点吗？')) return;
    const result = await apiCall(`/points/${id}`, 'DELETE');
    if (result) renderPage();
}

async function renderEquipments() {
    const main = document.getElementById('mainContent');
    const equipments = await apiCall('/equipments');
    const points = await apiCall('/points');
    if (!equipments || !points) return;

    const pointMap = {};
    points.forEach(p => pointMap[p.id] = p);

    main.innerHTML = `
        <div class="page-title">🔧 设备管理</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="showEquipmentForm()">+ 新增设备</button>
            <select id="filterPoint" onchange="filterEquipments()">
                <option value="">全部烘干点</option>
                ${points.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
            </select>
            <select id="filterStatus" onchange="filterEquipments()">
                <option value="">全部状态</option>
                <option value="正常">正常</option>
                <option value="检修中">检修中</option>
                <option value="停用">停用</option>
                <option value="已报废">已报废</option>
            </select>
        </div>
        <table>
            <tr><th>ID</th><th>资产编号</th><th>型号</th><th>所属烘干点</th><th>日产能(吨)</th><th>状态</th><th>操作</th></tr>
            <tbody id="equipTableBody">
                ${renderEquipRows(equipments, pointMap)}
            </tbody>
        </table>
    `;
    cache.equipments = equipments;
    cache.points = points;
    cache.pointMap = pointMap;
}

function renderEquipRows(equipments, pointMap) {
    return equipments.map(e => {
        const pt = pointMap[e.point_id];
        return `
        <tr>
            <td>${e.id}</td>
            <td>${e.asset_no || '-'}</td>
            <td>${e.model}</td>
            <td>${pt ? pt.name : '未知'}</td>
            <td>${e.daily_capacity_ton}</td>
            <td><span class="status-badge ${getStatusClass(e.status)}">${e.status}</span></td>
            <td class="action-btns">
                <button class="btn btn-default btn-sm" onclick="viewEquipmentResume(${e.id})">履历</button>
                <button class="btn btn-default btn-sm" onclick="showEquipmentForm(${e.id})">编辑</button>
                <button class="btn btn-warning btn-sm" onclick="scrapEquipment(${e.id})" ${e.status === '已报废' ? 'disabled style="opacity:0.5;"' : ''}>报废</button>
            </td>
        </tr>
    `}).join('');
}

async function filterEquipments() {
    const pointId = document.getElementById('filterPoint').value;
    const status = document.getElementById('filterStatus').value;
    let url = '/equipments?';
    if (pointId) url += `point_id=${pointId}&`;
    if (status) url += `status=${encodeURIComponent(status)}`;
    const equipments = await apiCall(url);
    if (equipments) {
        document.getElementById('equipTableBody').innerHTML = renderEquipRows(equipments, cache.pointMap);
    }
}

async function showEquipmentForm(id = null) {
    let data = {};
    if (id) {
        data = await apiCall(`/equipments/${id}`);
        if (!data) return;
    }
    const points = cache.points || await apiCall('/points');
    openModal(id ? '编辑设备' : '新增设备', `
        <div class="form-row">
            <div class="form-group">
                <label>所属烘干点</label>
                <select id="e_point_id">
                    ${points.map(p => `<option value="${p.id}" ${data.point_id === p.id ? 'selected' : ''}>${p.name}</option>`).join('')}
                </select>
            </div>
            <div class="form-group"><label>资产编号</label><input id="e_asset_no" value="${data.asset_no || ''}"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>设备型号</label><input id="e_model" value="${data.model || ''}"></div>
            <div class="form-group"><label>生产厂家</label><input id="e_manufacturer" value="${data.manufacturer || ''}"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>序列号</label><input id="e_serial_no" value="${data.serial_no || ''}"></div>
            <div class="form-group"><label>日烘干能力(吨)</label><input type="number" id="e_daily_capacity_ton" value="${data.daily_capacity_ton || 0}" min="0" step="0.1"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>购置金额(元)</label><input type="number" id="e_purchase_amount" value="${data.purchase_amount || 0}" min="0" step="0.01"></div>
            <div class="form-group"><label>补贴金额(元)</label><input type="number" id="e_subsidy_amount" value="${data.subsidy_amount || 0}" min="0" step="0.01"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>购置日期</label><input type="date" id="e_purchase_date" value="${data.purchase_date || ''}"></div>
            <div class="form-group"><label>安装日期</label><input type="date" id="e_install_date" value="${data.install_date || ''}"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>保修到期日</label><input type="date" id="e_warranty_expiry" value="${data.warranty_expiry || ''}"></div>
            <div class="form-group"><label>保养周期(天)</label><input type="number" id="e_maintenance_cycle_days" value="${data.maintenance_cycle_days || 90}" min="1"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>上次保养日期</label><input type="date" id="e_last_maintenance_date" value="${data.last_maintenance_date || ''}"></div>
            <div class="form-group"><label>成本预警阈值(元)</label><input type="number" id="e_cost_warning_threshold" value="${data.cost_warning_threshold || 3000}" min="0" step="0.01"></div>
        </div>
        ${id ? `
        <div class="form-group">
            <label>状态</label>
            <select id="e_status">
                <option value="正常" ${data.status === '正常' ? 'selected' : ''}>正常</option>
                <option value="检修中" ${data.status === '检修中' ? 'selected' : ''}>检修中</option>
                <option value="停用" ${data.status === '停用' ? 'selected' : ''}>停用</option>
            </select>
        </div>
        ` : ''}
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveEquipment(${id})">保存</button>
    `);
}

async function saveEquipment(id) {
    const data = {
        point_id: parseInt(document.getElementById('e_point_id').value),
        asset_no: document.getElementById('e_asset_no').value || null,
        model: document.getElementById('e_model').value,
        manufacturer: document.getElementById('e_manufacturer').value || null,
        serial_no: document.getElementById('e_serial_no').value || null,
        daily_capacity_ton: parseFloat(document.getElementById('e_daily_capacity_ton').value),
        purchase_amount: parseFloat(document.getElementById('e_purchase_amount').value),
        subsidy_amount: parseFloat(document.getElementById('e_subsidy_amount').value),
        purchase_date: document.getElementById('e_purchase_date').value || null,
        install_date: document.getElementById('e_install_date').value || null,
        warranty_expiry: document.getElementById('e_warranty_expiry').value || null,
        maintenance_cycle_days: parseInt(document.getElementById('e_maintenance_cycle_days').value),
        last_maintenance_date: document.getElementById('e_last_maintenance_date').value || null,
        cost_warning_threshold: parseFloat(document.getElementById('e_cost_warning_threshold').value)
    };
    if (id) {
        data.status = document.getElementById('e_status').value;
    }
    const result = id ? await apiCall(`/equipments/${id}`, 'PUT', data) : await apiCall('/equipments', 'POST', data);
    if (result) {
        closeModal();
        renderPage();
    }
}

async function scrapEquipment(id) {
    const date = prompt('请输入报废日期 (YYYY-MM-DD):', new Date().toISOString().split('T')[0]);
    if (!date) return;
    const operator = prompt('请输入操作人:');
    const remark = prompt('备注:');
    const result = await apiCall(`/history/equipment/${id}/scrap?event_date=${encodeURIComponent(date)}&operator=${encodeURIComponent(operator || '')}&remark=${encodeURIComponent(remark || '')}`, 'POST');
    if (result) {
        alert('设备已报废');
        renderPage();
    }
}

async function viewEquipmentResume(id) {
    const resume = await apiCall(`/history/resume/${id}`);
    if (!resume) return;

    const costAlert = resume.cost_exceeds_threshold ?
        `<div class="alert alert-danger">⚠️ ${resume.suggestion}</div>` : '';

    openModal(`📋 设备履历 - ${resume.equipment.model}`, `
        ${costAlert}
        <div class="resume-card">
            <div class="detail-section">
                <h4>基本信息</h4>
                <div class="detail-grid">
                    <div class="detail-item"><span class="label">资产编号：</span><span class="value">${resume.equipment.asset_no || '-'}</span></div>
                    <div class="detail-item"><span class="label">所属烘干点：</span><span class="value">${resume.point_name}</span></div>
                    <div class="detail-item"><span class="label">所属乡镇：</span><span class="value">${resume.township}</span></div>
                    <div class="detail-item"><span class="label">当前状态：</span><span class="value"><span class="status-badge ${getStatusClass(resume.equipment.status)}">${resume.equipment.status}</span></span></div>
                    <div class="detail-item"><span class="label">日产能：</span><span class="value">${resume.equipment.daily_capacity_ton} 吨</span></div>
                    <div class="detail-item"><span class="label">购置金额：</span><span class="value">${formatMoney(resume.equipment.purchase_amount)}</span></div>
                    <div class="detail-item"><span class="label">累计维护成本：</span><span class="value" style="${resume.cost_exceeds_threshold ? 'color:#f56c6c;' : ''}">${formatMoney(resume.total_maintenance_cost)}</span></div>
                    <div class="detail-item"><span class="label">成本阈值：</span><span class="value">${formatMoney(resume.equipment.cost_warning_threshold)}</span></div>
                </div>
            </div>
        </div>

        <div class="resume-card">
            <div class="detail-section">
                <h4>📜 全生命周期履历</h4>
                <div class="timeline">
                    ${resume.history.map(h => `
                    <div class="timeline-item">
                        <div class="timeline-date">${formatDate(h.event_date)}</div>
                        <div class="timeline-title">${h.event_type}${h.point_name ? ` - ${h.point_name}` : ''}</div>
                        <div class="timeline-content">${h.operator ? `操作人：${h.operator}` : ''}${h.remark ? ` | ${h.remark}` : ''}</div>
                    </div>
                    `).join('')}
                </div>
            </div>
        </div>

        <div class="resume-card">
            <div class="detail-section">
                <h4>🔧 保养维修记录 (${resume.maintenances.length}条)</h4>
                ${resume.maintenances.length ? `
                <table>
                    <tr><th>日期</th><th>类型</th><th>服务商</th><th>总费用</th><th>内容</th></tr>
                    ${resume.maintenances.map(m => `
                    <tr>
                        <td>${formatDate(m.maintenance_date)}</td>
                        <td>${m.maintenance_type}</td>
                        <td>${m.provider_name || '-'}</td>
                        <td>${formatMoney(m.total_cost)}</td>
                        <td>${m.content || '-'}</td>
                    </tr>
                    `).join('')}
                </table>
                ` : '<div class="empty">暂无保养维修记录</div>'}
            </div>
        </div>

        <div class="resume-card">
            <div class="detail-section">
                <h4>💰 年度成本统计</h4>
                <div class="detail-grid">
                    ${Object.entries(resume.yearly_cost).map(([y, c]) => `
                    <div class="detail-item"><span class="label">${y}年：</span><span class="value">${formatMoney(c)}</span></div>
                    `).join('') || '<div class="detail-item"><span class="label">暂无数据</span></div>'}
                </div>
            </div>
        </div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">关闭</button>
        <button class="btn btn-primary" onclick="exportEquipmentResume(${id})">导出履历</button>
        <button class="btn btn-warning" onclick="addMaintenanceRecord(${id})">新增保养</button>
    `);
}

async function exportEquipmentResume(id) {
    window.open(API_BASE + `/export/equipment-resume?equipment_id=${id}`, '_blank');
}

async function renderHistoryList() {
    const main = document.getElementById('mainContent');
    const equipments = await apiCall('/equipments');
    if (!equipments) return;

    main.innerHTML = `
        <div class="page-title">📋 设备履历管理</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="addHistoryEvent()">+ 新增履历节点</button>
            <select id="historyEquipFilter" onchange="filterHistory()">
                <option value="">选择设备查看履历</option>
                ${equipments.map(e => `<option value="${e.id}">${e.model} (ID:${e.id}${e.asset_no ? ', ' + e.asset_no : ''})</option>`).join('')}
            </select>
        </div>
        <div id="historyContent">
            <div class="empty">请选择设备查看完整履历</div>
        </div>
    `;
}

async function filterHistory() {
    const eqId = document.getElementById('historyEquipFilter').value;
    if (!eqId) return;
    const resume = await apiCall(`/history/resume/${eqId}`);
    if (resume) {
        document.getElementById('historyContent').innerHTML = `
            <div class="resume-card">
                <div class="detail-grid">
                    <div class="detail-item"><span class="label">设备：</span><span class="value">${resume.equipment.model}</span></div>
                    <div class="detail-item"><span class="label">资产编号：</span><span class="value">${resume.equipment.asset_no || '-'}</span></div>
                    <div class="detail-item"><span class="label">所属烘干点：</span><span class="value">${resume.point_name}</span></div>
                    <div class="detail-item"><span class="label">累计维护成本：</span><span class="value">${formatMoney(resume.total_maintenance_cost)}</span></div>
                </div>
                ${resume.cost_exceeds_threshold ? `<div class="alert alert-danger" style="margin-top:12px;">⚠️ ${resume.suggestion}</div>` : ''}
            </div>
            <table>
                <tr><th>日期</th><th>事件类型</th><th>所在烘干点</th><th>操作人</th><th>备注</th><th>操作</th></tr>
                ${resume.history.map(h => `
                <tr>
                    <td>${formatDate(h.event_date)}</td>
                    <td><span class="status-badge status-normal">${h.event_type}</span></td>
                    <td>${h.point_name || '-'}</td>
                    <td>${h.operator || '-'}</td>
                    <td>${h.remark || '-'}</td>
                    <td><button class="btn btn-danger btn-sm" onclick="deleteHistory(${h.id})">删除</button></td>
                </tr>
                `).join('')}
            </table>
        `;
    }
}

async function addHistoryEvent() {
    const equipments = await apiCall('/equipments');
    const points = await apiCall('/points');
    if (!equipments || !points) return;

    openModal('新增履历节点', `
        <div class="form-row">
            <div class="form-group">
                <label>设备</label>
                <select id="h_equipment_id">
                    ${equipments.map(e => `<option value="${e.id}">${e.model} (ID:${e.id})</option>`).join('')}
                </select>
            </div>
            <div class="form-group">
                <label>事件类型</label>
                <select id="h_event_type">
                    <option value="购置">购置</option>
                    <option value="安装投用">安装投用</option>
                    <option value="保养">保养</option>
                    <option value="维修">维修</option>
                    <option value="停用">停用</option>
                    <option value="重新启用">重新启用</option>
                    <option value="调出">调出</option>
                    <option value="调入">调入</option>
                    <option value="报废">报废</option>
                </select>
            </div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>事件日期</label><input type="date" id="h_event_date" value="${new Date().toISOString().split('T')[0]}"></div>
            <div class="form-group">
                <label>所在烘干点</label>
                <select id="h_point_id">
                    <option value="">无</option>
                    ${points.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
                </select>
            </div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>操作人</label><input id="h_operator"></div>
        </div>
        <div class="form-group"><label>备注</label><textarea id="h_remark" rows="3"></textarea></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveHistory()">保存</button>
    `);
}

async function saveHistory() {
    const data = {
        equipment_id: parseInt(document.getElementById('h_equipment_id').value),
        event_type: document.getElementById('h_event_type').value,
        event_date: document.getElementById('h_event_date').value,
        point_id: document.getElementById('h_point_id').value ? parseInt(document.getElementById('h_point_id').value) : null,
        operator: document.getElementById('h_operator').value || null,
        remark: document.getElementById('h_remark').value || null
    };
    const result = await apiCall('/history', 'POST', data);
    if (result) {
        closeModal();
        if (document.getElementById('historyEquipFilter')) {
            filterHistory();
        }
    }
}

async function deleteHistory(id) {
    if (!confirm('确定删除该履历记录吗？')) return;
    const result = await apiCall(`/history/${id}`, 'DELETE');
    if (result) {
        if (document.getElementById('historyEquipFilter')) {
            filterHistory();
        }
    }
}

async function renderMaintenance() {
    const main = document.getElementById('mainContent');
    const records = await apiCall('/maintenance');
    const equipments = await apiCall('/equipments');
    const providers = await apiCall('/service-providers');
    if (!records || !equipments || !providers) return;

    const eqMap = {}; equipments.forEach(e => eqMap[e.id] = e);

    main.innerHTML = `
        <div class="page-title">🔩 保养维修管理</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="addMaintenanceRecord()">+ 新增记录</button>
            <button class="btn btn-default" onclick="viewCostSummary()">📊 成本汇总</button>
        </div>

        <div class="tabs">
            <div class="tab active" onclick="switchMaintTab('records')">全部记录</div>
            <div class="tab" onclick="switchMaintTab('warnings')">成本预警</div>
        </div>

        <div id="maintTabContent">
            <table>
                <tr><th>日期</th><th>设备</th><th>类型</th><th>服务商</th><th>总费用</th><th>操作人</th><th>操作</th></tr>
                ${records.map(m => `
                <tr>
                    <td>${formatDate(m.maintenance_date)}</td>
                    <td>${eqMap[m.equipment_id]?.model || '-'}</td>
                    <td>${m.maintenance_type}</td>
                    <td>${m.provider_name || '-'}</td>
                    <td>${formatMoney(m.total_cost)}</td>
                    <td>${m.operator || '-'}</td>
                    <td class="action-btns">
                        <button class="btn btn-default btn-sm" onclick="viewMaintenanceDetail(${m.id})">详情</button>
                        <button class="btn btn-danger btn-sm" onclick="deleteMaintenance(${m.id})">删除</button>
                    </td>
                </tr>
                `).join('')}
            </table>
        </div>
    `;
    cache.maintenance = { records, equipments, providers, eqMap };
}

async function switchMaintTab(tab) {
    document.querySelectorAll('#maintTabContent + .tab, .tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');

    if (tab === 'records') {
        const { records, eqMap } = cache.maintenance;
        document.getElementById('maintTabContent').innerHTML = `
            <table>
                <tr><th>日期</th><th>设备</th><th>类型</th><th>服务商</th><th>总费用</th><th>操作人</th><th>操作</th></tr>
                ${records.map(m => `
                <tr>
                    <td>${formatDate(m.maintenance_date)}</td>
                    <td>${eqMap[m.equipment_id]?.model || '-'}</td>
                    <td>${m.maintenance_type}</td>
                    <td>${m.provider_name || '-'}</td>
                    <td>${formatMoney(m.total_cost)}</td>
                    <td>${m.operator || '-'}</td>
                    <td class="action-btns">
                        <button class="btn btn-default btn-sm" onclick="viewMaintenanceDetail(${m.id})">详情</button>
                        <button class="btn btn-danger btn-sm" onclick="deleteMaintenance(${m.id})">删除</button>
                    </td>
                </tr>
                `).join('')}
            </table>
        `;
    } else {
        const summary = await apiCall('/maintenance/cost/summary');
        if (summary) {
            const warnings = summary.filter(x => x.exceeds_threshold);
            document.getElementById('maintTabContent').innerHTML = `
                ${warnings.length ? `
                <div class="alert alert-danger">共 ${warnings.length} 台设备维护成本超过阈值</div>
                <table>
                    <tr><th>设备ID</th><th>资产编号</th><th>型号</th><th>累计成本</th><th>阈值</th><th>建议</th><th>操作</th></tr>
                    ${warnings.map(w => `
                    <tr>
                        <td>${w.equipment_id}</td>
                        <td>${w.asset_no || '-'}</td>
                        <td>${w.equipment_model}</td>
                        <td style="color:#f56c6c;">${formatMoney(w.total_cost)}</td>
                        <td>${formatMoney(w.threshold)}</td>
                        <td>${w.suggestion}</td>
                        <td><button class="btn btn-default btn-sm" onclick="viewEquipmentResume(${w.equipment_id})">查看履历</button></td>
                    </tr>
                    `).join('')}
                </table>
                ` : '<div class="empty">🎉 暂无超成本预警设备</div>'}
            `;
        }
    }
}

async function addMaintenanceRecord(equipId = null) {
    const { equipments, providers } = cache.maintenance || {};
    const equips = equipments || await apiCall('/equipments');
    const provs = providers || await apiCall('/service-providers');

    openModal('新增保养维修记录', `
        <div class="form-row">
            <div class="form-group">
                <label>设备</label>
                <select id="m_equipment_id">
                    ${equips.map(e => `<option value="${e.id}" ${equipId === e.id ? 'selected' : ''}>${e.model} (ID:${e.id})</option>`).join('')}
                </select>
            </div>
            <div class="form-group">
                <label>类型</label>
                <select id="m_maintenance_type">
                    <option value="常规保养">常规保养</option>
                    <option value="故障维修">故障维修</option>
                    <option value="大修">大修</option>
                    <option value="年检">年检</option>
                </select>
            </div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>日期</label><input type="date" id="m_maintenance_date" value="${new Date().toISOString().split('T')[0]}"></div>
            <div class="form-group">
                <label>服务商</label>
                <select id="m_provider_id">
                    <option value="">无</option>
                    ${provs.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
                </select>
            </div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>人工费(元)</label><input type="number" id="m_labor_cost" value="0" min="0" step="0.01"></div>
            <div class="form-group"><label>配件费(元)</label><input type="number" id="m_parts_cost" value="0" min="0" step="0.01"></div>
            <div class="form-group"><label>其他费用(元)</label><input type="number" id="m_other_cost" value="0" min="0" step="0.01"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>操作人</label><input id="m_operator"></div>
            <div class="form-group"><label>下次保养日期</label><input type="date" id="m_next_maintenance_date"></div>
        </div>
        <div class="form-group"><label>维修内容</label><textarea id="m_content" rows="3"></textarea></div>
        <div class="form-group"><label>更换配件</label><textarea id="m_parts_changed" rows="2"></textarea></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveMaintenance()">保存</button>
    `);
}

async function saveMaintenance() {
    const data = {
        equipment_id: parseInt(document.getElementById('m_equipment_id').value),
        maintenance_type: document.getElementById('m_maintenance_type').value,
        maintenance_date: document.getElementById('m_maintenance_date').value,
        provider_id: document.getElementById('m_provider_id').value ? parseInt(document.getElementById('m_provider_id').value) : null,
        labor_cost: parseFloat(document.getElementById('m_labor_cost').value),
        parts_cost: parseFloat(document.getElementById('m_parts_cost').value),
        other_cost: parseFloat(document.getElementById('m_other_cost').value),
        content: document.getElementById('m_content').value || null,
        parts_changed: document.getElementById('m_parts_changed').value || null,
        operator: document.getElementById('m_operator').value || null,
        next_maintenance_date: document.getElementById('m_next_maintenance_date').value || null
    };
    const result = await apiCall('/maintenance', 'POST', data);
    if (result) {
        closeModal();
        renderPage();
    }
}

async function viewMaintenanceDetail(id) {
    const m = await apiCall(`/maintenance/${id}`);
    if (!m) return;
    openModal('保养维修详情', `
        <div class="detail-grid">
            <div class="detail-item"><span class="label">日期：</span><span class="value">${formatDate(m.maintenance_date)}</span></div>
            <div class="detail-item"><span class="label">类型：</span><span class="value">${m.maintenance_type}</span></div>
            <div class="detail-item"><span class="label">服务商：</span><span class="value">${m.provider_name || '-'}</span></div>
            <div class="detail-item"><span class="label">操作人：</span><span class="value">${m.operator || '-'}</span></div>
            <div class="detail-item"><span class="label">人工费：</span><span class="value">${formatMoney(m.labor_cost)}</span></div>
            <div class="detail-item"><span class="label">配件费：</span><span class="value">${formatMoney(m.parts_cost)}</span></div>
            <div class="detail-item"><span class="label">其他费用：</span><span class="value">${formatMoney(m.other_cost)}</span></div>
            <div class="detail-item"><span class="label">总费用：</span><span class="value" style="color:#e6a23c;font-weight:600;">${formatMoney(m.total_cost)}</span></div>
        </div>
        <div class="detail-section" style="margin-top:16px;">
            <h4>维修内容</h4>
            <p style="font-size:13px;color:#606266;">${m.content || '无'}</p>
        </div>
        <div class="detail-section">
            <h4>更换配件</h4>
            <p style="font-size:13px;color:#606266;">${m.parts_changed || '无'}</p>
        </div>
    `, `<button class="btn btn-default" onclick="closeModal()">关闭</button>`);
}

async function deleteMaintenance(id) {
    if (!confirm('确定删除该记录吗？')) return;
    const result = await apiCall(`/maintenance/${id}`, 'DELETE');
    if (result) renderPage();
}

async function viewCostSummary() {
    window.open(API_BASE + '/export/maintenance-cost', '_blank');
}

async function renderTransfers() {
    const main = document.getElementById('mainContent');
    const transfers = await apiCall('/transfers');
    const equipments = await apiCall('/equipments');
    const points = await apiCall('/points');
    if (!transfers || !equipments || !points) return;

    main.innerHTML = `
        <div class="page-title">🔄 设备调拨管理</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="addTransfer()">+ 申请调拨</button>
            <select id="filterTransferStatus" onchange="filterTransfers()">
                <option value="">全部状态</option>
                <option value="待确认">待确认</option>
                <option value="已完成">已完成</option>
                <option value="已取消">已取消</option>
            </select>
        </div>
        <table>
            <tr><th>设备</th><th>调出烘干点</th><th>调入烘干点</th><th>日期</th><th>申请人</th><th>状态</th><th>操作</th></tr>
            <tbody id="transferTableBody">
                ${renderTransferRows(transfers)}
            </tbody>
        </table>
    `;
    cache.transfers = { transfers, equipments, points };
}

function renderTransferRows(transfers) {
    return transfers.map(t => `
        <tr>
            <td>${t.equipment_model}</td>
            <td>${t.from_point_name}</td>
            <td>${t.to_point_name}</td>
            <td>${formatDate(t.transfer_date)}</td>
            <td>${t.applicant || '-'}</td>
            <td><span class="status-badge ${getStatusClass(t.status)}">${t.status}</span></td>
            <td class="action-btns">
                ${t.status === '待确认' ? `
                <button class="btn btn-primary btn-sm" onclick="approveTransfer(${t.id})">审批</button>
                <button class="btn btn-danger btn-sm" onclick="deleteTransfer(${t.id})">删除</button>
                ` : `
                <button class="btn btn-default btn-sm" onclick="viewTransferDetail(${t.id})">详情</button>
                `}
            </td>
        </tr>
    `).join('');
}

async function filterTransfers() {
    const status = document.getElementById('filterTransferStatus').value;
    let url = '/transfers';
    if (status) url += `?status=${encodeURIComponent(status)}`;
    const transfers = await apiCall(url);
    if (transfers) {
        document.getElementById('transferTableBody').innerHTML = renderTransferRows(transfers);
    }
}

async function addTransfer() {
    const { equipments, points } = cache.transfers || {};
    const equips = equipments || await apiCall('/equipments');
    const pts = points || await apiCall('/points');
    const activeEquips = equips.filter(e => e.status !== '已报废');

    openModal('申请设备调拨', `
        <div class="form-row">
            <div class="form-group">
                <label>调拨设备</label>
                <select id="t_equipment_id">
                    ${activeEquips.map(e => `<option value="${e.id}">${e.model} (ID:${e.id}, 当前: ${e.point_id})</option>`).join('')}
                </select>
            </div>
            <div class="form-group"><label>调拨日期</label><input type="date" id="t_transfer_date" value="${new Date().toISOString().split('T')[0]}"></div>
        </div>
        <div class="form-row">
            <div class="form-group">
                <label>调出烘干点</label>
                <select id="t_from_point_id">
                    ${pts.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
                </select>
            </div>
            <div class="form-group">
                <label>调入烘干点</label>
                <select id="t_to_point_id">
                    ${pts.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
                </select>
            </div>
        </div>
        <div class="form-group"><label>申请人</label><input id="t_applicant"></div>
        <div class="form-group"><label>调拨原因</label><textarea id="t_transfer_reason" rows="3"></textarea></div>
        <div class="form-group"><label>备注</label><textarea id="t_remark" rows="2"></textarea></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveTransfer()">提交申请</button>
    `);
}

async function saveTransfer() {
    const eqId = parseInt(document.getElementById('t_equipment_id').value);
    const fromId = parseInt(document.getElementById('t_from_point_id').value);
    const toId = parseInt(document.getElementById('t_to_point_id').value);

    if (fromId === toId) {
        alert('调出和调入烘干点不能相同');
        return;
    }

    const data = {
        equipment_id: eqId,
        from_point_id: fromId,
        to_point_id: toId,
        transfer_date: document.getElementById('t_transfer_date').value,
        applicant: document.getElementById('t_applicant').value || null,
        transfer_reason: document.getElementById('t_transfer_reason').value || null,
        remark: document.getElementById('t_remark').value || null
    };
    const result = await apiCall('/transfers', 'POST', data);
    if (result) {
        closeModal();
        renderPage();
    }
}

async function approveTransfer(id) {
    const t = await apiCall(`/transfers/${id}`);
    if (!t) return;

    openModal('审批调拨', `
        <div class="alert alert-warning">
            设备 <strong>${t.equipment_model}</strong> 将从 <strong>${t.from_point_name}</strong> 调拨至 <strong>${t.to_point_name}</strong><br>
            审批通过后，设备所属烘干点将自动变更，两边台账和乡镇汇总同步更新
        </div>
        <div class="form-row">
            <div class="form-group">
                <label>审批结果</label>
                <select id="a_status">
                    <option value="已完成">通过</option>
                    <option value="已取消">驳回</option>
                </select>
            </div>
            <div class="form-group"><label>审批人</label><input id="a_approver"></div>
        </div>
        <div class="form-group"><label>审批备注</label><textarea id="a_remark" rows="2"></textarea></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="submitApprove(${id})">确认</button>
    `);
}

async function submitApprove(id) {
    const data = {
        status: document.getElementById('a_status').value,
        approver: document.getElementById('a_approver').value,
        remark: document.getElementById('a_remark').value || null
    };
    const result = await apiCall(`/transfers/${id}/approve`, 'PUT', data);
    if (result) {
        closeModal();
        alert(data.status === '已完成' ? '调拨已完成，台账已同步更新' : '调拨已驳回');
        renderPage();
    }
}

async function viewTransferDetail(id) {
    const t = await apiCall(`/transfers/${id}`);
    if (!t) return;
    openModal('调拨详情', `
        <div class="detail-grid">
            <div class="detail-item"><span class="label">设备：</span><span class="value">${t.equipment_model}</span></div>
            <div class="detail-item"><span class="label">状态：</span><span class="value"><span class="status-badge ${getStatusClass(t.status)}">${t.status}</span></span></div>
            <div class="detail-item"><span class="label">调出：</span><span class="value">${t.from_point_name}</span></div>
            <div class="detail-item"><span class="label">调入：</span><span class="value">${t.to_point_name}</span></div>
            <div class="detail-item"><span class="label">日期：</span><span class="value">${formatDate(t.transfer_date)}</span></div>
            <div class="detail-item"><span class="label">申请人：</span><span class="value">${t.applicant || '-'}</span></div>
            <div class="detail-item"><span class="label">审批人：</span><span class="value">${t.approver || '-'}</span></div>
            <div class="detail-item"><span class="label">审批时间：</span><span class="value">${formatDate(t.approved_at)}</span></div>
        </div>
        <div class="detail-section" style="margin-top:16px;">
            <h4>调拨原因</h4>
            <p style="font-size:13px;color:#606266;">${t.transfer_reason || '无'}</p>
        </div>
        <div class="detail-section">
            <h4>备注</h4>
            <p style="font-size:13px;color:#606266;">${t.remark || '无'}</p>
        </div>
    `, `<button class="btn btn-default" onclick="closeModal()">关闭</button>`);
}

async function deleteTransfer(id) {
    if (!confirm('确定删除该调拨申请吗？')) return;
    const result = await apiCall(`/transfers/${id}`, 'DELETE');
    if (result) renderPage();
}

async function renderDispatch() {
    const main = document.getElementById('mainContent');
    const currentYear = new Date().getFullYear();
    const forecasts = await apiCall(`/dispatch/forecast?harvest_year=${currentYear}`);

    main.innerHTML = `
        <div class="page-title">📅 麦收季调度</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="addForecast()">+ 录入乡镇预测</button>
            <input type="number" id="dispatchYear" value="${currentYear}" min="2020" style="width:120px;">
            <button class="btn btn-default" onclick="queryForecasts()">查询</button>
            <button class="btn btn-warning" onclick="generateSuggestions()">📊 生成调度建议</button>
        </div>

        <div class="tabs">
            <div class="tab active" onclick="switchDispatchTab('forecast')">乡镇预测</div>
            <div class="tab" onclick="switchDispatchTab('suggestions')">调度建议</div>
        </div>

        <div id="dispatchTabContent">
            ${forecasts && forecasts.length ? `
            <table>
                <tr><th>乡镇</th><th>种植面积(亩)</th><th>预计产量(吨)</th><th>需烘干比例</th><th>烘干天数</th><th>需日产能(吨)</th><th>现有产能(吨)</th><th>缺口(吨)</th><th>操作</th></tr>
                ${forecasts.map(f => `
                <tr>
                    <td>${f.township}</td>
                    <td>${f.planting_area_mu}</td>
                    <td>${f.expected_yield_ton}</td>
                    <td>${(f.need_drying_ratio * 100).toFixed(0)}%</td>
                    <td>${f.drying_days}</td>
                    <td>${f.required_daily_capacity}</td>
                    <td>${f.current_capacity}</td>
                    <td style="${f.capacity_gap > 0 ? 'color:#f56c6c;font-weight:600;' : 'color:#67c23a;'}">${f.capacity_gap > 0 ? '+' : ''}${f.capacity_gap}</td>
                    <td class="action-btns">
                        <button class="btn btn-default btn-sm" onclick="editForecast(${f.id})">编辑</button>
                        <button class="btn btn-danger btn-sm" onclick="deleteForecast(${f.id})">删除</button>
                    </td>
                </tr>
                `).join('')}
            </table>
            ` : '<div class="empty">暂无预测数据，请先录入各乡镇麦收预测</div>'}
        </div>
    `;
    cache.dispatchYear = currentYear;
}

async function queryForecasts() {
    const year = parseInt(document.getElementById('dispatchYear').value);
    cache.dispatchYear = year;
    const forecasts = await apiCall(`/dispatch/forecast?harvest_year=${year}`);
    if (forecasts) {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelector('.tab').classList.add('active');
        document.getElementById('dispatchTabContent').innerHTML = forecasts.length ? `
            <table>
                <tr><th>乡镇</th><th>种植面积(亩)</th><th>预计产量(吨)</th><th>需烘干比例</th><th>烘干天数</th><th>需日产能(吨)</th><th>现有产能(吨)</th><th>缺口(吨)</th><th>操作</th></tr>
                ${forecasts.map(f => `
                <tr>
                    <td>${f.township}</td>
                    <td>${f.planting_area_mu}</td>
                    <td>${f.expected_yield_ton}</td>
                    <td>${(f.need_drying_ratio * 100).toFixed(0)}%</td>
                    <td>${f.drying_days}</td>
                    <td>${f.required_daily_capacity}</td>
                    <td>${f.current_capacity}</td>
                    <td style="${f.capacity_gap > 0 ? 'color:#f56c6c;font-weight:600;' : 'color:#67c23a;'}">${f.capacity_gap > 0 ? '+' : ''}${f.capacity_gap}</td>
                    <td class="action-btns">
                        <button class="btn btn-default btn-sm" onclick="editForecast(${f.id})">编辑</button>
                        <button class="btn btn-danger btn-sm" onclick="deleteForecast(${f.id})">删除</button>
                    </td>
                </tr>
                `).join('')}
            </table>
            ` : '<div class="empty">暂无预测数据</div>';
    }
}

async function switchDispatchTab(tab) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');

    if (tab === 'forecast') {
        queryForecasts();
    } else {
        generateSuggestions();
    }
}

async function addForecast() {
    openModal('录入乡镇麦收预测', `
        <div class="form-group"><label>乡镇</label><input id="d_township"></div>
        <div class="form-row">
            <div class="form-group"><label>年份</label><input type="number" id="d_harvest_year" value="${cache.dispatchYear || new Date().getFullYear()}" min="2020"></div>
            <div class="form-group"><label>季节</label><input id="d_season" value="麦收"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>种植面积(亩)</label><input type="number" id="d_planting_area_mu" value="0" min="0" step="0.1"></div>
            <div class="form-group"><label>预计产量(吨)</label><input type="number" id="d_expected_yield_ton" value="0" min="0" step="0.1"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>需烘干比例(0-1)</label><input type="number" id="d_need_drying_ratio" value="0.7" min="0" max="1" step="0.01"></div>
            <div class="form-group"><label>预计烘干天数</label><input type="number" id="d_drying_days" value="15" min="1"></div>
        </div>
        <div class="form-group"><label>备注</label><textarea id="d_remark" rows="2"></textarea></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveForecast()">保存</button>
    `);
}

async function editForecast(id) {
    const f = await apiCall(`/dispatch/forecast/${id}`);
    if (!f) return;
    openModal('编辑预测', `
        <div class="form-group"><label>乡镇</label><input id="d_township" value="${f.township}" readonly></div>
        <div class="form-row">
            <div class="form-group"><label>种植面积(亩)</label><input type="number" id="d_planting_area_mu" value="${f.planting_area_mu}" min="0" step="0.1"></div>
            <div class="form-group"><label>预计产量(吨)</label><input type="number" id="d_expected_yield_ton" value="${f.expected_yield_ton}" min="0" step="0.1"></div>
        </div>
        <div class="form-row">
            <div class="form-group"><label>需烘干比例(0-1)</label><input type="number" id="d_need_drying_ratio" value="${f.need_drying_ratio}" min="0" max="1" step="0.01"></div>
            <div class="form-group"><label>预计烘干天数</label><input type="number" id="d_drying_days" value="${f.drying_days}" min="1"></div>
        </div>
        <div class="form-group"><label>备注</label><textarea id="d_remark" rows="2">${f.remark || ''}</textarea></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveForecast(${id})">保存</button>
    `);
}

async function saveForecast(id = null) {
    const data = {
        township: document.getElementById('d_township').value,
        harvest_year: parseInt(document.getElementById('d_harvest_year').value),
        season: document.getElementById('d_season').value,
        planting_area_mu: parseFloat(document.getElementById('d_planting_area_mu').value),
        expected_yield_ton: parseFloat(document.getElementById('d_expected_yield_ton').value),
        need_drying_ratio: parseFloat(document.getElementById('d_need_drying_ratio').value),
        drying_days: parseInt(document.getElementById('d_drying_days').value),
        remark: document.getElementById('d_remark').value || null
    };
    const result = id ? await apiCall(`/dispatch/forecast/${id}`, 'PUT', data) : await apiCall('/dispatch/forecast', 'POST', data);
    if (result) {
        closeModal();
        queryForecasts();
    }
}

async function deleteForecast(id) {
    if (!confirm('确定删除该预测记录吗？')) return;
    const result = await apiCall(`/dispatch/forecast/${id}`, 'DELETE');
    if (result) queryForecasts();
}

async function generateSuggestions() {
    const year = cache.dispatchYear || new Date().getFullYear();
    const suggestions = await apiCall(`/dispatch/suggestions?harvest_year=${year}`);
    if (!suggestions) return;

    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab')[1].classList.add('active');

    const totalEquip = suggestions.suggestions.reduce((s, x) => s + x.estimated_equipments_needed, 0);
    const totalPoints = suggestions.suggestions.reduce((s, x) => s + x.estimated_points_needed, 0);

    document.getElementById('dispatchTabContent').innerHTML = `
        <div class="stats-grid">
            <div class="stat-card"><div class="label">预计需烘干总量</div><div class="value">${suggestions.total_expected_drying_ton} 吨</div></div>
            <div class="stat-card"><div class="label">现有日烘干能力</div><div class="value">${suggestions.total_current_capacity} 吨</div></div>
            <div class="stat-card"><div class="label">总缺口</div><div class="value" style="color:#f56c6c;">${suggestions.total_capacity_gap} 吨/日</div></div>
            <div class="stat-card"><div class="label">需新增设备</div><div class="value">${totalEquip} 台</div></div>
            <div class="stat-card"><div class="label">需新建烘干点</div><div class="value">${totalPoints} 个</div></div>
        </div>
        <div class="toolbar">
            <button class="btn btn-default" onclick="exportDispatchSuggestions(${year})">📥 导出调度建议</button>
        </div>
        <table>
            <tr><th>乡镇</th><th>需烘干(吨)</th><th>现有产能(吨/日)</th><th>缺口(吨/日)</th><th>优先级</th><th>建议类型</th><th>建议详情</th><th>需设备</th><th>需烘干点</th></tr>
            ${suggestions.suggestions.map(s => `
            <tr>
                <td>${s.township}</td>
                <td>${s.expected_drying_ton}</td>
                <td>${s.current_capacity}</td>
                <td style="${s.capacity_gap > 0 ? 'color:#f56c6c;font-weight:600;' : 'color:#67c23a;'}">${s.capacity_gap > 0 ? '+' : ''}${s.capacity_gap}</td>
                <td><span class="status-badge ${getPriorityClass(s.priority)}">${s.priority}</span></td>
                <td>${s.suggestion_type}</td>
                <td>${s.suggestion_detail}</td>
                <td>${s.estimated_equipments_needed || '-'}</td>
                <td>${s.estimated_points_needed || '-'}</td>
            </tr>
            `).join('')}
        </table>
    `;
}

function exportDispatchSuggestions(year) {
    window.open(API_BASE + `/export/dispatch-suggestions?harvest_year=${year}`, '_blank');
}

async function renderProviders() {
    const main = document.getElementById('mainContent');
    const providers = await apiCall('/service-providers');
    if (!providers) return;

    main.innerHTML = `
        <div class="page-title">🏢 服务商管理</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="showProviderForm()">+ 新增服务商</button>
        </div>
        <table>
            <tr><th>ID</th><th>名称</th><th>联系人</th><th>电话</th><th>地址</th><th>资质</th><th>状态</th><th>操作</th></tr>
            <tbody id="providersTableBody">
                ${renderProviderRows(providers)}
            </tbody>
        </table>
    `;
    cache.providers = providers;
}

function renderProviderRows(providers) {
    return providers.map(p => `
        <tr>
            <td>${p.id}</td>
            <td>${p.name}</td>
            <td>${p.contact_person || '-'}</td>
            <td>${p.phone || '-'}</td>
            <td>${p.address || '-'}</td>
            <td>${p.qualification || '-'}</td>
            <td><span class="status-badge ${p.is_active ? 'status-normal' : 'status-stopped'}">${p.is_active ? '启用' : '停用'}</span></td>
            <td class="action-btns">
                <button class="btn btn-default btn-sm" onclick="showProviderForm(${p.id})">编辑</button>
                <button class="btn btn-danger btn-sm" onclick="deleteProvider(${p.id})">删除</button>
            </td>
        </tr>
    `).join('');
}

async function showProviderForm(id = null) {
    let data = {};
    if (id) {
        data = await apiCall(`/service-providers/${id}`);
        if (!data) return;
    }
    openModal(id ? '编辑服务商' : '新增服务商', `
        <div class="form-group"><label>名称</label><input id="p_name" value="${data.name || ''}"></div>
        <div class="form-row">
            <div class="form-group"><label>联系人</label><input id="p_contact_person" value="${data.contact_person || ''}"></div>
            <div class="form-group"><label>电话</label><input id="p_phone" value="${data.phone || ''}"></div>
        </div>
        <div class="form-group"><label>地址</label><input id="p_address" value="${data.address || ''}"></div>
        <div class="form-group"><label>资质</label><input id="p_qualification" value="${data.qualification || ''}"></div>
        <div class="form-group"><label>备注</label><textarea id="p_remark" rows="3">${data.remark || ''}</textarea></div>
        ${id ? `
        <div class="form-group">
            <label>状态</label>
            <select id="p_is_active">
                <option value="true" ${data.is_active ? 'selected' : ''}>启用</option>
                <option value="false" ${!data.is_active ? 'selected' : ''}>停用</option>
            </select>
        </div>
        ` : ''}
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveProvider(${id})">保存</button>
    `);
}

async function saveProvider(id) {
    const data = {
        name: document.getElementById('p_name').value,
        contact_person: document.getElementById('p_contact_person').value || null,
        phone: document.getElementById('p_phone').value || null,
        address: document.getElementById('p_address').value || null,
        qualification: document.getElementById('p_qualification').value || null,
        remark: document.getElementById('p_remark').value || null,
        is_active: id ? document.getElementById('p_is_active').value === 'true' : true
    };
    const result = id ? await apiCall(`/service-providers/${id}`, 'PUT', data) : await apiCall('/service-providers', 'POST', data);
    if (result) {
        closeModal();
        renderPage();
    }
}

async function deleteProvider(id) {
    if (!confirm('确定删除该服务商吗？')) return;
    const result = await apiCall(`/service-providers/${id}`, 'DELETE');
    if (result) renderPage();
}

async function renderReports() {
    const main = document.getElementById('mainContent');
    const reports = await apiCall('/reports');
    const points = await apiCall('/points');
    if (!reports || !points) return;

    const pointMap = {}; points.forEach(p => pointMap[p.id] = p);

    main.innerHTML = `
        <div class="page-title">📝 每日上报</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="showReportForm()">+ 新增上报</button>
            <select id="filterReportPoint" onchange="filterReports()">
                <option value="">全部烘干点</option>
                ${points.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
            </select>
            <input type="date" id="filterReportDate" onchange="filterReports()">
            <button class="btn btn-default" onclick="viewAnomalies()">查看异常</button>
        </div>
        <table>
            <tr><th>日期</th><th>烘干点</th><th>乡镇</th><th>实际烘干(吨)</th><th>运行时长</th><th>状态</th><th>操作</th></tr>
            <tbody id="reportsTableBody">
                ${renderReportRows(reports, pointMap)}
            </tbody>
        </table>
    `;
    cache.reports = { reports, points, pointMap };
}

function renderReportRows(reports, pointMap) {
    return reports.map(r => {
        const pt = pointMap[r.point_id];
        return `
        <tr>
            <td>${formatDate(r.report_date)}</td>
            <td>${pt ? pt.name : '未知'}</td>
            <td>${pt ? pt.township : '-'}</td>
            <td>${r.actual_drying_ton}</td>
            <td>${r.operating_hours} 小时</td>
            <td>${r.is_anomaly ? '<span class="status-badge status-stopped">异常</span>' : '<span class="status-badge status-normal">正常</span>'}</td>
            <td>${r.is_anomaly && r.anomaly_note ? `<button class="btn btn-warning btn-sm" onclick="showAnomalyDetail('${r.anomaly_note}')">异常详情</button>` : '-'}</td>
        </tr>
    `}).join('');
}

async function filterReports() {
    const pointId = document.getElementById('filterReportPoint').value;
    const date = document.getElementById('filterReportDate').value;
    let url = '/reports?';
    if (pointId) url += `point_id=${pointId}&`;
    if (date) url += `report_date=${date}`;
    const reports = await apiCall(url);
    if (reports) {
        document.getElementById('reportsTableBody').innerHTML = renderReportRows(reports, cache.reports.pointMap);
    }
}

async function viewAnomalies() {
    const anomalies = await apiCall('/reports/anomalies');
    if (anomalies) {
        document.getElementById('reportsTableBody').innerHTML = renderReportRows(anomalies, cache.reports.pointMap);
    }
}

function showAnomalyDetail(note) {
    alert('异常说明：' + note);
}

async function showReportForm() {
    const points = cache.reports?.points || await apiCall('/points');
    openModal('新增日报', `
        <div class="form-group">
            <label>烘干点</label>
            <select id="r_point_id">
                ${points.map(p => `<option value="${p.id}">${p.name}</option>`).join('')}
            </select>
        </div>
        <div class="form-row">
            <div class="form-group"><label>日期</label><input type="date" id="r_report_date" value="${new Date().toISOString().split('T')[0]}"></div>
            <div class="form-group"><label>实际烘干(吨)</label><input type="number" id="r_actual_drying_ton" value="0" min="0" step="0.1"></div>
        </div>
        <div class="form-group"><label>运行时长(小时)</label><input type="number" id="r_operating_hours" value="0" min="0" step="0.1"></div>
    `, `
        <button class="btn btn-default" onclick="closeModal()">取消</button>
        <button class="btn btn-primary" onclick="saveReport()">保存</button>
    `);
}

async function saveReport() {
    const data = {
        point_id: parseInt(document.getElementById('r_point_id').value),
        report_date: document.getElementById('r_report_date').value,
        actual_drying_ton: parseFloat(document.getElementById('r_actual_drying_ton').value),
        operating_hours: parseFloat(document.getElementById('r_operating_hours').value)
    };
    const result = await apiCall('/reports', 'POST', data);
    if (result) {
        closeModal();
        if (result.is_anomaly) {
            alert('⚠️ 注意：上报烘干量超过该点设备额定日烘干能力，已标记为异常');
        }
        renderPage();
    }
}

async function renderAlerts() {
    const main = document.getElementById('mainContent');
    const alerts = await apiCall('/alerts');
    if (!alerts) return;

    main.innerHTML = `
        <div class="page-title">⚠️ 提醒排查</div>
        <div class="toolbar">
            <button class="btn btn-primary" onclick="checkAlerts()">🔍 触发提醒检查</button>
            <select id="filterAlertType" onchange="filterAlerts()">
                <option value="">全部类型</option>
                <option value="保养提醒">保养提醒</option>
                <option value="保修到期提醒">保修到期提醒</option>
                <option value="停用排查">停用排查</option>
            </select>
            <select id="filterAlertResolved" onchange="filterAlerts()">
                <option value="">全部状态</option>
                <option value="false">未处理</option>
                <option value="true">已处理</option>
            </select>
        </div>
        <table>
            <tr><th>创建时间</th><th>类型</th><th>设备</th><th>烘干点</th><th>消息</th><th>状态</th><th>操作</th></tr>
            <tbody id="alertsTableBody">
                ${renderAlertRows(alerts)}
            </tbody>
        </table>
    `;
    cache.alerts = alerts;
}

function renderAlertRows(alerts) {
    return alerts.map(a => `
        <tr style="${!a.is_resolved ? 'background:#fef0f0;' : ''}">
            <td>${formatDate(a.created_at)}</td>
            <td><span class="status-badge status-warning">${a.alert_type}</span></td>
            <td>${a.equipment_id}</td>
            <td>${a.point_id}</td>
            <td style="max-width:400px;">${a.message}</td>
            <td>${a.is_resolved ? '<span class="status-badge status-normal">已处理</span>' : '<span class="status-badge status-stopped">未处理</span>'}</td>
            <td>
                ${!a.is_resolved ? `<button class="btn btn-default btn-sm" onclick="resolveAlert(${a.id})">标记处理</button>` : formatDate(a.resolved_at)}
            </td>
        </tr>
    `).join('');
}

async function checkAlerts() {
    const result = await apiCall('/alerts/check', 'POST');
    if (result) {
        alert(`检查完成，新增 ${result.new_alerts} 条提醒`);
        renderPage();
    }
}

async function filterAlerts() {
    const type = document.getElementById('filterAlertType').value;
    const resolved = document.getElementById('filterAlertResolved').value;
    let url = '/alerts?';
    if (type) url += `alert_type=${encodeURIComponent(type)}&`;
    if (resolved) url += `is_resolved=${resolved}`;
    const alerts = await apiCall(url);
    if (alerts) {
        document.getElementById('alertsTableBody').innerHTML = renderAlertRows(alerts);
    }
}

async function resolveAlert(id) {
    const result = await apiCall(`/alerts/${id}/resolve`, 'PUT', { is_resolved: true });
    if (result) renderPage();
}

async function renderStatistics() {
    const main = document.getElementById('mainContent');
    const cost = await apiCall('/statistics/maintenance-cost');
    const lifecycle = await apiCall('/statistics/equipment-lifecycle');
    const transfer = await apiCall('/statistics/transfer-stats');

    main.innerHTML = `
        <div class="page-title">📈 统计分析</div>

        <div class="tabs">
            <div class="tab active" onclick="switchStatTab('cost')">维护成本</div>
            <div class="tab" onclick="switchStatTab('lifecycle')">生命周期</div>
            <div class="tab" onclick="switchStatTab('transfer')">调拨统计</div>
        </div>

        <div id="statTabContent">
            <div class="stats-grid">
                <div class="stat-card"><div class="label">累计维护成本</div><div class="value">${formatMoney(cost?.total_maintenance_cost || 0)}</div></div>
            </div>
            <h4 style="margin:16px 0 8px;">按类型分布</h4>
            <table>
                <tr><th>类型</th><th>金额(元)</th><th>占比</th></tr>
                ${Object.entries(cost?.by_type || {}).map(([k, v]) => {
                    const total = cost?.total_maintenance_cost || 1;
                    return `<tr><td>${k}</td><td>${formatMoney(v)}</td><td>${(v / total * 100).toFixed(1)}%</td></tr>`;
                }).join('')}
            </table>
            <h4 style="margin:16px 0 8px;">按乡镇分布</h4>
            <table>
                <tr><th>乡镇</th><th>金额(元)</th></tr>
                ${Object.entries(cost?.by_township || {}).map(([k, v]) => `<tr><td>${k}</td><td>${formatMoney(v)}</td></tr>`).join('')}
            </table>
            <h4 style="margin:16px 0 8px;">年度趋势</h4>
            <table>
                <tr><th>年份</th><th>金额(元)</th></tr>
                ${Object.entries(cost?.yearly_trend || {}).map(([k, v]) => `<tr><td>${k}</td><td>${formatMoney(v)}</td></tr>`).join('')}
            </table>
        </div>
    `;
}

async function switchStatTab(tab) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');

    if (tab === 'cost') {
        const cost = await apiCall('/statistics/maintenance-cost');
        document.getElementById('statTabContent').innerHTML = `
            <div class="stats-grid">
                <div class="stat-card"><div class="label">累计维护成本</div><div class="value">${formatMoney(cost?.total_maintenance_cost || 0)}</div></div>
            </div>
            <h4 style="margin:16px 0 8px;">按类型分布</h4>
            <table>
                <tr><th>类型</th><th>金额(元)</th><th>占比</th></tr>
                ${Object.entries(cost?.by_type || {}).map(([k, v]) => {
                    const total = cost?.total_maintenance_cost || 1;
                    return `<tr><td>${k}</td><td>${formatMoney(v)}</td><td>${(v / total * 100).toFixed(1)}%</td></tr>`;
                }).join('')}
            </table>
        `;
    } else if (tab === 'lifecycle') {
        const lc = await apiCall('/statistics/equipment-lifecycle');
        document.getElementById('statTabContent').innerHTML = `
            <div class="stats-grid">
                <div class="stat-card"><div class="label">设备总数</div><div class="value">${lc?.total_equipment || 0}</div></div>
                <div class="stat-card"><div class="label">在用设备</div><div class="value">${lc?.active_count || 0}</div></div>
                <div class="stat-card"><div class="label">已报废</div><div class="value">${lc?.scrapped_count || 0}</div></div>
                <div class="stat-card"><div class="label">平均使用寿命</div><div class="value">${lc?.avg_lifespan_days ? lc.avg_lifespan_days + ' 天' : '-'}</div></div>
            </div>
            <h4 style="margin:16px 0 8px;">事件类型分布</h4>
            <table>
                <tr><th>事件类型</th><th>次数</th></tr>
                ${Object.entries(lc?.events_distribution || {}).map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('')}
            </table>
        `;
    } else {
        const tf = await apiCall('/statistics/transfer-stats');
        document.getElementById('statTabContent').innerHTML = `
            <div class="stats-grid">
                <div class="stat-card"><div class="label">总调拨次数</div><div class="value">${tf?.total_transfers || 0}</div></div>
                <div class="stat-card"><div class="label">已完成</div><div class="value" style="color:#67c23a;">${tf?.completed || 0}</div></div>
                <div class="stat-card"><div class="label">待确认</div><div class="value" style="color:#e6a23c;">${tf?.pending || 0}</div></div>
                <div class="stat-card"><div class="label">已取消</div><div class="value" style="color:#f56c6c;">${tf?.cancelled || 0}</div></div>
            </div>
            <h4 style="margin:16px 0 8px;">调出乡镇</h4>
            <table>
                <tr><th>乡镇</th><th>调出次数</th></tr>
                ${Object.entries(tf?.by_township_out || {}).map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('')}
            </table>
            <h4 style="margin:16px 0 8px;">调入乡镇</h4>
            <table>
                <tr><th>乡镇</th><th>调入次数</th></tr>
                ${Object.entries(tf?.by_township_in || {}).map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('')}
            </table>
        `;
    }
}

async function renderExportPage() {
    const main = document.getElementById('mainContent');
    const points = await apiCall('/points');
    const towns = [...new Set(points.map(p => p.township))];
    const equipments = await apiCall('/equipments');

    main.innerHTML = `
        <div class="page-title">📥 数据导出</div>
        <div class="stats-grid">
            <div class="stat-card" style="cursor:pointer;" onclick="exportTownship()">
                <div class="label">乡镇烘干能力家底</div>
                <div class="value" style="font-size:20px;">📊 导出</div>
                <div class="trend">
                    <select id="exportTownship" style="margin-top:8px;width:100%;">
                        ${towns.map(t => `<option value="${t}">${t}</option>`).join('')}
                    </select>
                </div>
            </div>
            <div class="stat-card" style="cursor:pointer;" onclick="exportEquipmentResume()">
                <div class="label">设备完整履历本</div>
                <div class="value" style="font-size:20px;">📋 导出</div>
                <div class="trend">
                    <select id="exportEquipment" style="margin-top:8px;width:100%;">
                        ${equipments.map(e => `<option value="${e.id}">${e.model} (ID:${e.id})</option>`).join('')}
                    </select>
                </div>
            </div>
            <div class="stat-card" style="cursor:pointer;" onclick="exportMaintenanceCost()">
                <div class="label">维护成本汇总</div>
                <div class="value" style="font-size:20px;">💰 导出</div>
                <div class="trend">
                    <input type="number" id="exportCostYear" placeholder="年份（不填导出全部）" style="margin-top:8px;width:100%;" min="2020">
                </div>
            </div>
            <div class="stat-card" style="cursor:pointer;" onclick="exportDispatch()">
                <div class="label">麦收季调度建议</div>
                <div class="value" style="font-size:20px;">📅 导出</div>
                <div class="trend">
                    <input type="number" id="exportDispatchYear" value="${new Date().getFullYear()}" style="margin-top:8px;width:100%;" min="2020">
                </div>
            </div>
        </div>
    `;
}

function exportTownship() {
    const t = document.getElementById('exportTownship').value;
    if (t) window.open(API_BASE + `/export/township?township=${encodeURIComponent(t)}`, '_blank');
}

function exportEquipmentResume() {
    const id = document.getElementById('exportEquipment').value;
    if (id) window.open(API_BASE + `/export/equipment-resume?equipment_id=${id}`, '_blank');
}

function exportMaintenanceCost() {
    const y = document.getElementById('exportCostYear').value;
    let url = API_BASE + '/export/maintenance-cost';
    if (y) url += `?year=${y}`;
    window.open(url, '_blank');
}

function exportDispatch() {
    const y = document.getElementById('exportDispatchYear').value;
    if (y) window.open(API_BASE + `/export/dispatch-suggestions?harvest_year=${y}`, '_blank');
}

document.addEventListener('DOMContentLoaded', () => {
    renderPage();
});
