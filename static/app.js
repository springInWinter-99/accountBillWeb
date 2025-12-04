// 页面加载时初始化
document.addEventListener('DOMContentLoaded', function() {
    initUpload();
    loadBills();
    loadStats();
});

// 初始化上传功能
function initUpload() {
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('fileInput');
    
    // 点击上传
    uploadArea.addEventListener('click', () => {
        fileInput.click();
    });
    
    // 文件选择
    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });
    
    // 拖拽上传
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        handleFiles(e.dataTransfer.files);
    });
}

// 处理文件上传
function handleFiles(files) {
    if (files.length === 0) return;
    
    const formData = new FormData();
    for (let file of files) {
        formData.append('files', file);
    }
    
    // 显示文件预览
    showFilePreview(files);
    
    // 上传文件
    uploadFiles(formData);
}

// 显示文件预览
function showFilePreview(files) {
    const fileList = document.getElementById('fileList');
    fileList.innerHTML = '';
    
    Array.from(files).forEach((file, index) => {
        const fileItem = document.createElement('div');
        fileItem.className = 'file-item';
        fileItem.innerHTML = `
            <img src="${URL.createObjectURL(file)}" alt="${file.name}">
            <div class="file-name">${file.name}</div>
            <div class="progress-bar">
                <div class="progress-fill" style="width: 0%" id="progress-${index}"></div>
            </div>
        `;
        fileList.appendChild(fileItem);
    });
}

// 上传文件到服务器
function uploadFiles(formData) {
    const progressBars = document.querySelectorAll('.progress-fill');
    
    fetch('/api/upload', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        // 更新进度条
        progressBars.forEach((bar, index) => {
            if (data.results[index]) {
                bar.style.width = '100%';
            }
        });
        
        // 显示结果
        setTimeout(() => {
            showUploadResults(data.results);
            loadBills();
            loadStats();
        }, 500);
    })
    .catch(error => {
        console.error('上传错误:', error);
        alert('上传失败: ' + error.message);
    });
}

// 显示上传结果
function showUploadResults(results) {
    const fileList = document.getElementById('fileList');
    fileList.innerHTML = '';
    
    results.forEach((result, index) => {
        const fileItem = document.createElement('div');
        fileItem.className = 'file-item';
        
        if (result.success) {
            fileItem.innerHTML = `
                <img src="${result.image_path}" alt="账单">
                <div class="file-name" style="background: #d4edda; color: #155724;">
                    ✓ ${result.merchant_name} - ¥${result.amount.toFixed(2)}
                </div>
            `;
        } else {
            fileItem.innerHTML = `
                <div style="height: 150px; background: #f8d7da; display: flex; align-items: center; justify-content: center; color: #721c24;">
                    ✗ 识别失败
                </div>
                <div class="file-name" style="background: #f8d7da; color: #721c24;">
                    ${result.filename || '未知文件'}
                </div>
            `;
        }
        
        fileList.appendChild(fileItem);
    });
}

// 加载账单列表
function loadBills() {
    const billsList = document.getElementById('billsList');
    billsList.innerHTML = '<div class="loading">加载中...</div>';
    
    fetch('/api/bills')
        .then(response => response.json())
        .then(data => {
            if (data.bills.length === 0) {
                billsList.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-state-icon">📋</div>
                        <p>还没有账单记录</p>
                        <p style="margin-top: 10px; font-size: 0.9em;">上传账单图片开始使用</p>
                    </div>
                `;
                return;
            }
            
            billsList.innerHTML = '';
            data.bills.forEach(bill => {
                const billCard = createBillCard(bill);
                billsList.appendChild(billCard);
            });
        })
        .catch(error => {
            console.error('加载错误:', error);
            billsList.innerHTML = '<div class="empty-state">加载失败，请刷新重试</div>';
        });
}

// 创建账单卡片
function createBillCard(bill) {
    const card = document.createElement('div');
    card.className = 'bill-card';
    
    const typeClass = bill.bill_type === 'alipay' ? 'alipay' : 
                     bill.bill_type === 'wechat' ? 'wechat' : 'unknown';
    const typeName = bill.bill_type === 'alipay' ? '支付宝' : 
                    bill.bill_type === 'wechat' ? '微信' : '未知';
    
    card.innerHTML = `
        <img src="${bill.image_path}" alt="账单" class="bill-image">
        <div class="bill-info">
            <div class="bill-merchant">${bill.merchant_name || '未知商户'}</div>
            <span class="bill-type ${typeClass}">${typeName}</span>
            <div class="bill-details">
                <div class="bill-detail-item">
                    <span>📅</span>
                    <span>${bill.date || '未知日期'}</span>
                </div>
                <div class="bill-detail-item">
                    <span>🕐</span>
                    <span>${formatDateTime(bill.created_at)}</span>
                </div>
            </div>
        </div>
        <div>
            <div class="bill-amount">¥${parseFloat(bill.amount).toFixed(2)}</div>
            <button class="btn-delete" onclick="deleteBill('${bill.id}')">删除</button>
        </div>
    `;
    
    return card;
}

// 删除账单
function deleteBill(billId) {
    if (!confirm('确定要删除这条账单吗？')) {
        return;
    }
    
    fetch(`/api/bills/${billId}`, {
        method: 'DELETE'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            loadBills();
            loadStats();
        } else {
            alert('删除失败: ' + (data.error || '未知错误'));
        }
    })
    .catch(error => {
        console.error('删除错误:', error);
        alert('删除失败: ' + error.message);
    });
}

// 加载统计数据
function loadStats() {
    fetch('/api/stats')
        .then(response => response.json())
        .then(data => {
            document.getElementById('totalCount').textContent = data.total_count || 0;
            document.getElementById('totalAmount').textContent = '¥' + (data.total_amount || 0).toFixed(2);
            
            const alipayStats = data.type_stats?.alipay || { count: 0 };
            const wechatStats = data.type_stats?.wechat || { count: 0 };
            
            document.getElementById('alipayCount').textContent = alipayStats.count || 0;
            document.getElementById('wechatCount').textContent = wechatStats.count || 0;
        })
        .catch(error => {
            console.error('加载统计错误:', error);
        });
}

// 格式化日期时间
function formatDateTime(dateTimeStr) {
    if (!dateTimeStr) return '未知';
    
    try {
        const date = new Date(dateTimeStr);
        const year = date.getFullYear();
        const month = String(date.getMonth() + 1).padStart(2, '0');
        const day = String(date.getDate()).padStart(2, '0');
        const hours = String(date.getHours()).padStart(2, '0');
        const minutes = String(date.getMinutes()).padStart(2, '0');
        
        return `${year}-${month}-${day} ${hours}:${minutes}`;
    } catch (e) {
        return dateTimeStr;
    }
}
