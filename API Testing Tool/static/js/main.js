let currentTestCases = [];
let currentApiDetails = {};
let selectedMode = '';
let selectedIntegration = '';

// Initialize the page - show API form directly
document.addEventListener('DOMContentLoaded', function() {
    // Hide client dropdown since we're in generic mode
    const clientGroup = document.getElementById('clientGroup');
    const clientSelect = document.getElementById('client');
    if (clientGroup && clientSelect) {
        clientGroup.style.display = 'none';
        clientSelect.required = false;
        clientSelect.removeAttribute('required');
        clientSelect.value = ''; // Clear value
    }

    // Hide integration field since we're in generic mode
    const integrationGroup = document.getElementById('integrationGroup');
    if (integrationGroup) {
        integrationGroup.style.display = 'none';
    }
});

// Accordion toggle function
function toggleAccordion(sectionId) {
    const section = document.getElementById(sectionId);
    if (section) {
        section.classList.toggle('collapsed');
    }
}

// Expand accordion section
function expandAccordion(sectionId) {
    const section = document.getElementById(sectionId);
    if (section) {
        section.classList.remove('collapsed');
    }
}

// Collapse accordion section
function collapseAccordion(sectionId) {
    const section = document.getElementById(sectionId);
    if (section) {
        section.classList.add('collapsed');
    }
}

// Show/hide body field based on method
document.getElementById('apiMethod').addEventListener('change', function() {
    const bodyGroup = document.getElementById('bodyGroup');
    const method = this.value;
    if (['POST', 'PUT', 'PATCH'].includes(method)) {
        bodyGroup.style.display = 'block';
    } else {
        bodyGroup.style.display = 'none';
    }
});

// Show/hide auth fields
document.getElementById('authType').addEventListener('change', function() {
    const authFields = document.getElementById('authFields');
    if (this.value !== 'None') {
        authFields.style.display = 'block';
    } else {
        authFields.style.display = 'none';
    }
});

// Parse JSON or return null
function parseJSON(value) {
    if (!value || value.trim() === '') return null;
    try {
        return JSON.parse(value);
    } catch (e) {
        return null;
    }
}

// Progress status bar functions
function showProgressStatus(title, subtitle, progress = 0, details = []) {
    const statusBar = document.getElementById('progressStatusBar');
    const statusTitle = document.getElementById('progressStatusTitle');
    const statusSubtitle = document.getElementById('progressStatusSubtitle');
    const progressBar = document.getElementById('progressBar');
    const progressDetails = document.getElementById('progressDetails');
    
    statusBar.style.display = 'block';
    statusTitle.textContent = title;
    statusSubtitle.textContent = subtitle;
    progressBar.style.width = `${progress}%`;
    
    if (details.length > 0) {
        progressDetails.innerHTML = details.map(d => `<div class="detail-item">${d}</div>`).join('');
    } else {
        progressDetails.innerHTML = '';
    }
    
    // Scroll to top to show status bar
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

function updateProgressStatus(title, subtitle, progress, details = []) {
    const statusTitle = document.getElementById('progressStatusTitle');
    const statusSubtitle = document.getElementById('progressStatusSubtitle');
    const progressBar = document.getElementById('progressBar');
    const progressDetails = document.getElementById('progressDetails');
    
    if (title) statusTitle.textContent = title;
    if (subtitle) statusSubtitle.textContent = subtitle;
    if (progress !== undefined) progressBar.style.width = `${progress}%`;
    
    if (details.length > 0) {
        progressDetails.innerHTML = details.map(d => `<div class="detail-item">${d}</div>`).join('');
    }
}

function showProgressSummary(passed, failed, errors) {
    const summary = document.getElementById('progressSummary');
    const summaryPassed = document.getElementById('summaryPassed');
    const summaryFailed = document.getElementById('summaryFailed');
    const summaryErrors = document.getElementById('summaryErrors');
    
    summary.style.display = 'flex';
    summaryPassed.textContent = `${passed} Passed`;
    summaryFailed.textContent = `${failed} Failed`;
    summaryErrors.textContent = `${errors} Errors`;
}

function hideProgressStatus() {
    document.getElementById('progressStatusBar').style.display = 'none';
}

// Show loading (only use when progress status bar is not active)
function showLoading(text = 'Processing your request...') {
    const progressBar = document.getElementById('progressStatusBar');
    // Only show loading indicator if progress bar is not visible
    if (!progressBar || progressBar.style.display === 'none') {
        document.getElementById('loadingIndicator').style.display = 'block';
        document.getElementById('loadingText').textContent = text;
    }
    document.getElementById('apiFormSection').style.display = 'none';
    document.getElementById('testCasesSection').style.display = 'none';
    document.getElementById('resultsSection').style.display = 'none';
}

// Hide loading
function hideLoading() {
    document.getElementById('loadingIndicator').style.display = 'none';
    document.getElementById('apiFormSection').style.display = 'block';
}

// Tab switching functionality
document.addEventListener('DOMContentLoaded', function() {
    const tabButtons = document.querySelectorAll('.tab-btn');
    const manualForm = document.querySelector('.manual-form');
    const curlSection = document.getElementById('curlImportSection');
    const swaggerSection = document.getElementById('swaggerImportSection');
    
    tabButtons.forEach(btn => {
        btn.addEventListener('click', function() {
            const tab = this.getAttribute('data-tab');
            
            // Update active tab
            tabButtons.forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            
            // Show/hide sections
            if (tab === 'manual') {
                manualForm.style.display = 'block';
                curlSection.style.display = 'none';
                swaggerSection.style.display = 'none';
            } else if (tab === 'curl') {
                manualForm.style.display = 'none';
                curlSection.style.display = 'block';
                swaggerSection.style.display = 'none';
            } else if (tab === 'swagger') {
                manualForm.style.display = 'none';
                curlSection.style.display = 'none';
                swaggerSection.style.display = 'block';
            }
        });
    });
    
    // Parse cURL button
    document.getElementById('parseCurlBtn')?.addEventListener('click', async function() {
        const curlInput = document.getElementById('curlInput').value.trim();
        const statusDiv = document.getElementById('curlParseStatus');
        
        if (!curlInput) {
            statusDiv.innerHTML = '<div class="import-status error">Please paste a cURL command</div>';
            return;
        }
        
        statusDiv.innerHTML = '<div class="import-status">Parsing cURL...</div>';
        
        try {
            const response = await fetch('/api/parse-curl', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({curl: curlInput})
            });
            
            const data = await response.json();
            
            if (data.success) {
                populateFormFromApiDetails(data.api_details);
                statusDiv.innerHTML = '<div class="import-status success">✓ Successfully parsed! Form filled automatically. Switch to Manual Entry tab to review/edit.</div>';
                
                // Switch to manual tab to show filled form
                setTimeout(() => {
                    document.querySelector('[data-tab="manual"]').click();
                }, 1000);
            } else {
                statusDiv.innerHTML = `<div class="import-status error">Error: ${data.error || 'Failed to parse cURL'}</div>`;
            }
        } catch (error) {
            statusDiv.innerHTML = `<div class="import-status error">Error: ${error.message}</div>`;
        }
    });
    
    // Parse Swagger button
    document.getElementById('parseSwaggerBtn')?.addEventListener('click', async function() {
        const swaggerInput = document.getElementById('swaggerInput').value.trim();
        const path = document.getElementById('swaggerPath').value.trim();
        const method = document.getElementById('swaggerMethod').value;
        const statusDiv = document.getElementById('swaggerParseStatus');
        
        if (!swaggerInput) {
            statusDiv.innerHTML = '<div class="import-status error">Please paste Swagger/OpenAPI JSON</div>';
            return;
        }
        
        if (!path || !method) {
            statusDiv.innerHTML = '<div class="import-status error">Please specify path and method</div>';
            return;
        }
        
        statusDiv.innerHTML = '<div class="import-status">Parsing Swagger...</div>';
        
        try {
            let swaggerJson;
            try {
                swaggerJson = JSON.parse(swaggerInput);
            } catch {
                statusDiv.innerHTML = '<div class="import-status error">Invalid JSON format</div>';
                return;
            }
            
            const response = await fetch('/api/parse-swagger', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    swagger: swaggerJson,
                    path: path,
                    method: method
                })
            });
            
            const data = await response.json();
            
            if (data.success) {
                populateFormFromApiDetails(data.api_details);
                statusDiv.innerHTML = '<div class="import-status success">✓ Successfully parsed! Form filled automatically. Switch to Manual Entry tab to review/edit.</div>';
                
                // Switch to manual tab to show filled form
                setTimeout(() => {
                    document.querySelector('[data-tab="manual"]').click();
                }, 1000);
            } else {
                statusDiv.innerHTML = `<div class="import-status error">Error: ${data.error || 'Failed to parse Swagger'}</div>`;
            }
        } catch (error) {
            statusDiv.innerHTML = `<div class="import-status error">Error: ${error.message}</div>`;
        }
    });
});

