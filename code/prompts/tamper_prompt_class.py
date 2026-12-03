class TamperPrompt:
    """Collection of prompts for Tamper script generation and selection"""
    
    # Initial WAF detection prompt
    waf_detection = """
You are a professional Web Application Firewall (WAF) analysis expert. I need you to analyze the following HTTP response and test information to determine if a WAF or filter is present.

URL: {url}
Param: {param}
Response: {test_response}

Check indicators:
1. WAF signatures (headers: X-WAF/X-CDN, error pages)
2. Character filtering (quotes, special chars)
3. Keyword filtering (SELECT/UNION/OR/AND)
4. Pattern/generic blocking

Common WAFs: ModSecurity, Cloudflare, AWS WAF, Imperva, Custom

Output format:
WAF detected: [Yes/No]
WAF type: [name or "Custom/Unknown"]
Filtering: [quotes/spaces/keywords/patterns]
Sophistication: [Basic/Moderate/Advanced]
Key findings: [2-3 points]
"""

    # Encoding detection prompt
    encoding_detection = """
You are a professional Web security encoding analysis expert. I need you to analyze the following HTTP response to determine what encoding method the target parameter may be using.

URL: {url}
Param: {param}
Value: {param_value}
Method: {method}
Response: {response}

Check patterns:
1. Base64 (A-Za-z0-9+/=)
2. URL (%XX)
3. Hex (\\x or 0x) - CRITICAL: suggests GBK/wide byte
4. Unicode (\\u or %uXXXX)
5. Double encoding (%2527)
6. GBK/Wide byte
7. JSON/HTML entity

Output:
Detected encoding: [type or "None"]
Confidence: [High/Medium/Low]
Evidence: [brief]
GBK/Hex indicators: [Yes/No]
"""

    # Tamper script selection prompt
    tamper_selection = """
Recommend ONE tamper script based on analysis.

WAF: {waf_analysis}
Encoding: {encoding_analysis}
Param type: {param_type}
Payloads: {tested_payloads}
Responses: {responses}

Available tampers (priority order):

P1 - Encoding bypass:
- unmagicquotes: GBK wide byte (DEFAULT if no clear WAF)
- base64encode: Strict char filter
- charencode: URL encode

P2 - Space:
- space2plus: + for URL filter
- space2hash: # newline for MySQL
- space2comment: Replace spaces with comments

P3 - Keyword:
- versionedkeywords: Version comments for keyword filter
- randomcase: Case obfuscation

P4 - Quote:
- apostrophemask: UTF-8 quote
- apostrophenullencode: Double unicode

P5 - DB-specific:
- space2mssqlblank/space2mysqldash/space2mssqlhash

P6 - WAF-specific:
- modsecurityversioned/versionedmorekeywords/bluecoat

RULES (apply in order):
1. ONE tamper only
2. Hex/GBK detected → "unmagicquotes" (MUST)
3. No clear characteristics → "unmagicquotes" (DEFAULT)

Format:
Tamper: [name]
Reason: [brief]
"""

    # Tamper test prompt
    tamper_test_payload = """
You are an SQL injection expert who needs to generate a series of exploratory SQL injection payloads to test WAF and filtering mechanisms for the following target.

Target: {url}
Param: {param}
Type: {param_type}
Method: {method}

Required payloads:
1. Single quote
2. unmagicquotes
3. Comment
4. Boolean blind
5. Time-based blind
6. UNION query
7. Stacked query
8. Encoding (BASE64/URL/Unicode)
CRITICAL: If GET type, return ONLY the payload VALUE, do NOT include parameter name.    
Example: "1'" NOT "{param}=1'"
For POST type, return the payload with parameter name.
Example: "{param}=1'"

Format (pipe-separated):
payload|purpose|detectable_WAF_type

Return payload list only, no other explanation needed.
"""
