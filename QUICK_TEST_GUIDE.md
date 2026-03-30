# Quick Test Guide - Clone Repositories with Token

## Step 1: Get a GitHub Token

1. Visit: https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Select `public_repo` scope
4. Click "Generate token"
5. Copy the token (starts with `github_pat_`)

## Step 2: Set Environment Variable

**Linux/macOS:**
```bash
export GITHUB_TOKEN="your_token_here"
```

**Windows (PowerShell):**
```powershell
$env:GITHUB_TOKEN = "your_token_here"
```

## Step 3: Run the Script

```bash
cd /home/vaishnavkoka/RE4BDD/Mining/cloning
python3 clone_repository.py
```

## Step 4: Choose Your Mode

When prompted:
- **Mode 1**: Clone single repository (append to single report)
- **Mode 2**: Clone multiple from file

### Example Mode 1 Session:

```
Choose mode (1 or 2): 1
Enter GitHub repository URL: https://github.com/octocat/Hello-World
Enter output directory (press Enter for default): 

[1/5] Validating URL...
✅ URL valid: octocat/Hello-World

[2/5] Checking repository...
✅ Repository found (Public)

...

✅ Main report: /path/to/clone_report.csv
```

### What Gets Created:

1. **Cloned repositories**: `cloned_repos/` directory
2. **Main report**: `clone_report.csv` (single file, all repos)
   - Creates on first run
   - Appends on subsequent runs
   - 35 columns with metadata

## Example: Multiple Repositories

**Create a file `urls.txt`:**
```
https://github.com/octocat/Hello-World
https://github.com/torvalds/linux
https://github.com/kubernetes/kubernetes
```

**Run Mode 2:**
```
Choose mode (1 or 2): 2
Enter path to file with repository URLs: urls.txt
Enter output directory (press Enter for default): 

[1/3] Processing: https://github.com/octocat/Hello-World
...
[2/3] Processing: https://github.com/torvalds/linux
...
[3/3] Processing: https://github.com/kubernetes/kubernetes
...

✅ All 3 repositories processed
📋 Main report location: clone_report.csv
```

## Check Your Rate Limit

After running, check how many requests you have left:

```bash
curl -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/rate_limit | python3 -m json.tool
```

You should see something like:
```json
{
  "message": "API rate limit exceeded",
  ...or if still under limit...
  "rate": {
    "limit": 5000,
    "remaining": 4987,
    "reset": 1234567890
  }
}
```

## CSV Report Columns

The `clone_report.csv` contains 35 columns:
- Basic info (URL, Owner, Repo, Branch, etc.)
- GitHub metadata (Stars, Forks, Language, License, etc.)
- Repository structure (File count, Directories, etc.)
- BDD analysis (Feature files, Scenarios, Framework detection)
- Error details (any issues encountered)

## Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| "API rate limit exceeded" | Set `GITHUB_TOKEN` environment variable |
| Token not recognized | Ensure `export GITHUB_TOKEN="..."` (no `$` before token) |
| Module not found | Run from: `/home/vaishnavkoka/RE4BDD/Mining/cloning` |
| Permission denied (clone) | Need write access to output directory |

---

**Need help?** Check [GITHUB_TOKEN_SETUP.md](GITHUB_TOKEN_SETUP.md) for detailed token setup instructions.
