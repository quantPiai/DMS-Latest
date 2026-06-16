/**
 * Search Invoices Page JavaScript
 */

const API_BASE = '/api';
let currentTab = 'semantic';

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupTabNavigation();
    setupSearchHandlers();
    setupThresholdSlider();
});

// Setup tab navigation
function setupTabNavigation() {
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            const tabName = button.getAttribute('data-tab');

            // Update active button
            tabButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            // Update active content
            tabContents.forEach(content => content.classList.remove('active'));
            document.getElementById(`${tabName}-tab`).classList.add('active');

            currentTab = tabName;
        });
    });
}

// Setup search handlers
function setupSearchHandlers() {
    const searchBtn = document.getElementById('searchBtn');
    const askBtn = document.getElementById('askBtn');
    const searchQuery = document.getElementById('searchQuery');
    const questionQuery = document.getElementById('questionQuery');

    searchBtn.addEventListener('click', performSearch);
    searchQuery.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performSearch();
    });

    askBtn.addEventListener('click', askQuestion);
    questionQuery.addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && e.ctrlKey) askQuestion();
    });
}

// Setup threshold slider
function setupThresholdSlider() {
    const slider = document.getElementById('threshold');
    const value = document.getElementById('thresholdValue');

    slider.addEventListener('input', (e) => {
        value.textContent = e.target.value;
    });
}

// Perform semantic search
async function performSearch() {
    const query = document.getElementById('searchQuery').value.trim();
    if (!query) {
        showStatus('Please enter a search query', 'error');
        return;
    }

    const topK = parseInt(document.getElementById('topK').value) || 5;
    const threshold = parseFloat(document.getElementById('threshold').value) || 0.5;

    showLoading(true);
    clearResults();

    try {
        const response = await fetch(`${API_BASE}/invoices/search`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                query: query,
                top_k: topK,
                threshold: threshold
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Search failed');
        }

        const results = await response.json();

        if (results.length === 0) {
            showStatus('No invoices found matching your search criteria', 'info');
        } else {
            displaySearchResults(results);
            showStatus(`Found ${results.length} matching invoice(s)`, 'success');
        }
    } catch (error) {
        showStatus(`Error: ${error.message}`, 'error');
    } finally {
        showLoading(false);
    }
}

// Ask question using RAG
async function askQuestion() {
    const question = document.getElementById('questionQuery').value.trim();
    if (!question) {
        showStatus('Please enter a question', 'error');
        return;
    }

    showLoading(true);
    clearResults();

    try {
        const response = await fetch(`${API_BASE}/invoices/ask`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                query: question,
                top_k: 3
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Question failed');
        }

        const result = await response.json();
        displayAnswer(result);
    } catch (error) {
        showStatus(`Error: ${error.message}`, 'error');
    } finally {
        showLoading(false);
    }
}

// Display search results
function displaySearchResults(results) {
    const resultsList = document.getElementById('resultsList');
    const resultsSection = document.getElementById('resultsSection');

    resultsList.innerHTML = '';

    results.forEach(result => {
        const card = document.createElement('div');
        card.className = 'result-card';

        const similarity = result.similarity 
            ? `<span class="similarity-score">${(result.similarity * 100).toFixed(1)}% Match</span>` 
            : '';

        card.innerHTML = `
            <h3>${result.invoice_number}</h3>
            <div class="result-field">
                <label>Vendor:</label>
                <value>${result.vendor_name}</value>
            </div>
            <div class="result-field">
                <label>Date:</label>
                <value>${new Date(result.invoice_date).toLocaleDateString()}</value>
            </div>
            <div class="result-field">
                <label>Amount:</label>
                <value>${formatCurrency(result.total_amount, result.currency)}</value>
            </div>
            ${similarity}
            ${result.extracted_text ? `<div class="result-field" style="margin-top: 1rem;"><label>Preview:</label><value style="font-size: 0.9rem;">${result.extracted_text.substring(0, 150)}...</value></div>` : ''}
        `;
        resultsList.appendChild(card);
    });

    resultsSection.classList.remove('hidden');
}

// Display answer with sources
function displayAnswer(result) {
    const answerText = document.getElementById('answerText');
    const sourcesList = document.getElementById('sourcesList');
    const answerSection = document.getElementById('answerSection');

    answerText.textContent = result.answer;

    sourcesList.innerHTML = '';
    result.retrieved_documents.forEach(doc => {
        const card = document.createElement('div');
        card.className = 'result-card';
        card.innerHTML = `
            <h3>${doc.invoice_number}</h3>
            <div class="result-field">
                <label>Vendor:</label>
                <value>${doc.vendor_name}</value>
            </div>
            <div class="result-field">
                <label>Date:</label>
                <value>${new Date(doc.invoice_date).toLocaleDateString()}</value>
            </div>
            <div class="result-field">
                <label>Amount:</label>
                <value>${formatCurrency(doc.total_amount, doc.currency)}</value>
            </div>
        `;
        sourcesList.appendChild(card);
    });

    answerSection.classList.remove('hidden');
}

// Show/hide loading state
function showLoading(show) {
    const loadingState = document.getElementById('loadingState');
    if (show) {
        loadingState.classList.remove('hidden');
    } else {
        loadingState.classList.add('hidden');
    }
}

// Clear results
function clearResults() {
    document.getElementById('resultsSection').classList.add('hidden');
    document.getElementById('answerSection').classList.add('hidden');
    document.getElementById('statusMessage').innerHTML = '';
}

// Show status message
function showStatus(message, type) {
    const statusDiv = document.getElementById('statusMessage');
    statusDiv.innerHTML = `<div class="status-message ${type}">${message}</div>`;

    if (type === 'success' || type === 'info') {
        setTimeout(() => {
            if (statusDiv.innerHTML.includes(message)) {
                statusDiv.innerHTML = '';
            }
        }, 5000);
    }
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
