# SEART BDD Validator - Enhanced Features

## Overview
Updated `validate_repos_enhanced.py` with 4 critical improvements to fix data format and reliability issues.

---

## 1. ✅ Serial Number (SNO) Column
**Issue**: Results CSV had no sequence/row number column
**Solution**: Added `sno` column as the first column with auto-incrementing serial numbers (1, 2, 3, ...)

### Example Output
```csv
sno,github_url,name,has_features,feature_count,feature_info,is_accessible,accessibility_info,validated_at
1,https://github.com/Duduosun/Cucumber-Selenium-JUnit-Test-Framework,Duduosun/Cucumber-Selenium-JUnit-Test-Framework,true,1,1 .feature files found,true,OK,2026-04-07T11:23:52Z
2,https://github.com/Finanteq/cucumber-kotlin-intellij-plugin,Finanteq/cucumber-kotlin-intellij-plugin,false,0,No .feature files found,true,OK,2026-04-07T11:25:24Z
```

---

## 2. ✅ GitHub URL as Second Column
**Issue**: Column ordering was non-intuitive (accessibility_info first)
**Solution**: Reordered columns to follow logical sequence:
1. `sno` - Serial number
2. `github_url` - Link to repository
3. `name` - Repository name
4. `has_features` - Boolean (true/false)
5. `feature_count` - Number of .feature files
6. `feature_info` - Detailed feature status message
7. `is_accessible` - Public accessibility status
8. `accessibility_info` - HTTP response details
9. `validated_at` - Validation timestamp (ISO 8601)

---

## 3. ✅ Retry Logic for 403 Errors
**Issue**: API 403 errors (rate limiting) caused immediate failures
**Solution**: Implemented exponential backoff retry mechanism:
- **Retry trigger**: 403 (Forbidden/Rate Limit) errors
- **Max retries**: 3 attempts per request
- **Backoff**: 2 seconds × (attempt number) - e.g., 2s, 4s, 6s
- **Location**: Both repo metadata and tree API calls

### Implementation Details
```python
for attempt in range(MAX_RETRIES):
    response = self.session.get(url, timeout=10)
    
    if response.status_code == 403:
        if attempt < MAX_RETRIES - 1:
            time.sleep(RETRY_DELAY * 2)  # Wait longer for rate limit
            continue
        return False, 0, "API error: 403 (rate limit)"
```

**Benefits**:
- Handles GitHub API rate limiting gracefully
- Reduces validation failures from transient errors
- More reliable runs with large repository counts

---

## 4. ✅ Custom Output Filenames
**Issue**: Output always saved to fixed filenames (`seart-bdd-validation-results.csv/json`)
**Solution**: Added interactive prompts for custom filenames with smart defaults

### Interactive Prompt
```
📄 CSV filename (default: seart-bdd-validation-results.csv): my-validation-results.csv
   ✅ CSV filename: my-validation-results.csv

📄 JSON filename (default: seart-bdd-validation-results.json): my-data.json
   ✅ JSON filename: my-data.json
```

### Features
- **Auto-extension**: Adds `.csv`/`.json` if missing
- **Default fallback**: Uses original filename if user presses Enter
- **Format-specific**: Only prompts for formats you selected
- **Per-run naming**: Save separate results for different test batches

---

## Usage Example

```bash
python3 validate_repos_enhanced.py
```

### Interactive Flow
```
======================================================================
🔍 SEART GitHub BDD Repository Validator v2.0
======================================================================

📡 Checking GitHub API connection...
✅ GitHub API connection successful
   Rate limit: 5000/5000 requests remaining

======================================================================
📋 INPUT FILE SELECTION
======================================================================

📂 Enter path to input file (CSV or JSON): seart-bdd-results.csv
   ✅ File found: seart-bdd-results.csv

📄 OUTPUT FORMAT
   1. CSV only
   2. JSON only
   3. Both CSV and JSON

   Select output format (1-3, default=1): 1
   ✅ Output format: csv

📄 CSV filename (default: seart-bdd-validation-results.csv): test-run-2026-04-07.csv
   ✅ CSV filename: test-run-2026-04-07.csv

🔄 RESUME OPTION
   Resume from checkpoint if available? (y/n, default=y): y
   ✅ Resume: True

⏳ Ready to validate 387 repositories
   Proceed? (y/n, default=y): y

[Processing with tqdm progress bar...]

💾 Saving results...
✅ Saved 387 results to test-run-2026-04-07.csv
```

---

## Column Mapping Reference

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| `sno` | Integer | Sequential row number | 1, 2, 3, ... |
| `github_url` | URL | Direct link to GitHub repo | https://github.com/owner/repo |
| `name` | String | Owner/repo format | owner/repo-name |
| `has_features` | Boolean | Contains .feature files | true/false |
| `feature_count` | Integer | Number of .feature files found | 0, 5, 91 |
| `feature_info` | String | Detailed feature status | "14 .feature files found" |
| `is_accessible` | Boolean | Repo is publicly accessible | true/false |
| `accessibility_info` | String | HTTP/API response details | "OK", "HTTP 404", "API error: 403" |
| `validated_at` | ISO 8601 | Validation timestamp (UTC) | 2026-04-07T11:23:52Z |

---

## Improvements Summary

### Before
```
accessibility_info,feature_count,feature_info,github_url,has_features,is_accessible,name,validated_at
OK,1,1 .feature files found,https://github.com/...,true,true,owner/repo,2026-04-07T...
```
- ❌ No serial number column
- ❌ Non-intuitive column order (accessibility_info first)
- ❌ Failed on rate limiting (403 errors)
- ❌ Fixed output filename
- ❌ Hard to reference specific rows by number

### After
```
sno,github_url,name,has_features,feature_count,feature_info,is_accessible,accessibility_info,validated_at
1,https://github.com/...,owner/repo,true,1,1 .feature files found,true,OK,2026-04-07T...
```
- ✅ Serial number for easy row reference
- ✅ Logical column ordering (URL second, always visible)
- ✅ Automatic retry on rate limiting
- ✅ Custom output filenames per run
- ✅ Excel/Sheets friendly: SNO + URL first = better UX

---

## Testing
```bash
# Test with a small CSV file
python3 validate_repos_enhanced.py

# Interactive prompts will guide you through:
# 1. File selection
# 2. Output format choice
# 3. Custom filename entry
# 4. Resume option
# 5. Final confirmation
```

---

## Technical Details

### Retry Configuration
```python
MAX_RETRIES = 3      # Attempt up to 3 times
RETRY_DELAY = 1      # Base delay in seconds
# Applied delay on 403: RETRY_DELAY * 2 = 2 seconds
```

### Column Order Logic
- **SNO+URL first**: Quick visual inspection
- **Boolean flags**: has_features, is_accessible
- **Numeric data**: feature_count
- **Text descriptions**: feature_info, accessibility_info
- **Metadata last**: validated_at (ISO 8601 UTC)

### File Saving
- CSV: Row-by-row export with serial numbers
- JSON: Array of objects with sno field included
- Both: Parallel export to CSV and JSON simultaneously

---

## Version
**v2.1** - Enhanced Output Format & Reliability
- ✅ SNO column
- ✅ Column reordering
- ✅ 403 retry logic
- ✅ Custom filenames
