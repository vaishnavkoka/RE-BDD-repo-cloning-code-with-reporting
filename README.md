# GitHub Repository Cloner with Validation

A robust Python script to clone GitHub repositories with comprehensive validation, error handling, progress tracking, and CSV reporting with GitHub authentication support.

## Features

✅ **GitHub Authentication**
- Supports GitHub Personal Access Tokens (PAT) for authenticated requests
- Dramatically increases API rate limits: 60 → 5,000 requests/hour
- Easy setup via environment variable or constructor parameter
- See [GitHub Token Setup](GITHUB_TOKEN_SETUP.md) for detailed instructions

✅ **URL Validation**
- Supports multiple GitHub URL formats (HTTPS, SSH, Git protocol)
- Normalizes URLs to standard HTTPS format
- Validates owner and repository names
- Handles URLs with or without `.git` extension

✅ **Repository Verification**
- Checks if repository exists on GitHub via API
- Identifies public vs private repositories
- Authenticated API calls for better reliability

✅ **Branch Management**
- Fetches available branches for the repository
- Validates specified branch existence
- Automatic fallback to `main` or `master` if branch doesn't exist
- Extracts branch from URL if specified (e.g., `github.com/owner/repo/tree/branch`)

✅ **CSV Reporting & Append Mode**
- Generates comprehensive CSV reports with 53 data columns
- Automatic append mode: continuous data collection to single file
- Smart file handling: creates new file on first run, appends on subsequent runs
- Track repository metadata, BDD framework usage, and analysis metrics
- ⚠️ Note: 'Used By' metric returns subscribers count (GitHub API limitation - true dependents metric is not publicly accessible)

✅ **Progress Tracking**
- Real-time progress indicators for all operations
- tqdm progress bars for visual feedback
- Displays repository size after cloning
- Shows detailed status messages

✅ **Error Handling**
- Comprehensive input validation
- Network error handling
- Graceful fallbacks
- Detailed error messages

## Installation

### Prerequisites
- Python 3.7+
- Git installed and available in PATH
- (Recommended) GitHub Personal Access Token for higher rate limits

### Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

   Or manually:
   ```bash
   pip install requests tqdm
   ```

2. **Set up GitHub authentication (Recommended):**

   **Option A: Environment Variable**
   ```bash
   export GITHUB_TOKEN="your_github_personal_access_token"
   python clone_repository.py
   ```

   **Option B: Interactive Prompt**
   If `GITHUB_TOKEN` is not set, the script will prompt you on first run.

   **For detailed token setup instructions**, see [GitHub Token Setup Guide](GITHUB_TOKEN_SETUP.md).

## Usage

### Method 1: Interactive Mode (Recommended for beginners)

```bash
python clone_repository.py
```

Then follow the prompts:
```
Enter GitHub repository URL: https://github.com/torvalds/linux
Enter output directory (press Enter for default): 
```

### Method 2: Programmatic Usage with CSV Reporting

```python
from clone_repository import GitHubRepositoryCloner

# Create cloner instance with GitHub authentication
cloner = GitHubRepositoryCloner(
    github_token="your_token_here",  # Or set GITHUB_TOKEN environment variable
    output_dir="my_repos"
)

# Clone a repository
result = cloner.run("https://github.com/torvalds/linux")

# Check result
if result["success"]:
    print(f"✅ Cloned to: {result['path']}")
    # Create/append to CSV report (auto-appends on subsequent runs)
    cloner.create_report([result], "clone_report.csv")
else:
    print(f"❌ Error: {result['error']}")
```

### Method 3: Batch Processing with Append Mode

```python
from clone_repository import GitHubRepositoryCloner

# Initialize cloner with GitHub authentication for higher rate limits
cloner = GitHubRepositoryCloner(
    github_token="your_token_here",  # Supports 5,000 requests/hour
    output_dir="cloned_projects"
)

# Input URLs (supports various formats)
github_urls = [
    "https://github.com/pallets/flask",  # HTTPS format
    "git@github.com:numpy/numpy.git",     # SSH format
    "github.com/django/django",           # Without protocol
    "https://github.com/keras-team/keras/tree/v2.13.0",  # With branch
]

# Process all URLs - each result appends to the same CSV report
for url in github_urls:
    result = cloner.run(url)
    print(f"\nRepository: {url}")
    print(f"Result: {'✅ Success' if result['success'] else '❌ Failed'}")
    
    # Append mode automatically detects if file exists
    cloner.create_report([result], "clone_report.csv")
    print(f"Result: {'✅ Success' if result['success'] else '❌ Failed'}")
```