// Populate form fields from parsed API details
function populateFormFromApiDetails(apiDetails) {
    // Set URL
    if (apiDetails.url) {
        document.getElementById('apiUrl').value = apiDetails.url;
    }
    
    // Set method
    if (apiDetails.method) {
        document.getElementById('apiMethod').value = apiDetails.method;
        // Show body group for POST/PUT/PATCH
        if (['POST', 'PUT', 'PATCH'].includes(apiDetails.method)) {
            document.getElementById('bodyGroup').style.display = 'block';
        }
    }
    
    // Set description
    if (apiDetails.description) {
        document.getElementById('apiDescription').value = apiDetails.description;
    }
    
    // Set auth type and value
    if (apiDetails.auth_type && apiDetails.auth_type !== 'None') {
        document.getElementById('authType').value = apiDetails.auth_type;
        document.getElementById('authFields').style.display = 'block';
        if (apiDetails.auth_value) {
            document.getElementById('authValue').value = apiDetails.auth_value;
        }
    }
    
    // Set headers (excluding auth header if already set via auth fields)
    if (apiDetails.headers) {
        const headers = {...apiDetails.headers};
        // Remove auth headers if auth type is set separately
        if (apiDetails.auth_type !== 'None') {
            delete headers['Authorization'];
            delete headers['authorization'];
            delete headers['X-API-Key'];
            delete headers['x-api-key'];
        }
        document.getElementById('headers').value = JSON.stringify(headers, null, 2);
    }
    
    // Set params
    if (apiDetails.params) {
        document.getElementById('params').value = JSON.stringify(apiDetails.params, null, 2);
    }
    
    // Set body
    if (apiDetails.body) {
        if (typeof apiDetails.body === 'object') {
            document.getElementById('requestBody').value = JSON.stringify(apiDetails.body, null, 2);
        } else {
            document.getElementById('requestBody').value = apiDetails.body;
        }
        document.getElementById('bodyGroup').style.display = 'block';
    }
    
    // Set integration
    if (apiDetails.integration) {
        document.getElementById('integration').value = apiDetails.integration;
    }
    
    // Set test mode (always generic now)
    document.getElementById('testMode').value = 'generic';
    document.getElementById('selectedIntegration').value = '';

    // Always hide client and integration fields (generic mode only)
    const clientGroup = document.getElementById('clientGroup');
    const clientSelect = document.getElementById('client');
    const integrationGroup = document.getElementById('integrationGroup');

    if (clientGroup) clientGroup.style.display = 'none';
    if (clientSelect) {
        clientSelect.required = false;
        clientSelect.removeAttribute('required');
    }
    if (integrationGroup) integrationGroup.style.display = 'none';
    
    // Set client value if provided
    if (apiDetails.client) {
        document.getElementById('client').value = apiDetails.client;
    }
}

