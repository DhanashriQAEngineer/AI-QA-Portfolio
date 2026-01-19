# QA Testing Guide - AI-Powered API Testing Tool

## 🎯 Overview

This document provides comprehensive testing guidelines for the AI-Powered API Testing Tool. As a QA professional, use this guide to systematically test all features and ensure quality before release.

## 📋 Pre-Testing Setup

### Environment Requirements
- Python 3.8+
- Azure OpenAI account with active subscription
- Flask development environment
- Test API endpoints (use mock APIs or staging environments)

### Installation Verification
```bash
# Verify Python version
python --version  # Should be 3.8+

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Verify installations
pip list | grep -E "(flask|openai|requests)"
```

## 🧪 Testing Categories

### 1. **Installation & Setup Testing**

#### Test Case: Environment Setup
- **Objective**: Verify application installs and runs correctly
- **Steps**:
  1. Clone repository
  2. Create virtual environment
  3. Install dependencies
  4. Set up `.env` file with Azure OpenAI credentials
  5. Run `python app.py`
  6. Access `http://localhost:5000`

- **Expected Results**:
  - ✅ Application starts without errors
  - ✅ Web interface loads at localhost:5000
  - ✅ No console errors in browser
  - ✅ All UI elements visible and functional

#### Test Case: Azure OpenAI Integration
- **Objective**: Verify AI service connectivity
- **Prerequisites**: Valid Azure OpenAI credentials
- **Steps**:
  1. Start application with valid `.env`
  2. Enter valid API details
  3. Click "Generate Test Cases"
  4. Monitor network requests and responses

- **Expected Results**:
  - ✅ AI generates test cases without errors
  - ✅ No authentication failures
  - ✅ Reasonable response time (< 30 seconds)

### 2. **UI/UX Testing**

#### Test Case: Interface Responsiveness
- **Objective**: Verify UI works across different screen sizes
- **Test Data**: Various screen resolutions (1920x1080, 1366x768, 768x1024, 375x667)
- **Steps**:
  1. Resize browser window
  2. Test on mobile/tablet/desktop
  3. Verify all elements remain accessible

#### Test Case: Form Validation
- **Objective**: Test input validation and error handling
- **Test Scenarios**:
  - Empty required fields
  - Invalid URLs
  - Malformed JSON
  - Invalid authentication data

### 3. **Core Functionality Testing**

#### Test Case: Manual API Entry
- **Objective**: Test manual API configuration
- **Test Data**:
  ```json
  {
    "url": "https://jsonplaceholder.typicode.com/users",
    "method": "GET",
    "description": "Retrieve all users"
  }
  ```
- **Steps**:
  1. Fill form manually
  2. Generate test cases
  3. Execute tests
  4. Verify results

#### Test Case: cURL Import
- **Objective**: Test cURL command parsing
- **Test Data**:
  ```bash
  curl -X POST "https://api.example.com/users" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer token123" \
  -d '{"name":"John","email":"john@example.com"}'
  ```
- **Steps**:
  1. Paste cURL command
  2. Click "Parse cURL"
  3. Verify auto-populated fields
  4. Generate and execute tests

#### Test Case: Swagger/OpenAPI Import
- **Objective**: Test OpenAPI specification parsing
- **Test Data**: Sample OpenAPI JSON
- **Steps**:
  1. Paste Swagger JSON
  2. Select path and method
  3. Click "Parse Swagger"
  4. Verify form population

### 4. **AI Test Generation Testing**

#### Test Case: Test Case Quality
- **Objective**: Verify AI generates relevant, comprehensive test cases
- **Evaluation Criteria**:
  - ✅ Covers functional scenarios
  - ✅ Includes negative testing
  - ✅ Contains boundary conditions
  - ✅ Addresses security concerns
  - ✅ Tests performance aspects

#### Test Case: Test Case Diversity
- **Objective**: Ensure variety in generated tests
- **Verification**:
  - Different HTTP methods (GET, POST, PUT, DELETE)
  - Various data types (strings, numbers, objects, arrays)
  - Error conditions and edge cases
  - Authentication scenarios

### 5. **Test Execution Testing**

