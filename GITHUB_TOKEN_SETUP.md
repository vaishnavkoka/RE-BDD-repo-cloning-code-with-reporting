# GitHub Token Setup Guide

## Why You Need a GitHub Token

The GitHub API has rate limits:
- **Without token**: 60 requests/hour (anonymous)
- **With token**: 5,000 requests/hour (authenticated)

When cloning many repositories, you'll quickly hit the 60-request limit without a token.

## How to Generate a GitHub Personal Access Token

### 1. Go to GitHub Settings
- Visit: https://github.com/settings/tokens
- Or: GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)

### 2. Create a New Token
1. Click **"Generate new token"** → **"Generate new token (classic)"**
2. Set **Token description**: "Repository Cloner"
3. Set **Expiration**: 90 days (or as needed)

### 4. Required Permissions
Check the following scopes:
- ✅ `public_repo` - Access public repositories
- ✅ `repo` - Full control of private repositories (optional, only if cloning private repos)

### 5. Generate and Copy
1. Click **"Generate token"**
2. **Copy the token immediately** (you won't see it again!)
3. Store it safely

## How to Use the Token

### Option 1: Environment Variable (Recommended)
Set the token as an environment variable before running the script:

**Linux/macOS:**
```bash
export GITHUB_TOKEN="github_pat_xxxxxxxxxxxxxxxxxxxxx"
python3 clone_repository.py
```

**Windows (PowerShell):**
```powershell
$env:GITHUB_TOKEN = "github_pat_xxxxxxxxxxxxxxxxxxxxx"
python3 clone_repository.py
```

**Windows (Command Prompt):**
```cmd
set GITHUB_TOKEN=github_pat_xxxxxxxxxxxxxxxxxxxxx
python3 clone_repository.py
```

### Option 2: Interactive Input
When you run the script, it will ask if you want to provide a token:
```
⚠️  GitHub token not detected in GITHUB_TOKEN environment variable
   Rate limit: 60 requests/hour (may hit limits quickly)

Enter GitHub Personal Access Token (press Enter to skip): [paste token here]
```

## Verification

Once you've set the token, run the script:
```bash
python3 clone_repository.py
```

You should see:
```
✅ GitHub token detected from GITHUB_TOKEN environment variable
   Rate limit: 5000 requests/hour
```

## Permanent Setup (Linux/macOS)

To make the token persistent across sessions, add it to your shell profile:

**For Bash (~/.bashrc or ~/.bash_profile):**
```bash
export GITHUB_TOKEN="github_pat_xxxxxxxxxxxxxxxxxxxxx"
```

**For Zsh (~/.zshrc):**
```bash
export GITHUB_TOKEN="github_pat_xxxxxxxxxxxxxxxxxxxxx"
```

Then reload:
```bash
source ~/.bashrc  # or ~/.zshrc
```

## Security Notes

- ⚠️ **Never commit tokens** to version control
- ⚠️ **Never share your token** publicly
- ⚠️ If you accidentally expose a token, **regenerate it immediately** at https://github.com/settings/tokens
- ✅ Use environment variables to keep tokens out of scripts

## Troubleshooting

### Still Getting Rate Limit Errors?
1. Verify the token is set: `echo $GITHUB_TOKEN`
2. Check the token hasn't expired: https://github.com/settings/tokens
3. Regenerate a new token if needed

### Token Not Working?
1. Ensure you copied the **entire token** (it starts with `github_pac` or `github_pat`)
2. Check there are no extra spaces or characters
3. Verify the token has the required scopes

### How to Check Rate Limit Status
The script will show your rate limit status when you run it. You can also check programmatically:
```bash
curl -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/rate_limit
```