## Supported URL Formats

The script accepts and normalizes various GitHub URL formats:

| Format | Example | Note |
|--------|---------|------|
| HTTPS | `https://github.com/owner/repo` | Standard format |
| HTTPS + Branch | `https://github.com/owner/repo/tree/branch-name` | Clones specific branch |
| HTTPS with .git | `https://github.com/owner/repo.git` | Auto-removes .git suffix |
| SSH | `git@github.com:owner/repo` | Converts to HTTPS |
| SSH with .git | `git@github.com:owner/repo.git` | Handles .git suffix |
| Git Protocol | `git://github.com/owner/repo` | Converts to HTTPS |
| Short Format | `github.com/owner/repo` | Auto-adds HTTPS protocol |

## Process Flow

```
1. URL Validation
   ├─ Strip whitespace
   ├─ Check if contains "github.com"
   ├─ Normalize to HTTPS format
   └─ Validate owner/repo names

2. Repository Check
   ├─ Query GitHub API
   ├─ Verify repository exists
   └─ Determine if public/private

3. Branch Management
   ├─ Fetch available branches
   ├─ Validate specified branch
   ├─ Fallback to main/master if needed
   └─ Confirm final branch

4. Clone Process
   ├─ Check if directory exists
   ├─ Run git clone with --depth 1 (shallow clone)
   ├─ Show progress with tqdm
   ├─ Calculate repository size
   └─ Display final results
```

## Output

### Success Output
```
✅ Clone successful!
   Repository: /path/to/cloned_repos/owner_repo
   Size: 123.45 MB
```

### Result Dictionary
```python
{
    "success": True,
    "owner": "torvalds",
    "repo": "linux",
    "branch": "master",
    "path": "/path/to/cloned_repos/torvalds_linux",
    "url": "https://github.com/torvalds/linux"
}
```

### Failure Result
```python
{
    "success": False,
    "error": "Repository not found: invalid/repo",
    "owner": "invalid",
    "repo": "repo"
}
```

## Progress Indicators

The script provides visual feedback for each step:

- 🔍 **URL Validation**: Checks URL format and syntax
- 📡 **Repository Check**: Verifies repo existence via API
- 🌿 **Branch Fetching**: Retrieves available branches
- ✓ **Branch Validation**: Confirms branch exists
- 🔄 **Cloning**: Shows real-time clone progress
- 📥 **Size Calculation**: Displays final repo size

## Validation Details

### URL Validation
- Checks for "github.com" in URL
- Validates owner and repo names (alphanumeric, hyphens, underscores)
- Handles multiple URL formats
- Removes trailing slashes and newlines

### Repository Validation
- Uses GitHub API (`api.github.com/repos/{owner}/{repo}`)
- Checks 404 (not found), 403 (access denied), or 200 (exists)
- Determines if repository is public or private
- Handles API rate limiting

### Branch Validation
- Fetches all branches from repository
- Validates specified branch exists
- Fallback priority: `main` → `master` → `develop` → first available
- Extracts branch from URL if specified

## Error Handling

The script gracefully handles:

| Error | Handling |
|-------|----------|
| Invalid URL | Show error, ask for retry |
| Repository not found | Suggest checking owner/repo names |
| API rate limit | Inform user to wait |
| Branch not found | Use fallback branch (main/master) |
| Clone failure | Provide git error message |
| Network timeout | Retry with error message |
| Directory exists | Don't overwrite, show error |

## Performance Tips

1. **Use shallow clones**: The script uses `--depth 1` by default for faster cloning
2. **Batch operations**: Clone multiple repos using the programmatic interface
3. **Custom directories**: Organize clones by category

```python
cloner = GitHubRepositoryCloner(output_dir="ml_projects")
repos = ["pytorch/pytorch", "tensorflow/tensorflow", "keras-team/keras"]

for repo in repos:
    cloner.run(f"https://github.com/{repo}")
```

## Limitations

- Shallow clones only (use `--depth 1` for faster cloning)
- Private repositories not currently supported
- API rate limiting applies:
  - Without authentication: 60 requests/hour
  - With GitHub token: 5,000 requests/hour (recommended)
- Branch names with special characters may need escaping
- CSV reports require explicit call to `create_report()` method

## CSV Reporting