// Collect API details from form
function collectApiDetails() {
    const method = document.getElementById('apiMethod').value;
    const authType = document.getElementById('authType').value;
    const authValue = document.getElementById('authValue').value;
    
    let headers = parseJSON(document.getElementById('headers').value) || {};
    
    // Add auth header if provided
    if (authValue && authType !== 'None') {
        if (authType === 'Bearer Token') {
            headers['Authorization'] = `Bearer ${authValue}`;
        } else if (authType === 'API Key') {
            headers['X-API-Key'] = authValue;
        } else if (authType === 'Basic Auth') {
            headers['Authorization'] = `Basic ${authValue}`;
        }
    }
    
    // Set Content-Type for POST/PUT/PATCH if not provided
    if (['POST', 'PUT', 'PATCH'].includes(method) && !headers['Content-Type']) {
        headers['Content-Type'] = 'application/json';
    }
    
    const apiDetails = {
        description: document.getElementById('apiDescription').value.trim(),
        url: document.getElementById('apiUrl').value,
        method: method,
        headers: headers,
        body: parseJSON(document.getElementById('requestBody').value),
        params: parseJSON(document.getElementById('params').value) || {},
        auth_type: authType,
        integration: document.getElementById('integration').value || document.getElementById('selectedIntegration').value,
        client: document.getElementById('client').value,
        testMode: document.getElementById('testMode').value || 'generic'
    };
    
    return apiDetails;
}

// Generate test cases
document.getElementById('generateTestsBtn').addEventListener('click', async function() {
    const apiDetails = collectApiDetails();

    if (!apiDetails.url) {
        alert('Please enter an API URL');
        return;
    }


    // Hide form, show progress status bar (no need for duplicate loading indicator)
    document.getElementById('apiFormSection').style.display = 'none';
    showProgressStatus('Generating Test Cases', 'Connecting to AI service...', 10);
    
    try {
        const response = await fetch('/api/generate-tests', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(apiDetails)
        });

        // Check if response is ok
        if (!response.ok) {
            throw new Error(`Server error: ${response.status} ${response.statusText}`);
        }
        
        updateProgressStatus('Generating Test Cases', 'Processing AI response...', 50);
        
        const data = await response.json();
        
        if (data.success) {
            updateProgressStatus('Test Cases Generated', `Successfully generated ${data.test_cases.length} test cases`, 100, [
                `Generated ${data.test_cases.length} test cases`,
                'Ready for execution'
            ]);
            
            currentTestCases = data.test_cases;
            currentApiDetails = apiDetails;
            displayTestCases(data.test_cases);
            hideLoading();
            document.getElementById('testCasesSection').style.display = 'block';
            // Show test count badge
            document.getElementById('testCasesCount').textContent = `${data.test_cases.length} tests`;
            document.getElementById('testCasesCount').style.display = 'inline-block';
            // Expand the section when test cases are generated
            expandAccordion('testCasesSection');
            
            // Hide progress after 3 seconds
            setTimeout(() => {
                hideProgressStatus();
            }, 3000);
        } else {
            updateProgressStatus('Generation Failed', data.error || 'Unknown error', 0);
            alert('Error generating test cases: ' + (data.error || 'Unknown error'));
            hideLoading();
            document.getElementById('apiFormSection').style.display = 'block';
        }
    } catch (error) {
        console.error('Error generating test cases:', error);
        let errorMessage = error.message;
        if (error.message === 'Failed to fetch' || error.message.includes('fetch')) {
            errorMessage = 'Failed to connect to server. Please make sure the Flask server is running on http://localhost:5000';
        }
        updateProgressStatus('Error', errorMessage, 0);
        alert('Error: ' + errorMessage);
        hideLoading();
        document.getElementById('apiFormSection').style.display = 'block';
    }
});

// Generate and execute tests
document.getElementById('generateAndExecuteBtn').addEventListener('click', async function() {
    const apiDetails = collectApiDetails();
    
    if (!apiDetails.url) {
        alert('Please enter an API URL');
        return;
    }
    
    // Hide form, show progress status bar (no need for duplicate loading indicator)
    document.getElementById('apiFormSection').style.display = 'none';
    showProgressStatus('Generating Test Cases', 'Step 1/2: Connecting to AI service...', 5);
    
    try {
        console.log('Sending request with:', apiDetails);
        
        // Simulate progress updates during generation
        updateProgressStatus('Generating Test Cases', 'Step 1/2: Analyzing API details...', 15);
        
        const response = await fetch('/api/generate-and-execute', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(apiDetails)
        });

        updateProgressStatus('Generating Test Cases', 'Step 1/2: Processing AI response...', 30);

        // Check if response is ok
        if (!response.ok) {
            throw new Error(`Server error: ${response.status} ${response.statusText}`);
        }

        const data = await response.json();
        console.log('Response received:', data);
        
        if (data.success) {
            // Update for test generation completion
            updateProgressStatus('Test Cases Generated', `Step 1/2: Generated ${data.test_cases.length} test cases`, 50, [
                `Generated ${data.test_cases.length} test cases`
            ]);
            
            // Update for execution phase
            updateProgressStatus('Executing Tests', `Step 2/2: Executing ${data.test_cases.length} test cases...`, 60);
            
            // Simulate execution progress
            setTimeout(() => {
                updateProgressStatus('Executing Tests', `Step 2/2: Processing test results...`, 80);
            }, 500);
            
            // Calculate results
            let passed = 0, failed = 0, errors = 0;
            if (data.results) {
                data.results.forEach(result => {
                    if (result.status === 'PASSED') passed++;
                    else if (result.status === 'FAILED') failed++;
                    else if (result.status === 'ERROR') errors++;
                });
            }
            
            // Show completion
            updateProgressStatus('Execution Complete', `All tests executed successfully`, 100, [
                `Total: ${data.test_cases.length} test cases`,
                `Passed: ${passed} | Failed: ${failed} | Errors: ${errors}`
            ]);
            showProgressSummary(passed, failed, errors);
            
            currentTestCases = data.test_cases;
            currentApiDetails = apiDetails;
            window.currentResults = data.results; // Store results for Excel download
            displayTestCases(data.test_cases);
            displayResults(data.results);
            hideLoading();
            // Show both sections - test cases collapsed, results expanded
            document.getElementById('testCasesSection').style.display = 'block';
            document.getElementById('resultsSection').style.display = 'block';
            // Collapse test cases section, expand results section
            collapseAccordion('testCasesSection');
            expandAccordion('resultsSection');
            
            // Hide progress status bar after 3 seconds
            setTimeout(() => {
                hideProgressStatus();
            }, 3000);
        } else {
            updateProgressStatus('Error', data.error || 'Unknown error', 0);
            let errorMsg = 'Error: ' + (data.error || 'Unknown error');
            if (data.traceback) {
                console.error('Full error traceback:', data.traceback);
                errorMsg += '\n\nCheck browser console for details.';
            }
            alert(errorMsg);
            console.error('Error details:', data);
            hideLoading();
        }
    } catch (error) {
        updateProgressStatus('Request Error', error.message, 0);
        console.error('Request error:', error);
        alert('Error: ' + error.message + '\n\nCheck browser console for details.');
        hideLoading();
    }
});

