# Quick Reference

## Installation

```bash
cd /home/vaishnavkoka/RE4BDD/Mining/cloning
pip install -r requirements.txt
```

## Setup

### Get GitHub Token
1. Visit: https://github.com/settings/tokens
2. Create token with `public_repo` scope
3. Copy token

### Set Token
```bash
export GITHUB_TOKEN="github_pat_xxxxx"
```

## Usage

### Single Repository
```bash
python3 clone_repository.py
# Choose: 1
# Enter URL: https://github.com/owner/repo
```

### Multiple Repositories
```bash
python3 clone_repository.py
# Choose: 2
# Enter file path: urls.txt
```

### Programmatic Usage

#### Basic Clone
```python
from clone_repository import GitHubRepositoryCloner

cloner = GitHubRepositoryCloner(github_token="your_token")
result = cloner.run("https://github.com/owner/repo")
```

#### With Append Mode
```python
# First run
cloner.create_report([result1], "report.csv", append=False)

# Subsequent runs
cloner.create_report([result2], "report.csv", append=True)
cloner.create_report([result3], "report.csv", append=True)
```

#### Batch Processing
```python
urls = [
    "https://github.com/owner/repo1",
    "https://github.com/owner/repo2",
    "https://github.com/owner/repo3",
]

for idx, url in enumerate(urls):
    result = cloner.run(url)
    append_mode = (idx > 0)  # Create on first, append rest
    cloner.create_report([result], "report.csv", append=append_mode)
```

## CSV Append Mode

### Create vs Append

**First run (Create):**
```python
cloner.create_report([result], "report.csv", append=False)
# Output: "📋 Creating new report: report.csv"
# Result: New file created with headers + 1 data row
```

**Subsequent runs (Append):**
```python
cloner.create_report([result], "report.csv", append=True)
# Output: "📝 Appending to existing report: report.csv"
# Result: Data row added, no duplicate headers
```

### Auto-Detection
```python
from pathlib import Path

report_file = "report.csv"
append_mode = Path(report_file).exists()  # True if file exists
cloner.create_report([result], report_file, append=append_mode)
```

### Multiple Appends
```python
from pathlib import Path

report_file = "report.csv"
report_path = Path(report_file)

# Loop through many repositories
for url in many_urls:
    result = cloner.run(url)
    append_mode = report_path.exists()
    cloner.create_report([result], report_file, append=append_mode)
    report_path = Path(report_file)  # Update for next iteration
```

## CSV Report

### Columns (35 total)
- Basic Info: URL, Owner, Repo, Branch, Duration
- Metadata: Stars, Forks, Language, License, etc.
- Structure: Files, Directories, README, License, Tests, CI/CD, etc.
- BDD: Feature Files, Scenarios, Framework
- Status: Success flag

### Location
Default: `./clone_report.csv` (in current directory)

### Size
- With GitHub token: ~1KB per repository
- Without token: ~500 bytes per repository
- 1000 repos ≈ 1MB uncompressed

## Rate Limits

| Scenario | Limit | Status |
|----------|-------|--------|
| With token | 5000/hour | ✅ Recommended |
| Without token | 60/hour | ⚠️ Limited |

## Error Messages

### "API rate limit exceeded"
**Solution:** Set `GITHUB_TOKEN` environment variable

### "Repository not found"
**Cause:** Invalid URL or private repo without access
**Solution:** Check URL, ensure repo is public

### "No valid URLs found"
**Cause:** urls.txt file is empty or only has comments
**Solution:** Add URLs one per line (no comments)

## Common Tasks

### Mine 100 Repositories
```bash
# Create urls.txt with 100 URLs
python3 clone_repository.py
# Mode 2 → urls.txt
# Result: clone_report.csv with 100 rows + metadata
```

### Clone Specific Framework
```bash
# Create urls.txt with Cucumber/Behave repos
python3 clone_repository.py
# Mode 2 → urls.txt
# Filter BDD Framework column != "Unknown"
```

### Analyze Language Distribution
```python
import csv

with open('clone_report.csv', 'r') as f:
    reader = csv.DictReader(f)
    languages = {}
    for row in reader:
        lang = row['Primary Language']
        languages[lang] = languages.get(lang, 0) + 1
    
    for lang, count in sorted(languages.items(), key=lambda x: x[1], reverse=True):
        print(f"{lang}: {count} repos")
```

### Find BDD Projects
```python
import csv

with open('clone_report.csv', 'r') as f:
    reader = csv.DictReader(f)
    bdd_repos = [r for r in reader if r['BDD Framework'] != 'Unknown']
    print(f"Found {len(bdd_repos)} BDD projects")
    for repo in bdd_repos:
        print(f"  - {repo['Repository Name']}: {repo['BDD Framework']}")
```

### Get Statistics
```bash
# Using common command-line tools
wc -l clone_report.csv          # Number of rows + header
cut -d',' -f2 clone_report.csv | sort | uniq -c | sort -rn  # Owner distribution
```

## Configuration

### Environment Variables
```bash
GITHUB_TOKEN          # GitHub Personal Access Token
```

### Script Parameters
```python
GitHubRepositoryCloner(
    output_dir="cloned_repos",      # Directory for cloned repos
    github_token="your_token"       # GitHub token
)
```

## Command Cheatsheet

```bash
# Set token
export GITHUB_TOKEN="your_token"

# Run script
cd /home/vaishnavkoka/RE4BDD/Mining/cloning
python3 clone_repository.py

# View report
cat clone_report.csv
head -5 clone_report.csv
tail -10 clone_report.csv

# Count repos
wc -l clone_report.csv

# Open in Excel/Numbers
open clone_report.csv
libreoffice clone_report.csv
```

## Tips & Tricks

1. **Fast Testing**: Test with 1 URL first, then scale
2. **Rate Limiting**: Use token to avoid hitting limits
3. **Append Mode**: Keep building same report over time
4. **Batch Size**: Process 50-100 repos per session
5. **Error Recovery**: Script handles failures gracefully

## Documentation

Quick links to detailed guides:
- [README.md](README.md) - Main documentation & features
- [GITHUB_TOKEN_SETUP.md](GITHUB_TOKEN_SETUP.md) - GitHub authentication setup
- [QUICK_TEST_GUIDE.md](QUICK_TEST_GUIDE.md) - Testing & verification guide

---

**Questions?** See documentation files or check code comments.