The `create_report()` method generates comprehensive reports with 35 data columns including:
- Repository metadata (owner, name, URL, branch)
- Repository statistics (size, language, forks, stars)
- BDD framework detection (Cucumber, Serenity, Tessgrator, etc.)
- Git information (commit history, last update)
- And more analysis fields

### Append Mode Usage

```python
# First run - creates new file with headers
cloner.create_report([result1], "clone_report.csv")

# Subsequent runs - appends to existing file (append=True auto-detected)
cloner.create_report([result2], "clone_report.csv")
cloner.create_report([result3], "clone_report.csv")
# Result: Single file with headers once, 3 data rows appended
```

The append mode automatically detects existing files and:
- Creates new file on first run
- Appends data on subsequent runs
- Never writes duplicate headers

## Example Workflows

### Clone multiple repositories with CSV reporting

```python
from clone_repository import GitHubRepositoryCloner

# Use GitHub token for higher rate limits (5,000 req/hour)
cloner = GitHubRepositoryCloner(
    github_token="your_token_here",
    output_dir="data_science_repos"
)

repos = [
    "https://github.com/scikit-learn/scikit-learn",
    "https://github.com/numpy/numpy",
    "https://github.com/pandas-dev/pandas",
]

for repo_url in repos:
    print(f"\n{'='*60}")
    result = cloner.run(repo_url)
    if result["success"]:
        print(f"✅ Cloned: {result['repo']}")
        # Append to CSV report (auto-detects if file exists)
        cloner.create_report([result], "repos_report.csv")
```

### Clone with specific branch

```python
from clone_repository import GitHubRepositoryCloner

cloner = GitHubRepositoryCloner()

# URL with specific branch
result = cloner.run("https://github.com/tensorflow/tensorflow/tree/v2.13.0")

# Or with fallback if branch doesn't exist
result = cloner.run("https://github.com/django/django/tree/stable/4.2.x")
```

### Clone and process with reporting

```python
from clone_repository import GitHubRepositoryCloner
import os

cloner = GitHubRepositoryCloner(
    github_token="your_token_here",
    output_dir="temp_clones"
)

result = cloner.run("https://github.com/flask/flask")

if result["success"]:
    # Create CSV report
    cloner.create_report([result], "clone_analysis.csv")
    
    repo_path = result["path"]
    
    # Process files
    for root, dirs, files in os.walk(repo_path):
        for file in files:
            if file.endswith(".py"):
                print(f"Found Python file: {os.path.join(root, file)}")
```

## GitHub Token Setup

**Why use a token?**
- Default (unauthenticated): 60 API requests per hour
- With token: 5,000 API requests per hour (83x increase!)
- Essential when processing many repositories or in batch mode

**Setup Instructions:**