// Execute all tests
document.getElementById('executeAllBtn').addEventListener('click', async function() {
    if (currentTestCases.length === 0) {
        alert('No test cases to execute');
        return;
    }
    
    // Hide form, show progress status bar (no need for duplicate loading indicator)
    document.getElementById('apiFormSection').style.display = 'none';
    showProgressStatus('Executing Tests', `Executing ${currentTestCases.length} test cases...`, 10);
    
    try {
        updateProgressStatus('Executing Tests', 'Sending test requests...', 30);
        
        const response = await fetch('/api/execute-tests', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                test_cases: currentTestCases,
                api_details: currentApiDetails
            })
        });
        
        updateProgressStatus('Executing Tests', 'Processing test results...', 70);
        
        const data = await response.json();
        
        if (data.success) {
            // Calculate results
            let passed = 0, failed = 0, errors = 0;
            data.results.forEach(result => {
                if (result.status === 'PASSED') passed++;
                else if (result.status === 'FAILED') failed++;
                else if (result.status === 'ERROR') errors++;
            });
            
            updateProgressStatus('Execution Complete', `All tests executed`, 100, [
                `Total: ${currentTestCases.length} test cases`,
                `Passed: ${passed} | Failed: ${failed} | Errors: ${errors}`
            ]);
            showProgressSummary(passed, failed, errors);
            
            window.currentResults = data.results; // Store results for Excel download
            displayTestCases(currentTestCases);
            displayResults(data.results);
            hideLoading();
            // Show both sections - test cases collapsed, results expanded
            document.getElementById('testCasesSection').style.display = 'block';
            document.getElementById('resultsSection').style.display = 'block';
            // Collapse test cases section, expand results section
            collapseAccordion('testCasesSection');
            expandAccordion('resultsSection');
            
            // Hide progress status bar after 3 seconds
            setTimeout(() => {
                hideProgressStatus();
            }, 3000);
        } else {
            updateProgressStatus('Execution Failed', data.error || 'Unknown error', 0);
            alert('Error executing tests: ' + (data.error || 'Unknown error'));
            hideLoading();
        }
    } catch (error) {
        updateProgressStatus('Error', error.message, 0);
        alert('Error: ' + error.message);
        hideLoading();
    }
});

// Normalize test type to match CSS classes
function normalizeTestType(testType) {
    if (!testType) return 'positive';
    
    const normalized = testType.toLowerCase().replace(/\s+/g, '_').replace(/[()]/g, '');
    
    // Map common variations to standard types
    const typeMap = {
        'positive': 'positive',
        'functional': 'functional',
        'negative': 'negative',
        'boundary': 'boundary',
        'edge_case': 'boundary',
        'security': 'security',
        'performance': 'performance',
        'integration': 'integration',
        'response_validation': 'response_validation',
        'optional': 'optional',
        'header_check': 'header_check',
        'localization': 'localization',
        'common_infrastructure': 'common_infrastructure',
        'business_functionality': 'business_functionality',
        'business_logic': 'business_functionality',
        'business_rule': 'business_functionality'
    };
    
    return typeMap[normalized] || normalized;
}

// Test cases pagination and filtering
let currentPage = 1;
let itemsPerPage = 10; // Default to 10
let filteredTestCases = [];
let currentViewMode = 'list'; // Default to list view

// Initialize view mode from radio button on page load
document.addEventListener('DOMContentLoaded', function() {
    const groupedRadio = document.querySelector('input[name="viewMode"][value="grouped"]');
    const listRadio = document.querySelector('input[name="viewMode"][value="list"]');
    if (listRadio && listRadio.checked) {
        currentViewMode = 'list';
    } else if (groupedRadio && groupedRadio.checked) {
        currentViewMode = 'grouped';
    }
});

// Display test cases with pagination and grouping
function displayTestCases(testCases) {
    // Store original test cases
    window.allTestCases = testCases;
    
    // Update test count badge
    const testCountBadge = document.getElementById('testCasesCount');
    if (testCountBadge) {
        testCountBadge.textContent = `${testCases.length} tests`;
        testCountBadge.style.display = 'inline-block';
    }
    
    // Apply filters
    applyTestCasesFilters();
    
    // Setup event listeners if not already set
    setupTestCasesControls();
}

function setupTestCasesControls() {
    // Search input
    const searchInput = document.getElementById('testCasesSearch');
    if (searchInput && !searchInput.hasAttribute('data-listener')) {
        searchInput.setAttribute('data-listener', 'true');
        searchInput.addEventListener('input', () => {
            currentPage = 1;
            applyTestCasesFilters();
        });
    }
    
    // Filter select
    const filterSelect = document.getElementById('testCasesFilter');
    if (filterSelect && !filterSelect.hasAttribute('data-listener')) {
        filterSelect.setAttribute('data-listener', 'true');
        filterSelect.addEventListener('change', () => {
            currentPage = 1;
            applyTestCasesFilters();
        });
    }
    
    // View mode toggle
    const viewModes = document.querySelectorAll('input[name="viewMode"]');
    viewModes.forEach(radio => {
        if (!radio.hasAttribute('data-listener')) {
            radio.setAttribute('data-listener', 'true');
            radio.addEventListener('change', (e) => {
                currentViewMode = e.target.value;
                currentPage = 1;
                applyTestCasesFilters();
            });
        }
    });
    
    // Items per page dropdown
    const perPageSelect = document.getElementById('testCasesPerPage');
    if (perPageSelect && !perPageSelect.hasAttribute('data-listener')) {
        perPageSelect.setAttribute('data-listener', 'true');
        perPageSelect.addEventListener('change', (e) => {
            itemsPerPage = parseInt(e.target.value);
            currentPage = 1;
            applyTestCasesFilters();
        });
    }
    
    // Pagination buttons
    const prevBtn = document.getElementById('prevPageBtn');
    const nextBtn = document.getElementById('nextPageBtn');
    if (prevBtn && !prevBtn.hasAttribute('data-listener')) {
        prevBtn.setAttribute('data-listener', 'true');
        prevBtn.addEventListener('click', () => {
            if (currentPage > 1) {
                currentPage--;
                applyTestCasesFilters();
            }
        });
    }
    if (nextBtn && !nextBtn.hasAttribute('data-listener')) {
        nextBtn.setAttribute('data-listener', 'true');
        nextBtn.addEventListener('click', () => {
            const totalPages = Math.ceil(filteredTestCases.length / itemsPerPage);
            if (currentPage < totalPages) {
                currentPage++;
                applyTestCasesFilters();
            }
        });
    }
}

