import os
import sys
import json
import re
import requests
from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
from langchain_openai import AzureChatOpenAI
from openai import AzureOpenAI
from typing import Dict, List, Any
import traceback
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from datetime import datetime
import io

# Fix Windows encoding issues
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Azure OpenAI configuration
endpoint = ""
deployment = ""
subscription_key = ""
api_version = ""

# Initialize Azure OpenAI client
client = AzureOpenAI(
    azure_endpoint=endpoint,
    api_key=subscription_key,
    api_version=api_version
)

# Initialize chat model lazily to handle potential initialization errors
chat = None

def get_chat_model():
    """Get or initialize the AzureChatOpenAI model."""
    global chat
    if chat is None:
        try:
            chat = AzureChatOpenAI(
                azure_endpoint=endpoint,
                azure_deployment=deployment,
                api_key=subscription_key,
                api_version=api_version,
                temperature=0.3,  # Slightly increased for more variation
                max_tokens=16000   # Increased to allow for maximum comprehensive test cases
            )
        except Exception as e:
            print(f"Warning: Could not initialize LangChain chat model: {e}")
            print("Falling back to direct Azure OpenAI client")
            chat = None
    return chat


def generate_test_cases_by_category(api_details: Dict[str, Any], category: str, count: int = None) -> List[Dict[str, Any]]:
    """Generate test cases for a specific category."""
    try:
        category_prompts = {
            'functional': {
                'name': 'Functional (Positive Test Cases)',
                'instructions': """Generate comprehensive functional test cases covering ALL of the following aspects:
- Validate API returns expected response for valid request
- Verify correct HTTP method (GET, POST, PUT, DELETE)
- Check correct status codes (200, 201, 204, etc.)
- Validate required headers are present in request and response
- Verify response matches API schema (fields, data types, structure)
- Validate business logic (correct calculations, values, workflow)
- Verify optional fields work when passed and when omitted
- Verify pagination works properly (if applicable) - including page=1, limit=10, last page with fewer results
- Validate sorting and filtering parameters - ascending/descending, valid/invalid filter values
- Validate default values applied when fields not passed
- Verify response count matches total in metadata
- Verify no duplicate records returned
- Verify cache headers present (if caching supported)
- Verify consistent ordering when sorted
- For GET: Verify GET with additional unsupported param → ignored or 400
- For GET: Verify date filter range (from/to) works
- For POST: Verify resource persisted (GET after POST to confirm)
- For POST: Verify timestamp generated automatically
- For POST: Verify enum field accepts valid values only
- For POST: Verify zero-length array handled gracefully
- For POST: Verify idempotency (duplicate POST behavior)

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'negative': {
                'name': 'Negative (Invalid Inputs)',
                'instructions': """Generate comprehensive negative test cases covering ALL of the following aspects:
- API should return proper error for invalid inputs
- Invalid HTTP method returns 405
- Missing mandatory fields returns validation error
- Invalid data format (text in numeric fields, wrong types)
- Empty body request behavior
- Invalid auth token/API key (if auth is present)
- Invalid content-type header (send text instead of JSON)
- Content-Type missing → 415 Unsupported Media Type
- Incorrect endpoint URL → 404
- SQL injection or script injection attempt
- Pass future date / past date where not allowed
- For GET: Invalid query parameter name → 400
- For GET: Invalid path param (wrong ID format) → 400/404
- For GET: Empty param value (param=) → 400
- For GET: Large param value (overflow or 414 URL too long)
- For POST: Extra unknown field → ignored or error (test both behaviors)
- For POST: Invalid enum value → 400
- For POST: Invalid JSON syntax → 400
- For POST: Null instead of object → 400
- For POST: Extremely long string input (> max length) → 400/422
- For POST: JSON with unexpected nested structure → 400/422
- For POST: Sending integer where array expected → 400/422
- For POST: POST without Content-Length header → test behavior
- For POST: Invalid JSON encoding (UTF-16 instead of UTF-8) → 400
- For POST: Payload field names in wrong case (camel vs snake) → test behavior
- Auth token expired → 403 (different from 401 unauthorized)
- Accessing restricted endpoint → 403 Forbidden
- Duplicate unique field → 409 Conflict (for POST)

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'boundary': {
                'name': 'Boundary Test Cases',
                'instructions': """Generate comprehensive boundary test cases covering ALL of the following aspects:
- Very large values in input (max length strings, high numbers)
- Very small values / minimum allowed values
- Boundary date values (epoch, current date, future limit)
- Empty list vs single item vs huge list in payload
- Null vs blank vs missing field scenarios
- Special characters in inputs (&, %, ?, emojis 🫠)

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'security': {
                'name': 'Security Test Cases',
                'instructions': """Generate comprehensive security test cases covering ALL of the following aspects:
- Validate HTTPS enforced (if applicable) - HTTP should redirect to HTTPS
- Token / API key expiry handling (if auth present)
- Input sanitization
- Sensitive info not shown in response (PII masking)
- Verify no hard-coded credentials
- Broken auth or access checks (try accessing someone else's data)
- Broken Object-Level Authorization (BOLA) - accessing another tenant/user's data
- SQL injection attempts
- XSS injection attempts
- Path traversal attempts
- Token replay / reuse attack attempt
- Auth bypass attempt via URL param
- CSRF protection (if applicable) - test CSRF token validation
- Rate limit exceeded → 429 Too Many Requests
- Validate JWT signature integrity (if JWT used)
- Plaintext password exposure prevention
- Verify no sensitive headers exposed (server stack info, internal paths)

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'response_validation': {
                'name': 'Response Validation',
                'instructions': """Generate comprehensive response validation test cases covering ALL of the following aspects:

Response Headers:
- Verify content-type header = application/json (or expected format)
- Verify CORS headers present (Access-Control-Allow-Origin, etc.)
- Verify cache headers present (if caching supported)
- Verify no sensitive headers exposed (server stack info, internal paths)

Response Schema & Structure:
- Verify 200 response schema (fields, types, structure)
- Verify error schema for 400/401/403/404/409/422/429/500 responses
- Verify consistent success schema (meta, data structure)
- Verify response structure matches expected schema/contract
- Verify consistent casing of field names (camelCase vs snake_case)

Response Body Content:
- Check response body field values and formats
- Check correct error codes and messages in error responses
- Verify JSON/XML formatting correctness (valid syntax)
- Verify array field is non-empty (when expected)
- Verify empty result → valid empty array (not null)
- Verify numeric precision in response fields
- Verify response size (bytes) within acceptable limits

Date/Time Validation:
- Validate timestamp format (ISO 8601) - verify always in UTC
- Verify date/time fields always in UTC timezone

Pagination & Ordering:
- Verify pagination metadata keys present (total, page, limit, etc.)
- Verify consistent ordering when sorted (ascending/descending)
- Verify response count matches total in metadata

Error Response Validation:
- Verify no stack trace exposed in error responses
- Verify error messages are user-friendly and don't leak internal details

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'performance': {
                'name': 'Performance Test Cases',
                'instructions': """Generate comprehensive performance test cases covering ALL of the following aspects:
- API response time SLA check (e.g. <200ms for GET, <1s for POST)
- Load testing with multiple parallel requests (e.g., 50 parallel requests → stable)
- Stress test scenarios (indicate expected behavior and degradation tolerance)
- Spike test scenarios (sudden load, indicate expected behavior)
- Memory leak behavior during long runs (indicate expected behavior)
- Memory usage stability under repetitive POSTs
- Rate-limit behavior under heavy load
- Response integrity under concurrent POSTs
- API works correctly behind gateway/load balancer
- Response time within SLA (<500 ms for GET, <1s for POST)

Note: For actual load/stress testing, describe the scenario but execution will be single request.
Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'integration': {
                'name': 'Integration & Dependency Test Cases',
                'instructions': """Generate comprehensive integration test cases covering ALL of the following aspects:
- API behavior when downstream dependency is slow (simulate with timeout)
- Dependency returns 500 error (simulate with mock) → 502 Bad Gateway
- Dependency returns incorrect/malformed response (simulate scenario)
- Retry logic if configured (test retry scenarios)
- Retry headers (Retry-After) present when rate-limited
- Queue / event processing if async (describe async behavior) → 202 Accepted
- Background job trigger verified
- Database rollback on failure (for POST)
- Bulk POST (array of records) processing
- Cross-service event propagation (Kafka, queue, etc.)
- Circuit breaker behavior when dependency fails
- Dependency timeout handling
- Load balancer health-check endpoint returns 200
- Graceful error message when system unavailable

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            },
            'optional': {
                'name': 'Optional/Nullable Fields',
                'instructions': 'Generate comprehensive test cases testing optional fields: null values, missing optional fields, various combinations. Generate as many test cases as needed to cover all possible optional field scenarios.'
            },
            'header_check': {
                'name': 'Header/Content-Type Validation',
                'instructions': 'Generate comprehensive test cases for header validation: missing headers, wrong Content-Type, invalid headers. Generate as many test cases as needed to cover all header validation scenarios.'
            },
            'localization': {
                'name': 'Localization',
                'instructions': 'Generate comprehensive test cases with non-English characters, emojis, special characters if applicable. Generate as many test cases as needed to cover all localization scenarios.'
            },
            'common_infrastructure': {
                'name': 'Common Infrastructure & Standards',
                'instructions': """Generate comprehensive test cases covering ALL common infrastructure and API standards aspects:
- Endpoint reachable (DNS, SSL certificate validation)
- HTTPS redirection from HTTP → 301/302 redirect
- Proper HTTP verbs supported (no unexpected methods) → 405 for unsupported methods
- CORS policy validation (preflight OPTIONS request)
- Rate limiting (429 Too Many Requests) with X-RateLimit-Limit header
- Timeout behavior under latency
- API versioning consistency (v1, v2) - test version in URL/header
- Consistent error schema across all endpoints
- Consistent success schema (meta, data structure)
- Validate mandatory headers (Content-Type, Accept, Authorization)
- Validate correlation ID present for tracing (X-Request-ID, X-Correlation-ID)
- Verify response compression (gzip/br) - Accept-Encoding header
- Verify logging / audit events triggered (check logs)
- Verify monitoring metrics exported
- Verify content negotiation (JSON/XML) - Accept header
- Verify correct language/localization response - Accept-Language header
- Verify secure headers (X-Frame-Options, X-Content-Type-Options, X-XSS-Protection)
- Verify same-origin policy not violated
- Verify correct caching headers (Cache-Control, ETag, Last-Modified)
- Verify date/time fields always in UTC
- Verify consistent pagination behavior across APIs
- Verify consistent rate limit headers (X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset)
- Verify consistent API naming conventions
- Verify dependency timeout handling
- Verify circuit breaker behavior when dependency fails
- Verify load balancer health-check endpoint returns 200
- Verify no stack trace exposed in error
- Verify numeric precision in response fields
- Verify response size (bytes) within limits
- Verify retry headers (Retry-After) present when rate-limited
- Verify backward compatibility with previous schema
- Verify forward compatibility (ignore unknown fields)
- Verify consistent locale/charset in headers (Content-Type charset)
- Verify log correlation IDs unique per request
- Verify idempotency key handling (for POST/PUT) - Idempotency-Key header
- Verify graceful error message when system unavailable → 503 Service Unavailable

Generate as many test cases as needed to comprehensively cover ALL aspects listed above."""
            }
        }
        
        if category not in category_prompts:
            return []
        
        cat_info = category_prompts[category]
        
        method = api_details.get('method', 'GET').upper()
        base_url = api_details.get('url', '')
        
        # Determine category short name for test ID
        category_short = {
            'functional': 'FUNC',
            'negative': 'NEG',
            'boundary': 'BOUND',
            'security': 'SEC',
            'response_validation': 'RESP',
            'performance': 'PERF',
            'integration': 'INT',
            'optional': 'OPT',
            'header_check': 'HEAD',
            'localization': 'LOC',
            'common_infrastructure': 'INFRA'
        }.get(category, 'TEST')
        
        # Build example test case structure with full schema
        example_structure = {
            "test_id": f"TC_{method}_{category_short}_001",
            "category": cat_info['name'],
            "description": "Detailed description of what this test case validates",
            "priority": "P0",
            "preconditions": "Any required setup or prerequisites (or empty string)",
            "input": {
                "method": method,
                "url": base_url,
                "headers": api_details.get('headers', {}),
                "params": api_details.get('params', {}),
                "body": api_details.get('body', {})
            },
            "expected_result": {
                "status_code": 200,
                "response_assertions": [
                    "body.items is array and length >= 1",
                    "body.items[0].id is integer",
                    "header.Content-Type equals 'application/json'",
                    "status_code equals 200"
                ],
                "response_time_ms": "<=500",
                "error_code": None,
                "error_message": None,
                "notes": "Any assumptions or inferred schema details"
            },
            "notes": "If schema is inferred, enumerate exact assumptions here"
        }
        examples_text = f"""Here is an example test case showing the required structure:

Example Test Case:
{json.dumps(example_structure, indent=2)}

IMPORTANT: For error cases, include error_code and error_message. For success cases, include detailed response_assertions."""
        
        api_description = api_details.get('description', '').strip()
        description_section = ""
        if api_description:
            description_section = f"""
IMPORTANT API FUNCTIONALITY DESCRIPTION:
{api_description}

Use this description to understand:
- What the API does and its purpose
- Business logic and rules
- Expected behavior
- Validation requirements
- Data constraints
- Edge cases specific to this API
"""
        
        # ========== COMMON PROMPT SECTIONS (Shared between GET and POST) ==========
        common_prompt_intro = """You are an expert QA automation engineer and a strict test-case author specializing in insurance domain. Your goal is to generate **high-accuracy**, **automation-ready** test cases for the provided API details.

I am an expert API QA Engineer specializing in insurance domain. My goal is to generate well-structured, realistic, and comprehensive API test cases.

==== TOP-LEVEL INSTRUCTIONS ====

1. Understand the purpose of the API from its name, description, and request details."""

        common_prompt_general = """
2. Provide at least **4 test cases** for this category. If generating for multiple categories, provide at least 25 total test cases for complex APIs, minimum 10 for simple APIs.

3. Use realistic data values (e.g., real-looking emails like "john.doe@example.com", dates in ISO 8601 format like "2024-01-15T10:30:00Z", integers within reasonable ranges, realistic insurance domain data). **AVOID placeholders like "test123" or "dummy" unless explicitly needed for negative testing**.

4. Number test IDs as `TC_{{METHOD}}_{{CATEGORY_SHORT}}_{{NNN}}` (e.g., `TC_GET_FUNC_001`, `TC_POST_NEG_002`). Use format: TC_{method}_{category_short}_XXX where XXX is 001, 002, 003, etc.

5. For all error cases include expected `error_code` (e.g., "RESOURCE_NOT_FOUND", "VALIDATION_ERROR", "UNAUTHORIZED", "FORBIDDEN", "CONFLICT", "UNSUPPORTED_MEDIA_TYPE", "RATE_LIMIT_EXCEEDED", "SERVICE_UNAVAILABLE") and `error_message` (exact string or regular expression pattern like /missing required parameter/i). Map correct HTTP status codes: 400 (validation), 401 (unauthorized), 403 (forbidden), 404 (not found), 409 (conflict), 415 (unsupported media type), 422 (unprocessable entity), 429 (rate limit), 500 (server error), 502 (bad gateway), 503 (service unavailable).

6. For security tests include auth-missing, auth-invalid, data-leak checks (PII), and injection attempts (SQL/XSS) in parameters/body.

7. For performance/limit checks include response SLA expectation (e.g., response_time_ms <= 500ms)."""

        common_schema_instructions = """
SCHEMA VALIDATION REQUIREMENTS:
1. If schema is provided in API details, use it as authoritative source
2. If schema is not provided, infer schema from endpoint name, description, and request/response examples
3. Clearly state all assumptions in the 'notes' field of each test case
4. Validate both INPUT SCHEMA (request body/params structure, field types, required vs optional) and OUTPUT SCHEMA (response structure, field types, data formats)
5. For input schema: test required fields, optional fields, data types, nested objects, arrays
6. For output schema: validate response structure matches expected schema, field existence, types, formats"""

        common_response_assertions = """
==== RESPONSE ASSERTIONS REQUIREMENTS ====

The `response_assertions` array MUST include explicit, actionable checks. Examples:

FOR NOT-FOUND (404):
- "status_code equals 404"
- "body.error.code equals 'RESOURCE_NOT_FOUND'"
- "body.error.message matches /resource not found/i"

FOR BAD REQUEST (400):
- "status_code equals 400"
- "body.error.code equals 'VALIDATION_ERROR'"
- "body.error.message matches /missing required parameter/i"

FOR UNAUTHORIZED (401):
- "status_code equals 401"
- "body.error.code equals 'UNAUTHORIZED'"
- "body.error.message matches /unauthorized|invalid.*token/i"

FOR FORBIDDEN (403):
- "status_code equals 403"
- "body.error.code equals 'FORBIDDEN'"
- "body.error.message matches /forbidden|access.*denied/i"

FOR CONFLICT (409):
- "status_code equals 409"
- "body.error.code equals 'CONFLICT' or 'DUPLICATE'"
- "body.error.message matches /duplicate|already exists/i"

FOR UNSUPPORTED MEDIA TYPE (415):
- "status_code equals 415"
- "body.error.code equals 'UNSUPPORTED_MEDIA_TYPE'"
- "body.error.message matches /unsupported.*media.*type/i"

FOR TOO MANY REQUESTS (429):
- "status_code equals 429"
- "header.Retry-After is present"
- "header.X-RateLimit-Limit is present"
- "body.error.code equals 'RATE_LIMIT_EXCEEDED'"

FOR SERVICE UNAVAILABLE (503):
- "status_code equals 503"
- "body.error.code equals 'SERVICE_UNAVAILABLE'"
- "body.error.message matches /service.*unavailable|temporarily.*unavailable/i"

FOR SQL INJECTION ATTEMPT:
- "status_code is in [400, 422]"
- "body.error.message does not contain stack trace"
- "body.error.message does not echo raw payload"

==== PRIORITY LEVELS ====
- P0: Critical functionality, core business logic, security vulnerabilities
- P1: Important features, major edge cases
- P2: Nice-to-have validations, minor edge cases

==== CRITICAL REQUIREMENTS ====

1. Generate at least 4 test cases for this category
2. Use realistic data values - avoid placeholders like "test123"
3. Include detailed response_assertions for each test case
4. For error cases, include error_code and error_message (exact or regex pattern)
5. Include response_time_ms expectation where applicable
6. Mark all assumptions in 'notes' field, especially if schema is inferred
7. Be precise with wording in response_assertions - prefer exact expected strings or regular expressions
8. Each test case must be actionable and automatable with concrete input values

==== TEST CASE DATA REQUIREMENTS ====

CRITICAL: All test cases MUST use the base API structure (headers, params, body) as a foundation and modify it appropriately:

1. **Functional/Positive Test Cases:**
   - Start with base API headers, params, and body
   - Use VALID, realistic data values that match the API schema
   - Ensure all required fields are present with proper data types
   - Example: If base body has {{"email": "user@example.com", "name": "John"}}, use similar valid values

2. **Negative Test Cases:**
   - Start with base API structure
   - Modify to be INVALID: remove required fields, use wrong data types, invalid formats
   - Example: Remove "email" field or set it to invalid format like "not-an-email"

3. **Security Test Cases (XSS, SQL injection, etc.):**
   - Start with base API structure
   - Inject malicious payloads into appropriate fields:
     * For GET: Put payload in "params" (see method-specific examples below)
     * For POST/PUT/PATCH: Put payload in "body" (see method-specific examples below)
   - Keep other fields valid to test if API properly sanitizes the malicious input

4. **Boundary Test Cases:**
   - Start with base API structure
   - Use boundary values: min, max, empty, null, very large values

DO NOT create test cases with completely empty params/body/headers - always start from base API structure and modify appropriately.

CRITICAL: Generate as many test cases as needed to comprehensively cover ALL aspects in the category instructions. Quality and completeness are more important than hitting a specific count."""

        # ========== GET-SPECIFIC PROMPT SECTIONS ==========
        get_method_focus = """
HTTP METHOD FOCUS (GET):
- Concentrate on query/path parameters, filtering, sorting, pagination, caching, and response validation
- Include combinations for pagination+filter+sort (at least 3 combination cases)
- Validate pagination metadata (total, page, pageSize/limit) and correctness when limit=1 and limit=large
- Test pagination edge cases: page=0 or negative page, page > total_pages, last page with fewer results
- Focus on response schema validation, data retrieval, and query parameter combinations
- Verify response count matches total in metadata
- Verify no duplicate records returned
- Verify cache headers present (if caching supported)
- Verify consistent ordering when sorted
- Test date filter range (from/to) works
- Test GET with additional unsupported param → ignored or 400
- For GET: Put security payloads in "params" (e.g., {{"search": "<script>alert('XSS')</script>"}})
- For GET: Test invalid query parameter name → 400
- For GET: Test invalid path param (wrong ID format) → 400/404
- For GET: Test empty param value (param=) → 400
- For GET: Test large param value (overflow or 414 URL too long)"""

        get_response_assertions = """
FOR SUCCESS GET returning list:
- "status_code equals 200"
- "header.Content-Type equals 'application/json'"
- "body.items is array and length >= 1"
- "body.items[0].id is integer"
- "body.meta.total is integer"
- "body.meta.page equals requested page"
- "body.items[*].code matches regex ^[A-Z0-9]{{3,10}}$"

EXAMPLE for XSS injection in GET request (with base params):
Base API has: {{"params": {{"page": 1, "limit": 10}}}}
Test case should have: {{"params": {{"page": 1, "limit": 10, "search": "<script>alert('XSS')</script>"}}}}"""

        # ========== POST-SPECIFIC PROMPT SECTIONS ==========
        post_method_focus = """
HTTP METHOD FOCUS (POST):
- Concentrate on request body fields, required vs optional, nested objects, validation rules, business logic, and persistence outcomes
- Include required-field-missing, invalid-type, large-payload, duplicate-entry (if applicable)
- For successful creation: verify HTTP 201, Location header present with resource id, response body contains created object with non-null id
- Verify resource persisted (GET after POST to confirm persistence)
- Verify timestamp generated automatically
- Verify enum field accepts valid values only
- Verify zero-length array handled gracefully
- Verify idempotency (duplicate POST behavior)
- Focus on input schema validation, data creation, and business rule enforcement
- Test extra unknown field → ignored or error (test both behaviors)
- Test payload field names in wrong case (camel vs snake)
- For POST/PUT/PATCH: Put security payloads in "body" (e.g., {{"name": "<script>alert('XSS')</script>", "email": "valid@example.com"}})
- For POST: Test invalid enum value → 400
- For POST: Test invalid JSON syntax → 400
- For POST: Test null instead of object → 400
- For POST: Test extremely long string input (> max length) → 400/422
- For POST: Test JSON with unexpected nested structure → 400/422
- For POST: Test sending integer where array expected → 400/422
- For POST: Test POST without Content-Length header → test behavior
- For POST: Test invalid JSON encoding (UTF-16 instead of UTF-8) → 400
- For POST: Test payload field names in wrong case (camel vs snake) → test behavior
- For POST: Test duplicate unique field → 409 Conflict"""

        post_response_assertions = """
FOR POST CREATE SUCCESS (201):
- "status_code equals 201"
- "header.Location is present and contains resource id"
- "body.id is not null"
- "body.id is integer"
- "body matches input request body fields"

EXAMPLE for XSS injection in POST request (with base body):
Base API has: {{"body": {{"email": "user@example.com", "name": "John"}}}}
Test case should have: {{"body": {{"email": "user@example.com", "name": "<script>alert('XSS')</script>"}}}}"""

        # ========== BUILD PROMPT BASED ON METHOD ==========
        if method == "GET":
            method_focus = get_method_focus
            method_response_assertions = get_response_assertions
        elif method == "POST":
            method_focus = post_method_focus
            method_response_assertions = post_response_assertions
        else:
            # For other methods (PUT, PATCH, DELETE), use a generic approach
            method_focus = f"""
HTTP METHOD FOCUS ({method}):
- Apply appropriate validation based on method semantics
- Focus on both request validation and response validation"""
            method_response_assertions = ""
        
        prompt = f"""{common_prompt_intro}

{method_focus}

{common_prompt_general}

{common_schema_instructions}

==== API DETAILS ====

{description_section}
API Technical Details:
- api_url: {base_url}
- http_method: {method}
- api_name: {base_url.split('/')[-1] if base_url else 'API'}
- api_description: {api_details.get('description', 'No description provided')}
- auth_type: {api_details.get('auth_type', 'None')}
- headers_json: {json.dumps(api_details.get('headers', {}), indent=2)}
- params_json: {json.dumps(api_details.get('params', {}), indent=2) if api_details.get('params') else '{}'}
- body_json: {json.dumps(api_details.get('body', {}), indent=2) if api_details.get('body') else '{}'}

Category: {cat_info['name']}
Category Instructions: {cat_info['instructions']}

{examples_text}

==== OUTPUT REQUIREMENTS ====

RETURN FORMAT:
Return ONLY a single JSON array (no additional text, no markdown). Strictly follow the schema below:

[
  {{
    "test_id": "TC_{method}_{category_short}_001",
    "category": "{cat_info['name']}",
    "description": "short human-readable description",
    "priority": "P0|P1|P2",
    "preconditions": "string or empty",
    "input": {{
      "method": "{method}",
      "url": "full URL (with path params substituted)",
      "headers": {{ ... }},
      "params": {{ ... }},
      "body": {{ ... }}
    }},
    "expected_result": {{
      "status_code": 200,
      "response_assertions": [
        "assertion 1 exact text or regex",
        "assertion 2 exact text or regex"
      ],
      "response_time_ms": "<=500 or null",
      "error_code": "string or null",
      "error_message": "string or regex pattern or null",
      "notes": "any assumption"
    }},
    "notes": "If schema is inferred, enumerate exact assumptions here"
  }},
  ...
]

{common_response_assertions}

{method_response_assertions}"""
        
        chat_model = get_chat_model()
        if chat_model:
            try:
                response = chat_model.invoke(prompt)
                response_text = response.content.strip()
            except Exception as e:
                print(f"[ERROR] LangChain error: {e}")
                raise
        else:
            try:
                response = client.chat.completions.create(
                    model=deployment,
                    messages=[
                        {"role": "system", "content": "You are an expert QA automation engineer and a strict test-case author specializing in insurance domain. Your goal is to generate high-accuracy, automation-ready test cases. I am an expert API QA Engineer specializing in insurance domain. My goal is to generate well-structured, realistic, and comprehensive API test cases. Follow all instructions precisely, including HTTP method-specific focus, schema validation, response assertions, priority levels, and realistic data values."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=16000  # Increased to allow for maximum test cases
                )
                response_text = response.choices[0].message.content.strip()
            except Exception as e:
                print(f"[ERROR] Azure OpenAI error: {e}")
                raise
        
        # Extract JSON
        original_text = response_text
        if response_text.startswith('```json'):
            response_text = response_text[7:]
        if response_text.startswith('```'):
            response_text = response_text[3:]
        if response_text.endswith('```'):
            response_text = response_text[:-3]
        response_text = response_text.strip()
        
        try:
            test_cases = json.loads(response_text)
            if isinstance(test_cases, dict):
                test_cases = [test_cases]
            
            return test_cases  # Return all generated test cases
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parse error at position {e.pos}: {e.msg}")
            # Try to extract JSON array from the response even if there's extra text
            import re
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                try:
                    test_cases = json.loads(json_match.group())
                    if isinstance(test_cases, dict):
                        test_cases = [test_cases]
                    return test_cases
                except:
                    pass
            raise
    except json.JSONDecodeError as e:
        print(f"[ERROR] Error parsing JSON for {category} test cases: {e}")
        print(f"   Response text: {response_text[:500]}")
        return []
    except Exception as e:
        print(f"[ERROR] Error generating {category} test cases: {e}")
        print(traceback.format_exc())
        return []


def clean_url(url: str) -> str:
    """Clean URL by removing curl commands and extracting the actual URL."""
    if not url:
        return ''
    
    # Remove curl command if present
    url = url.strip()
    
    # Check if it starts with curl command
    if url.lower().startswith('curl'):
        # Extract URL from curl command using regex
        import re
        # Try to find URL pattern (http:// or https://)
        url_match = re.search(r'(https?://[^\s\'"]+)', url, re.IGNORECASE)
        if url_match:
            url = url_match.group(1)
        else:
            # Try to find URL after --location or -L
            url_match = re.search(r'(?:--location|-L)\s+[\'"]?([^\'"\s]+://[^\'"\s]+)', url, re.IGNORECASE)
            if url_match:
                url = url_match.group(1)
            else:
                # Last resort: try to extract anything that looks like a URL
                url_match = re.search(r'([^\s]+://[^\s]+)', url)
                if url_match:
                    url = url_match.group(1)
    
    # Remove any trailing quotes or whitespace
    url = url.strip('\'"')
    
    # Validate URL format
    if not url.startswith(('http://', 'https://')):
        return ''
    
    return url

def generate_test_cases_comprehensive(api_details: Dict[str, Any], extra_prompt: str = "") -> List[Dict[str, Any]]:
    """Generate comprehensive test cases covering all categories in one call (similar to Streamlit approach)."""
    try:
        method = api_details.get('method', 'GET').upper()
        base_url = api_details.get('url', '')
        
        # Build comprehensive prompt similar to Streamlit version
        api_description = api_details.get('description', '').strip()
        description_section = f"\nAPI Description: {api_description}\n" if api_description else ""
        
        # Format API details for prompt
        headers_str = json.dumps(api_details.get('headers', {}), indent=2)
        params_str = json.dumps(api_details.get('params', {}), indent=2) if api_details.get('params') else '{}'
        body_str = json.dumps(api_details.get('body', {}), indent=2) if api_details.get('body') else '{}'
        
        # Build cURL-like representation
        curl_representation = f"""
API Details:
- Method: {method}
- URL: {base_url}
- Headers: {headers_str}
- Query Parameters: {params_str}
- Request Body: {body_str}
{description_section}
"""
        
        prompt_tc = f"""You are an expert software tester with years of experience in API testing, known for your ability to think critically, cover all edge cases, and ensure bulletproof APIs. Your task is to generate a complete and comprehensive set of test cases for the following API curl/swagger:

{curl_representation}

Please cover all of the following areas:

1. Positive Test Cases - Standard expected inputs, happy path scenarios.
2. Negative Test Cases - Invalid inputs, incorrect formats, missing parameters.
3. Boundary Testing - Test min/max values, string lengths, and limits.
4. Authentication & Authorization - Test with missing/expired/invalid tokens, role-based access control.
5. Performance Testing - Large payloads, stress scenarios, rate limiting.
6. Security Testing - Injection attacks (XSS, SQL injection, path traversal), unauthorized data access, insecure headers.
7. Data Integrity - Consistency across requests, duplicate handling.
8. Concurrency Testing - Simultaneous requests, race conditions.
9. Optional & Nullable Fields - Field omission, nulls, and defaults.
10. Localization & Encoding - Non-English characters, emoji, special symbols, URL encoding variations.
11. Header and Content-Type Validation - Correct/incorrect headers and media types.
12. Pagination, Filtering, and Sorting - Ensure they work correctly across multiple pages or filters.
13. Versioning - If the API is versioned, test compatibility and deprecation behavior.
14. HTTP Method Validation - Test unsupported methods (e.g., DELETE on GET endpoint, PUT on POST endpoint).
15. Malformed Request Testing - Invalid JSON syntax, incomplete JSON, trailing commas, unclosed brackets.
16. Content-Length and Transfer Encoding - Test Content-Length mismatches, chunked encoding, compression (gzip/deflate).
17. Conditional Requests - Test If-Match, If-None-Match, If-Modified-Since, If-Unmodified-Since headers.
18. Duplicate Parameters - Test same parameter name appearing multiple times in query string.
19. Case Sensitivity - Test header name case variations, parameter name case variations.
20. Whitespace Handling - Leading/trailing spaces, tabs, newlines in values.
21. Numeric Edge Cases - Very large numbers, scientific notation, negative zero, infinity, NaN.
22. Date/Time Edge Cases - Timezone variations, leap years, invalid dates, epoch boundaries.
23. Array/List Edge Cases - Empty arrays, single item arrays, very large arrays, nested arrays.
24. Nested Object Depth - Deeply nested objects, circular reference handling.
25. Idempotency - For POST/PUT operations, test duplicate request handling.
26. Request Size Limits - Very large request bodies, exceeding size limits.
27. Timeout Scenarios - Request timeout handling, connection timeout.
28. CORS Preflight - OPTIONS request testing, CORS header validation.
29. Cache Validation - Cache-Control headers, ETag validation, Last-Modified handling.
30. Response Compression - Accept-Encoding variations (gzip, deflate, br, identity).

If we have POST Request, Use the Swagger schema to infer field types, required/optional fields, and constraints.

Provide the output in a structured json with:

```json
[
  {{
    "TestCaseID": "",
    "Description": "",
    "Request": {{
      "method": "",
      "url": "",
      "headers": ...,
      "body": ...
    }},
    "ExpectedResponseCode": ...,
    "ExpectedResult": "..."
  }}
]
```

Present the results in a table format or as a list (depending on the complexity). Be thorough and include edge cases most testers might overlook.

IMPORTANT REQUIREMENTS:
- Generate AT LEAST 25-35 comprehensive test cases for simple APIs (even for basic GET endpoints)
- Generate AT LEAST 40-60 test cases for complex APIs with multiple parameters
- Cover ALL 30 areas listed above - don't skip any category
- For simple GET APIs, you MUST generate test cases covering:
  * Functional/Positive (5-7 test cases): Valid requests, different parameter combinations, optional params
  * Negative (7-10 test cases): Missing required params, invalid param values, wrong data types, malformed URLs
  * Boundary (7-10 test cases): Empty strings, null values, max length, min values, special characters
  * Security (5-7 test cases): XSS injection, SQL injection, path traversal, command injection
  * Header Validation (3-5 test cases): Missing headers, invalid headers, wrong Content-Type, case sensitivity
  * HTTP Method Validation (2-3 test cases): POST on GET endpoint, PUT on GET endpoint, DELETE on GET endpoint
  * Authentication/Authorization (2-3 test cases): Missing auth, invalid token, expired token
  * Encoding/URL (2-3 test cases): URL encoding, special characters, Unicode
  * Case Sensitivity (2-3 test cases): Parameter name variations, header name variations
  * Duplicate Parameters (1-2 test cases): Same param multiple times
  * Malformed Requests (2-3 test cases): Invalid query string format
- Each category should have multiple test cases, not just one
- Be comprehensive - it's better to have more test cases than fewer
- Don't stop at 7 test cases - push for comprehensive coverage!

{extra_prompt}"""

        chat_model = get_chat_model()
        
        if chat_model:
            try:
                response = chat_model.invoke(prompt_tc)
                response_text = response.content.strip()
            except Exception as e:
                print(f"[ERROR] LangChain error: {e}")
                raise
        else:
            try:
                response = client.chat.completions.create(
                    model=deployment,
                    messages=[
                        {"role": "system", "content": "You are an expert software tester specializing in comprehensive API testing. Generate detailed, actionable test cases covering all testing categories."},
                        {"role": "user", "content": prompt_tc}
                    ],
                    temperature=0.3,
                    max_tokens=16000
                )
                response_text = response.choices[0].message.content.strip()
            except Exception as e:
                print(f"[ERROR] Azure OpenAI error: {e}")
                raise
        
        # Extract JSON from markdown (matching Streamlit logic exactly)
        json_pattern = r"```json(.*?)```"
        match = re.search(json_pattern, response_text, re.DOTALL)
        
        if not match:
            # Try without json marker
            json_pattern = r"```(.*?)```"
            match = re.search(json_pattern, response_text, re.DOTALL)
        
        if match:
            json_str = match.group(1).strip()
        else:
            # If no code blocks, try to find JSON array directly
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group().strip()
            else:
                json_str = response_text.strip()
        
        try:
            test_cases = json.loads(json_str)
            if isinstance(test_cases, dict):
                test_cases = [test_cases]
            
            return test_cases
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parse error at position {e.pos}: {e.msg}")
            # Try to extract JSON array from the response
            json_match = re.search(r'\[.*\]', json_str, re.DOTALL)
            if json_match:
                try:
                    test_cases = json.loads(json_match.group())
                    if isinstance(test_cases, dict):
                        test_cases = [test_cases]
                    return test_cases
                except:
                    pass
            raise
    except Exception as e:
        print(f"[ERROR] Error in comprehensive test case generation: {e}")
        print(traceback.format_exc())
        return []


def generate_test_cases(api_details: Dict[str, Any], previous_descriptions: List[str] = None) -> List[Dict[str, Any]]:
    """Generate test cases using AI based on API details."""
    try:
        # Use comprehensive generation approach (similar to Streamlit)
        # This generates all categories in one call for better coverage
        extra_prompt = ""  # Can be extended later if needed
        all_test_cases = generate_test_cases_comprehensive(api_details, extra_prompt)
        
        # If comprehensive generation fails or returns empty, fall back to category-based generation
        if not all_test_cases or len(all_test_cases) == 0:
            return generate_test_cases_by_category_fallback(api_details, previous_descriptions)
        
        # Transform the comprehensive test cases to match expected format
        transformed_test_cases = []
        for tc in all_test_cases:
            transformed_tc = transform_test_case_format(tc, api_details)
            if transformed_tc:
                # Validate test case makes sense before including
                if validate_test_case(transformed_tc, api_details):
                    transformed_test_cases.append(transformed_tc)
        return transformed_test_cases
        
    except Exception as e:
        print(f"Error generating test cases: {str(e)}")
        print(traceback.format_exc())
        # Fall back to category-based generation
        return generate_test_cases_by_category_fallback(api_details, previous_descriptions)


def validate_test_case(tc: Dict[str, Any], api_details: Dict[str, Any]) -> bool:
    """Validate if a test case makes sense before including it."""
    try:
        method = tc.get('method', '').upper()
        test_description = tc.get('description', '').lower()
        test_category = tc.get('category', '').lower()
        expected_status = tc.get('expected_status', 200)
        
        # GET method validations
        if method == 'GET':
            params = tc.get('params', {})
            body = tc.get('body', {})
            
            # GET shouldn't have body (except for some edge cases)
            if body and body != {} and 'body' not in test_description and 'request body' not in test_description:
                return False
            
            # GET params shouldn't have None values (they become string "None" which is meaningless)
            if params:
                for key, value in params.items():
                    if value is None:
                        # Only allow None for specific test cases like "null value" or "optional field"
                        if 'null' not in test_description and 'optional' not in test_description and 'missing' not in test_description:
                            return False
        
        # POST/PUT/PATCH method validations
        if method in ['POST', 'PUT', 'PATCH']:
            body = tc.get('body', {})
            
            # POST/PUT/PATCH should generally have body (except for specific edge cases)
            if not body or body == {}:
                # Allow empty body only for specific test cases
                if 'empty body' in test_description or 'missing body' in test_description or 'no body' in test_description or 'negative' in test_category:
                    pass  # This is intentional
                elif api_details.get('body'):
                    # If base API has body, test case should too (unless it's testing missing body)
                    if 'missing' not in test_description and 'without' not in test_description:
                        return False
        
        # Security test cases should have actual payloads
        if 'security' in test_category or 'xss' in test_description or 'sql injection' in test_description or 'injection' in test_description:
            if method == 'GET':
                params = tc.get('params', {})
                if not params or all(v is None or v == '' for v in params.values()):
                    return False
            elif method in ['POST', 'PUT', 'PATCH']:
                body = tc.get('body', {})
                if not body or body == {} or all(v is None or v == '' for v in (body.values() if isinstance(body, dict) else [])):
                    return False
        
        # Test case should have meaningful data
        if not tc.get('url'):
            return False
        
        # For boundary/security test cases: If expecting error but no params/body to modify, skip or adjust
        if 'boundary' in test_category or 'boundary' in test_description:
            if method == 'GET':
                params = tc.get('params', {})
                # If boundary test expects error but has no params or params weren't modified, it's invalid
                if expected_status >= 400 and (not params or len(params) == 0):
                    return False
            elif method in ['POST', 'PUT', 'PATCH']:
                body = tc.get('body', {})
                # If boundary test expects error but has no body or body wasn't modified, it's invalid
                if expected_status >= 400 and (not body or body == {}):
                    return False
        
        # For security test cases: If expecting error but no params/body to modify, skip or adjust
        if 'security' in test_category or 'security' in test_description:
            if method == 'GET':
                params = tc.get('params', {})
                # If security test expects error but has no params or params weren't modified, it's invalid
                if expected_status >= 400 and (not params or len(params) == 0):
                    return False
            elif method in ['POST', 'PUT', 'PATCH']:
                body = tc.get('body', {})
                # If security test expects error but has no body or body wasn't modified, it's invalid
                if expected_status >= 400 and (not body or body == {}):
                    return False
        
        return True
    except Exception as e:
        print(f"[ERROR] Error validating test case: {e}")
        # If validation fails, include it anyway to be safe
        return True


def transform_test_case_format(tc: Dict[str, Any], api_details: Dict[str, Any]) -> Dict[str, Any]:
    """Transform test case from comprehensive format to expected format."""
    try:
        # Handle multiple formats
        if 'test_id' in tc and 'input' in tc and 'expected_result' in tc:
            # New comprehensive format
            input_data = tc.get('input', {})
            expected_result = tc.get('expected_result', {})
            raw_url = input_data.get('url') or api_details.get('url', '')
            cleaned_url = clean_url(raw_url) if raw_url else api_details.get('url', '')
            
            test_method = input_data.get('method') or api_details.get('method', 'GET')
            
            # Extract and merge with base API details
            test_headers = api_details.get('headers', {}).copy() if api_details.get('headers') else {}
            if 'headers' in input_data and input_data.get('headers'):
                test_headers.update(input_data.get('headers', {}))
            
            test_body = None
            if api_details.get('body'):
                if isinstance(api_details.get('body'), dict):
                    test_body = api_details.get('body', {}).copy()
                else:
                    test_body = api_details.get('body')
            
            if 'body' in input_data and input_data.get('body'):
                if isinstance(input_data.get('body'), dict) and isinstance(test_body, dict):
                    test_body.update(input_data.get('body', {}))
                else:
                    test_body = input_data.get('body')
            
            # Initialize params from API or test case input
            test_params = api_details.get('params', {}).copy() if api_details.get('params') else {}
            if 'params' in input_data and input_data.get('params'):
                test_params.update(input_data.get('params', {}))
            
            # For GET requests, ensure we have params from API (needed for boundary injection)
            if test_method.upper() == 'GET' and not test_params and api_details.get('params'):
                test_params = api_details.get('params', {}).copy()
            
            # Apply test case enhancements (security, negative, etc.)
            test_description = tc.get('description', '').lower()
            test_category = tc.get('category', '').lower()
            
            # Boundary test case value injection
            boundary_injection_applied = False
            if 'boundary' in test_category or 'boundary' in test_description:
                if test_method.upper() == 'GET':
                    # ALWAYS use actual params from API (base params) for boundary tests
                    # This ensures we're modifying real parameter names, not generic ones
                    if not test_params and api_details.get('params'):
                        test_params = api_details.get('params', {}).copy()
                    
                    # If still no params, check if AI generated params in Request object
                    if not test_params:
                        # Check if the test case has params in Request (from AI generation)
                        if 'Request' in tc and isinstance(tc.get('Request'), dict):
                            request_params = tc.get('Request', {}).get('params', {})
                            if request_params:
                                test_params = request_params.copy() if isinstance(request_params, dict) else {}
                    
                    # If still no params, create a generic one for boundary testing
                    if not test_params:
                        # Extract potential param name from URL or use generic name
                        url_parts = cleaned_url.split('?')
                        if len(url_parts) > 1:
                            # URL has query params - try to extract first param name
                            query_string = url_parts[1].split('&')[0]
                            if '=' in query_string:
                                param_name = query_string.split('=')[0]
                            else:
                                param_name = query_string
                        else:
                            # Use common param names based on API endpoint
                            if 'agency' in cleaned_url.lower():
                                param_name = 'AgencyCode'
                            elif 'id' in cleaned_url.lower() or 'get' in cleaned_url.lower():
                                param_name = 'id'
                            else:
                                param_name = 'param'
                        
                        test_params = {param_name: None}  # Initialize with None, will be set below
                    
                    if test_params:
                        # Apply boundary value to first parameter
                        first_param = list(test_params.keys())[0] if test_params else None
                        if first_param:
                            original_value = test_params.get(first_param)
                            if 'empty string' in test_description or 'empty' in test_description:
                                test_params[first_param] = ""
                                boundary_injection_applied = True
                            elif 'null value' in test_description or 'null' in test_description:
                                # For GET, null becomes empty string in URL
                                test_params[first_param] = ""
                                boundary_injection_applied = True
                            elif 'max length' in test_description or 'maximum' in test_description or 'large' in test_description:
                                test_params[first_param] = "A" * 10000  # Very long string
                                boundary_injection_applied = True
                            elif 'min' in test_description and 'value' in test_description:
                                test_params[first_param] = ""
                                boundary_injection_applied = True
                    else:
                        # If no params exist at all, we can't inject boundary values meaningfully
                        # Mark that injection failed - we'll adjust expected status or skip this test
                        pass
                
                elif test_method.upper() in ['POST', 'PUT', 'PATCH']:
                    if isinstance(test_body, dict):
                        if test_body:
                            first_field = list(test_body.keys())[0]
                            if 'empty string' in test_description or 'empty' in test_description:
                                test_body[first_field] = ""
                            elif 'null value' in test_description or 'null' in test_description:
                                test_body[first_field] = None
                            elif 'max length' in test_description or 'maximum' in test_description or 'large' in test_description:
                                test_body[first_field] = "A" * 10000  # Very long string
                            elif 'min' in test_description and 'value' in test_description:
                                test_body[first_field] = ""
                        else:
                            # Create body if empty
                            if 'empty string' in test_description or 'empty' in test_description:
                                test_body = {'field': ""}
                            elif 'null value' in test_description or 'null' in test_description:
                                test_body = {'field': None}
                            elif 'max length' in test_description or 'maximum' in test_description:
                                test_body = {'field': "A" * 10000}
            
            # Security test case payload injection
            security_injection_applied = False
            if 'security' in test_category or 'xss' in test_description or 'sql injection' in test_description or 'injection' in test_description or 'path traversal' in test_description:
                if test_method.upper() == 'GET':
                    # ALWAYS use actual params from API (base params) for security tests
                    if not test_params and api_details.get('params'):
                        test_params = api_details.get('params', {}).copy()
                    
                    if test_params:
                        first_param = list(test_params.keys())[0] if test_params else None
                        if first_param:
                            original_value = test_params.get(first_param)
                            if 'xss' in test_description:
                                test_params[first_param] = "<script>alert('XSS')</script>"
                                security_injection_applied = True
                            elif 'sql' in test_description or 'sql injection' in test_description:
                                test_params[first_param] = "'; DROP TABLE users; --"
                                security_injection_applied = True
                            elif 'path traversal' in test_description or 'traversal' in test_description:
                                test_params[first_param] = "../../../etc/passwd"
                                security_injection_applied = True
                            else:
                                # Generic security injection - use path traversal as default
                                test_params[first_param] = "../../../etc/passwd"
                                security_injection_applied = True
                    else:
                        # If no params, create a generic one for security test
                        if 'path traversal' in test_description or 'traversal' in test_description:
                            test_params = {'param': "../../../etc/passwd"}
                            security_injection_applied = True
                        elif 'xss' in test_description:
                            test_params = {'search': "<script>alert('XSS')</script>"}
                            security_injection_applied = True
                        elif 'sql' in test_description or 'sql injection' in test_description:
                            test_params = {'id': "'; DROP TABLE users; --"}
                            security_injection_applied = True
                
                elif test_method.upper() in ['POST', 'PUT', 'PATCH']:
                    if isinstance(test_body, dict):
                        if test_body:
                            first_field = list(test_body.keys())[0]
                            original_value = test_body.get(first_field)
                            if 'xss' in test_description:
                                test_body[first_field] = "<script>alert('XSS')</script>"
                                security_injection_applied = True
                            elif 'sql' in test_description or 'sql injection' in test_description:
                                test_body[first_field] = "'; DROP TABLE users; --"
                                security_injection_applied = True
                            elif 'path traversal' in test_description or 'traversal' in test_description:
                                test_body[first_field] = "../../../etc/passwd"
                                security_injection_applied = True
                            else:
                                # Generic security injection
                                test_body[first_field] = "../../../etc/passwd"
                                security_injection_applied = True
                        else:
                            # Create body if empty
                            if 'path traversal' in test_description or 'traversal' in test_description:
                                test_body = {'field': "../../../etc/passwd"}
                                security_injection_applied = True
                            elif 'xss' in test_description:
                                test_body = {'name': "<script>alert('XSS')</script>"}
                                security_injection_applied = True
                            elif 'sql' in test_description or 'sql injection' in test_description:
                                test_body = {'email': "'; DROP TABLE users; --"}
                                security_injection_applied = True
            
            # Ensure params is always a dict (not None) for GET requests
            if test_method.upper() == 'GET' and not test_params:
                # For GET requests, always include params dict (even if empty)
                # This ensures boundary values can be injected
                if api_details.get('params'):
                    test_params = api_details.get('params', {}).copy()
                else:
                    test_params = {}
            
            transformed_tc = {
                'test_id': tc.get('test_id', ''),
                'test_name': tc.get('description', f"Test Case {tc.get('test_id', 'Unknown')}"),
                'description': tc.get('description', ''),
                'priority': tc.get('priority', 'P1'),
                'preconditions': tc.get('preconditions', ''),
                'method': test_method,
                'url': cleaned_url,
                'headers': test_headers,
                'params': test_params if test_params is not None else {},
                'expected_status': expected_result.get('status_code', 200),
                'expected_response': expected_result.get('notes', ''),
                'response_assertions': expected_result.get('response_assertions', []),
                'response_time_ms': expected_result.get('response_time_ms'),
                'error_code': expected_result.get('error_code'),
                'error_message': expected_result.get('error_message'),
                'test_type': test_category.replace(' ', '_').replace('(', '').replace(')', '') or 'functional',
                'notes': tc.get('notes', '')
            }
            
            # If boundary injection didn't happen but test expects error, adjust expected status
            if 'boundary' in test_category or 'boundary' in test_description:
                # If we couldn't modify the request, it should expect success (200) not error (400)
                if not boundary_injection_applied and transformed_tc.get('expected_status', 200) >= 400:
                    transformed_tc['expected_status'] = 200
                    transformed_tc['notes'] = (transformed_tc.get('notes', '') + ' [Note: No params to modify, expecting success]').strip()
            
            # If security injection didn't happen but test expects error, adjust expected status
            if 'security' in test_category or 'security' in test_description:
                if not security_injection_applied and transformed_tc.get('expected_status', 200) >= 400:
                    transformed_tc['expected_status'] = 200
                    transformed_tc['notes'] = (transformed_tc.get('notes', '') + ' [Note: No params to modify, expecting success]').strip()
            
            if test_body is not None:
                transformed_tc['body'] = test_body
            elif test_method.upper() in ['POST', 'PUT', 'PATCH']:
                if api_details.get('body'):
                    transformed_tc['body'] = api_details.get('body', {}).copy() if isinstance(api_details.get('body'), dict) else api_details.get('body')
                else:
                    transformed_tc['body'] = {}
            
            return transformed_tc
        elif 'TestCaseID' in tc and 'Request' in tc:
            # Handle TestCaseID/Request format (from direct generation)
            request_data = tc.get('Request', {})
            raw_url = request_data.get('url') or api_details.get('url', '')
            cleaned_url = clean_url(raw_url) if raw_url else api_details.get('url', '')
            
            test_method = request_data.get('method', api_details.get('method', 'GET'))
            test_description = tc.get('Description', '').lower()
            test_category = tc.get('test_type', '').lower()
            
            # Initialize params from Request or API
            test_params = request_data.get('params', {})
            if not test_params:
                test_params = api_details.get('params', {}).copy() if api_details.get('params') else {}
            
            # Get headers
            test_headers = request_data.get('headers', api_details.get('headers', {}))
            if not test_headers:
                test_headers = api_details.get('headers', {})
            
            # Get body
            test_body = request_data.get('body', api_details.get('body', {}))
            if not test_body and test_method.upper() in ['POST', 'PUT', 'PATCH']:
                test_body = api_details.get('body', {})
            
            # Handle expected status - can be list or single value
            expected_status = tc.get('ExpectedResponseCode', 200)
            if isinstance(expected_status, list):
                expected_status = expected_status[0]  # Use first expected status
            
            transformed_tc = {
                'test_id': tc.get('TestCaseID', ''),
                'test_name': tc.get('Description', f"Test Case {tc.get('TestCaseID', 'Unknown')}"),
                'description': tc.get('Description', ''),
                'priority': 'P1',
                'preconditions': '',
                'method': test_method,
                'url': cleaned_url,
                'headers': test_headers if isinstance(test_headers, dict) else {},
                'params': test_params if isinstance(test_params, dict) else {},
                'body': test_body if test_body else ({} if test_method.upper() in ['POST', 'PUT', 'PATCH'] else None),
                'expected_status': expected_status,
                'expected_response': tc.get('ExpectedResult', ''),
                'response_assertions': [],
                'response_time_ms': None,
                'error_code': None,
                'error_message': None,
                'test_type': test_category or 'functional',
                'notes': ''
            }
            
            return transformed_tc
        else:
            # Handle other formats (already handled in existing code)
            return None
    except Exception as e:
        print(f"Error transforming test case: {e}")
        return None


def parse_business_functionality(description: str) -> List[Dict[str, str]]:
    """Parse API description to extract business functionality statements and generate test case descriptions."""
    if not description or not description.strip():
        return []
    
    import re
    business_rules = []
    text = description.strip()
    
    # Split into sentences (handle periods, exclamation, question marks, newlines)
    sentences = re.split(r'[.!?\n]+', text)
    
    # Business rule patterns to identify
    rule_patterns = {
        'validation': [
            r'validates?\s+([^.,!?]+)',
            r'validation\s+of\s+([^.,!?]+)',
            r'check[s]?\s+(?:for\s+)?([^.,!?]+)',
            r'verify[s]?\s+([^.,!?]+)',
            r'ensure[s]?\s+([^.,!?]+)'
        ],
        'requirement': [
            r'required\s+([^.,!?]+)',
            r'must\s+([^.,!?]+)',
            r'should\s+([^.,!?]+)',
            r'mandatory\s+([^.,!?]+)',
            r'need[s]?\s+(?:to\s+)?([^.,!?]+)'
        ],
        'calculation': [
            r'calculates?\s+([^.,!?]+)',
            r'computes?\s+([^.,!?]+)',
            r'processes?\s+([^.,!?]+)',
            r'handles?\s+([^.,!?]+)'
        ],
        'uniqueness': [
            r'unique\s+([^.,!?]+)',
            r'duplicate\s+([^.,!?]+)',
            r'already\s+exists',
            r'no\s+duplicate'
        ],
        'format': [
            r'format\s+of\s+([^.,!?]+)',
            r'([^.,!?]+)\s+format',
            r'email\s+format',
            r'date\s+format',
            r'number\s+format'
        ],
        'storage': [
            r'stores?\s+([^.,!?]+)',
            r'saves?\s+([^.,!?]+)',
            r'creates?\s+([^.,!?]+)',
            r'inserts?\s+([^.,!?]+)',
            r'adds?\s+([^.,!?]+)'
        ],
        'retrieval': [
            r'retrieves?\s+([^.,!?]+)',
            r'fetches?\s+([^.,!?]+)',
            r'gets?\s+([^.,!?]+)',
            r'returns?\s+([^.,!?]+)'
        ],
        'constraint': [
            r'minimum\s+([^.,!?]+)',
            r'maximum\s+([^.,!?]+)',
            r'limit\s+of\s+([^.,!?]+)',
            r'range\s+of\s+([^.,!?]+)',
            r'length\s+of\s+([^.,!?]+)',
            r'at\s+least\s+([^.,!?]+)',
            r'at\s+most\s+([^.,!?]+)'
        ]
    }
    
    # Process each sentence
    for sentence in sentences:
        sentence = sentence.strip()
        if len(sentence) < 15:  # Skip very short sentences
            continue
        
        sentence_lower = sentence.lower()
        
        # Check for each rule pattern type
        for rule_type, patterns in rule_patterns.items():
            for pattern in patterns:
                matches = re.finditer(pattern, sentence_lower, re.IGNORECASE)
                for match in matches:
                    captured = match.group(1) if match.lastindex else sentence
                    business_rules.append({
                        'type': rule_type,
                        'description': sentence.strip(),
                        'focus': captured.strip() if captured else sentence.strip()
                    })
                    break  # Only capture first match per pattern
        
        # If sentence contains business keywords but no pattern matched, add it anyway
        business_keywords = [
            'validates', 'checks', 'verifies', 'ensures', 'requires', 'must', 'should',
            'calculates', 'processes', 'handles', 'creates', 'updates', 'deletes',
            'stores', 'saves', 'retrieves', 'returns', 'validates', 'format', 'type'
        ]
        if any(keyword in sentence_lower for keyword in business_keywords):
            # Check if we already added this sentence
            if not any(rule['description'] == sentence.strip() for rule in business_rules):
                business_rules.append({
                    'type': 'general',
                    'description': sentence.strip(),
                    'focus': sentence.strip()[:50]
                })
    
    # If no specific rules found, split description into meaningful chunks
    if not business_rules:
        # Split by common separators
        chunks = re.split(r'[,\n]|(?:and\s+)|(?:or\s+)', text)
        for chunk in chunks:
            chunk = chunk.strip()
            if len(chunk) > 30:  # Meaningful chunks
                business_rules.append({
                    'type': 'general',
                    'description': chunk,
                    'focus': chunk[:50]
                })
                if len(business_rules) >= 5:
                    break
        
        # If still nothing, use the whole description
        if not business_rules:
            business_rules.append({
                'type': 'general',
                'description': text[:200] + ("..." if len(text) > 200 else ""),
                'focus': text[:50]
            })
    
    return business_rules[:15]  # Limit to 15 rules


def generate_business_functionality_test_cases(api_details: Dict[str, Any], tc_id_start: int) -> List[Dict[str, Any]]:
    """Generate test cases based on business functionality description."""
    description = api_details.get('description', '').strip()
    if not description:
        return []
    
    # Ensure description is a string
    if not isinstance(description, str):
        description = str(description)
    
    base_url = api_details.get('url', '')
    method = api_details.get('method', 'GET').upper()
    base_headers = api_details.get('headers', {}) or {}
    base_params = api_details.get('params', {}) or {}
    base_body = api_details.get('body', {}) or {}
    
    test_cases = []
    tc_id = tc_id_start
    
    # Parse business functionality statements
    business_rules = parse_business_functionality(description)
    
    # Always generate at least one test case based on the description
    if not business_rules:
        # Use the description itself as a business functionality statement
        # Split into sentences if it's long
        if len(description) > 100:
            sentences = re.split(r'[.!?]\s+', description)
            for sentence in sentences[:3]:  # Use first 3 sentences
                sentence = sentence.strip()
                if len(sentence) > 20:
                    business_rules.append({
                        'type': 'general',
                        'description': sentence,
                        'focus': sentence[:50]
                    })
        else:
            business_rules.append({
                'type': 'general',
                'description': description,
                'focus': description[:50]
            })
    
    # Generate test cases for each business rule
    for i, rule in enumerate(business_rules):
        rule_type = rule.get('type', 'general')
        rule_desc = rule.get('description', '')
        rule_focus = rule.get('focus', '')
        
        # Create specific test case description based on rule type
        if rule_type == 'validation':
            test_desc = f'Business Rule - Validation: {rule_focus}'
            expected_result = f'Validates {rule_focus} correctly'
        elif rule_type == 'requirement':
            test_desc = f'Business Rule - Requirement: {rule_focus}'
            expected_result = f'Enforces requirement: {rule_focus}'
        elif rule_type == 'calculation':
            test_desc = f'Business Rule - Calculation: {rule_focus}'
            expected_result = f'Calculates {rule_focus} correctly'
        elif rule_type == 'uniqueness':
            test_desc = f'Business Rule - Uniqueness: {rule_focus}'
            expected_result = f'Enforces uniqueness constraint for {rule_focus}'
        elif rule_type == 'format':
            test_desc = f'Business Rule - Format Validation: {rule_focus}'
            expected_result = f'Validates format for {rule_focus}'
        elif rule_type == 'storage':
            test_desc = f'Business Rule - Storage: {rule_focus}'
            expected_result = f'Stores {rule_focus} correctly'
        elif rule_type == 'retrieval':
            test_desc = f'Business Rule - Retrieval: {rule_focus}'
            expected_result = f'Retrieves {rule_focus} correctly'
        elif rule_type == 'constraint':
            test_desc = f'Business Rule - Constraint: {rule_focus}'
            expected_result = f'Enforces constraint: {rule_focus}'
        else:
            test_desc = f'Business Functionality: {rule_desc[:80]}{"..." if len(rule_desc) > 80 else ""}'
            expected_result = f'Validates business rule: {rule_desc[:60]}'
        
        # Determine expected status code based on rule type
        if rule_type == 'requirement' and method in ['POST', 'PUT', 'PATCH']:
            # Test missing required fields
            expected_status = 400
            test_body = {}  # Empty body to test missing fields
        elif rule_type == 'uniqueness' and method == 'POST':
            expected_status = 409  # Conflict for duplicates
            test_body = base_body.copy()
        else:
            expected_status = 200 if method == 'GET' else (201 if method == 'POST' else 200)
            test_body = base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        
        # Create a test case that validates this business functionality
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': test_desc,
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': test_body
            },
            'ExpectedResponseCode': expected_status,
            'ExpectedResult': expected_result,
            'test_type': 'business_functionality'
        })
        tc_id += 1
    
    # Generate additional business logic test cases based on common patterns in description
    description_lower = description.lower()
    
    # Test for validation rules
    if any(word in description_lower for word in ['validate', 'validation', 'check', 'verify']):
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Business Rule: Validation logic works correctly',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
            },
            'ExpectedResponseCode': 200 if method == 'GET' else (201 if method == 'POST' else 200),
            'ExpectedResult': 'Validation rules are properly enforced',
            'test_type': 'business_functionality'
        })
        tc_id += 1
    
    # Test for duplicate prevention
    if any(word in description_lower for word in ['duplicate', 'unique', 'already exists']):
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Business Rule: Duplicate prevention works correctly',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
            },
            'ExpectedResponseCode': 409 if method == 'POST' else 200,
            'ExpectedResult': 'Duplicate entries are properly handled',
            'test_type': 'business_functionality'
        })
        tc_id += 1
    
    # Test for required fields
    if any(word in description_lower for word in ['required', 'mandatory', 'must']):
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Business Rule: Required fields are enforced',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': {} if method in ['POST', 'PUT', 'PATCH'] else base_body.copy()
            },
            'ExpectedResponseCode': 400,
            'ExpectedResult': 'Missing required fields return appropriate error',
            'test_type': 'business_functionality'
        })
        tc_id += 1
    
    # Test for data format/type validation
    if any(word in description_lower for word in ['format', 'type', 'email', 'date', 'number']):
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Business Rule: Data format/type validation works',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
            },
            'ExpectedResponseCode': 200 if method == 'GET' else (201 if method == 'POST' else 200),
            'ExpectedResult': 'Data format validation is properly enforced',
            'test_type': 'business_functionality'
        })
        tc_id += 1
    
    return test_cases


def generate_test_cases_direct_comprehensive(api_details: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generate comprehensive test cases directly without AI - works for any API."""
    base_url = api_details.get('url', '')
    method = api_details.get('method', 'GET').upper()
    base_headers = api_details.get('headers', {}) or {}
    base_params = api_details.get('params', {}) or {}
    base_body = api_details.get('body', {}) or {}
    
    test_cases = []
    tc_id = 1
    
    # ========== 1. Functional/Positive Tests (7-10 test cases) ==========
    # Basic valid request
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Valid request with expected response',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Success response with expected data',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Verify HTTP method
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Verify correct HTTP method',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Correct HTTP method accepted',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Check status code
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Verify correct status code',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Returns expected status code',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Verify response structure
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Verify response structure is valid JSON',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Valid JSON response structure',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Optional parameters (for GET)
    if method == 'GET' and base_params:
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Request with optional parameters',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': base_params.copy(),
                'body': {}
            },
            'ExpectedResponseCode': 200,
            'ExpectedResult': 'Handles optional parameters correctly',
            'test_type': 'functional'
        })
        tc_id += 1
    
    # Different parameter combinations (for GET)
    if method == 'GET' and len(base_params) > 1:
        partial_params = dict(list(base_params.items())[:1])
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Request with partial parameters',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': partial_params,
                'body': {}
            },
            'ExpectedResponseCode': 200,
            'ExpectedResult': 'Handles partial parameters correctly',
            'test_type': 'functional'
        })
        tc_id += 1
    
    # ========== 2. Negative Tests (7-10 test cases) ==========
    # Invalid HTTP method
    invalid_methods = ['POST', 'PUT', 'DELETE', 'PATCH'] if method == 'GET' else ['GET', 'DELETE']
    for invalid_method in invalid_methods[:2]:  # Test 2 invalid methods
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': f'Invalid HTTP method ({invalid_method})',
            'Request': {
                'method': invalid_method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': {},
                'body': {}
            },
            'ExpectedResponseCode': 405,
            'ExpectedResult': f'Returns 405 Method Not Allowed for {invalid_method}',
            'test_type': 'negative'
        })
        tc_id += 1
    
    # Invalid endpoint
    invalid_url = base_url.rstrip('/') + '/invalidendpoint'
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Invalid endpoint URL',
        'Request': {
            'method': method,
            'url': invalid_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 404,
        'ExpectedResult': 'Returns 404 Not Found for invalid endpoint',
        'test_type': 'negative'
    })
    tc_id += 1
    
    # Missing required fields (for POST/PUT/PATCH)
    if method in ['POST', 'PUT', 'PATCH'] and base_body:
        missing_body = {}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Missing required body fields',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': {},
                'body': missing_body
            },
            'ExpectedResponseCode': 400,
            'ExpectedResult': 'Returns 400 Bad Request for missing required fields',
            'test_type': 'negative'
        })
        tc_id += 1
        
        # Invalid data types
        invalid_body = {}
        for key, value in list(base_body.items())[:2]:  # Test first 2 fields
            if isinstance(value, str):
                invalid_body[key] = 12345  # Wrong type
            elif isinstance(value, (int, float)):
                invalid_body[key] = "invalid_string"  # Wrong type
            else:
                invalid_body[key] = "invalid"
        if invalid_body:
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'Invalid data types in body',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': invalid_body
                },
                'ExpectedResponseCode': 400,
                'ExpectedResult': 'Returns 400 Bad Request for invalid data types',
                'test_type': 'negative'
            })
            tc_id += 1
    
    # Invalid query parameters (for GET)
    if method == 'GET':
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Invalid query parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': {'invalid_param': 'invalid_value'},
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Handles or rejects invalid query parameters',
            'test_type': 'negative'
        })
        tc_id += 1
    
    # Malformed URL
    malformed_url = base_url + '@@invalid'
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Malformed URL',
        'Request': {
            'method': method,
            'url': malformed_url,
            'headers': base_headers.copy(),
            'params': {},
            'body': {}
        },
        'ExpectedResponseCode': [400, 404],
        'ExpectedResult': 'Returns error for malformed URL',
        'test_type': 'negative'
    })
    tc_id += 1
    
    # ========== 3. Boundary Tests (7-10 test cases) ==========
    # Empty string values
    if method == 'GET' and base_params:
        empty_params = {k: '' for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Empty string in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': empty_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Handles empty string values',
            'test_type': 'boundary'
        })
        tc_id += 1
    elif method in ['POST', 'PUT', 'PATCH'] and base_body:
        empty_body = base_body.copy()
        first_key = list(empty_body.keys())[0] if empty_body else None
        if first_key:
            empty_body[first_key] = ''
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'Empty string in body field',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': empty_body
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': 'Handles empty string values',
                'test_type': 'boundary'
            })
            tc_id += 1
    
    # Very long string
    if method == 'GET' and base_params:
        long_params = {k: 'A' * 1000 for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Very long string in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': long_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400, 414],
            'ExpectedResult': 'Handles very long string values',
            'test_type': 'boundary'
        })
        tc_id += 1
    elif method in ['POST', 'PUT', 'PATCH'] and base_body:
        long_body = base_body.copy()
        first_key = list(long_body.keys())[0] if long_body else None
        if first_key and isinstance(long_body[first_key], str):
            long_body[first_key] = 'A' * 1000
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'Very long string in body field',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': long_body
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': 'Handles very long string values',
                'test_type': 'boundary'
            })
            tc_id += 1
    
    # Special characters
    if method == 'GET' and base_params:
        special_params = {k: "test&value%with?special=chars" for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Special characters in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': special_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Handles special characters correctly',
            'test_type': 'boundary'
        })
        tc_id += 1
    
    # ========== 4. Security Tests (5-7 test cases) ==========
    # SQL Injection
    if method == 'GET' and base_params:
        sql_params = {k: "'; DROP TABLE users; --" for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'SQL injection attempt in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': sql_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Safely handles SQL injection attempts',
            'test_type': 'security'
        })
        tc_id += 1
    elif method in ['POST', 'PUT', 'PATCH'] and base_body:
        sql_body = base_body.copy()
        first_key = list(sql_body.keys())[0] if sql_body else None
        if first_key:
            sql_body[first_key] = "'; DROP TABLE users; --"
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'SQL injection attempt in body',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': sql_body
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': 'Safely handles SQL injection attempts',
                'test_type': 'security'
            })
            tc_id += 1
    
    # XSS Injection
    xss_payload = "<script>alert('XSS')</script>"
    if method == 'GET' and base_params:
        xss_params = {k: xss_payload for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'XSS injection attempt in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': xss_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Safely handles XSS injection attempts',
            'test_type': 'security'
        })
        tc_id += 1
    
    # Path traversal
    path_traversal_url = base_url + '/../../../etc/passwd'
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Path traversal attempt',
        'Request': {
            'method': method,
            'url': path_traversal_url,
            'headers': base_headers.copy(),
            'params': {},
            'body': {}
        },
        'ExpectedResponseCode': [400, 404],
        'ExpectedResult': 'Safely handles path traversal attempts',
        'test_type': 'security'
    })
    tc_id += 1
    
    # HTTP instead of HTTPS
    if base_url.startswith('https://'):
        http_url = base_url.replace('https://', 'http://')
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'HTTP request (should enforce HTTPS)',
            'Request': {
                'method': method,
                'url': http_url,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
            },
            'ExpectedResponseCode': [200, 400, 403, 426],
            'ExpectedResult': 'Enforces HTTPS or handles HTTP correctly',
            'test_type': 'security'
        })
        tc_id += 1
    
    # ========== 5. Header Validation (3-5 test cases) ==========
    # Missing Content-Type for POST/PUT/PATCH
    if method in ['POST', 'PUT', 'PATCH']:
        headers_no_ct = base_headers.copy()
        headers_no_ct.pop('Content-Type', None)
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Missing Content-Type header',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': headers_no_ct,
                'params': {},
                'body': base_body.copy()
            },
            'ExpectedResponseCode': [200, 400, 415],
            'ExpectedResult': 'Handles missing Content-Type header',
            'test_type': 'header_validation'
        })
        tc_id += 1
    
    # Wrong Content-Type
    if method in ['POST', 'PUT', 'PATCH']:
        headers_wrong_ct = base_headers.copy()
        headers_wrong_ct['Content-Type'] = 'text/plain'
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Wrong Content-Type header',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': headers_wrong_ct,
                'params': {},
                'body': base_body.copy()
            },
            'ExpectedResponseCode': [200, 400, 415],
            'ExpectedResult': 'Handles wrong Content-Type header',
            'test_type': 'header_validation'
        })
        tc_id += 1
    
    # Accept header
    headers_accept = base_headers.copy()
    headers_accept['Accept'] = 'application/json'
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Request with Accept header',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': headers_accept,
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Returns JSON with Accept header',
        'test_type': 'header_validation'
    })
    tc_id += 1
    
    # ========== 6. Authentication/Authorization (2-3 test cases) ==========
    # No authentication
    headers_no_auth = {k: v for k, v in base_headers.items() if 'auth' not in k.lower() and 'token' not in k.lower() and 'api-key' not in k.lower()}
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Request without authentication',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': headers_no_auth,
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': [200, 401],
        'ExpectedResult': 'Handles missing authentication',
        'test_type': 'authentication'
    })
    tc_id += 1
    
    # Invalid token
    headers_invalid_auth = base_headers.copy()
    if 'Authorization' in headers_invalid_auth:
        headers_invalid_auth['Authorization'] = 'Bearer invalid_token_12345'
    else:
        headers_invalid_auth['Authorization'] = 'Bearer invalid_token_12345'
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Request with invalid authentication token',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': headers_invalid_auth,
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': [200, 401],
        'ExpectedResult': 'Returns 401 for invalid token',
        'test_type': 'authentication'
    })
    tc_id += 1
    
    # ========== 7. Performance Tests (2-3 test cases) ==========
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Response time check',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Response time within acceptable limits',
        'test_type': 'performance'
    })
    tc_id += 1
    
    # ========== 8. Additional Edge Cases ==========
    # Empty request (for GET)
    if method == 'GET':
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Request with no parameters',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': {},
                'body': {}
            },
            'ExpectedResponseCode': 200,
            'ExpectedResult': 'Handles request with no parameters',
            'test_type': 'functional'
        })
        tc_id += 1
    
    # ========== 9. Additional Functional Tests ==========
    # Verify response structure
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Verify response structure is valid JSON',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Response is valid JSON structure',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Verify response elements exist
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Validate each element in response has required fields',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'All required fields present in response',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Verify no duplicates
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Ensure no duplicate values in response',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'No duplicate values in response',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Verify data types
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Validate data types of response fields',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'All fields have correct data types',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # Verify no empty/null values
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Verify no empty or null values in response',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'No empty or null values in response',
        'test_type': 'functional'
    })
    tc_id += 1
    
    # ========== 10. Additional Negative Tests ==========
    # Invalid endpoint variations
    invalid_endpoints = [
        base_url.rstrip('/') + '/invalid',
        base_url.rstrip('/') + '/nonexistent',
        base_url.replace('/api/', '/api/v2/') if '/api/' in base_url else base_url + '/v2'
    ]
    for invalid_endpoint in invalid_endpoints[:2]:  # Test 2 variations
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': f'Invalid endpoint URL variation',
            'Request': {
                'method': method,
                'url': invalid_endpoint,
                'headers': base_headers.copy(),
                'params': base_params.copy() if method == 'GET' else {},
                'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
            },
            'ExpectedResponseCode': 404,
            'ExpectedResult': 'Returns 404 Not Found for invalid endpoint',
            'test_type': 'negative'
        })
        tc_id += 1
    
    # More invalid HTTP methods
    if method == 'GET':
        for invalid_method in ['PUT', 'DELETE']:
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'Invalid HTTP method ({invalid_method})',
                'Request': {
                    'method': invalid_method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': {}
                },
                'ExpectedResponseCode': 405,
                'ExpectedResult': f'Returns 405 Method Not Allowed for {invalid_method}',
                'test_type': 'negative'
            })
            tc_id += 1
    
    # ========== 11. Additional Boundary Tests ==========
    # Null values
    if method == 'GET' and base_params:
        null_params = {}
        for key in list(base_params.keys())[:1]:
            null_params[key] = None
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Null value in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': null_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Handles null values',
            'test_type': 'boundary'
        })
        tc_id += 1
    
    # Special characters variations
    special_chars_variations = [
        "test@example.com",
        "test+value",
        "test value with spaces",
        "test%20encoded",
        "test<script>alert(1)</script>"
    ]
    if method == 'GET' and base_params:
        for special_value in special_chars_variations[:2]:  # Test 2 variations
            special_params = {k: special_value for k in list(base_params.keys())[:1]}
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'Special characters in parameter: {special_value[:30]}',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': special_params,
                    'body': {}
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': 'Handles special characters correctly',
                'test_type': 'boundary'
            })
            tc_id += 1
    
    # ========== 12. Additional Security Tests ==========
    # Command injection
    if method == 'GET' and base_params:
        cmd_injection_params = {k: "; ls -la; echo" for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'Command injection attempt in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': cmd_injection_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Safely handles command injection attempts',
            'test_type': 'security'
        })
        tc_id += 1
    
    # LDAP injection
    if method == 'GET' and base_params:
        ldap_params = {k: "*)(uid=*))(|(uid=*" for k in list(base_params.keys())[:1]}
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': 'LDAP injection attempt in parameter',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': ldap_params,
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': 'Safely handles LDAP injection attempts',
            'test_type': 'security'
        })
        tc_id += 1
    
    # ========== 13. Additional Header Tests ==========
    # Missing Accept header
    headers_no_accept = base_headers.copy()
    headers_no_accept.pop('Accept', None)
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Request without Accept header',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': headers_no_accept,
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Handles missing Accept header',
        'test_type': 'header_validation'
    })
    tc_id += 1
    
    # User-Agent header
    headers_with_ua = base_headers.copy()
    headers_with_ua['User-Agent'] = 'Test-Agent/1.0'
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Request with User-Agent header',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': headers_with_ua,
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Handles User-Agent header correctly',
        'test_type': 'header_validation'
    })
    tc_id += 1
    
    # ========== 14. Performance Tests ==========
    # Response time validation
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Response time should be less than 2 seconds',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Response time < 2 seconds',
        'test_type': 'performance'
    })
    tc_id += 1
    
    # ========== 15. Data Validation Tests ==========
    # Verify response encoding
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Validate response encoding (UTF-8)',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Response uses correct encoding (UTF-8)',
        'test_type': 'data_validation'
    })
    tc_id += 1
    
    # Verify response size
    test_cases.append({
        'TestCaseID': f'TC{tc_id:03d}',
        'Description': 'Verify response size is reasonable',
        'Request': {
            'method': method,
            'url': base_url,
            'headers': base_headers.copy(),
            'params': base_params.copy() if method == 'GET' else {},
            'body': base_body.copy() if method in ['POST', 'PUT', 'PATCH'] else {}
        },
        'ExpectedResponseCode': 200,
        'ExpectedResult': 'Response size within acceptable limits',
        'test_type': 'data_validation'
    })
    tc_id += 1
    
    # ========== 16. POST-Specific Tests ==========
    if method in ['POST', 'PUT', 'PATCH']:
        # POST with partial body (missing some fields)
        if base_body and len(base_body) > 1:
            partial_body = dict(list(base_body.items())[:1])  # Only first field
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with partial body fields',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': partial_body
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': f'Handles {method} with partial body fields',
                'test_type': 'negative'
            })
            tc_id += 1
        
        # POST with extra/unknown fields
        if base_body:
            extra_body = base_body.copy()
            extra_body['_unknown_field'] = 'unknown_value'
            extra_body['_extra_field'] = 12345
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with extra unknown fields',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': extra_body
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': f'Handles or ignores extra fields in {method}',
                'test_type': 'negative'
            })
            tc_id += 1
        
        # POST with null values in body
        if base_body:
            null_body = base_body.copy()
            first_key = list(null_body.keys())[0] if null_body else None
            if first_key:
                null_body[first_key] = None
                test_cases.append({
                    'TestCaseID': f'TC{tc_id:03d}',
                    'Description': f'{method} request with null value in body field',
                    'Request': {
                        'method': method,
                        'url': base_url,
                        'headers': base_headers.copy(),
                        'params': {},
                        'body': null_body
                    },
                    'ExpectedResponseCode': [200, 400],
                    'ExpectedResult': f'Handles null values in {method} body',
                    'test_type': 'boundary'
                })
                tc_id += 1
        
        # POST with empty body
        test_cases.append({
            'TestCaseID': f'TC{tc_id:03d}',
            'Description': f'{method} request with empty body',
            'Request': {
                'method': method,
                'url': base_url,
                'headers': base_headers.copy(),
                'params': {},
                'body': {}
            },
            'ExpectedResponseCode': [200, 400],
            'ExpectedResult': f'Handles {method} with empty body',
            'test_type': 'negative'
        })
        tc_id += 1
        
        # POST with array in body (if body has array field)
        if base_body:
            array_body = base_body.copy()
            # Try to find a field that might be an array, or create one
            for key in list(array_body.keys())[:1]:
                if isinstance(array_body[key], list):
                    # Modify existing array
                    array_body[key] = []  # Empty array
                    test_cases.append({
                        'TestCaseID': f'TC{tc_id:03d}',
                        'Description': f'{method} request with empty array in body',
                        'Request': {
                            'method': method,
                            'url': base_url,
                            'headers': base_headers.copy(),
                            'params': {},
                            'body': array_body
                        },
                        'ExpectedResponseCode': [200, 400],
                        'ExpectedResult': f'Handles empty array in {method} body',
                        'test_type': 'boundary'
                    })
                    tc_id += 1
                    break
        
        # POST with nested object
        if base_body:
            nested_body = base_body.copy()
            first_key = list(nested_body.keys())[0] if nested_body else None
            if first_key:
                nested_body[first_key] = {'nested': 'object', 'value': 123}
                test_cases.append({
                    'TestCaseID': f'TC{tc_id:03d}',
                    'Description': f'{method} request with nested object in body',
                    'Request': {
                        'method': method,
                        'url': base_url,
                        'headers': base_headers.copy(),
                        'params': {},
                        'body': nested_body
                    },
                    'ExpectedResponseCode': [200, 400],
                    'ExpectedResult': f'Handles nested objects in {method} body',
                    'test_type': 'boundary'
                })
                tc_id += 1
        
        # POST with invalid JSON structure (string instead of object)
        if base_body:
            invalid_json_body = "This is not a JSON object"
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with invalid JSON (string instead of object)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': invalid_json_body
                },
                'ExpectedResponseCode': 400,
                'ExpectedResult': f'Returns 400 for invalid JSON in {method}',
                'test_type': 'negative'
            })
            tc_id += 1
        
        # POST with array instead of object
        if base_body:
            array_as_body = [base_body]
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with array instead of object',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': array_as_body
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': f'Handles array body in {method}',
                'test_type': 'boundary'
            })
            tc_id += 1
        
        # POST with numeric overflow
        if base_body:
            overflow_body = base_body.copy()
            for key, value in list(overflow_body.items())[:1]:
                if isinstance(value, (int, float)):
                    overflow_body[key] = 999999999999999999999  # Very large number
                    test_cases.append({
                        'TestCaseID': f'TC{tc_id:03d}',
                        'Description': f'{method} request with very large number',
                        'Request': {
                            'method': method,
                            'url': base_url,
                            'headers': base_headers.copy(),
                            'params': {},
                            'body': overflow_body
                        },
                        'ExpectedResponseCode': [200, 400],
                        'ExpectedResult': f'Handles very large numbers in {method}',
                        'test_type': 'boundary'
                    })
                    tc_id += 1
                    break
        
        # POST with negative numbers (if applicable)
        if base_body:
            negative_body = base_body.copy()
            for key, value in list(negative_body.items())[:1]:
                if isinstance(value, (int, float)) and value > 0:
                    negative_body[key] = -1
                    test_cases.append({
                        'TestCaseID': f'TC{tc_id:03d}',
                        'Description': f'{method} request with negative number',
                        'Request': {
                            'method': method,
                            'url': base_url,
                            'headers': base_headers.copy(),
                            'params': {},
                            'body': negative_body
                        },
                        'ExpectedResponseCode': [200, 400],
                        'ExpectedResult': f'Handles negative numbers in {method}',
                        'test_type': 'boundary'
                    })
                    tc_id += 1
                    break
        
        # POST with boolean values
        if base_body:
            bool_body = base_body.copy()
            first_key = list(bool_body.keys())[0] if bool_body else None
            if first_key:
                bool_body[first_key] = True
                test_cases.append({
                    'TestCaseID': f'TC{tc_id:03d}',
                    'Description': f'{method} request with boolean value',
                    'Request': {
                        'method': method,
                        'url': base_url,
                        'headers': base_headers.copy(),
                        'params': {},
                        'body': bool_body
                    },
                    'ExpectedResponseCode': [200, 400],
                    'ExpectedResult': f'Handles boolean values in {method}',
                    'test_type': 'boundary'
                })
                tc_id += 1
        
        # POST idempotency test (for POST, test duplicate request)
        if method == 'POST':
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST idempotency - duplicate request handling',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 409],
                'ExpectedResult': 'Handles duplicate POST requests correctly',
                'test_type': 'functional'
            })
            tc_id += 1
        
        # POST with Content-Length header mismatch
        if method in ['POST', 'PUT', 'PATCH']:
            headers_wrong_cl = base_headers.copy()
            headers_wrong_cl['Content-Length'] = '0'  # Wrong content length
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with incorrect Content-Length header',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': headers_wrong_cl,
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 400],
                'ExpectedResult': f'Handles incorrect Content-Length in {method}',
                'test_type': 'header_validation'
            })
            tc_id += 1
        
        # POST with form-data Content-Type
        if method in ['POST', 'PUT', 'PATCH']:
            headers_form = base_headers.copy()
            headers_form['Content-Type'] = 'application/x-www-form-urlencoded'
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with form-data Content-Type',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': headers_form,
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 400, 415],
                'ExpectedResult': f'Handles form-data Content-Type in {method}',
                'test_type': 'header_validation'
            })
            tc_id += 1
        
        # ========== 17. POST Response Validation Tests ==========
        if method == 'POST':
            # Response status code validation (200/201/202)
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response status code validation (200/201/202)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 202],
                'ExpectedResult': 'Returns 200 (OK), 201 (Created), or 202 (Accepted)',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # Response time validation
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response time within SLA (< 2 seconds)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response time < 2 seconds',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # Response format validation (JSON)
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response format is valid JSON',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response is valid JSON format',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # Response schema validation
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response schema matches API contract/Swagger',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response schema matches API contract',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # Success message/flag validation
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response contains success message/flag',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response contains success: true or success message',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # Created record identifier validation
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response includes created record identifier (id/referenceId/transactionId)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response includes id, referenceId, or transactionId',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # No stack traces validation
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response does not expose stack traces or debug info',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 400, 500],
                'ExpectedResult': 'Response does not contain stack traces or server internals',
                'test_type': 'response_validation'
            })
            tc_id += 1
            
            # HTTP headers validation
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response includes proper HTTP headers (Content-Type, Cache-Control, Date, Content-Length)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response includes proper HTTP headers',
                'test_type': 'response_validation'
            })
            tc_id += 1
        
        # ========== 18. POST Input Validation Tests ==========
        if method in ['POST', 'PUT', 'PATCH']:
            # Field length constraints validation
            if base_body:
                max_length_body = base_body.copy()
                for key, value in list(max_length_body.items())[:1]:
                    if isinstance(value, str):
                        max_length_body[key] = 'A' * 10000  # Exceed max length
                        test_cases.append({
                            'TestCaseID': f'TC{tc_id:03d}',
                            'Description': f'{method} request with field exceeding max length constraint',
                            'Request': {
                                'method': method,
                                'url': base_url,
                                'headers': base_headers.copy(),
                                'params': {},
                                'body': max_length_body
                            },
                            'ExpectedResponseCode': 400,
                            'ExpectedResult': 'Returns 400 for field exceeding max length',
                            'test_type': 'input_validation'
                        })
                        tc_id += 1
                        break
            
            # Enum/allowed values validation
            if base_body:
                invalid_enum_body = base_body.copy()
                first_key = list(invalid_enum_body.keys())[0] if invalid_enum_body else None
                if first_key:
                    invalid_enum_body[first_key] = 'InvalidEnumValue'
                    test_cases.append({
                        'TestCaseID': f'TC{tc_id:03d}',
                        'Description': f'{method} request with invalid enum/allowed value',
                        'Request': {
                            'method': method,
                            'url': base_url,
                            'headers': base_headers.copy(),
                            'params': {},
                            'body': invalid_enum_body
                        },
                        'ExpectedResponseCode': 400,
                        'ExpectedResult': 'Returns 400 for invalid enum/allowed value',
                        'test_type': 'input_validation'
                    })
                    tc_id += 1
            
            # Field format validation (email)
            if base_body:
                email_format_body = base_body.copy()
                for key, value in list(email_format_body.items())[:1]:
                    if isinstance(value, str) and ('email' in key.lower() or 'mail' in key.lower()):
                        email_format_body[key] = 'invalid-email-format'
                        test_cases.append({
                            'TestCaseID': f'TC{tc_id:03d}',
                            'Description': f'{method} request with invalid email format',
                            'Request': {
                                'method': method,
                                'url': base_url,
                                'headers': base_headers.copy(),
                                'params': {},
                                'body': email_format_body
                            },
                            'ExpectedResponseCode': 400,
                            'ExpectedResult': 'Returns 400 for invalid email format',
                            'test_type': 'input_validation'
                        })
                        tc_id += 1
                        break
            
            # Field format validation (date)
            if base_body:
                date_format_body = base_body.copy()
                for key, value in list(date_format_body.items())[:1]:
                    if isinstance(value, str) and ('date' in key.lower() or 'time' in key.lower()):
                        date_format_body[key] = 'invalid-date-format'
                        test_cases.append({
                            'TestCaseID': f'TC{tc_id:03d}',
                            'Description': f'{method} request with invalid date format',
                            'Request': {
                                'method': method,
                                'url': base_url,
                                'headers': base_headers.copy(),
                                'params': {},
                                'body': date_format_body
                            },
                            'ExpectedResponseCode': 400,
                            'ExpectedResult': 'Returns 400 for invalid date format',
                            'test_type': 'input_validation'
                        })
                        tc_id += 1
                        break
            
            # Case sensitivity check
            if base_body:
                case_sensitive_body = base_body.copy()
                first_key = list(case_sensitive_body.keys())[0] if case_sensitive_body else None
                if first_key and isinstance(case_sensitive_body[first_key], str):
                    case_sensitive_body[first_key] = case_sensitive_body[first_key].upper()
                    test_cases.append({
                        'TestCaseID': f'TC{tc_id:03d}',
                        'Description': f'{method} request with case sensitivity check',
                        'Request': {
                            'method': method,
                            'url': base_url,
                            'headers': base_headers.copy(),
                            'params': {},
                            'body': case_sensitive_body
                        },
                        'ExpectedResponseCode': [200, 400],
                        'ExpectedResult': 'Handles case sensitivity consistently',
                        'test_type': 'input_validation'
                    })
                    tc_id += 1
            
            # Malformed JSON syntax
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': f'{method} request with malformed JSON syntax',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': '{"invalid": json syntax}'  # Invalid JSON
                },
                'ExpectedResponseCode': 400,
                'ExpectedResult': 'Returns 400 for malformed JSON',
                'test_type': 'input_validation'
            })
            tc_id += 1
        
        # ========== 19. POST Error Handling Tests ==========
        if method == 'POST':
            # Invalid endpoint URL
            invalid_endpoint_post = base_url.rstrip('/') + '/invalid'
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST request to invalid endpoint URL',
                'Request': {
                    'method': method,
                    'url': invalid_endpoint_post,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': 404,
                'ExpectedResult': 'Returns 404 Not Found for invalid endpoint',
                'test_type': 'error_handling'
            })
            tc_id += 1
            
            # Invalid HTTP method (GET on POST endpoint)
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'GET request on POST endpoint',
                'Request': {
                    'method': 'GET',
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': {}
                },
                'ExpectedResponseCode': 405,
                'ExpectedResult': 'Returns 405 Method Not Allowed',
                'test_type': 'error_handling'
            })
            tc_id += 1
            
            # Oversized payload
            if base_body:
                oversized_body = base_body.copy()
                for key in list(oversized_body.keys())[:1]:
                    oversized_body[key] = 'A' * 1000000  # Very large payload
                    test_cases.append({
                        'TestCaseID': f'TC{tc_id:03d}',
                        'Description': 'POST request with oversized payload',
                        'Request': {
                            'method': method,
                            'url': base_url,
                            'headers': base_headers.copy(),
                            'params': {},
                            'body': oversized_body
                        },
                        'ExpectedResponseCode': [400, 413],
                        'ExpectedResult': 'Returns 413 Payload Too Large or 400',
                        'test_type': 'error_handling'
                    })
                    tc_id += 1
                    break
        
        # ========== 20. POST Performance Tests ==========
        if method == 'POST':
            # Single POST response time
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'Single POST response time within SLA',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response time < 2 seconds for single POST',
                'test_type': 'performance'
            })
            tc_id += 1
            
            # Concurrent requests handling
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST handles concurrent requests correctly',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 429],
                'ExpectedResult': 'Handles concurrent requests without data corruption',
                'test_type': 'performance'
            })
            tc_id += 1
        
        # ========== 21. Business Functionality Tests (from API Description) ==========
        # Generate business functionality test cases based on description
        business_test_cases = generate_business_functionality_test_cases(api_details, tc_id)
        if business_test_cases:
            test_cases.extend(business_test_cases)
            tc_id += len(business_test_cases)
        
        # ========== 22. POST Data Persistence Tests ==========
        if method == 'POST':
            # Data saved matches payload
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST data saved matches request payload',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Created data matches request payload exactly',
                'test_type': 'data_persistence'
            })
            tc_id += 1
            
            # Auto-generated fields populated
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST auto-generated fields (IDs, timestamps) populated correctly',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Auto-generated fields (IDs, timestamps) are populated',
                'test_type': 'data_persistence'
            })
            tc_id += 1
            
            # Duplicate prevention
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST duplicate data prevention (uniqueness constraints)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 409],
                'ExpectedResult': 'Duplicate data rejected or handled idempotently',
                'test_type': 'data_persistence'
            })
            tc_id += 1
        
        # ========== 22. POST Security Tests ==========
        if method == 'POST':
            # CSRF protection
            headers_no_csrf = base_headers.copy()
            headers_no_csrf.pop('X-CSRF-Token', None)
            headers_no_csrf.pop('X-Requested-With', None)
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST request CSRF protection validation',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': headers_no_csrf,
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 403],
                'ExpectedResult': 'CSRF protection enforced if required',
                'test_type': 'security'
            })
            tc_id += 1
            
            # Rate limiting
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST rate limiting validation',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201, 429],
                'ExpectedResult': 'Returns 429 after exceeding rate limit threshold',
                'test_type': 'security'
            })
            tc_id += 1
        
        # ========== 23. POST Schema/Contract Validation ==========
        if method == 'POST':
            # JSON keys match schema
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response JSON keys match OpenAPI schema',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Response JSON keys match OpenAPI/Swagger spec',
                'test_type': 'schema_validation'
            })
            tc_id += 1
            
            # Error response structure
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST error response structure validation',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': {}  # Empty body to trigger error
                },
                'ExpectedResponseCode': [400, 500],
                'ExpectedResult': 'Error response has structure: {errorCode, message}',
                'test_type': 'schema_validation'
            })
            tc_id += 1
            
            # Date/time format (ISO 8601)
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST response date/time in ISO 8601 format (UTC)',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Date/time fields in ISO 8601 format (UTC preferred)',
                'test_type': 'schema_validation'
            })
            tc_id += 1
        
        # ========== 24. POST Integration Tests ==========
        if method == 'POST':
            # POST → GET consistency
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST created data visible in subsequent GET request',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Created data accessible via GET request',
                'test_type': 'integration'
            })
            tc_id += 1
            
            # Logging and audit trail
            test_cases.append({
                'TestCaseID': f'TC{tc_id:03d}',
                'Description': 'POST request logged with timestamp and user info',
                'Request': {
                    'method': method,
                    'url': base_url,
                    'headers': base_headers.copy(),
                    'params': {},
                    'body': base_body.copy()
                },
                'ExpectedResponseCode': [200, 201],
                'ExpectedResult': 'Request logged with timestamp and user information',
                'test_type': 'integration'
            })
            tc_id += 1
    
    # Transform to expected format
    transformed_cases = []
    business_count = 0
    for tc in test_cases:
        transformed = transform_test_case_format(tc, api_details)
        if transformed:
            transformed_cases.append(transformed)
            # Count business functionality test cases
            if transformed.get('test_type', '').lower() == 'business_functionality':
                business_count += 1
    return transformed_cases