1. **Create a Personal Access Token:**
   - Go to GitHub Settings → Developer Settings → Personal Access Tokens
   - Create a new "Classic" token with `public_repo` scope
   - Copy the token (you'll only see it once!)

2. **Configure the Token:**
   ```bash
   export GITHUB_TOKEN="ghp_xxxxxxxxxxxxx"
   ```

3. **Use in code:**
   ```python
   cloner = GitHubRepositoryCloner(github_token="your_token")
   ```

**For detailed setup instructions**, see [GitHub Token Setup Guide](GITHUB_TOKEN_SETUP.md).

## Enhanced CSV Reporting

The cloner now generates comprehensive CSV reports with **35 columns** of rich metadata for each cloned repository.

### CSV Report Structure

#### Data Categories

**Basic Information (9 columns)**
- Timestamp, Repository, Owner, Repo Name, Status, Branch, URL, Local Path, Size

**Performance Metrics (1 column)**
- Clone Duration (seconds)

**GitHub Metadata (8 columns)**
- Stars, Forks, Language, License, Created Date, Last Updated, Default Branch, Is Private

**Repository Structure (9 columns)**
- File Count, Directory Count, Has README, Has License, Has Tests, Has CI/CD, Has Documentation, Build Tool, Primary File Types

**BDD Framework Metrics (7 columns)**
- Feature Files, Step Definitions, Gherkin Scenarios, Gherkin Steps, Framework

**Descriptive Information (2 columns)**
- Description, Error Message

### Automatic Report Generation

#### Mode 1: Single Repository
```python
from clone_repository import GitHubRepositoryCloner

cloner = GitHubRepositoryCloner()
result = cloner.run("https://github.com/cucumber/cucumber-java-skeleton")

# CSV report is automatically generated with timestamp:
# clone_report_20240115_102345.csv
```

#### Mode 2: Batch Processing
```bash
python clone_repository.py
# Select mode: 2
# Provide file with URLs (one per line)
# Get consolidated report: clone_report_TIMESTAMP.csv with all repositories
```

### Report Example Output

```csv
Timestamp,Repository,Owner,Repo Name,Status,Branch,URL,Local Path,Size,Clone Duration (sec),Stars,Forks,Language,License,Created Date,Last Updated,Default Branch,Is Private,File Count,Directory Count,Has README,Has License,Has Tests,Has CI/CD,Has Documentation,Build Tool,Primary File Types,Feature Files,Step Definitions,Gherkin Scenarios,Gherkin Steps,Framework,Commit Count,Description,Error Message

2024-01-15 10:23:45,cucumber/cucumber-java-skeleton,cucumber,cucumber-java-skeleton,✅ SUCCESS,main,https://github.com/cucumber/cucumber-java-skeleton,/path/to/cloned_repos/cucumber_cucumber-java-skeleton,190.59 KB,1.21,497,N/A,Java,MIT License,2014-06-25T18:46:22Z,2024-01-10T15:32:10Z,main,No,10,N/A,Yes,Yes,Yes,Yes,Yes,Maven,.java .cmd .xml,1,1,1,3,Cucumber,15,Cucumber Java Skeleton repository,
```

### BDD Framework Detection

The cloner automatically detects BDD frameworks and counts Gherkin metrics:

| Framework | Detection Method | Example |
|-----------|----------------|---------|
| **Cucumber** | pom.xml (cucumber-java) or package.json | Java, JavaScript |
| **JBehave** | pom.xml (jbehave dependency) | Java |
| **Behave** | requirements.txt (behave package) | Python |
| **Cucumber.js** | package.json (cucumber package) | JavaScript/Node.js |

### Gherkin Metrics

The report counts:
- **Feature Files**: Number of .feature files
- **Gherkin Scenarios**: Total scenarios (including outlines)
- **Gherkin Steps**: Total steps (Given/When/Then/And/But)
- **Step Definitions**: Files containing step implementations

### Using CSV Reports for Analysis

```python
import pandas as pd

# Load the report
df = pd.read_csv('clone_report_20240115_102345.csv')

# Analyze repositories
print(f"Total repos: {len(df)}")
print(f"Successful: {(df['Status'] == '✅ SUCCESS').sum()}")
print(f"Failed: {(df['Status'] == '❌ FAILED').sum()}")

# BDD-specific analysis
bdd_repos = df[df['Feature Files'] > 0]
print(f"\nRepositories with BDD content: {len(bdd_repos)}")

# Framework distribution
print("\nFramework distribution:")
print(df[df['Feature Files'] > 0]['Framework'].value_counts())

# Performance analysis
avg_clone_time = df['Clone Duration (sec)'].mean()
print(f"\nAverage clone duration: {avg_clone_time:.2f} seconds")

# Language distribution
print("\nPrimary languages:")
print(df['Language'].value_counts())
```

### Export for Mining Tools

The CSV reports are compatible with all data analysis tools:

```bash
# Use with pandas
python -c "import pandas as pd; df = pd.read_csv('clone_report.csv'); print(df[['Repository', 'Feature Files', 'Framework']])"

# Use with awk/grep for quick filtering
grep "Feature Files" clone_report.csv | grep -v "0$"  # Find repos with BDD

# Use with Excel or Google Sheets
# Simply open the CSV file directly
```

## Troubleshooting

### "Repository not found" error
- Check repository name spelling
- Verify repository is public (private repos need auth)
- Check if repository still exists

### "API rate limit exceeded"
- Wait 1 hour before making new requests
- For authenticated requests, implement GitHub token support

### Clone hangs
- Check internet connection
- Repository may be too large (implement size limit if needed)
- Try smaller repository first

### "Directory already exists"
- Remove existing clone: `rm -rf cloned_repos/owner_repo`
- Or use different output directory

## Future Enhancements

- [ ] GitHub authentication (PAT token)
- [ ] Resume incomplete clones
- [ ] Clone size limit validation
- [ ] Parallel cloning (multiple repos)
- [ ] Recursive cloning (clone submodules)
- [ ] Private repository support
- [ ] Webhook configuration
- [ ] Repository statistics extraction

## License

MIT License - Feel free to use and modify

## Contributing

Found an issue or want to improve? Feel free to contribute!

---

**Made for BDD Mining Project** - Efficiently clone repositories with metadata extraction