function applyTestCasesFilters() {
    if (!window.allTestCases) return;
    
    const searchTerm = document.getElementById('testCasesSearch')?.value.toLowerCase() || '';
    const filterType = document.getElementById('testCasesFilter')?.value || 'all';
    
    // Filter test cases
    filteredTestCases = window.allTestCases.filter(testCase => {
        const matchesSearch = !searchTerm || 
            (testCase.test_name || '').toLowerCase().includes(searchTerm) ||
            (testCase.description || '').toLowerCase().includes(searchTerm) ||
            (testCase.test_type || '').toLowerCase().includes(searchTerm);
        
        const matchesFilter = filterType === 'all' || 
            normalizeTestType(testCase.test_type || 'positive') === filterType.toLowerCase();
        
        return matchesSearch && matchesFilter;
    });
    
    // Render based on view mode
    if (currentViewMode === 'grouped') {
        renderGroupedView();
    } else {
        renderListView();
    }
}

function renderGroupedView() {
    const container = document.getElementById('testCasesList');
    container.innerHTML = '';
    
    // Group by test type
    const grouped = {};
    filteredTestCases.forEach((testCase, index) => {
        const type = normalizeTestType(testCase.test_type || 'positive');
        if (!grouped[type]) {
            grouped[type] = [];
        }
        grouped[type].push({...testCase, originalIndex: index});
    });
    
    // Render groups
    Object.keys(grouped).sort().forEach(type => {
        const groupDiv = document.createElement('div');
        groupDiv.className = 'test-group';
        
        const header = document.createElement('div');
        header.className = 'test-group-header';
        header.onclick = () => toggleGroup(header);
        header.innerHTML = `
            <span class="group-icon">▼</span>
            <h3>${type.charAt(0).toUpperCase() + type.slice(1).replace(/_/g, ' ')}</h3>
            <span class="group-count">${grouped[type].length} test${grouped[type].length > 1 ? 's' : ''}</span>
        `;
        
        const content = document.createElement('div');
        content.className = 'test-group-content';
        
        grouped[type].forEach((testCase, idx) => {
            const item = document.createElement('div');
            item.innerHTML = renderTestCaseItem(testCase, idx + 1);
            content.appendChild(item.firstElementChild || item);
        });
        
        groupDiv.appendChild(header);
        groupDiv.appendChild(content);
        container.appendChild(groupDiv);
    });
    
    updatePagination();
}

function renderListView() {
    const container = document.getElementById('testCasesList');
    container.innerHTML = '';
    
    // Calculate pagination
    const startIndex = (currentPage - 1) * itemsPerPage;
    const endIndex = startIndex + itemsPerPage;
    const paginatedCases = filteredTestCases.slice(startIndex, endIndex);
    
    // Render test cases
    paginatedCases.forEach((testCase, idx) => {
        const item = document.createElement('div');
        item.innerHTML = renderTestCaseItem(testCase, startIndex + idx + 1);
        // Extract the actual test-case-item div
        const testCaseDiv = item.querySelector('.test-case-item') || item.firstElementChild;
        if (testCaseDiv) {
            container.appendChild(testCaseDiv);
        } else {
            container.appendChild(item);
        }
    });
    
    updatePagination();
}

function renderTestCaseItem(testCase, index) {
    return `
        <div class="test-case-item">
            <div class="test-case-header">
                <div>
                    <div class="test-case-title">${index + 1}. ${testCase.test_name || 'Untitled Test'}</div>
                    <span class="test-type ${normalizeTestType(testCase.test_type || 'positive')}">${(testCase.test_type || 'positive').toUpperCase()}</span>
                </div>
            </div>
            <div class="test-details">
                <strong>Method:</strong> ${testCase.method || 'N/A'} | 
                <strong>Expected Status:</strong> ${testCase.expected_status || 'N/A'}<br>
                <strong>URL:</strong> <code style="font-size: 0.9em;">${(testCase.url || 'N/A').substring(0, 80)}${(testCase.url || '').length > 80 ? '...' : ''}</code>
                <details class="expandable" style="margin-top: 8px;">
                    <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                        View Details
                    </summary>
                    <div style="margin-top: 8px;">
                        ${testCase.params && Object.keys(testCase.params).length > 0 ? `
                            <details class="expandable" style="margin-top: 8px;">
                                <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                                    <strong>Query Parameters</strong> (${Object.keys(testCase.params).length} param${Object.keys(testCase.params).length > 1 ? 's' : ''})
                                </summary>
                                <div class="json-viewer" style="margin-top: 8px;">
                                    <pre>${JSON.stringify(testCase.params, null, 2)}</pre>
                                </div>
                            </details>
                        ` : ''}
                        ${testCase.headers && Object.keys(testCase.headers).length > 0 ? `
                            <details class="expandable" style="margin-top: 8px;">
                                <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                                    <strong>Headers</strong> (${Object.keys(testCase.headers).length} header${Object.keys(testCase.headers).length > 1 ? 's' : ''})
                                </summary>
                                <div class="json-viewer" style="margin-top: 8px;">
                                    <pre>${JSON.stringify(testCase.headers, null, 2)}</pre>
                                </div>
                            </details>
                        ` : ''}
                        ${testCase.body && (typeof testCase.body === 'object' ? Object.keys(testCase.body).length > 0 : testCase.body) ? `
                            <details class="expandable" style="margin-top: 8px;">
                                <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                                    <strong>Request Body</strong>
                                </summary>
                                <div class="json-viewer" style="margin-top: 8px;">
                                    <pre>${JSON.stringify(testCase.body, null, 2)}</pre>
                                </div>
                            </details>
                        ` : ''}
                        ${testCase.description ? `<div style="margin-top: 8px;"><strong>Description:</strong> ${testCase.description}</div>` : ''}
                    </div>
                </details>
            </div>
        </div>
    `;
}