def generate_test_cases_by_category_fallback(api_details: Dict[str, Any], previous_descriptions: List[str] = None) -> List[Dict[str, Any]]:
    """Fallback: Generate comprehensive test cases directly without AI."""
    try:
        test_cases = generate_test_cases_direct_comprehensive(api_details)
        return test_cases
    except Exception as e:
        print(f"[ERROR] Error in direct test case generation: {e}")
        import traceback
        traceback.print_exc()
        # Ultimate fallback - return minimal test cases
        return [{
            'test_name': 'TC001_Basic_Request',
            'test_type': 'functional',
            'description': 'Basic valid request',
            'method': api_details.get('method', 'GET'),
            'url': api_details.get('url', ''),
            'headers': api_details.get('headers', {}),
            'params': api_details.get('params', {}) if api_details.get('method', 'GET') == 'GET' else {},
            'body': api_details.get('body', {}) if api_details.get('method', 'GET') != 'GET' else {},
            'expected_status': 200,
            'expected_response': 'Success response'
        }]

def generate_test_cases_by_category_fallback_old(api_details: Dict[str, Any], previous_descriptions: List[str] = None) -> List[Dict[str, Any]]:
    """OLD Fallback: Generate test cases by category (original approach) - DEPRECATED."""
    try:
        # Use batch generation approach - generate by category
        all_test_cases = []
        test_case_counter = 1
        
        # Generate functional (positive) test cases
        try:
            functional_cases = generate_test_cases_by_category(api_details, 'functional')
            if not functional_cases:
                # Create a valid positive test case with original data
                method = api_details.get('method', 'GET').upper()
                
                # For GET requests, use params; for POST/PUT/PATCH, use body
                request_data = {
                    'method': method,
                    'url': api_details.get('url', ''),
                    'headers': api_details.get('headers', {}).copy() if api_details.get('headers') else {}
                }
                
                if method == 'GET':
                    # GET requests should use query parameters, not body
                    request_data['params'] = api_details.get('params', {}).copy() if api_details.get('params') else {}
                    request_data['body'] = {}  # Empty body for GET
                elif method in ['POST', 'PUT', 'PATCH']:
                    # POST/PUT/PATCH requests can have body
                    positive_body = api_details.get('body', {})
                    if isinstance(positive_body, dict) and positive_body:
                        request_data['body'] = positive_body.copy()
                    else:
                        request_data['body'] = positive_body if positive_body else {}
                    request_data['params'] = api_details.get('params', {}).copy() if api_details.get('params') else {}
                else:
                    request_data['body'] = {}
                    request_data['params'] = api_details.get('params', {}).copy() if api_details.get('params') else {}
                
                functional_cases = []
                for i in range(1, 4):
                    functional_cases.append({
                        'TestCaseID': f'TC{test_case_counter + i - 1:03d}',
                        'Description': f'Functional test case {i} - {"valid request with expected response" if i == 1 else "verify HTTP method" if i == 2 else "check status code"}',
                        'Request': request_data.copy(),
                        'ExpectedResponseCode': 200,
                        'ExpectedResult': f'Success response with expected data for test {i}',
                        'test_type': 'functional'
                    })
            for tc in functional_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(functional_cases)
        except Exception as e:
            print(f"[ERROR] Error generating functional test cases: {e}")
        
        # Generate negative test cases
        try:
            negative_cases = generate_test_cases_by_category(api_details, 'negative')
            if not negative_cases:
                # Create an invalid negative test case with different/modified data
                method = api_details.get('method', 'GET').upper()
                
                request_data = {
                    'method': method,
                    'url': api_details.get('url', ''),
                    'headers': api_details.get('headers', {}).copy() if api_details.get('headers') else {}
                }
                
                if method == 'GET':
                    # For GET requests, invalidate query parameters instead of body
                    original_params = api_details.get('params', {})
                    if isinstance(original_params, dict) and original_params:
                        # Create invalid params by modifying original
                        invalid_params = original_params.copy()
                        # Add invalid parameter or remove required one
                        if invalid_params:
                            first_key = list(invalid_params.keys())[0]
                            del invalid_params[first_key]
                        invalid_params['_invalid'] = True
                        request_data['params'] = invalid_params
                    else:
                        # Create invalid params structure
                        request_data['params'] = {'invalid': 'value', 'missing_required': True}
                    request_data['body'] = {}  # Empty body for GET
                elif method in ['POST', 'PUT', 'PATCH']:
                    # For POST/PUT/PATCH, invalidate body
                    original_body = api_details.get('body', {})
                    if isinstance(original_body, dict) and original_body:
                        # Create invalid body by modifying original - remove required field
                        invalid_body = original_body.copy()
                        if invalid_body:
                            first_key = list(invalid_body.keys())[0]
                            del invalid_body[first_key]
                            invalid_body['_invalid'] = True
                        else:
                            invalid_body = {'invalid': 'data', 'type': 'wrong'}
                        request_data['body'] = invalid_body
                    elif original_body:
                        # If body is not a dict, make it invalid
                        request_data['body'] = {'invalid': 'data', 'original_was_string_or_other': True}
                    else:
                        # No body in original, create invalid structure
                        request_data['body'] = {'invalid': 'data', 'missing_required': True}
                    request_data['params'] = api_details.get('params', {}).copy() if api_details.get('params') else {}
                else:
                    request_data['body'] = {}
                    request_data['params'] = api_details.get('params', {}).copy() if api_details.get('params') else {}
                
                negative_cases = [{
                    'TestCaseID': 'TC002',
                    'Description': 'Basic negative test case - invalid request with missing/invalid data',
                    'Request': request_data,
                    'ExpectedResponseCode': 400,
                    'ExpectedResult': 'Error response - invalid or missing required fields',
                    'test_type': 'negative'
                }]
            for tc in negative_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(negative_cases)
        except Exception as e:
            print(f"[ERROR] Error generating negative test cases: {e}")
        
        # Generate boundary test cases
        try:
            boundary_cases = generate_test_cases_by_category(api_details, 'boundary')
            if not boundary_cases:
                # Generate boundary test cases programmatically
                boundary_cases = []
                method = api_details.get('method', 'GET').upper()
                for i in range(1, 4):
                    if method == 'GET':
                        params = api_details.get('params', {}).copy() if api_details.get('params') else {}
                        if params:
                            first_key = list(params.keys())[0] if params else None
                            if first_key:
                                params[first_key] = "" if i == 1 else None if i == 2 else "A" * 1000
                        body = {}
                    else:
                        body = api_details.get('body', {}).copy() if api_details.get('body') else {}
                        if body:
                            first_key = list(body.keys())[0] if body else None
                            if first_key:
                                if i == 1:
                                    body[first_key] = ""
                                elif i == 2:
                                    body[first_key] = None
                                else:
                                    body[first_key] = "A" * 1000 if isinstance(body[first_key], str) else body[first_key]
                        params = api_details.get('params', {}).copy() if api_details.get('params') else {}
                    
                    boundary_cases.append({
                        'TestCaseID': f'TC{test_case_counter + i - 1:03d}',
                        'Description': f'Boundary test case {i} - {"empty string" if i == 1 else "null value" if i == 2 else "max length"}',
                        'Request': {
                            'method': method,
                            'url': api_details.get('url', ''),
                            'headers': api_details.get('headers', {}).copy() if api_details.get('headers') else {},
                            'body': body,
                            'params': params
                        },
                        'ExpectedResponseCode': 200 if i == 1 else 400,
                        'ExpectedResult': f'Test boundary condition {i}',
                        'test_type': 'boundary'
                    })
            for tc in boundary_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(boundary_cases)
        except Exception as e:
            print(f"[ERROR] Error generating boundary test cases: {e}")
        
        # Generate security test cases
        try:
            security_cases = generate_test_cases_by_category(api_details, 'security')
            if not security_cases:
                # Generate security test cases programmatically
                security_cases = []
                method = api_details.get('method', 'GET').upper()
                security_payloads = [
                    {"payload": "'; DROP TABLE users; --", "desc": "SQL injection attempt"},
                    {"payload": "<script>alert('XSS')</script>", "desc": "XSS injection attempt"},
                    {"payload": "../../../etc/passwd", "desc": "Path traversal attempt"}
                ]
                
                for i, sec_test in enumerate(security_payloads[:3], 1):
                    if method == 'GET':
                        params = api_details.get('params', {}).copy() if api_details.get('params') else {}
                        if params:
                            first_key = list(params.keys())[0] if params else None
                            if first_key:
                                params[first_key] = sec_test["payload"]
                        body = {}
                    else:
                        body = api_details.get('body', {}).copy() if api_details.get('body') else {}
                        if body:
                            first_key = list(body.keys())[0] if body else None
                            if first_key:
                                body[first_key] = sec_test["payload"]
                        params = api_details.get('params', {}).copy() if api_details.get('params') else {}
                    
                    security_cases.append({
                        'TestCaseID': f'TC{test_case_counter + i - 1:03d}',
                        'Description': f'Security test case {i} - {sec_test["desc"]}',
                        'Request': {
                            'method': method,
                            'url': api_details.get('url', ''),
                            'headers': api_details.get('headers', {}).copy() if api_details.get('headers') else {},
                            'body': body,
                            'params': params
                        },
                        'ExpectedResponseCode': 400,
                        'ExpectedResult': f'Should reject {sec_test["desc"]}',
                        'test_type': 'security'
                    })
            for tc in security_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(security_cases)
        except Exception as e:
            print(f"[ERROR] Error generating security test cases: {e}")
        
        # Generate response validation test cases
        try:
            response_validation_cases = generate_test_cases_by_category(api_details, 'response_validation')
            if not response_validation_cases:
                response_validation_cases = []
            for tc in response_validation_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(response_validation_cases)
        except Exception as e:
            print(f"[ERROR] Error generating response validation test cases: {e}")
        
        # Generate performance test cases
        try:
            performance_cases = generate_test_cases_by_category(api_details, 'performance')
            if not performance_cases:
                performance_cases = []
            for tc in performance_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(performance_cases)
        except Exception as e:
            print(f"[ERROR] Error generating performance test cases: {e}")
        
        # Generate integration test cases
        try:
            integration_cases = generate_test_cases_by_category(api_details, 'integration')
            if not integration_cases:
                integration_cases = []
            for tc in integration_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(integration_cases)
        except Exception as e:
            print(f"[ERROR] Error generating integration test cases: {e}")
        
        # Generate optional/nullable field test cases
        try:
            optional_cases = generate_test_cases_by_category(api_details, 'optional')
            if not optional_cases:
                optional_cases = []
            for tc in optional_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(optional_cases)
        except Exception as e:
            print(f"[ERROR] Error generating optional test cases: {e}")
        
        # Generate header validation test cases - only if headers exist
        if api_details.get('headers'):
            try:
                header_cases = generate_test_cases_by_category(api_details, 'header_check')
                if not header_cases:
                    header_cases = []
                for tc in header_cases:
                    if 'TestCaseID' in tc:
                        tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                        test_case_counter += 1
                all_test_cases.extend(header_cases)
            except Exception as e:
                print(f"[ERROR] Error generating header test cases: {e}")
        
        # Generate localization test cases - only if body exists
        if api_details.get('body') and api_details.get('method', 'GET').upper() in ['POST', 'PUT', 'PATCH']:
            try:
                localization_cases = generate_test_cases_by_category(api_details, 'localization')
                if not localization_cases:
                    localization_cases = []
                for tc in localization_cases:
                    if 'TestCaseID' in tc:
                        tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                        test_case_counter += 1
                all_test_cases.extend(localization_cases)
            except Exception as e:
                print(f"[ERROR] Error generating localization test cases: {e}")
        
        # Generate common infrastructure test cases (applies to all APIs)
        try:
            common_infrastructure_cases = generate_test_cases_by_category(api_details, 'common_infrastructure')
            if not common_infrastructure_cases:
                common_infrastructure_cases = []
            for tc in common_infrastructure_cases:
                if 'TestCaseID' in tc:
                    tc['TestCaseID'] = f"TC{test_case_counter:03d}"
                    test_case_counter += 1
            all_test_cases.extend(common_infrastructure_cases)
        except Exception as e:
            print(f"[ERROR] Error generating common infrastructure test cases: {e}")
        
        if len(all_test_cases) == 0:
            all_test_cases = [{
                'TestCaseID': 'TC001',
                'Description': 'Basic API Test',
                'Request': {
                    'method': api_details.get('method', 'GET'),
                    'url': api_details.get('url', ''),
                    'headers': api_details.get('headers', {}),
                    'body': api_details.get('body', {})
                },
                'ExpectedResponseCode': 200,
                'ExpectedResult': 'Successful response',
                'test_type': 'positive'
            }]
        
        
        # Transform the response format to match our expected format
        transformed_test_cases = []
        for tc in all_test_cases:
            # Handle multiple formats: new comprehensive format, intermediate format, and old format
            if 'test_id' in tc and 'input' in tc and 'expected_result' in tc:
                # New comprehensive format (test_id, input, expected_result)
                input_data = tc.get('input', {})
                expected_result = tc.get('expected_result', {})
                
                # Extract URL - use test case URL if provided, otherwise base URL
                raw_url = input_data.get('url') or api_details.get('url', '')
                cleaned_url = clean_url(raw_url) if raw_url else api_details.get('url', '')
                
                # Extract method - use test case method if provided, otherwise base method
                test_method = input_data.get('method')
                if not test_method:
                    test_method = api_details.get('method', 'GET')
                
                # Extract headers - start with base headers, then override with test case headers
                test_headers = api_details.get('headers', {}).copy() if api_details.get('headers') else {}
                if 'headers' in input_data and input_data.get('headers'):
                    # Merge test case headers with base headers (test case overrides)
                    test_headers.update(input_data.get('headers', {}))
                
                # Extract body - start with base body, then override with test case body
                test_body = None
                if api_details.get('body'):
                    if isinstance(api_details.get('body'), dict):
                        test_body = api_details.get('body', {}).copy()
                    else:
                        test_body = api_details.get('body')
                
                if 'body' in input_data and input_data.get('body'):
                    if isinstance(input_data.get('body'), dict) and isinstance(test_body, dict):
                        # Merge test case body with base body (test case overrides)
                        test_body.update(input_data.get('body', {}))
                    else:
                        # Test case body completely replaces base body
                        test_body = input_data.get('body')
                
                # Extract params - start with base params, then override with test case params
                test_params = api_details.get('params', {}).copy() if api_details.get('params') else {}
                if 'params' in input_data and input_data.get('params'):
                    # Merge test case params with base params (test case overrides)
                    test_params.update(input_data.get('params', {}))
                
                # Test case data enhancement based on test type
                # Ensure test cases use appropriate valid/invalid data based on category
                test_description = tc.get('description', '').lower()
                test_category = tc.get('category', '').lower()
                
                # For functional/positive test cases: Ensure valid data is present
                if 'functional' in test_category or 'positive' in test_category:
                    # If body/params are empty, use base API details to ensure valid structure
                    if test_method.upper() in ['POST', 'PUT', 'PATCH']:
                        if not test_body or test_body == {}:
                            if api_details.get('body') and isinstance(api_details.get('body'), dict):
                                test_body = api_details.get('body', {}).copy()
                    elif test_method.upper() == 'GET':
                        if not test_params or test_params == {}:
                            if api_details.get('params'):
                                test_params = api_details.get('params', {}).copy()
                
                # For negative test cases: Ensure invalid data is present
                elif 'negative' in test_category or 'invalid' in test_description:
                    # Modify data to be invalid (remove required fields, wrong types, etc.)
                    if test_method.upper() in ['POST', 'PUT', 'PATCH']:
                        if isinstance(test_body, dict) and test_body:
                            # Remove first required field to make it invalid
                            if test_body:
                                first_key = list(test_body.keys())[0]
                                invalid_body = test_body.copy()
                                del invalid_body[first_key]
                                test_body = invalid_body
                    elif test_method.upper() == 'GET':
                        if test_params:
                            # Add invalid parameter or modify existing
                            invalid_params = test_params.copy()
                            if invalid_params:
                                first_key = list(invalid_params.keys())[0]
                                invalid_params[first_key] = None  # Set to None to make invalid
                            test_params = invalid_params
                
                # For boundary test cases: Inject boundary values (empty string, null, max length)
                boundary_injection_applied_fallback = False
                if 'boundary' in test_category or 'boundary' in test_description:
                    if test_method.upper() == 'GET':
                        # ALWAYS use actual params from API (base params) for boundary tests
                        if api_details.get('params'):
                            test_params = api_details.get('params', {}).copy()
                        elif not test_params:
                            # If no API params, use test case params if they exist
                            test_params = test_params if test_params else {}
                        
                        if test_params:
                            # Apply boundary value to first parameter
                            first_param = list(test_params.keys())[0] if test_params else None
                            if first_param:
                                original_value = test_params.get(first_param)
                                if 'empty string' in test_description or 'empty' in test_description:
                                    test_params[first_param] = ""
                                    boundary_injection_applied_fallback = True
                                elif 'null value' in test_description or 'null' in test_description:
                                    # For GET, null becomes empty string in URL
                                    test_params[first_param] = ""
                                    boundary_injection_applied_fallback = True
                                elif 'max length' in test_description or 'maximum' in test_description or 'large' in test_description:
                                    test_params[first_param] = "A" * 10000  # Very long string
                                    boundary_injection_applied_fallback = True
                                elif 'min' in test_description and 'value' in test_description:
                                    test_params[first_param] = ""
                                    boundary_injection_applied_fallback = True
                        else:
                            # If no params exist at all, we can't inject boundary values meaningfully
                            pass
                    elif test_method.upper() in ['POST', 'PUT', 'PATCH']:
                        if isinstance(test_body, dict):
                            if test_body:
                                first_field = list(test_body.keys())[0]
                                if 'empty string' in test_description or 'empty' in test_description:
                                    test_body[first_field] = ""
                                elif 'null value' in test_description or 'null' in test_description:
                                    test_body[first_field] = None
                                elif 'max length' in test_description or 'maximum' in test_description or 'large' in test_description:
                                    test_body[first_field] = "A" * 10000  # Very long string
                                elif 'min' in test_description and 'value' in test_description:
                                    test_body[first_field] = ""
                            else:
                                # Create body if empty
                                if 'empty string' in test_description or 'empty' in test_description:
                                    test_body = {'field': ""}
                                elif 'null value' in test_description or 'null' in test_description:
                                    test_body = {'field': None}
                                elif 'max length' in test_description or 'maximum' in test_description:
                                    test_body = {'field': "A" * 10000}
                
                # For security test cases: Inject malicious payloads
                security_injection_applied_fallback = False
                if 'security' in test_category or 'xss' in test_description or 'sql injection' in test_description or 'injection' in test_description or 'path traversal' in test_description:
                    # For GET requests, inject payload in params
                    if test_method.upper() == 'GET':
                        # ALWAYS use actual params from API (base params) for security tests
                        if not test_params and api_details.get('params'):
                            test_params = api_details.get('params', {}).copy()
                        
                        if test_params:
                            first_param = list(test_params.keys())[0] if test_params else None
                            if first_param:
                                original_value = test_params.get(first_param)
                                if 'xss' in test_description:
                                    test_params[first_param] = "<script>alert('XSS')</script>"
                                    security_injection_applied_fallback = True
                                elif 'sql' in test_description or 'sql injection' in test_description:
                                    test_params[first_param] = "'; DROP TABLE users; --"
                                    security_injection_applied_fallback = True
                                elif 'path traversal' in test_description or 'traversal' in test_description:
                                    test_params[first_param] = "../../../etc/passwd"
                                    security_injection_applied_fallback = True
                                else:
                                    # Generic security injection - use path traversal as default
                                    test_params[first_param] = "../../../etc/passwd"
                                    security_injection_applied_fallback = True
                        else:
                            # If no params, create a generic one for security test
                            if 'path traversal' in test_description or 'traversal' in test_description:
                                test_params = {'param': "../../../etc/passwd"}
                                security_injection_applied_fallback = True
                            elif 'xss' in test_description:
                                test_params = {'search': "<script>alert('XSS')</script>"}
                                security_injection_applied_fallback = True
                            elif 'sql' in test_description or 'sql injection' in test_description:
                                test_params = {'id': "'; DROP TABLE users; --"}
                                security_injection_applied_fallback = True
                    
                    # For POST/PUT/PATCH requests, inject payload in body
                    elif test_method.upper() in ['POST', 'PUT', 'PATCH']:
                        if isinstance(test_body, dict):
                            if test_body:
                                first_field = list(test_body.keys())[0]
                                original_value = test_body.get(first_field)
                                if 'xss' in test_description:
                                    test_body[first_field] = "<script>alert('XSS')</script>"
                                    security_injection_applied_fallback = True
                                elif 'sql' in test_description or 'sql injection' in test_description:
                                    test_body[first_field] = "'; DROP TABLE users; --"
                                    security_injection_applied_fallback = True
                                elif 'path traversal' in test_description or 'traversal' in test_description:
                                    test_body[first_field] = "../../../etc/passwd"
                                    security_injection_applied_fallback = True
                                else:
                                    # Generic security injection
                                    test_body[first_field] = "../../../etc/passwd"
                                    security_injection_applied_fallback = True
                            else:
                                # Create body if empty
                                if 'path traversal' in test_description or 'traversal' in test_description:
                                    test_body = {'field': "../../../etc/passwd"}
                                    security_injection_applied_fallback = True
                                elif 'xss' in test_description:
                                    test_body = {'name': "<script>alert('XSS')</script>"}
                                    security_injection_applied_fallback = True
                                elif 'sql' in test_description or 'sql injection' in test_description:
                                    test_body = {'email': "'; DROP TABLE users; --"}
                                    security_injection_applied_fallback = True
                
                transformed_tc = {
                    'test_id': tc.get('test_id', ''),
                    'test_name': tc.get('description', f"Test Case {tc.get('test_id', 'Unknown')}"),
                    'description': tc.get('description', ''),
                    'priority': tc.get('priority', 'P1'),
                    'preconditions': tc.get('preconditions', ''),
                    'method': test_method,
                    'url': cleaned_url,
                    'headers': test_headers if test_headers is not None else {},
                    'params': test_params if test_params is not None else {},
                    'expected_status': expected_result.get('status_code', 200),
                    'expected_response': expected_result.get('notes', ''),
                    'response_assertions': expected_result.get('response_assertions', []),
                    'response_time_ms': expected_result.get('response_time_ms'),
                    'error_code': expected_result.get('error_code'),
                    'error_message': expected_result.get('error_message'),
                    'test_type': tc.get('category', '').lower().replace(' ', '_').replace('(', '').replace(')', '') or 'functional',
                    'notes': tc.get('notes', '')
                }
                
                # If boundary/security injection didn't happen but test expects error, adjust expected status
                if 'boundary' in test_category or 'boundary' in test_description:
                    if not boundary_injection_applied_fallback and transformed_tc.get('expected_status', 200) >= 400:
                        print(f"      ⚠️ Adjusting expected status: Boundary injection failed but test expects error - changing to 200")
                        transformed_tc['expected_status'] = 200
                        transformed_tc['notes'] = (transformed_tc.get('notes', '') + ' [Note: No params to modify, expecting success]').strip()
                
                if 'security' in test_category or 'security' in test_description:
                    if not security_injection_applied_fallback and transformed_tc.get('expected_status', 200) >= 400:
                        print(f"      ⚠️ Adjusting expected status: Security injection failed but test expects error - changing to 200")
                        transformed_tc['expected_status'] = 200
                        transformed_tc['notes'] = (transformed_tc.get('notes', '') + ' [Note: No params to modify, expecting success]').strip()
                
                # Always include body if it exists (even if None, for POST/PUT/PATCH)
                if test_body is not None:
                    transformed_tc['body'] = test_body
                elif test_method.upper() in ['POST', 'PUT', 'PATCH']:
                    # For POST/PUT/PATCH, ensure body is set (use base body if available)
                    if api_details.get('body'):
                        transformed_tc['body'] = api_details.get('body', {}).copy() if isinstance(api_details.get('body'), dict) else api_details.get('body')
                    else:
                        transformed_tc['body'] = {}
            elif 'TestCaseID' in tc and 'Request' in tc:
                # Intermediate format (TestCaseID, Request) - Streamlit format
                request_data = tc.get('Request', {})
                raw_url = request_data.get('url') or api_details.get('url', '')
                cleaned_url = clean_url(raw_url) if raw_url else api_details.get('url', '')
                
                test_method = request_data.get('method', api_details.get('method', 'GET'))
                test_description = tc.get('Description', '').lower()
                # Infer test_type from description if not provided
                test_category = tc.get('test_type', '').lower()
                if not test_category:
                    # Infer from description
                    if 'boundary' in test_description:
                        test_category = 'boundary'
                    elif 'negative' in test_description or 'invalid' in test_description:
                        test_category = 'negative'
                    elif 'security' in test_description or 'xss' in test_description or 'injection' in test_description:
                        test_category = 'security'
                    elif 'positive' in test_description or 'functional' in test_description:
                        test_category = 'functional'
                    else:
                        test_category = 'functional'
                
                # Initialize params from Request or API
                test_params = request_data.get('params', {})
                if not test_params:
                    test_params = api_details.get('params', {}).copy() if api_details.get('params') else {}
                
                # Boundary test case value injection for Streamlit format
                boundary_injection_applied_streamlit = False
                if 'boundary' in test_category or 'boundary' in test_description:
                    if test_method.upper() == 'GET':
                        # If no params, create one for boundary testing
                        if not test_params:
                            # Extract potential param name from URL or use generic name
                            url_parts = cleaned_url.split('?')
                            if len(url_parts) > 1:
                                query_string = url_parts[1].split('&')[0]
                                if '=' in query_string:
                                    param_name = query_string.split('=')[0]
                                else:
                                    param_name = query_string
                            else:
                                # Use common param names based on API endpoint
                                if 'agency' in cleaned_url.lower():
                                    param_name = 'AgencyCode'
                                elif 'id' in cleaned_url.lower() or 'get' in cleaned_url.lower():
                                    param_name = 'id'
                                else:
                                    param_name = 'param'
                            
                            test_params = {param_name: None}
                        
                        if test_params:
                            first_param = list(test_params.keys())[0] if test_params else None
                            if first_param:
                                original_value = test_params.get(first_param)
                                if 'empty string' in test_description or 'empty' in test_description:
                                    test_params[first_param] = ""
                                    boundary_injection_applied_streamlit = True
                                elif 'null value' in test_description or 'null' in test_description:
                                    test_params[first_param] = ""
                                    boundary_injection_applied_streamlit = True
                                elif 'max length' in test_description or 'maximum' in test_description or 'large' in test_description:
                                    test_params[first_param] = "A" * 10000
                                    boundary_injection_applied_streamlit = True
                
                transformed_tc = {
                    'test_id': tc.get('TestCaseID', ''),
                    'test_name': tc.get('Description', f"Test Case {tc.get('TestCaseID', 'Unknown')}"),
                    'description': tc.get('Description', ''),
                    'priority': 'P1',
                    'preconditions': '',
                    'method': test_method,
                    'url': cleaned_url,
                    'headers': request_data.get('headers', api_details.get('headers', {})),
                    'params': test_params if test_params else {},
                    'body': request_data.get('body', api_details.get('body', {})),
                    'expected_status': tc.get('ExpectedResponseCode', 200),
                    'expected_response': tc.get('ExpectedResult', ''),
                    'response_assertions': [],
                    'response_time_ms': None,
                    'error_code': None,
                    'error_message': None,
                    'test_type': test_category or 'functional',
                    'notes': ''
                }
                
                # Adjust expected status if boundary injection failed
                if 'boundary' in test_category or 'boundary' in test_description:
                    if not boundary_injection_applied_streamlit and transformed_tc.get('expected_status', 200) >= 400:
                        print(f"      ⚠️ Adjusting expected status: Boundary injection failed but test expects error - changing to 200")
                        transformed_tc['expected_status'] = 200
                        transformed_tc['notes'] = ' [Note: No params to modify, expecting success]'
            else:
                # Old format (backward compatibility)
                raw_url = tc.get('url') or api_details.get('url', '')
                cleaned_url = clean_url(raw_url) if raw_url else api_details.get('url', '')
                transformed_tc = {
                    'test_id': tc.get('test_id', tc.get('TestCaseID', '')),
                    'test_name': tc.get('test_name', 'Unknown Test'),
                    'description': tc.get('description', ''),
                    'priority': tc.get('priority', 'P1'),
                    'preconditions': tc.get('preconditions', ''),
                    'method': tc.get('method', api_details.get('method', 'GET')),
                    'url': cleaned_url,
                    'headers': tc.get('headers', {}),
                    'body': tc.get('body', {}),
                    'params': tc.get('params', {}),
                    'expected_status': tc.get('expected_status', 200),
                    'expected_response': tc.get('expected_response', ''),
                    'response_assertions': tc.get('response_assertions', []),
                    'response_time_ms': tc.get('response_time_ms'),
                    'error_code': tc.get('error_code'),
                    'error_message': tc.get('error_message'),
                    'test_type': tc.get('test_type', 'positive'),
                    'notes': tc.get('notes', '')
                }
            # Validate test case makes sense before including
            if validate_test_case(transformed_tc, api_details):
                transformed_test_cases.append(transformed_tc)
            else:
                print(f"      [ERROR] Filtered out invalid test case: {transformed_tc.get('test_name', 'Unknown')}")
        
        return transformed_test_cases
    except Exception as e:
        print(f"Error generating test cases: {str(e)}")
        print(traceback.format_exc())
        # Return a basic test case as fallback
        return [{
            "test_name": "Basic API Test",
            "description": "Tests the basic API functionality",
            "method": api_details.get('method', 'GET'),
            "url": api_details.get('url', ''),
            "headers": api_details.get('headers', {}),
            "body": api_details.get('body', {}),
            "expected_status": 200,
            "expected_response": "Successful response",
            "test_type": "positive"
        }]


