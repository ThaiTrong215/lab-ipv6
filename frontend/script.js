document.addEventListener('DOMContentLoaded', () => {
    const tableBody = document.getElementById('server-list');
    
    // Stats Elements
    const statTotal = document.getElementById('stat-total');
    const statIpv4 = document.getElementById('stat-ipv4');
    const statIpv6 = document.getElementById('stat-ipv6');
    const statOnline = document.getElementById('stat-online');
    const statOffline = document.getElementById('stat-offline');
    
    // Form Elements
    const searchInput = document.getElementById('searchInput');
    const modal = document.getElementById('addModal');
    const btnAdd = document.getElementById('addServerBtn');
    const spanClose = document.getElementsByClassName('close-btn')[0];
    const addForm = document.getElementById('addServerForm');
    
    // AI Modal Elements
    const aiModal = document.getElementById('aiModal');
    const closeAiModal = document.getElementById('closeAiModal');
    const closeAiBtn = document.getElementById('closeAiBtn');
    const aiLoading = document.getElementById('aiLoading');
    const aiResult = document.getElementById('aiResult');
    
    // Import/Export Elements
    const exportBtn = document.getElementById('exportBtn');
    const importBtn = document.getElementById('importBtn');
    const importFileInput = document.getElementById('importFile');
    const importResultModal = document.getElementById('importResultModal');
    const importResultMessage = document.getElementById('importResultMessage');
    const closeImportResult = document.getElementById('closeImportResult');
    const importResultOk = document.getElementById('importResultOk');

    // Stat Filter Cards
    const statItems = document.querySelectorAll('.stat-item[data-filter]');
    let activeFilter = 'all';
    let currentData = [];
    let isEditing = false;
    let editingHostname = '';
    
    // Pagination State
    let currentPage = 1;
    const itemsPerPage = 10;

    // Stat Card Click → Filter
    statItems.forEach(item => {
        item.addEventListener('click', () => {
            statItems.forEach(i => i.classList.remove('active'));
            item.classList.add('active');
            activeFilter = item.dataset.filter;
            currentPage = 1; // Reset to page 1 on filter change
            renderTable(currentData);
        });
    });
    
    // Pagination Elements
    const prevPageBtn = document.getElementById('prevPage');
    const nextPageBtn = document.getElementById('nextPage');
    const pageInfo = document.getElementById('pageInfo');

    prevPageBtn.addEventListener('click', () => {
        if (currentPage > 1) {
            currentPage--;
            renderTable(currentData);
        }
    });

    nextPageBtn.addEventListener('click', () => {
        const totalPages = Math.ceil(applyFilter(currentData).length / itemsPerPage);
        if (currentPage < totalPages) {
            currentPage++;
            renderTable(currentData);
        }
    });

    // Fetch data from backend
    async function fetchData() {
        try {
            const response = await fetch('/api/resources');
            const result = await response.json();
            if (result.status === "success") {
                currentData = result.data;
                renderTable(currentData);
            }
        } catch (error) {
            console.error('Error fetching data:', error);
        }
    }

    // Modal Logic
    btnAdd.onclick = () => {
        isEditing = false;
        document.getElementById('modalTitle').textContent = "Thêm Server & IPv6 mới";
        document.getElementById('modalSubmitBtn').textContent = "Lưu & Bắt đầu Giám sát";
        document.getElementById('m_hostname').disabled = false;
        addForm.reset();
        modal.style.display = "flex";
    };
    spanClose.onclick = () => modal.style.display = "none";

    // AI Modal Logic
    closeAiModal.onclick = () => aiModal.style.display = "none";
    closeAiBtn.onclick = () => aiModal.style.display = "none";
    
    window.onclick = (event) => {
        if (event.target == modal) {
            modal.style.display = "none";
        }
        if (event.target == aiModal) {
            aiModal.style.display = "none";
        }
    };

    // Add/Edit Server Form Submit
    addForm.onsubmit = async (e) => {
        e.preventDefault();
        const submitBtn = document.getElementById('modalSubmitBtn');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Đang xử lý...';

        const payload = {
            Hostname: document.getElementById('m_hostname').value,
            Role: document.getElementById('m_role').value,
            IPv4: document.getElementById('m_ipv4').value,
            IPv6: document.getElementById('m_ipv6').value,
            Prefix: document.getElementById('m_prefix').value
        };

        const url = isEditing ? `/api/resources/${encodeURIComponent(editingHostname)}` : '/api/resources';
        const method = isEditing ? 'PUT' : 'POST';

        try {
            const res = await fetch(url, {
                method: method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();
            if(data.status === 'success') {
                modal.style.display = "none";
                addForm.reset();
                fetchData();
            } else {
                alert('Lỗi: ' + data.message);
            }
        } catch(err) {
            alert('Lỗi kết nối Backend: ' + err);
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = isEditing ? 'Cập nhật Server' : 'Lưu & Bắt đầu Giám sát';
        }
    };

    // Apply filter logic
    function applyFilter(data) {
        switch(activeFilter) {
            case 'ipv4':
                return data.filter(s => s.IPv4 && s.IPv4 !== "N/A" && s.IPv4.trim() !== "");
            case 'ipv6':
                return data.filter(s => s.IPv6 && s.IPv6 !== "N/A" && s.IPv6.trim() !== "");
            case 'online':
                return data.filter(s => s.Status === 'Online');
            case 'offline':
                return data.filter(s => s.Status === 'Offline');
            default:
                return data;
        }
    }

    // Render table rows
    function renderTable(data) {
        if (data.length === 0) {
            tableBody.innerHTML = `<tr><td colspan="7" class="loading-state">No data available. Please check Excel file...</td></tr>`;
            return;
        }

        const searchTerm = searchInput.value.toLowerCase();
        
        // Apply stat filter first, then search
        let filteredData = applyFilter(data);
        
        filteredData = filteredData.filter(item => {
            return item.Hostname.toLowerCase().includes(searchTerm) || 
                   item.IPv6.toLowerCase().includes(searchTerm) ||
                   item.IPv4.toLowerCase().includes(searchTerm);
        });

        tableBody.innerHTML = '';
        
        if (filteredData.length === 0) {
            tableBody.innerHTML = `<tr><td colspan="7" class="loading-state">Không tìm thấy kết quả phù hợp.</td></tr>`;
            updatePagination(0);
        } else {
            const totalItems = filteredData.length;
            const totalPages = Math.ceil(totalItems / itemsPerPage);
            
            // Adjust currentPage if it's out of bounds
            if (currentPage > totalPages && totalPages > 0) currentPage = totalPages;
            
            // Slice data for pagination
            const startIndex = (currentPage - 1) * itemsPerPage;
            const paginatedData = filteredData.slice(startIndex, startIndex + itemsPerPage);

            paginatedData.forEach(server => {
                let statusIcon = server.Status === 'Online' ? '🟢' : (server.Status === 'Offline' ? '🔴' : '⚪');
                let badgeClass = server.Status === 'Online' ? 'online' : (server.Status === 'Offline' ? 'offline' : 'unknown');

                const row = document.createElement('tr');
                row.dataset.hostname = server.Hostname;
                row.dataset.server = JSON.stringify(server); // Store full data for editing
                
                row.innerHTML = `
                    <td><span class="badge ${badgeClass}">${statusIcon} ${server.Status}</span></td>
                    <td><strong>${server.Hostname}</strong></td>
                    <td><span class="role-tag">${server.Role}</span></td>
                    <td><span class="ip-mono">${server.IPv4}</span></td>
                    <td><span class="ip-mono">${server.IPv6}</span></td>
                    <td>${server.Prefix}</td>
                    <td>
                        <div class="actions-cell">
                            <button type="button" class="btn-ai-diag" data-hostname="${server.Hostname}" title="Chẩn đoán AI">✨ AI Diag</button>
                        </div>
                    </td>
                `;
                tableBody.appendChild(row);
            });
            
            updatePagination(totalItems);
        }

        // Update stats (always from full data, not filtered)
        statTotal.textContent = data.length.toLocaleString();
        statIpv4.textContent = data.filter(s => s.IPv4 && s.IPv4 !== "N/A" && s.IPv4.trim() !== "").length.toLocaleString();
        statIpv6.textContent = data.filter(s => s.IPv6 && s.IPv6 !== "N/A" && s.IPv6.trim() !== "").length.toLocaleString();
        statOnline.textContent = data.filter(s => s.Status === 'Online').length.toLocaleString();
        statOffline.textContent = data.filter(s => s.Status === 'Offline').length.toLocaleString();
    }

    // Event Delegation for Table Body
    tableBody.addEventListener('click', (e) => {
        const btnAi = e.target.closest('.btn-ai-diag');
        const row = e.target.closest('tr');

        if (btnAi) {
            e.stopPropagation();
            const hostname = btnAi.dataset.hostname;
            if (hostname) startAiDiagnosis(hostname);
        } else if (row && row.dataset.server) {
            const serverData = JSON.parse(row.dataset.server);
            openEditModal(serverData);
        }
    });

    function updatePagination(totalItems) {
        const totalPages = Math.ceil(totalItems / itemsPerPage) || 1;
        pageInfo.textContent = `Trang ${currentPage} / ${totalPages}`;
        
        prevPageBtn.disabled = currentPage === 1;
        nextPageBtn.disabled = currentPage === totalPages || totalItems === 0;
    }

    function openEditModal(server) {
        isEditing = true;
        editingHostname = server.Hostname;
        
        document.getElementById('modalTitle').textContent = "Chỉnh sửa Server";
        document.getElementById('modalSubmitBtn').textContent = "Cập nhật Server";
        
        document.getElementById('m_hostname').value = server.Hostname;
        document.getElementById('m_hostname').disabled = true; // Hostname acts as ID
        document.getElementById('m_role').value = server.Role;
        document.getElementById('m_ipv4').value = server.IPv4;
        document.getElementById('m_ipv6').value = server.IPv6 === "N/A" ? "" : server.IPv6;
        document.getElementById('m_prefix').value = server.Prefix;
        
        modal.style.display = "flex";
    }


    async function startAiDiagnosis(hostname) {
        aiModal.style.display = "flex";
        aiLoading.style.display = "block";
        aiResult.style.display = "none";
        
        try {
            const res = await fetch(`/api/ai-diag/${encodeURIComponent(hostname)}`);
            const data = await res.json();
            
            if (data.status === 'success') {
                // Simple markdown-ish formatter
                let formatted = data.diagnosis
                    .replace(/### (.*)/g, '<h3>$1</h3>')
                    .replace(/\*\*(.*)\*\*/g, '<strong>$1</strong>')
                    .replace(/`(.*)`/g, '<code>$1</code>')
                    .replace(/\n/g, '<br>')
                    .replace(/✅/g, '<span class="icon-success">✅</span>')
                    .replace(/❌/g, '<span class="icon-error">❌</span>')
                    .replace(/⚠️/g, '<span class="icon-warn">⚠️</span>');
                
                // Add delay for "AI thinking" feel
                setTimeout(() => {
                    aiLoading.style.display = "none";
                    aiResult.innerHTML = formatted;
                    aiResult.style.display = "block";
                }, 800);
            } else {
                aiResult.innerHTML = `<p class="error-text">Lỗi: ${data.message}</p>`;
                aiLoading.style.display = "none";
                aiResult.style.display = "block";
            }
        } catch (err) {
            aiResult.innerHTML = `<p class="error-text">Lỗi kết nối Backend.</p>`;
            aiLoading.style.display = "none";
            aiResult.style.display = "block";
        }
    }

    // Export Logic
    exportBtn.onclick = () => {
        window.location.href = '/api/export';
    };

    // Import Logic
    importBtn.onclick = () => {
        importFileInput.click();
    };

    importResultOk.onclick = () => importResultModal.style.display = "none";
    closeImportResult.onclick = () => importResultModal.style.display = "none";

    importFileInput.onchange = async (e) => {
        if (!e.target.files.length) return;
        
        const file = e.target.files[0];
        const formData = new FormData();
        formData.append('file', file);
        
        const originalText = importBtn.textContent;
        importBtn.disabled = true;
        importBtn.innerHTML = '<div class="spinner-small"></div> Đang xử lý...';
        
        try {
            const res = await fetch('/api/import', {
                method: 'POST',
                body: formData
            });
            const data = await res.json();
            
            if (data.status === 'success') {
                let html = "";
                
                if (data.num_new > 0) {
                    html += `<div class="import-success-header">✅ Thành công: Đã thêm ${data.num_new} máy chủ mới</div>`;
                }
                
                if (data.num_updated > 0) {
                    html += `<div class="import-warning-header">⚠️ Phát hiện ${data.num_updated} dữ liệu trùng lặp (Đã cập nhật):</div>`;
                    html += `<div class="import-details-list">`;
                    
                    const dups = data.duplicates;
                    if (dups.hostnames.length) {
                        html += `<strong>Hostnames:</strong><ul>${dups.hostnames.map(h => `<li>${h}</li>`).join('')}</ul>`;
                    }
                    if (dups.ipv4.length) {
                        html += `<strong>IPv4:</strong><ul>${dups.ipv4.map(ip => `<li>${ip}</li>`).join('')}</ul>`;
                    }
                    if (dups.ipv6.length) {
                        html += `<strong>IPv6:</strong><ul>${dups.ipv6.map(ip => `<li>${ip}</li>`).join('')}</ul>`;
                    }
                    html += `</div>`;
                }
                
                if (!html) html = '<div class="import-success-header">ℹ️ Không có thay đổi nào được thực hiện.</div>';
                
                importResultMessage.innerHTML = html;
                importResultModal.style.display = "flex";
                fetchData();
            } else {
                importResultMessage.innerHTML = `<div class="import-warning-header" style="color: #ef4444">❌ Lỗi Import:</div><p>${data.message}</p>`;
                importResultModal.style.display = "flex";
            }
        } catch (err) {
            importResultMessage.innerHTML = `<div class="import-warning-header" style="color: #ef4444">❌ Lỗi kết nối server.</div>`;
            importResultModal.style.display = "flex";
        } finally {
            importBtn.disabled = false;
            importBtn.textContent = originalText;
            importFileInput.value = '';
        }
    };

    // Setup Search
    searchInput.addEventListener('input', () => {
        renderTable(currentData);
    });

    // Auto-refresh every 5 seconds
    fetchData();
    setInterval(fetchData, 5000);
});