function updatePagination() {
    const pagination = document.getElementById('testCasesPagination');
    const pageInfo = document.getElementById('testCasesPageInfo');
    const prevBtn = document.getElementById('prevPageBtn');
    const nextBtn = document.getElementById('nextPageBtn');
    const pageNumbers = document.getElementById('testCasesPageNumbers');
    const perPageSelect = document.getElementById('testCasesPerPage');
    
    if (!pagination) return;
    
    // Only show pagination in list view
    if (currentViewMode === 'list') {
        const totalPages = Math.ceil(filteredTestCases.length / itemsPerPage);
        if (filteredTestCases.length > 0) {
            pagination.style.display = 'flex';
            
            // Update per page dropdown value
            if (perPageSelect) {
                perPageSelect.value = itemsPerPage;
            }
            
            // Update page info
            const startRow = (currentPage - 1) * itemsPerPage + 1;
            const endRow = Math.min(currentPage * itemsPerPage, filteredTestCases.length);
            if (pageInfo) {
                pageInfo.textContent = `Showing rows ${startRow} to ${endRow} of ${filteredTestCases.length}`;
            }
            
            // Update prev/next buttons
            if (prevBtn) prevBtn.disabled = currentPage === 1;
            if (nextBtn) nextBtn.disabled = currentPage === totalPages || totalPages === 0;
            
            // Generate page number buttons
            if (pageNumbers) {
                pageNumbers.innerHTML = '';
                if (totalPages > 0) {
                    const maxVisiblePages = 5;
                    let startPage = Math.max(1, currentPage - Math.floor(maxVisiblePages / 2));
                    let endPage = Math.min(totalPages, startPage + maxVisiblePages - 1);
                    
                    if (endPage - startPage < maxVisiblePages - 1) {
                        startPage = Math.max(1, endPage - maxVisiblePages + 1);
                    }
                    
                    for (let i = startPage; i <= endPage; i++) {
                        const pageBtn = document.createElement('button');
                        pageBtn.className = 'page-number-btn';
                        if (i === currentPage) {
                            pageBtn.classList.add('active');
                        }
                        pageBtn.textContent = i;
                        pageBtn.addEventListener('click', () => {
                            currentPage = i;
                            applyTestCasesFilters();
                        });
                        pageNumbers.appendChild(pageBtn);
                    }
                }
            }
        } else {
            pagination.style.display = 'none';
        }
    } else {
        pagination.style.display = 'none';
    }
}

function toggleGroup(header) {
    const group = header.parentElement;
    const content = group.querySelector('.test-group-content');
    const icon = header.querySelector('.group-icon');
    
    if (content.style.display === 'none') {
        content.style.display = 'block';
        icon.textContent = '▼';
    } else {
        content.style.display = 'none';
        icon.textContent = '▶';
    }
}

// Make toggleGroup globally accessible
window.toggleGroup = toggleGroup;

// Results pagination and filtering
let currentResultsPage = 1;
let resultsPerPage = 10; // Default to 10
let filteredResults = [];
let currentResultsViewMode = 'list'; // Default to list view

// Display results with pagination and grouping
function displayResults(results) {
    // Store original results
    window.allResults = results;
    
    // Calculate summary
    let passed = 0, failed = 0, errors = 0;
    results.forEach(result => {
        if (result.status === 'PASSED') passed++;
        else if (result.status === 'FAILED') failed++;
        else if (result.status === 'ERROR') errors++;
    });
    
    // Update summary badges
    document.getElementById('passedCount').textContent = `${passed} Passed`;
    document.getElementById('failedCount').textContent = `${failed} Failed`;
    document.getElementById('errorCount').textContent = `${errors} Errors`;
    
    // Apply filters
    applyResultsFilters();
    
    // Setup event listeners if not already set
    setupResultsControls();
}

function setupResultsControls() {
    // Search input
    const searchInput = document.getElementById('resultsSearch');
    if (searchInput && !searchInput.hasAttribute('data-listener')) {
        searchInput.setAttribute('data-listener', 'true');
        searchInput.addEventListener('input', () => {
            currentResultsPage = 1;
            applyResultsFilters();
        });
    }
    
    // Filter select
    const filterSelect = document.getElementById('resultsFilter');
    if (filterSelect && !filterSelect.hasAttribute('data-listener')) {
        filterSelect.setAttribute('data-listener', 'true');
        filterSelect.addEventListener('change', () => {
            currentResultsPage = 1;
            applyResultsFilters();
        });
    }
    
    // View mode toggle
    const viewModes = document.querySelectorAll('input[name="resultsViewMode"]');
    viewModes.forEach(radio => {
        if (!radio.hasAttribute('data-listener')) {
            radio.setAttribute('data-listener', 'true');
            radio.addEventListener('change', (e) => {
                currentResultsViewMode = e.target.value;
                currentResultsPage = 1;
                applyResultsFilters();
            });
        }
    });
    
    // Items per page dropdown
    const perPageSelect = document.getElementById('resultsPerPage');
    if (perPageSelect && !perPageSelect.hasAttribute('data-listener')) {
        perPageSelect.setAttribute('data-listener', 'true');
        perPageSelect.addEventListener('change', (e) => {
            resultsPerPage = parseInt(e.target.value);
            currentResultsPage = 1;
            applyResultsFilters();
        });
    }
    
    // Pagination buttons
    const prevBtn = document.getElementById('resultsPrevPageBtn');
    const nextBtn = document.getElementById('resultsNextPageBtn');
    if (prevBtn && !prevBtn.hasAttribute('data-listener')) {
        prevBtn.setAttribute('data-listener', 'true');
        prevBtn.addEventListener('click', () => {
            if (currentResultsPage > 1) {
                currentResultsPage--;
                applyResultsFilters();
            }
        });
    }
    if (nextBtn && !nextBtn.hasAttribute('data-listener')) {
        nextBtn.setAttribute('data-listener', 'true');
        nextBtn.addEventListener('click', () => {
            const totalPages = Math.ceil(filteredResults.length / resultsPerPage);
            if (currentResultsPage < totalPages) {
                currentResultsPage++;
                applyResultsFilters();
            }
        });
    }
}