#### Test Case: Real API Testing
- **Objective**: Test against real APIs
- **Test APIs**:
  - JSONPlaceholder (https://jsonplaceholder.typicode.com)
  - ReqRes (https://reqres.in)
  - GitHub API (https://api.github.com)
  - REST Countries (https://restcountries.com)

#### Test Case: Error Handling
- **Objective**: Test application behavior with failures
- **Scenarios**:
  - Network timeouts
  - Invalid API responses
  - Authentication failures
  - Rate limiting
  - Server errors (5xx)

### 6. **Performance Testing**

#### Test Case: Response Time
- **Objective**: Verify acceptable performance
- **Metrics**:
  - Test case generation: < 30 seconds
  - Individual test execution: < 10 seconds
  - UI responsiveness: < 2 seconds

#### Test Case: Memory Usage
- **Objective**: Monitor resource consumption
- **Tools**: Task Manager / Activity Monitor
- **Acceptable Limits**: < 500MB RAM usage

### 7. **Security Testing**

#### Test Case: Input Sanitization
- **Objective**: Prevent injection attacks
- **Test Data**: Malicious inputs
  - SQL injection: `'; DROP TABLE users; --`
  - XSS: `<script>alert('XSS')</script>`
  - Command injection: `; rm -rf /`

#### Test Case: Credential Protection
- **Objective**: Ensure sensitive data is not exposed
- **Verification**:
  - API keys not logged in console
  - Credentials not stored in local storage
  - No sensitive data in error messages

### 8. **Cross-Browser Testing**

#### Test Case: Browser Compatibility
- **Objective**: Verify functionality across browsers
- **Browsers**: Chrome, Firefox, Safari, Edge
- **Versions**: Latest 2 versions of each

### 9. **Data Export Testing**

#### Test Case: Excel Export
- **Objective**: Verify test results export correctly
- **Verification**:
  - File downloads successfully
  - Contains all test results
  - Proper formatting and data structure
  - File opens in Excel/LibreOffice

## 📊 Test Case Template

### Template for Writing Test Cases

```markdown
**Test Case ID**: TC_API_001
**Test Case Name**: Verify Manual API Entry
**Objective**: Ensure users can manually enter API details
**Preconditions**:
- Application is running
- User has valid API endpoint details
**Test Steps**:
1. Navigate to application
2. Select "Manual Entry" tab
3. Fill in URL field
4. Select HTTP method
5. Add description
6. Click "Generate Test Cases"
**Expected Results**:
- Form accepts input
- Test cases generate successfully
- No validation errors
**Actual Results**:
- [To be filled during testing]
**Pass/Fail**: [PASS/FAIL]
**Comments**: [Any observations]
```

## 🔧 Testing Tools & Utilities

### Recommended Tools
- **Browser Developer Tools**: Network tab, Console
- **Postman**: API testing comparison
- **Mockoon**: Mock API server for testing
- **Wireshark**: Network traffic analysis
- **BrowserStack**: Cross-browser testing

### Test Data Sources
- **Public APIs**: JSONPlaceholder, ReqRes, GitHub API
- **Mock Data**: Use JSON Generator, Mockaroo
- **Edge Cases**: Empty strings, null values, special characters

## 📋 Regression Testing Checklist

### Pre-Release Checklist
- [ ] All manual test cases executed
- [ ] Cross-browser testing completed
- [ ] Performance benchmarks met
- [ ] Security testing passed
- [ ] Error handling verified
- [ ] Data export functionality working
- [ ] Documentation updated

### Post-Release Monitoring
- [ ] Error logs monitored
- [ ] User feedback collected
- [ ] Performance metrics tracked
- [ ] Azure OpenAI usage monitored

## 🚨 Common Issues & Solutions

### Issue: Application Won't Start
**Symptoms**: Flask app fails to start
**Solutions**:
- Check Python version (3.8+ required)
- Verify all dependencies installed
- Check `.env` file exists with correct credentials
- Ensure port 5000 is available

### Issue: AI Generation Fails
**Symptoms**: Test case generation fails
**Solutions**:
- Verify Azure OpenAI credentials
- Check API quota and limits
- Test network connectivity
- Review API endpoint validity

### Issue: UI Elements Not Working
**Symptoms**: Buttons/forms not responsive
**Solutions**:
- Clear browser cache
- Check browser console for JavaScript errors
- Verify static files are served correctly
- Test on different browsers

## 📞 Support & Reporting

### Bug Report Template
```
**Title**: [Descriptive bug title]
**Environment**: Browser, OS, Python version
**Steps to Reproduce**:
1. [Step 1]
2. [Step 2]
3. [Step 3]
**Expected Behavior**: [What should happen]
**Actual Behavior**: [What actually happens]
**Screenshots**: [Attach if applicable]
**Additional Context**: [Any other information]
```

### Severity Levels
- **Critical**: Application crash, data loss, security issues
- **High**: Major functionality broken
- **Medium**: Feature partially broken
- **Low**: Minor UI issues, cosmetic problems

## 🎯 Success Criteria

### Quality Gates
- **Code Coverage**: Minimum 80% (if unit tests exist)
- **Performance**: All operations < 30 seconds
- **Compatibility**: Works on all major browsers
- **Security**: No critical vulnerabilities
- **Usability**: Intuitive interface, clear error messages

### Exit Criteria
- All critical and high-severity bugs fixed
- All test cases passing
- Performance benchmarks met
- Cross-browser compatibility verified
- Security testing completed
- Documentation updated

---

**Remember**: Quality is not an act, it's a habit. Test thoroughly, document findings, and ensure a great user experience! 🧪✨