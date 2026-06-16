/**
 * Upload Invoice Page JavaScript
 */

const API_BASE = '/api';
let selectedFiles = [];

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupUploadArea();
    loadRecentInvoices();
});

// Setup upload area
function setupUploadArea() {
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('fileInput');
    const uploadBtn = document.getElementById('uploadBtn');

    // Click to select files
    uploadArea.addEventListener('click', () => fileInput.click());

    // Drag and drop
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

    // File input change
    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });

    // Upload button
    uploadBtn.addEventListener('click', uploadFiles);
}

// Handle file selection
function handleFiles(files) {
    selectedFiles = Array.from(files).filter(file => file.type === 'application/pdf');

    if (selectedFiles.length === 0) {
        showStatus('Only PDF files are supported', 'error');
        return;
    }

    displayFileList();
    document.getElementById('uploadBtn').disabled = false;
}

// Display selected files
function displayFileList() {
    const fileListDiv = document.getElementById('fileList');
    fileListDiv.innerHTML = '';

    selectedFiles.forEach((file, index) => {
        const fileItem = document.createElement('div');
        fileItem.className = 'file-item';
        fileItem.innerHTML = `
            <div>
                <div class="file-item-name">📄 ${file.name}</div>
                <div class="file-item-size">${formatFileSize(file.size)}</div>
            </div>
            <button class="file-item-remove" onclick="removeFile(${index})">✕</button>
        `;
        fileListDiv.appendChild(fileItem);
    });
}

// Remove file from selection
function removeFile(index) {
    selectedFiles.splice(index, 1);
    displayFileList();

    if (selectedFiles.length === 0) {
        document.getElementById('uploadBtn').disabled = true;
    }
}

// Upload files
async function uploadFiles() {
    if (selectedFiles.length === 0) {
        showStatus('No files selected', 'error');
        return;
    }

    const uploadBtn = document.getElementById('uploadBtn');
    const statusDiv = document.getElementById('uploadStatus');

    uploadBtn.disabled = true;
    statusDiv.innerHTML = '<div class="status-message info">Uploading and processing invoices...</div>';

    try {
        for (let i = 0; i < selectedFiles.length; i++) {
            const file = selectedFiles[i];
            const progress = `(${i + 1}/${selectedFiles.length})`;

            statusDiv.innerHTML = `<div class="status-message info">Processing ${file.name} ${progress}...</div>`;

            await uploadFile(file);
        }

        showStatus('All invoices uploaded and processed successfully!', 'success');
        selectedFiles = [];
        document.getElementById('fileInput').value = '';
        displayFileList();
        loadRecentInvoices();
    } catch (error) {
        showStatus(`Error uploading files: ${error.message}`, 'error');
    } finally {
        uploadBtn.disabled = selectedFiles.length === 0;
    }
}

// Upload single file
async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_BASE}/invoices/upload`, {
        method: 'POST',
        body: formData
    });

    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Upload failed');
    }

    return await response.json();
}

// Load recent invoices
async function loadRecentInvoices() {
    try {
        const response = await fetch(`${API_BASE}/invoices?skip=0&limit=6`);
        if (!response.ok) throw new Error('Failed to fetch invoices');

        const invoices = await response.json();
        displayInvoices(invoices);
    } catch (error) {
        console.error('Error loading invoices:', error);
    }
}

// Display invoices
function displayInvoices(invoices) {
    const invoicesList = document.getElementById('invoicesList');
    invoicesList.innerHTML = '';

    if (invoices.length === 0) {
        invoicesList.innerHTML = '<p style="grid-column: 1/-1; text-align: center; color: #64748b;">No invoices yet</p>';
        return;
    }

    invoices.forEach(invoice => {
        const card = document.createElement('div');
        card.className = 'invoice-card';
        card.innerHTML = `
            <h3>${invoice.invoice_number}</h3>
            <div class="invoice-field">
                <label>Vendor:</label>
                <value>${invoice.vendor_name}</value>
            </div>
            <div class="invoice-field">
                <label>Date:</label>
                <value>${new Date(invoice.invoice_date).toLocaleDateString()}</value>
            </div>
            <div class="invoice-field">
                <label>Amount:</label>
                <value>${formatCurrency(invoice.total_amount, invoice.currency)}</value>
            </div>
            <div class="invoice-field">
                <label>Uploaded:</label>
                <value>${new Date(invoice.uploaded_at).toLocaleDateString()}</value>
            </div>
        `;
        invoicesList.appendChild(card);
    });
}

// Format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// Format currency
function formatCurrency(amount, currency) {
    const symbols = {
        'USD': '$',
        'EUR': '€',
        'GBP': '£',
        'INR': '₹',
        'AUD': 'A$'
    };
    const symbol = symbols[currency] || currency;
    return `${symbol}${amount.toFixed(2)}`;
}

// Show status message
function showStatus(message, type) {
    const statusDiv = document.getElementById('uploadStatus');
    statusDiv.innerHTML = `<div class="status-message ${type}">${message}</div>`;

    if (type === 'success') {
        setTimeout(() => {
            statusDiv.innerHTML = '';
        }, 5000);
    }
}