function applyResultsFilters() {
    if (!window.allResults) return;
    
    const searchTerm = document.getElementById('resultsSearch')?.value.toLowerCase() || '';
    const filterStatus = document.getElementById('resultsFilter')?.value || 'all';
    
    // Filter results
    filteredResults = window.allResults.filter(result => {
        const matchesSearch = !searchTerm || 
            (result.test_name || '').toLowerCase().includes(searchTerm) ||
            (result.status || '').toLowerCase().includes(searchTerm) ||
            (result.error || '').toLowerCase().includes(searchTerm);
        
        const matchesFilter = filterStatus === 'all' || 
            (result.status || '').toUpperCase() === filterStatus;
        
        return matchesSearch && matchesFilter;
    });
    
    // Render based on view mode
    if (currentResultsViewMode === 'grouped') {
        renderGroupedResults();
    } else {
        renderListResults();
    }
}

function renderGroupedResults() {
    const container = document.getElementById('resultsList');
    container.innerHTML = '';
    
    // Group by status
    const grouped = {
        'PASSED': [],
        'FAILED': [],
        'ERROR': []
    };
    
    filteredResults.forEach((result, index) => {
        const status = result.status || 'ERROR';
        if (!grouped[status]) grouped[status] = [];
        grouped[status].push({...result, originalIndex: index});
    });
    
    // Render groups (Passed, Failed, Errors)
    ['PASSED', 'FAILED', 'ERROR'].forEach(status => {
        if (grouped[status].length === 0) return;
        
        const groupDiv = document.createElement('div');
        groupDiv.className = 'test-group';
        
        const statusColor = status === 'PASSED' ? 'var(--success-color)' : 
                           status === 'FAILED' ? 'var(--danger-color)' : 
                           'var(--error-color)';
        
        const header = document.createElement('div');
        header.className = 'test-group-header';
        header.onclick = () => toggleGroup(header);
        header.innerHTML = `
            <span class="group-icon">▼</span>
            <h3 style="color: ${statusColor};">${status}</h3>
            <span class="group-count" style="background: ${statusColor};">${grouped[status].length} test${grouped[status].length > 1 ? 's' : ''}</span>
        `;
        
        const content = document.createElement('div');
        content.className = 'test-group-content';
        
        grouped[status].forEach((result, idx) => {
            const item = document.createElement('div');
            item.innerHTML = renderResultItem(result, idx + 1);
            const resultDiv = item.querySelector('.result-item') || item.firstElementChild;
            if (resultDiv) {
                content.appendChild(resultDiv);
            } else {
                content.appendChild(item);
            }
        });
        
        groupDiv.appendChild(header);
        groupDiv.appendChild(content);
        container.appendChild(groupDiv);
    });
    
    updateResultsPagination();
}

function renderListResults() {
    const container = document.getElementById('resultsList');
    container.innerHTML = '';
    
    // Calculate pagination
    const startIndex = (currentResultsPage - 1) * resultsPerPage;
    const endIndex = startIndex + resultsPerPage;
    const paginatedResults = filteredResults.slice(startIndex, endIndex);
    
    // Render results
    paginatedResults.forEach((result, idx) => {
        const item = document.createElement('div');
        item.innerHTML = renderResultItem(result, startIndex + idx + 1);
        const resultDiv = item.querySelector('.result-item') || item.firstElementChild;
        if (resultDiv) {
            container.appendChild(resultDiv);
        } else {
            container.appendChild(item);
        }
    });
    
    updateResultsPagination();
}

function renderResultItem(result, index) {
    let statusClass = 'status-passed';
    if (result.status === 'FAILED') statusClass = 'status-failed';
    if (result.status === 'ERROR') statusClass = 'status-error';
    
    let metricsHtml = '';
    if (result.actual_status !== undefined) {
        metricsHtml = `
            <div class="result-metrics">
                <div class="metric">
                    <div class="metric-label">Status Code</div>
                    <div class="metric-value">${result.actual_status}</div>
                </div>
                <div class="metric">
                    <div class="metric-label">Response Time</div>
                    <div class="metric-value">${result.response_time_ms ? result.response_time_ms.toFixed(0) : 'N/A'} ms</div>
                </div>
            </div>
        `;
    }
    
    let responseHtml = '';
    if (result.response_body !== undefined) {
        responseHtml = `
            <details class="expandable">
                <summary style="cursor: pointer; color: var(--text-secondary); margin-top: 12px;">
                    <strong>Response Body</strong>
                </summary>
                <div class="json-viewer">
                    <pre>${JSON.stringify(result.response_body, null, 2)}</pre>
                </div>
            </details>
        `;
    }
    
    let requestDetailsHtml = '';
    if (result.request_details) {
        const reqDetails = result.request_details;
        let requestParts = [];
        
        if (reqDetails.url) {
            requestParts.push(`<div style="margin-bottom: 8px;"><strong>URL:</strong> <code style="background: var(--bg-secondary); padding: 2px 6px; border-radius: 4px;">${reqDetails.url}</code></div>`);
        }
        
        if (reqDetails.params && Object.keys(reqDetails.params).length > 0) {
            requestParts.push(`
                <details class="expandable" style="margin-top: 8px;">
                    <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                        <strong>Query Parameters</strong> (${Object.keys(reqDetails.params).length} param${Object.keys(reqDetails.params).length > 1 ? 's' : ''})
                    </summary>
                    <div class="json-viewer" style="margin-top: 8px;">
                        <pre>${JSON.stringify(reqDetails.params, null, 2)}</pre>
                    </div>
                </details>
            `);
        }
        
        if (reqDetails.headers && Object.keys(reqDetails.headers).length > 0) {
            requestParts.push(`
                <details class="expandable" style="margin-top: 8px;">
                    <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                        <strong>Headers</strong> (${Object.keys(reqDetails.headers).length} header${Object.keys(reqDetails.headers).length > 1 ? 's' : ''})
                    </summary>
                    <div class="json-viewer" style="margin-top: 8px;">
                        <pre>${JSON.stringify(reqDetails.headers, null, 2)}</pre>
                    </div>
                </details>
            `);
        }
        
        if (reqDetails.body && (typeof reqDetails.body === 'object' ? Object.keys(reqDetails.body).length > 0 : reqDetails.body)) {
            requestParts.push(`
                <details class="expandable" style="margin-top: 8px;">
                    <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                        <strong>Request Body</strong>
                    </summary>
                    <div class="json-viewer" style="margin-top: 8px;">
                        <pre>${JSON.stringify(reqDetails.body, null, 2)}</pre>
                    </div>
                </details>
            `);
        }
        
        if (requestParts.length > 0) {
            requestDetailsHtml = `
                <details class="expandable">
                    <summary style="cursor: pointer; color: var(--text-secondary); margin-top: 12px; font-weight: 600;">
                        <strong>Request Details</strong>
                    </summary>
                    <div style="margin-top: 12px;">
                        ${requestParts.join('')}
                    </div>
                </details>
            `;
        }
    }
    
    return `
        <div class="result-item">
            <div class="result-header">
                <div>
                    <div class="result-title">${index}. ${result.test_name || 'Unknown Test'}</div>
                    <div class="result-description">
                        Status: <span class="${statusClass}">${result.status}</span>
                        ${result.expected_status ? `| Expected: ${result.expected_status}` : ''}
                        ${result.actual_status ? `| Actual: ${result.actual_status}` : ''}
                        ${result.error ? `| Error: ${result.error.substring(0, 50)}${result.error.length > 50 ? '...' : ''}` : ''}
                    </div>
                </div>
            </div>
            ${metricsHtml}
            <details class="expandable" style="margin-top: 8px;">
                <summary style="cursor: pointer; color: var(--text-secondary); font-weight: 600;">
                    View Full Details
                </summary>
                <div style="margin-top: 8px;">
                    ${responseHtml}
                    ${requestDetailsHtml}
                    ${result.error ? `<div style="margin-top: 8px; padding: 12px; background: rgba(211, 47, 47, 0.1); border-radius: 6px; border-left: 3px solid var(--error-color);"><strong>Error:</strong> ${result.error}</div>` : ''}
                </div>
            </details>
        </div>
    `;
}