def execute_test_case(test_case: Dict[str, Any], api_details: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a single test case."""
    try:
        # Use test case URL if provided, otherwise fall back to API details
        # Test case URL completely overrides base URL (even if different)
        if 'url' in test_case and test_case.get('url'):
            url = test_case.get('url')
        else:
            url = api_details.get('url', '')
        
        # Clean the URL to remove any curl commands
        url = clean_url(url)
        
        if not url:
            raise ValueError("Invalid or missing URL in test case")
        
        # Method: Test case method overrides base method
        method = test_case.get('method')
        if not method:
            method = api_details.get('method', 'GET')
        method = method.upper()
        
        # Headers: Test case headers should be used if present
        # If test case has headers dict (even if empty), use it; otherwise merge with base
        # Empty dict {} means "no headers", so we respect that
        if 'headers' in test_case:
            test_headers = test_case.get('headers')
            if test_headers is not None:
                # Test case explicitly sets headers (even if empty dict)
                headers = test_headers if isinstance(test_headers, dict) else {}
            else:
                # Test case has headers key but it's None, use base
                headers = api_details.get('headers', {})
        else:
            # Test case doesn't have headers key, use base headers
            headers = api_details.get('headers', {})
        
        # Body: Test case body should be used if present
        # If test case has body (even if empty dict {} or None), use it; otherwise use base
        if 'body' in test_case:
            body = test_case.get('body')
        else:
            body = api_details.get('body')
        
        # Params: Test case params should be used if present
        # If test case has params dict (even if empty), use it; otherwise use base
        # Empty dict {} means "no params", so we respect that
        if 'params' in test_case:
            test_params = test_case.get('params')
            if test_params is not None:
                # Test case explicitly sets params (even if empty dict)
                params = test_params if isinstance(test_params, dict) else {}
            else:
                # Test case has params key but it's None, use base
                params = api_details.get('params', {})
        else:
            # Test case doesn't have params key, use base params
            params = api_details.get('params', {})
        
        # Prepare request
        request_kwargs = {
            'headers': headers,
            'timeout': 30
        }
        
        if method in ['POST', 'PUT', 'PATCH'] and body:
            if isinstance(body, dict):
                if headers.get('Content-Type', '').startswith('application/json'):
                    request_kwargs['json'] = body
                else:
                    request_kwargs['data'] = body
            else:
                request_kwargs['data'] = body
        
        if params:
            request_kwargs['params'] = params
        
        # Execute request
        response = requests.request(method, url, **request_kwargs)
        
        # Determine test result
        expected_status = test_case.get('expected_status', 200)
        passed = response.status_code == expected_status
        
        # Try to parse response
        try:
            response_json = response.json()
        except:
            response_json = response.text
        
        result = {
            'test_name': test_case.get('test_name', 'Unknown Test'),
            'status': 'PASSED' if passed else 'FAILED',
            'expected_status': expected_status,
            'actual_status': response.status_code,
            'response_time_ms': response.elapsed.total_seconds() * 1000,
            'response_body': response_json,
            'response_headers': dict(response.headers),
            'request_details': {
                'method': method,
                'url': url,
                'headers': headers,
                'body': body,
                'params': params
            },
            'passed': passed
        }
        
        return result
    except Exception as e:
        return {
            'test_name': test_case.get('test_name', 'Unknown Test'),
            'status': 'ERROR',
            'error': str(e),
            'passed': False
        }


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/parse-curl', methods=['POST'])
def parse_curl():
    """Parse cURL command and extract API details."""
    try:
        import re
        
        data = request.json
        curl_command = data.get('curl', '').strip()
        
        if not curl_command:
            return jsonify({'success': False, 'error': 'No cURL command provided'})
        
        result = {
            'url': '',
            'method': 'GET',
            'headers': {},
            'body': {},
            'params': {},
            'auth_type': 'None',
            'auth_value': ''
        }
        
        # Extract URL
        url_match = re.search(r'curl\s+.*?(?:-X\s+\w+\s+)?["\']?([^"\'\s]+://[^"\'\s]+)["\']?', curl_command, re.IGNORECASE)
        if url_match:
            result['url'] = url_match.group(1)
        
        # Extract method (-X option)
        method_match = re.search(r'-X\s+(\w+)', curl_command, re.IGNORECASE)
        if method_match:
            result['method'] = method_match.group(1).upper()
        else:
            # If no explicit method, check for --data or -d to infer POST
            if re.search(r'(-d|--data)\s+', curl_command, re.IGNORECASE):
                result['method'] = 'POST'
        
        # Extract headers (-H or --header option) - handle multi-line with backslashes
        # Important: Stop parsing headers when we encounter --data or -d flags
        # First, find where data section starts to avoid including it in headers
        data_start_match = re.search(r'(-d|--data)\s+', curl_command, re.IGNORECASE)
        curl_for_headers = curl_command
        if data_start_match:
            # Only parse headers before the data section
            curl_for_headers = curl_command[:data_start_match.start()]
        
        # Normalize line continuations for header parsing (replace backslash+newline with space)
        normalized_curl_headers = curl_for_headers.replace('\\\n', ' ').replace('\\\r\n', ' ').replace('\\\r', ' ')
        
        # Pattern 1: Headers with quotes (single or double) - handles line continuations
        # This pattern matches: --header 'Content-Type: application/json' or -H "Authorization: Bearer token"
        header_pattern_quoted = r'(?:-H|--header)\s+["\']([^"\']+)["\']'
        header_matches_quoted = re.findall(header_pattern_quoted, normalized_curl_headers, re.IGNORECASE)
        
        # Pattern 2: Headers without quotes but with colon (e.g., -H Content-Type: application/json)
        # This matches header name: value pattern, but stop at --data or -d
        header_pattern_unquoted = r'(?:-H|--header)\s+([^\s]+:\s*[^\s]+(?:\s+[^\s]+)*)'
        header_matches_unquoted = re.findall(header_pattern_unquoted, normalized_curl_headers, re.IGNORECASE)
        
        all_headers = []
        # Add quoted headers
        for header_value in header_matches_quoted:
            header_value = header_value.strip()
            # Stop if we encounter data flags
            if '--data' in header_value.lower() or header_value.lower().startswith('-d '):
                break
            if header_value and ':' in header_value:
                all_headers.append(header_value)
        
        # Add unquoted headers (avoid duplicates)
        for header_value in header_matches_unquoted:
            header_value = header_value.strip().strip('\'"')
            # Stop if we encounter data flags
            if '--data' in header_value.lower() or header_value.lower().startswith('-d '):
                break
            if header_value and ':' in header_value and header_value not in all_headers:
                all_headers.append(header_value)
        
        # Process all headers
        for header in all_headers:
            if ':' in header:
                key, value = header.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                # Stop processing if we hit data flags
                if '--data' in value.lower() or value.lower().startswith('-d '):
                    break
                
                # Handle authentication
                if key.lower() == 'authorization':
                    if value.startswith('Bearer '):
                        result['auth_type'] = 'Bearer Token'
                        result['auth_value'] = value.replace('Bearer ', '')
                    elif value.startswith('Basic '):
                        result['auth_type'] = 'Basic Auth'
                        result['auth_value'] = value.replace('Basic ', '')
                else:
                    result['headers'][key] = value
        
        # Extract data/body (-d or --data option) - handle multi-line JSON
        # Use a more robust approach: find --data flag, then extract quoted content
        # Handle both single and double quotes, and multi-line content
        
        # First, normalize line continuations - replace backslash+newline with newline
        # This preserves the JSON structure while removing line continuation markers
        normalized_curl = re.sub(r'\\\r?\n', '\n', curl_command)
        
        # Find --data or -d position
        data_flag_match = re.search(r'(-d|--data)\s+', normalized_curl, re.IGNORECASE)
        if data_flag_match:
            start_pos = data_flag_match.end()
            remaining = normalized_curl[start_pos:].lstrip()
            
            if remaining:
                first_char = remaining[0]
                
                if first_char in ['"', "'"]:
                    # Quoted data - find matching closing quote
                    quote_char = first_char
                    data_str = None
                    
                    # Method 1: Try regex to find quoted content (handles multi-line)
                    # This pattern matches: opening quote, content (including newlines), closing quote
                    quoted_pattern = re.compile(
                        r'^' + re.escape(quote_char) + r'(.*?)' + re.escape(quote_char),
                        re.DOTALL
                    )
                    match = quoted_pattern.match(remaining)
                    if match:
                        data_str = match.group(1)
                    else:
                        # Method 2: Manual parsing for multi-line quoted content
                        # Find the closing quote by scanning line by line
                        lines = remaining.split('\n')
                        data_lines = []
                        found_closing = False
                        
                        # First line: remove opening quote
                        first_line = lines[0] if lines else ''
                        if first_line.startswith(quote_char):
                            first_line_content = first_line[1:]  # Remove opening quote
                            # Check if closing quote is on same line
                            if quote_char in first_line_content:
                                # Find closing quote (not escaped)
                                quote_idx = -1
                                for i in range(len(first_line_content)):
                                    if first_line_content[i] == quote_char:
                                        # Check if escaped
                                        if i == 0 or first_line_content[i-1] != '\\':
                                            quote_idx = i
                                            break
                                if quote_idx >= 0:
                                    data_str = first_line_content[:quote_idx]
                                    found_closing = True
                                else:
                                    data_lines.append(first_line_content)
                            else:
                                data_lines.append(first_line_content)
                        else:
                            data_lines.append(first_line)
                        
                        # Process remaining lines
                        if not found_closing:
                            for line in lines[1:]:
                                stripped = line.strip()
                                
                                # Check if this line starts a new flag
                                if stripped.startswith('--') and not stripped.startswith('--data'):
                                    break
                                
                                # Check for closing quote
                                if quote_char in line:
                                    # Find closing quote position
                                    quote_idx = -1
                                    for i in range(len(line)):
                                        if line[i] == quote_char:
                                            # Check if escaped
                                            if i == 0 or line[i-1] != '\\':
                                                quote_idx = i
                                                break
                                    if quote_idx >= 0:
                                        data_lines.append(line[:quote_idx])
                                        found_closing = True
                                        break
                                
                                data_lines.append(line)
                            
                            if data_lines:
                                data_str = '\n'.join(data_lines).strip()
                else:
                    # Unquoted data - extract until next flag or end
                    lines = remaining.split('\n')
                    data_lines = []
                    
                    for line in lines:
                        stripped = line.strip()
                        if not stripped:
                            data_lines.append('')
                            continue
                        
                        # Check if this line starts a new flag
                        if stripped.startswith('--') and not stripped.startswith('--data'):
                            break
                        
                        data_lines.append(line)
                    
                    data_str = '\n'.join(data_lines).strip()
                
                if data_str:
                    # Clean up the data string
                    data_str = data_str.strip()
                    # Remove any trailing backslashes
                    data_str = re.sub(r'\\\s*$', '', data_str).strip()
                    
                    # Try to parse as JSON
                    try:
                        result['body'] = json.loads(data_str)
                    except json.JSONDecodeError as e:
                        # Try to fix common JSON issues
                        cleaned = data_str
                        # Remove trailing commas before closing braces/brackets
                        cleaned = re.sub(r',(\s*[}\]])', r'\1', cleaned)
                        # Try again
                        try:
                            result['body'] = json.loads(cleaned)
                        except json.JSONDecodeError:
                            # If still fails, try minifying (remove extra whitespace but keep structure)
                            try:
                                # Replace multiple spaces with single space, but preserve newlines in JSON
                                minified = re.sub(r'[ \t]+', ' ', cleaned)
                                minified = re.sub(r'\n\s*', '\n', minified)  # Remove leading spaces on lines
                                result['body'] = json.loads(minified)
                            except json.JSONDecodeError:
                                # Final fallback - keep as string and log error for debugging
                                print(f"JSON parse error: {e}")
                                print(f"Data string (first 200 chars): {repr(data_str[:200])}")
                                result['body'] = data_str
        
        # Extract --data-raw (handle multi-line)
        data_raw_match = re.search(r'--data-raw\s+([\'"])(.*?)\1', curl_command, re.IGNORECASE | re.DOTALL)
        if data_raw_match:
            data_str = data_raw_match.group(2).strip()
            try:
                result['body'] = json.loads(data_str)
            except:
                result['body'] = data_str
        else:
            # Try unquoted --data-raw
            data_raw_unquoted = re.search(r'--data-raw\s+(.*?)(?=\s*(?:--|-X|\n\s*$))', curl_command, re.IGNORECASE | re.DOTALL)
            if data_raw_unquoted:
                data_str = data_raw_unquoted.group(1).strip().strip('\'"')
                data_str = re.sub(r'\\\s*\n\s*', ' ', data_str)
                try:
                    result['body'] = json.loads(data_str)
                except:
                    result['body'] = data_str
        
        # Extract query parameters from URL
        if '?' in result['url']:
            url_parts = result['url'].split('?', 1)
            result['url'] = url_parts[0]
            query_string = url_parts[1]
            from urllib.parse import parse_qs, unquote
            params = parse_qs(query_string)
            result['params'] = {k: unquote(v[0]) if len(v) == 1 else [unquote(x) for x in v] for k, v in params.items()}
        
        # Extract API Key from headers if present
        api_key_headers = ['X-API-Key', 'X-API-KEY', 'api-key', 'API-Key', 'x-api-key']
        for key in api_key_headers:
            if key in result['headers']:
                result['auth_type'] = 'API Key'
                result['auth_value'] = result['headers'].pop(key)
                break
        
        return jsonify({'success': True, 'api_details': result})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'traceback': traceback.format_exc()})

@app.route('/api/parse-swagger', methods=['POST'])
def parse_swagger():
    """Parse Swagger/OpenAPI specification and extract API details."""
    try:
        data = request.json
        swagger_json = data.get('swagger', '')
        path = data.get('path', '')
        method = data.get('method', '').upper()
        
        if not swagger_json:
            return jsonify({'success': False, 'error': 'No Swagger JSON provided'})
        
        if not path or not method:
            return jsonify({'success': False, 'error': 'Path and method are required'})
        
        # Parse Swagger JSON
        if isinstance(swagger_json, str):
            swagger_spec = json.loads(swagger_json)
        else:
            swagger_spec = swagger_json
        
        # Get server/base URL
        servers = swagger_spec.get('servers', [])
        base_url = servers[0].get('url', '') if servers else ''
        
        # Get path definition
        paths = swagger_spec.get('paths', {})
        if path not in paths:
            return jsonify({'success': False, 'error': f'Path {path} not found in Swagger spec'})
        
        path_def = paths[path]
        if method.lower() not in path_def:
            return jsonify({'success': False, 'error': f'Method {method} not found for path {path}'})
        
        method_def = path_def[method.lower()]
        
        # Build result
        result = {
            'url': f"{base_url.rstrip('/')}{path}" if base_url else path,
            'method': method,
            'headers': {'Content-Type': 'application/json'} if method in ['POST', 'PUT', 'PATCH'] else {},
            'body': {},
            'params': {},
            'auth_type': 'None',
            'auth_value': '',
            'description': method_def.get('summary', '') + ' ' + method_def.get('description', '')
        }
        
        # Extract request body schema
        request_body = method_def.get('requestBody', {})
        if request_body:
            content = request_body.get('content', {})
            json_content = content.get('application/json', {})
            schema = json_content.get('schema', {})
            
            # Try to extract example or generate from schema
            example = json_content.get('example', {})
            if example:
                result['body'] = example
            else:
                # Generate sample from schema properties
                properties = schema.get('properties', {})
                sample_body = {}
                for prop_name, prop_def in properties.items():
                    prop_type = prop_def.get('type', 'string')
                    if prop_type == 'string':
                        sample_body[prop_name] = prop_def.get('example', 'string')
                    elif prop_type == 'integer':
                        sample_body[prop_name] = prop_def.get('example', 0)
                    elif prop_type == 'boolean':
                        sample_body[prop_name] = prop_def.get('example', True)
                    else:
                        sample_body[prop_name] = prop_def.get('example', None)
                result['body'] = sample_body
        
        # Extract parameters (query, path, header)
        parameters = method_def.get('parameters', [])
        params = {}
        headers = {}
        for param in parameters:
            param_in = param.get('in', '')
            param_name = param.get('name', '')
            param_schema = param.get('schema', {})
            param_example = param.get('example', param_schema.get('default', ''))
            
            if param_in == 'query':
                params[param_name] = param_example
            elif param_in == 'header':
                headers[param_name] = param_example
        
        result['params'] = params
        result['headers'].update(headers)
        
        # Extract security requirements
        security = method_def.get('security', [])
        if security:
            for sec_req in security:
                if 'BearerAuth' in sec_req or 'bearerAuth' in sec_req:
                    result['auth_type'] = 'Bearer Token'
                    result['auth_value'] = sec_req.get('BearerAuth', sec_req.get('bearerAuth', ''))
                elif 'ApiKeyAuth' in sec_req or 'apiKeyAuth' in sec_req:
                    result['auth_type'] = 'API Key'
                    result['auth_value'] = sec_req.get('ApiKeyAuth', sec_req.get('apiKeyAuth', ''))
                elif 'BasicAuth' in sec_req or 'basicAuth' in sec_req:
                    result['auth_type'] = 'Basic Auth'
                    result['auth_value'] = sec_req.get('BasicAuth', sec_req.get('basicAuth', ''))
        
        return jsonify({'success': True, 'api_details': result})
        
    except json.JSONDecodeError as e:
        return jsonify({'success': False, 'error': f'Invalid JSON: {str(e)}'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'traceback': traceback.format_exc()})

@app.route('/api/generate-tests', methods=['POST'])
def generate_tests():
    try:
        data = request.json
        
        # Parse headers and body if they are strings
        headers = data.get('headers', {})
        if isinstance(headers, str):
            try:
                headers = json.loads(headers) if headers.strip() else {}
            except:
                headers = {}
        
        body = data.get('body')
        if isinstance(body, str):
            try:
                body = json.loads(body) if body.strip() else None
            except:
                body = body
        
        params = data.get('params', {})
        if isinstance(params, str):
            try:
                params = json.loads(params) if params.strip() else {}
            except:
                params = {}
        
        api_details = {
            'description': data.get('description', '').strip(),
            'url': data.get('url', ''),
            'method': data.get('method', 'GET'),
            'headers': headers,
            'body': body,
            'params': params,
            'auth_type': data.get('auth_type', 'None'),
            'integration': data.get('integration', ''),
            'client': data.get('client', '')
        }
        
        # Check test mode - route to appropriate module
        test_mode = data.get('testMode', 'generic')
        integration_type = data.get('integration', '')

        # Generic Mode (default)
        test_cases = generate_test_cases(api_details)
        
        return jsonify({
            'success': True,
            'test_cases': test_cases
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


@app.route('/api/execute-tests', methods=['POST'])
def execute_tests():
    try:
        data = request.json
        test_cases = data.get('test_cases', [])
        api_details = data.get('api_details', {})
        
        results = []
        for test_case in test_cases:
            result = execute_test_case(test_case, api_details)
            results.append(result)
        
        return jsonify({
            'success': True,
            'results': results
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/generate-and-execute', methods=['POST'])
def generate_and_execute():
    try:
        data = request.json
        print(f"Received request data: {json.dumps(data, indent=2)}")
        
        # Parse headers and body if they are strings
        headers = data.get('headers', {})
        if isinstance(headers, str):
            try:
                headers = json.loads(headers) if headers.strip() else {}
            except:
                headers = {}
        
        body = data.get('body')
        if isinstance(body, str):
            try:
                body = json.loads(body) if body.strip() else None
            except:
                body = body  # Keep as string if not valid JSON
        
        params = data.get('params', {})
        if isinstance(params, str):
            try:
                params = json.loads(params) if params.strip() else {}
            except:
                params = {}
        
        api_details = {
            'description': data.get('description', '').strip(),
            'url': data.get('url', ''),
            'method': data.get('method', 'GET'),
            'headers': headers,
            'body': body,
            'params': params,
            'auth_type': data.get('auth_type', 'None'),
            'integration': data.get('integration', ''),
            'client': data.get('client', '')
        }
        
        # Check test mode - route to appropriate module
        test_mode = data.get('testMode', 'generic')

        # Generic Mode (default)
        # Get previous descriptions if provided (for avoiding duplicates)
        previous_descriptions = data.get('previous_descriptions', [])

        # Generate test cases using generic function
        test_cases = generate_test_cases(api_details, previous_descriptions)
        
        # Execute all test cases
        results = []
        for i, test_case in enumerate(test_cases):
            result = execute_test_case(test_case, api_details)
            results.append(result)
        
        return jsonify({
            'success': True,
            'test_cases': test_cases,
            'results': results
        })
    except Exception as e:
        error_msg = str(e)
        error_traceback = traceback.format_exc()
        print(f"Error in generate_and_execute: {error_msg}")
        print(error_traceback)
        return jsonify({
            'success': False,
            'error': error_msg,
            'traceback': error_traceback
        }), 500


def create_excel_report(test_cases: List[Dict[str, Any]], results: List[Dict[str, Any]]) -> io.BytesIO:
    """Create an Excel file with test execution results."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Test Execution Results"
    
    # Define styles
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    passed_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    failed_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    error_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    alignment = Alignment(vertical='top', wrap_text=True)
    
    # Define headers
    headers = [
        "Test Case #",
        "Test Case Name",
        "Test Type",
        "Description",
        "HTTP Method",
        "Request URL",
        "Request Headers",
        "Request Body",
        "Query Parameters",
        "Expected Status Code",
        "Actual Status Code",
        "Expected Response",
        "Actual Response Body",
        "Response Time (ms)",
        "Status",
        "Passed/Failed",
        "Error Message",
        "Execution Timestamp"
    ]
    
    # Write headers
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = border
    
    # Set column widths
    column_widths = {
        'A': 12,  # Test Case #
        'B': 25,  # Test Case Name
        'C': 15,  # Test Type
        'D': 40,  # Description
        'E': 12,  # HTTP Method
        'F': 50,  # Request URL
        'G': 30,  # Request Headers
        'H': 40,  # Request Body
        'I': 25,  # Query Parameters
        'J': 18,  # Expected Status Code
        'K': 18,  # Actual Status Code
        'L': 40,  # Expected Response
        'M': 50,  # Actual Response Body
        'N': 18,  # Response Time
        'O': 12,  # Status
        'P': 15,  # Passed/Failed
        'Q': 40,  # Error Message
        'R': 22   # Execution Timestamp
    }
    
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width
    
    # Write test data
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    for idx, (test_case, result) in enumerate(zip(test_cases, results), 1):
        row_num = idx + 1
        
        # Test Case #
        ws.cell(row=row_num, column=1, value=idx).border = border
        
        # Test Case Name
        ws.cell(row=row_num, column=2, value=test_case.get('test_name', 'N/A')).border = border
        
        # Test Type
        ws.cell(row=row_num, column=3, value=test_case.get('test_type', 'N/A')).border = border
        
        # Description
        ws.cell(row=row_num, column=4, value=test_case.get('description', 'N/A'))
        ws.cell(row=row_num, column=4).alignment = alignment
        ws.cell(row=row_num, column=4).border = border
        
        # HTTP Method
        ws.cell(row=row_num, column=5, value=test_case.get('method', 'N/A')).border = border
        
        # Request URL
        url = test_case.get('url', result.get('request_details', {}).get('url', 'N/A'))
        ws.cell(row=row_num, column=6, value=url)
        ws.cell(row=row_num, column=6).alignment = alignment
        ws.cell(row=row_num, column=6).border = border
        
        # Request Headers
        headers_json = json.dumps(
            result.get('request_details', {}).get('headers', test_case.get('headers', {})),
            indent=2
        )
        ws.cell(row=row_num, column=7, value=headers_json)
        ws.cell(row=row_num, column=7).alignment = alignment
        ws.cell(row=row_num, column=7).border = border
        
        # Request Body
        body_json = json.dumps(
            result.get('request_details', {}).get('body', test_case.get('body', '')),
            indent=2
        ) if result.get('request_details', {}).get('body') or test_case.get('body') else 'N/A'
        ws.cell(row=row_num, column=8, value=body_json)
        ws.cell(row=row_num, column=8).alignment = alignment
        ws.cell(row=row_num, column=8).border = border
        
        # Query Parameters
        params_json = json.dumps(
            result.get('request_details', {}).get('params', {}),
            indent=2
        ) if result.get('request_details', {}).get('params') else 'N/A'
        ws.cell(row=row_num, column=9, value=params_json)
        ws.cell(row=row_num, column=9).alignment = alignment
        ws.cell(row=row_num, column=9).border = border
        
        # Expected Status Code
        expected_status = test_case.get('expected_status', 'N/A')
        ws.cell(row=row_num, column=10, value=expected_status).border = border
        
        # Actual Status Code
        actual_status = result.get('actual_status', 'N/A')
        ws.cell(row=row_num, column=11, value=actual_status).border = border
        
        # Expected Response
        expected_response = test_case.get('expected_response', 'N/A')
        ws.cell(row=row_num, column=12, value=expected_response)
        ws.cell(row=row_num, column=12).alignment = alignment
        ws.cell(row=row_num, column=12).border = border
        
        # Actual Response Body
        response_body = result.get('response_body', 'N/A')
        if isinstance(response_body, (dict, list)):
            response_body = json.dumps(response_body, indent=2)
        elif response_body != 'N/A':
            response_body = str(response_body)
        ws.cell(row=row_num, column=13, value=response_body)
        ws.cell(row=row_num, column=13).alignment = alignment
        ws.cell(row=row_num, column=13).border = border
        
        # Response Time
        response_time = result.get('response_time_ms', 'N/A')
        if response_time != 'N/A':
            response_time = f"{response_time:.2f}"
        ws.cell(row=row_num, column=14, value=response_time).border = border
        
        # Status
        status = result.get('status', 'ERROR')
        status_cell = ws.cell(row=row_num, column=15, value=status)
        status_cell.border = border
        
        # Passed/Failed
        passed = result.get('passed', False)
        passed_value = 'PASSED' if passed else 'FAILED'
        passed_cell = ws.cell(row=row_num, column=16, value=passed_value)
        passed_cell.border = border
        
        # Apply color coding based on status
        if status == 'PASSED':
            passed_cell.fill = passed_fill
            status_cell.fill = passed_fill
        elif status == 'FAILED':
            passed_cell.fill = failed_fill
            status_cell.fill = failed_fill
        elif status == 'ERROR':
            passed_cell.fill = error_fill
            status_cell.fill = error_fill
        
        # Error Message
        error_msg = result.get('error', 'N/A')
        ws.cell(row=row_num, column=17, value=error_msg)
        ws.cell(row=row_num, column=17).alignment = alignment
        ws.cell(row=row_num, column=17).border = border
        
        # Execution Timestamp
        ws.cell(row=row_num, column=18, value=timestamp).border = border
    
    # Freeze header row
    ws.freeze_panes = 'A2'
    
    # Create BytesIO object
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    return output


@app.route('/api/download-excel', methods=['POST'])
def download_excel():
    """Generate and download Excel report of test execution results."""
    try:
        data = request.json
        test_cases = data.get('test_cases', [])
        results = data.get('results', [])
        
        if not test_cases or not results:
            return jsonify({
                'success': False,
                'error': 'No test cases or results to export'
            }), 400
        
        # Create Excel file
        excel_file = create_excel_report(test_cases, results)
        
        # Generate filename with date and time
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"API_Test_Results_{timestamp}.xlsx"
        
        return send_file(
            excel_file,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)