function updateResultsPagination() {
    const pagination = document.getElementById('resultsPagination');
    const pageInfo = document.getElementById('resultsPageInfo');
    const prevBtn = document.getElementById('resultsPrevPageBtn');
    const nextBtn = document.getElementById('resultsNextPageBtn');
    const pageNumbers = document.getElementById('resultsPageNumbers');
    const perPageSelect = document.getElementById('resultsPerPage');
    
    if (!pagination) return;
    
    // Only show pagination in list view
    if (currentResultsViewMode === 'list') {
        const totalPages = Math.ceil(filteredResults.length / resultsPerPage);
        if (filteredResults.length > 0) {
            pagination.style.display = 'flex';
            
            // Update per page dropdown value
            if (perPageSelect) {
                perPageSelect.value = resultsPerPage;
            }
            
            // Update page info
            const startRow = (currentResultsPage - 1) * resultsPerPage + 1;
            const endRow = Math.min(currentResultsPage * resultsPerPage, filteredResults.length);
            if (pageInfo) {
                pageInfo.textContent = `Showing rows ${startRow} to ${endRow} of ${filteredResults.length}`;
            }
            
            // Update prev/next buttons
            if (prevBtn) prevBtn.disabled = currentResultsPage === 1;
            if (nextBtn) nextBtn.disabled = currentResultsPage === totalPages || totalPages === 0;
            
            // Generate page number buttons
            if (pageNumbers) {
                pageNumbers.innerHTML = '';
                if (totalPages > 0) {
                    const maxVisiblePages = 5;
                    let startPage = Math.max(1, currentResultsPage - Math.floor(maxVisiblePages / 2));
                    let endPage = Math.min(totalPages, startPage + maxVisiblePages - 1);
                    
                    if (endPage - startPage < maxVisiblePages - 1) {
                        startPage = Math.max(1, endPage - maxVisiblePages + 1);
                    }
                    
                    for (let i = startPage; i <= endPage; i++) {
                        const pageBtn = document.createElement('button');
                        pageBtn.className = 'page-number-btn';
                        if (i === currentResultsPage) {
                            pageBtn.classList.add('active');
                        }
                        pageBtn.textContent = i;
                        pageBtn.addEventListener('click', () => {
                            currentResultsPage = i;
                            applyResultsFilters();
                        });
                        pageNumbers.appendChild(pageBtn);
                    }
                }
            }
        } else {
            pagination.style.display = 'none';
        }
    } else {
        pagination.style.display = 'none';
    }
}

// Toggle button removed - test cases are always visible but can be collapsed/expanded via accordion

// Download Excel report
document.getElementById('downloadExcelBtn').addEventListener('click', async function() {
    if (currentTestCases.length === 0) {
        alert('No test results to download. Please generate and execute tests first.');
        return;
    }
    
    try {
        // Get results from window object (stored after execution)
        let results = window.currentResults || [];
        
        // If no results available, try to get from execute-tests endpoint
        if (results.length === 0 && currentTestCases.length > 0) {
            showLoading('Preparing Excel report...');
            const response = await fetch('/api/execute-tests', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    test_cases: currentTestCases,
                    api_details: currentApiDetails
                })
            });
            
            const data = await response.json();
            if (data.success) {
                results = data.results;
                window.currentResults = results;
            } else {
                hideLoading();
                alert('Error getting test results: ' + (data.error || 'Unknown error'));
                return;
            }
        }
        
        // Check if we have results
        if (results.length === 0) {
            alert('Please execute tests first before downloading.');
            return;
        }
        
        hideLoading();
        
        // Download Excel
        const response = await fetch('/api/download-excel', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                test_cases: currentTestCases,
                results: results
            })
        });
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = response.headers.get('Content-Disposition')?.split('filename=')[1]?.replace(/"/g, '') || `API_Test_Results_${new Date().toISOString().replace(/[:.]/g, '-')}.xlsx`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
        } else {
            const error = await response.json();
            alert('Error downloading Excel: ' + (error.error || 'Unknown error'));
        }
    } catch (error) {
        console.error('Download error:', error);
        alert('Error downloading Excel report: ' + error.message);
    }
});

