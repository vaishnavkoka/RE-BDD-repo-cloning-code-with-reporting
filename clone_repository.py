"""
GitHub Repository Cloner with Validation and Progress Tracking

This script:
1. Takes a GitHub URL as input
2. Validates the URL format
3. Extracts owner and repository information
4. Checks if repository exists
5. Validates branch existence
6. Clones the repository with progress tracking
7. Falls back to main branch if specified branch doesn't exist
"""

import os
import sys
import re
import subprocess
import time
import csv
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
import requests
from tqdm import tqdm
import tempfile
import shutil


class GitHubRepositoryCloner:
    """
    A robust GitHub repository cloner with validation and progress tracking.
    Supports GitHub authentication to increase API rate limits.
    """
    
    def __init__(self, output_dir="cloned_repos", github_token=None):
        """
        Initialize the cloner.
        
        Args:
            output_dir (str): Directory to store cloned repositories
            github_token (str): Optional GitHub Personal Access Token (PAT) for higher rate limits
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.github_api = "https://api.github.com"
        
        # Try to get token from parameter, environment variable, or None
        self.github_token = github_token or os.environ.get('GITHUB_TOKEN')
        self._headers = self._get_headers()
    
    def _get_headers(self):
        """
        Get request headers with authentication if token is available.
        
        Returns:
            dict: Headers for API requests
        """
        headers = {
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'GitHub-Repository-Cloner'
        }
        if self.github_token:
            headers['Authorization'] = f'token {self.github_token}'
        return headers
        
    def validate_url(self, url):
        """
        Validate and normalize GitHub URL.
        
        Args:
            url (str): GitHub URL to validate
            
        Returns:
            tuple: (is_valid, normalized_url, error_message)
        """
        with tqdm(total=100, desc="🔍 Validating URL", unit="%", leave=False) as pbar:
            
            # Strip whitespace
            url = url.strip()
            pbar.update(10)
            
            # Check if URL is empty
            if not url:
                pbar.close()
                return False, None, "❌ URL is empty"
            
            # Check if it's a GitHub URL
            if "github.com" not in url.lower():
                pbar.close()
                return False, None, "❌ Not a GitHub URL"
            
            pbar.update(20)
            
            # Normalize URL to HTTPS format
            try:
                # Remove .git suffix if present
                url = url.rstrip('/').rstrip('\n').rstrip('\r')
                if url.endswith('.git'):
                    url = url[:-4]
                
                pbar.update(30)
                
                # Convert various formats to HTTPS
                if url.startswith('git@github.com:'):
                    # SSH format: git@github.com:owner/repo
                    parts = url.replace('git@github.com:', '').replace('.git', '')
                    url = f"https://github.com/{parts}"
                elif url.startswith('git://'):
                    # Git protocol: git://github.com/owner/repo
                    url = url.replace('git://', 'https://')
                elif not url.startswith('http'):
                    # Assume HTTPS if no protocol
                    url = f"https://{url}"
                
                pbar.update(40)
                
                # Parse URL
                parsed = urlparse(url)
                if not parsed.netloc or "github.com" not in parsed.netloc:
                    pbar.close()
                    return False, None, "❌ Invalid GitHub URL format"
                
                pbar.update(60)
                
                # Extract path components
                path_parts = parsed.path.strip('/').split('/')
                if len(path_parts) < 2:
                    pbar.close()
                    return False, None, "❌ URL must contain owner/repo"
                
                # Reconstruct proper HTTPS URL
                owner = path_parts[0]
                repo = path_parts[1]
                
                # Validate owner and repo names (alphanumeric, hyphens, underscores)
                if not re.match(r'^[a-zA-Z0-9_-]+$', owner):
                    pbar.close()
                    return False, None, f"❌ Invalid owner name: {owner}"
                
                if not re.match(r'^[a-zA-Z0-9_-]+$', repo):
                    pbar.close()
                    return False, None, f"❌ Invalid repository name: {repo}"
                
                pbar.update(80)
                
                # Extract branch if specified (URL format: repo/tree/branch)
                branch = None
                if len(path_parts) >= 4 and path_parts[2] == 'tree':
                    branch = '/'.join(path_parts[3:])
                
                normalized_url = f"https://github.com/{owner}/{repo}"
                
                pbar.update(100)
                
                return True, (normalized_url, branch, owner, repo), None
                
            except Exception as e:
                pbar.close()
                return False, None, f"❌ URL validation error: {str(e)}"
    
    def check_repository_exists(self, owner, repo):
        """
        Check if repository exists on GitHub using API.
        
        Args:
            owner (str): Repository owner
            repo (str): Repository name
            
        Returns:
            tuple: (exists, is_public, error_message)
        """
        with tqdm(total=100, desc="📡 Checking repository", unit="%", leave=False) as pbar:
            try:
                pbar.update(20)
                
                url = f"{self.github_api}/repos/{owner}/{repo}"
                response = requests.get(url, headers=self._headers, timeout=10)
                
                pbar.update(60)
                
                if response.status_code == 200:
                    repo_data = response.json()
                    is_public = not repo_data.get('private', False)
                    pbar.update(100)
                    return True, is_public, None
                elif response.status_code == 404:
                    pbar.close()
                    return False, False, f"❌ Repository not found: {owner}/{repo}"
                elif response.status_code == 403:
                    pbar.close()
                    return False, False, "❌ API rate limit exceeded. Please set GITHUB_TOKEN environment variable"
                else:
                    pbar.close()
                    return False, False, f"❌ GitHub API error: {response.status_code}"
                    
            except requests.exceptions.Timeout:
                pbar.close()
                return False, False, "❌ Request timeout - GitHub not reachable"
            except Exception as e:
                pbar.close()
                return False, False, f"❌ Repository check error: {str(e)}"
    
    def get_available_branches(self, url, owner, repo):
        """
        Fetch available branches from the repository.
        
        Args:
            url (str): Repository URL
            owner (str): Repository owner
            repo (str): Repository name
            
        Returns:
            tuple: (branches_list, error_message)
        """
        with tqdm(total=100, desc="🌿 Fetching branches", unit="%", leave=False) as pbar:
            try:
                pbar.update(20)
                
                # Try to fetch from GitHub API
                api_url = f"{self.github_api}/repos/{owner}/{repo}/branches"
                response = requests.get(api_url, headers=self._headers, timeout=10, params={"per_page": 100})
                
                pbar.update(60)
                
                if response.status_code == 200:
                    branches = [branch['name'] for branch in response.json()]
                    pbar.update(100)
                    return branches, None
                else:
                    pbar.close()
                    return [], f"❌ Could not fetch branches: {response.status_code}"
                    
            except Exception as e:
                pbar.close()
                return [], f"⚠️  Could not fetch branches via API: {str(e)}"
    
    def validate_branch(self, owner, repo, branch):
        """
        Validate if branch exists in repository.
        
        Args:
            owner (str): Repository owner
            repo (str): Repository name
            branch (str): Branch name to validate
            
        Returns:
            tuple: (branch_exists, suggested_branch, error_message)
        """
        if not branch:
            return True, "main", None
        
        with tqdm(total=100, desc=f"✓ Validating branch '{branch}'", unit="%", leave=False) as pbar:
            try:
                pbar.update(20)
                
                branches, error = self.get_available_branches(None, owner, repo)
                
                pbar.update(60)
                
                if error:
                    pbar.update(100)
                    return False, None, error
                
                # Check if requested branch exists
                if branch in branches:
                    pbar.update(100)
                    return True, branch, None
                
                pbar.update(80)
                
                # Try common fallback branches
                fallback_branches = ["main", "master", "develop", "dev"]
                for fallback in fallback_branches:
                    if fallback in branches:
                        pbar.update(100)
                        return False, fallback, f"⚠️  Branch '{branch}' not found. Falling back to '{fallback}'"
                
                pbar.close()
                return False, None, f"❌ Branch '{branch}' not found and no fallback available"
                
            except Exception as e:
                pbar.close()
                return False, None, f"❌ Branch validation error: {str(e)}"
    
    def clone_repository(self, url, branch, owner, repo, output_dir=None):
        """
        Clone repository with progress tracking.
        
        Args:
            url (str): Repository URL
            branch (str): Branch to clone
            owner (str): Repository owner
            repo (str): Repository name
            output_dir (str): Custom output directory
            
        Returns:
            tuple: (success, repo_path, error_message, clone_duration)
        """
        if output_dir is None:
            output_dir = self.output_dir
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create target directory
        repo_path = output_dir / f"{owner}_{repo}"
        
        # Check if already exists
        if repo_path.exists():
            with tqdm(total=100, desc="⚠️  Repository exists", unit="%", leave=False) as pbar:
                pbar.update(100)
            return False, repo_path, f"Repository already exists at {repo_path}. Please remove it first or use a different directory.", 0
        
        clone_start_time = time.time()
        
        try:
            # Build git command
            git_cmd = ["git", "clone"]
            
            if branch and branch != "main":
                git_cmd.extend(["--branch", branch])
            
            git_cmd.extend(["--depth", "1"])  # Shallow clone for faster download
            git_cmd.extend([url, str(repo_path)])
            
            # Show cloning progress
            print(f"\n📥 Cloning {owner}/{repo}")
            print(f"   URL: {url}")
            print(f"   Branch: {branch if branch else 'default'}")
            print(f"   Target: {repo_path}\n")
            
            with tqdm(total=100, desc="🔄 Cloning repository", unit="%", bar_format='{l_bar}{bar}| {n_fmt}%') as pbar:
                pbar.update(10)
                
                # Run git clone with output capture
                process = subprocess.Popen(
                    git_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    universal_newlines=True
                )
                
                # Track progress with time-based updates
                start_time = time.time()
                update_counter = 0
                while process.poll() is None:
                    elapsed = time.time() - start_time
                    # Update progress gradually based on time (max 80%)
                    progress = min(80, 10 + (elapsed * 5))
                    current = int(progress)
                    if current > update_counter:
                        pbar.update(current - update_counter)
                        update_counter = current
                    time.sleep(0.1)  # Check every 100ms to avoid excessive updates
                
                # Complete the progress bar - ensure we reach 100% exactly
                remaining = 100 - pbar.n
                if remaining > 0:
                    pbar.update(remaining)  # Bring to exactly 100%
                
                # Check result
                returncode = process.returncode
                
                if returncode == 0:
                    
                    # Fetch tags for accurate tag count
                    try:
                        subprocess.run(
                            ['git', '-C', str(repo_path), 'fetch', '--tags'],
                            capture_output=True,
                            text=True,
                            timeout=30
                        )
                    except:
                        pass  # Tag fetch failure is non-critical
                    
                    # Get repo size
                    total_size = self._get_directory_size(repo_path)
                    clone_duration = time.time() - clone_start_time
                    
                    print(f"\n✅ Clone successful!")
                    print(f"   Repository: {repo_path}")
                    print(f"   Size: {self._format_size(total_size)}")
                    print(f"   Duration: {clone_duration:.2f} seconds")
                    
                    return True, repo_path, None, clone_duration
                else:
                    pbar.close()
                    clone_duration = time.time() - clone_start_time
                    _, stderr = process.communicate()
                    return False, repo_path, f"Git clone failed: {stderr}", clone_duration
                    
        except Exception as e:
            clone_duration = time.time() - clone_start_time
            return False, repo_path, f"Clone error: {str(e)}", clone_duration
    
    @staticmethod
    def _get_directory_size(path):
        """Get total size of directory in bytes."""
        total = 0
        try:
            for dirpath, dirnames, filenames in os.walk(path):
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    if os.path.exists(filepath):
                        total += os.path.getsize(filepath)
        except Exception:
            pass
        return total
    
    @staticmethod
    def _format_size(bytes_size):
        """Format bytes to human-readable size."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if bytes_size < 1024:
                return f"{bytes_size:.2f} {unit}"
            bytes_size /= 1024
        return f"{bytes_size:.2f} TB"
    
    def get_repository_metadata(self, owner, repo):
        """
        Fetch repository metadata from GitHub API.
        
        Args:
            owner (str): Repository owner
            repo (str): Repository name
            
        Returns:
            dict: Repository metadata
        """
        with tqdm(total=100, desc="📊 Fetching metadata", unit="%", leave=False) as pbar:
            try:
                pbar.update(20)
                
                url = f"{self.github_api}/repos/{owner}/{repo}"
                response = requests.get(url, headers=self._headers, timeout=10)
                
                pbar.update(60)
                
                if response.status_code == 200:
                    repo_data = response.json()
                    
                    # Try to get contributors count
                    contributors = 0
                    try:
                        contrib_url = f"{self.github_api}/repos/{owner}/{repo}/contributors"
                        contrib_response = requests.get(contrib_url, headers=self._headers, timeout=10, params={'per_page': 1})
                        if contrib_response.status_code == 200:
                            link_header = contrib_response.headers.get('Link', '')
                            if 'last' in link_header:
                                import re
                                match = re.search(r'page=(\d+)>; rel="last"', link_header)
                                if match:
                                    contributors = int(match.group(1))
                    except:
                        contributors = 'N/A'
                    
                    pbar.update(100)
                    
                    return {
                        'stars': repo_data.get('stargazers_count', 0),
                        'forks': repo_data.get('forks_count', 0),
                        'watchers': repo_data.get('watchers_count', 0),
                        'contributors': contributors,
                        'language': repo_data.get('language', 'Unknown'),
                        'license': repo_data.get('license', {}).get('name', 'N/A') if repo_data.get('license') else 'N/A',
                        'description': (repo_data.get('description', '') or 'N/A')[:100],
                        'created_at': repo_data.get('created_at', 'N/A')[:10],
                        'updated_at': repo_data.get('updated_at', 'N/A')[:10],
                        'is_private': repo_data.get('private', False),
                        'default_branch': repo_data.get('default_branch', 'N/A'),
                    }
                else:
                    pbar.close()
                    return {key: 'N/A' for key in ['stars', 'forks', 'watchers', 'contributors', 'language', 'license', 
                                                     'description', 'created_at', 'updated_at', 'is_private', 'default_branch']}
                    
            except Exception as e:
                pbar.close()
                return {key: 'N/A' for key in ['stars', 'forks', 'watchers', 'contributors', 'language', 'license',
                                                'description', 'created_at', 'updated_at', 'is_private', 'default_branch']}
    
    def analyze_repository(self, repo_path):
        """
        Analyze local repository for content and structure.
        
        Args:
            repo_path (str): Path to cloned repository
            
        Returns:
            dict: Repository analysis
        """
        analysis = {
            'file_count': 0,
            'directory_count': 0,
            'has_readme': False,
            'has_license': False,
            'has_tests': False,
            'has_ci_cd': False,
            'has_documentation': False,
            'build_tool': 'Unknown',
            'primary_languages': [],
        }
        
        file_extensions = {}
        
        try:
            for root, dirs, files in os.walk(repo_path):
                # Skip hidden and large directories
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__', '.git']]
                
                analysis['directory_count'] += len(dirs)
                analysis['file_count'] += len(files)
                
                # Check for key files
                for file in files:
                    file_lower = file.lower()
                    
                    if file_lower in ['readme.md', 'readme.rst', 'readme.txt', 'readme']:
                        analysis['has_readme'] = True
                    elif file_lower in ['license', 'license.md', 'license.txt', 'copying']:
                        analysis['has_license'] = True
                    elif file in ['pom.xml', 'build.gradle', 'build.gradle.kts', 'setup.py', 'requirements.txt', 'package.json']:
                        if 'pom' in file:
                            analysis['build_tool'] = 'Maven'
                        elif 'gradle' in file:
                            analysis['build_tool'] = 'Gradle'
                        elif 'setup.py' in file:
                            analysis['build_tool'] = 'Python setuptools'
                        elif 'package.json' in file:
                            analysis['build_tool'] = 'npm'
                    
                    # Count file extensions
                    ext = os.path.splitext(file)[1].lower()
                    if ext:
                        file_extensions[ext] = file_extensions.get(ext, 0) + 1
                
                # Check for test directories
                if any(test_dir in root.lower() for test_dir in ['test', 'spec', 'tests', '__tests__']):
                    analysis['has_tests'] = True
                
                # Check for documentation
                if any(doc_dir in root.lower() for doc_dir in ['docs', 'doc', 'documentation']):
                    analysis['has_documentation'] = True
                
                # Check for CI/CD
                if '.github/workflows' in root or '.gitlab-ci.yml' in files or '.travis.yml' in files or 'Jenkinsfile' in files:
                    analysis['has_ci_cd'] = True
        
        except Exception as e:
            pass
        
        # Get top 3 file types
        if file_extensions:
            top_3 = sorted(file_extensions.items(), key=lambda x: x[1], reverse=True)[:3]
            analysis['primary_languages'] = [ext for ext, count in top_3]
        
        return analysis
    
    def analyze_bdd_content(self, repo_path):
        """
        Analyze BDD/Gherkin content in repository.
        
        Args:
            repo_path (str): Path to cloned repository
            
        Returns:
            dict: BDD analysis
        """
        bdd_analysis = {
            'feature_files': 0,
            'step_definitions': 0,
            'gherkin_scenarios': 0,
            'gherkin_steps': 0,
            'framework': 'Unknown',
        }
        
        try:
            for root, dirs, files in os.walk(repo_path):
                for file in files:
                    # Count Gherkin feature files
                    if file.endswith('.feature'):
                        bdd_analysis['feature_files'] += 1
                        try:
                            filepath = os.path.join(root, file)
                            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read()
                                bdd_analysis['gherkin_scenarios'] += content.count('Scenario:') + content.count('Scenario Outline:')
                                bdd_analysis['gherkin_steps'] += content.count('Given ') + content.count('When ') + content.count('Then ') + content.count('And ') + content.count('But ')
                        except:
                            pass
                    
                    # Check for step definitions
                    if any(step_file in file.lower() for step_file in ['step', 'stepdefinition']) and file.endswith(('.java', '.py', '.js', '.rb')):
                        bdd_analysis['step_definitions'] += 1
                    
                    # Detect framework in pom.xml or requirements.txt
                    if file == 'pom.xml':
                        try:
                            filepath = os.path.join(root, file)
                            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read().lower()
                                if 'cucumber' in content:
                                    bdd_analysis['framework'] = 'Cucumber'
                                elif 'jbehave' in content:
                                    bdd_analysis['framework'] = 'JBehave'
                        except:
                            pass
                    
                    elif file == 'requirements.txt':
                        try:
                            filepath = os.path.join(root, file)
                            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read().lower()
                                if 'behave' in content:
                                    bdd_analysis['framework'] = 'Behave'
                        except:
                            pass
                    
                    elif file == 'package.json':
                        try:
                            filepath = os.path.join(root, file)
                            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read().lower()
                                if 'cucumber' in content:
                                    bdd_analysis['framework'] = 'Cucumber.js'
                        except:
                            pass
        
        except Exception as e:
            pass
        
        return bdd_analysis
    
    def count_git_commits(self, owner, repo):
        """
        Count total commits in the repository via GitHub API.
        Note: Using API instead of local git count because shallow clones only have 1 commit.
        
        Args:
            owner (str): Repository owner
            repo (str): Repository name
            
        Returns:
            int: Total number of commits
        """
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}/commits"
            response = requests.get(url, headers=self._headers, timeout=10, params={'per_page': 1})
            if response.status_code == 200:
                # Get total commit count from link headers (same as Activity)
                link_header = response.headers.get('Link', '')
                if 'last' in link_header:
                    import re
                    match = re.search(r'page=(\d+)>; rel="last"', link_header)
                    if match:
                        return int(match.group(1))
                return 1  # If no pagination, at least 1 commit
        except:
            pass
        
        return 0
    
    def get_releases_count(self, owner, repo):
        """Fetch number of releases from GitHub API with proper pagination."""
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}/releases"
            # Use per_page=100 to get more results in first request
            response = requests.get(url, headers=self._headers, timeout=10, params={'per_page': 100})
            if response.status_code == 200:
                releases = response.json()
                total_releases = len(releases)
                
                # Check for pagination in Link header
                link_header = response.headers.get('Link', '')
                if 'last' in link_header:
                    import re
                    match = re.search(r'page=(\d+)>; rel="last"', link_header)
                    if match:
                        last_page = int(match.group(1))
                        total_releases = (last_page - 1) * 100 + len(releases)
                
                return total_releases
        except:
            pass
        return 0
    
    def get_sponsors_count(self, owner, repo):
        """Fetch number of sponsors from GitHub GraphQL (fallback to 0)."""
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}"
            response = requests.get(url, headers=self._headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data.get('sponsorship_count', 0) or 0
        except:
            pass
        return 0
    
    def get_activity_level(self, owner, repo):
        """Fetch recent commit activity (last 50 commits count)."""
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}/commits"
            response = requests.get(url, headers=self._headers, timeout=10, params={'per_page': 1})
            if response.status_code == 200:
                # Get last commit count from link headers or API response
                link_header = response.headers.get('Link', '')
                if 'last' in link_header:
                    import re
                    match = re.search(r'page=(\d+)>; rel="last"', link_header)
                    if match:
                        return int(match.group(1))
                return 1
        except:
            pass
        return 0
    
    def get_languages_with_percentages(self, owner, repo):
        """Fetch all languages used in repository."""
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}/languages"
            response = requests.get(url, headers=self._headers, timeout=10)
            if response.status_code == 200:
                languages = response.json()
                if not languages:
                    return 'Unknown'
                total_bytes = sum(languages.values())
                lang_list = []
                for lang, bytes_count in sorted(languages.items(), key=lambda x: x[1], reverse=True):
                    percentage = (bytes_count / total_bytes * 100) if total_bytes > 0 else 0
                    lang_list.append(f"{lang}: {percentage:.1f}%")
                return ', '.join(lang_list[:5])  # Top 5 languages
        except:
            pass
        return 'Unknown'
    
    def get_network_usage_count(self, owner, repo):
        """
        Get 'used by' metric (limitations documented).
        
        ⚠️  IMPORTANT LIMITATION:
        GitHub's true 'used by' metric (dependents showing ~3,700 on website)
        is NOT available via any public REST API. This value comes from GitHub's
        private Dependency Graph engine which analyzes dependency files across
        millions of repositories.
        
        Currently returns: subscribers_count (people watching for updates)
        Website shows:ependents_count (from private API, not accessible)
        
        See: METRICS_INVESTIGATION_FINAL.md for full analysis
        
        Returns:
            int: Subscribers count (watchers) - not true 'used by'
        """
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}"
            response = requests.get(url, headers=self._headers, timeout=10)
            if response.status_code == 200:
                repo_data = response.json()
                # Note: This is subscribers, not true dependents (unavailable)
                return repo_data.get('subscribers_count', 0) or 0
        except:
            pass
        return 0
    
    def has_packages_file(self, repo_path):
        """Check if repository has package/dependency files."""
        package_files = [
            'package.json',      # Node.js
            'setup.py',          # Python
            'requirements.txt',  # Python
            'Gemfile',           # Ruby
            'pom.xml',           # Maven
            'build.gradle',      # Gradle
            'Cargo.toml',        # Rust
            'go.mod',            # Go
            'composer.json'      # PHP
        ]
        try:
            repo_path = Path(repo_path)
            for file in package_files:
                if (repo_path / file).exists():
                    return True
        except:
            pass
        return False
    
    def has_code_of_conduct(self, repo_path):
        """Check if repository has CODE_OF_CONDUCT.md."""
        try:
            repo_path = Path(repo_path)
            conduct_files = ['CODE_OF_CONDUCT.md', 'code-of-conduct.md', 'CODE_OF_CONDUCT.txt']
            for file in conduct_files:
                if (repo_path / file).exists():
                    return True
        except:
            pass
        return False
    
    def has_security_policy(self, repo_path):
        """Check if repository has SECURITY.md."""
        try:
            repo_path = Path(repo_path)
            security_files = ['SECURITY.md', 'security.md', 'SECURITY.txt']
            for file in security_files:
                if (repo_path / file).exists():
                    return True
        except:
            pass
        return False
    
    def count_custom_properties(self, repo_path):
        """Count custom properties like Docker, Kubernetes, etc."""
        count = 0
        custom_files = {
            'Dockerfile': 1,
            'docker-compose.yml': 1,
            'docker-compose.yaml': 1,
            '.dockerignore': 0,
            'kubernetes.yaml': 1,
            'k8s.yaml': 1,
            '.github/workflows': 1,  # GitHub Actions
            'Jenkinsfile': 1,
            '.gitlab-ci.yml': 1,
            'Makefile': 1,
            '.env': 0,
            'terraform': 1,
            'ansible': 1
        }
        try:
            repo_path = Path(repo_path)
            for item in custom_files:
                path = repo_path / item
                if path.exists():
                    count += custom_files[item]
        except:
            pass
        return count
    
    def count_branches(self, owner, repo):
        """Count total branches in repository."""
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}/branches"
            response = requests.get(url, headers=self._headers, timeout=10, params={'per_page': 1})
            if response.status_code == 200:
                link_header = response.headers.get('Link', '')
                if 'last' in link_header:
                    import re
                    match = re.search(r'page=(\d+)>; rel="last"', link_header)
                    if match:
                        return int(match.group(1))
                # If no pagination, at least 1 branch
                return 1
        except:
            pass
        return 0
    
    def count_pull_requests(self, owner, repo):
        """
        Count open pull requests.
        
        Changed from state='all' to state='open' to return more meaningful counts
        that match typical user expectations (open/active PRs, not total history).
        """
        try:
            url = f"{self.github_api}/repos/{owner}/{repo}/pulls"
            # Use state='open' for open PRs only (more meaningful metric)
            response = requests.get(url, headers=self._headers, timeout=10, params={'state': 'open', 'per_page': 1})
            if response.status_code == 200:
                link_header = response.headers.get('Link', '')
                if 'last' in link_header:
                    import re
                    match = re.search(r'page=(\d+)>; rel="last"', link_header)
                    if match:
                        return int(match.group(1))
                # If no pagination, could be 0 or 1
                return len(response.json()) if isinstance(response.json(), list) else 0
        except:
            pass
        return 0
    
    def count_issues(self, owner, repo):
        """
        Count open issues (EXCLUDING pull requests).
        
        Uses GitHub Search API with is:issue is:open filter for accurate count.
        Changed from state='all' to is:open to return meaningful count of active issues.
        
        Note: GitHub /issues endpoint returns BOTH issues AND PRs mixed together,
        which is why we use Search API with is:issue filter for purity.
        """
        try:
            # Use Search API for accurate open issue count (excludes PRs)
            url = "https://api.github.com/search/issues"
            query = f"repo:{owner}/{repo} is:issue is:open"
            params = {'q': query, 'per_page': 1}
            
            response = requests.get(url, headers=self._headers, timeout=10, params=params)
            
            if response.status_code == 200:
                data = response.json()
                # The search API returns 'total_count' directly
                total_count = data.get('total_count', 0)
                return total_count
            else:
                # Fallback to pagination method if search fails
                url = f"{self.github_api}/repos/{owner}/{repo}/issues"
                response = requests.get(url, headers=self._headers, timeout=10, params={'state': 'open', 'per_page': 1})
                if response.status_code == 200:
                    link_header = response.headers.get('Link', '')
                    if 'last' in link_header:
                        import re
                        match = re.search(r'page=(\d+)>; rel="last"', link_header)
                        if match:
                            return int(match.group(1))
                    return len(response.json()) if isinstance(response.json(), list) else 0
        except:
            pass
        return 0
        """Count deployment/CI-CD configuration files and workflow files."""
        ci_files = [
            'Jenkinsfile',
            '.gitlab-ci.yml',
            'cloudbuild.yaml',
            '.circleci',
            'travis.yml',
            '.travis.yml',
            'appveyor.yml',
            'azure-pipelines.yml'
        ]
        count = 0
        try:
            repo_path = Path(repo_path)
            
            # Count CI/CD config files
            for ci_file in ci_files:
                if (repo_path / ci_file).exists():
                    count += 1
            
            # Count GitHub Actions workflow files (.github/workflows/*.yml|*.yaml)
            workflows_dir = repo_path / '.github' / 'workflows'
            if workflows_dir.exists() and workflows_dir.is_dir():
                workflow_files = list(workflows_dir.glob('*.yml')) + list(workflows_dir.glob('*.yaml'))
                count += len(workflow_files)
        except:
            pass
        return count
    
    def calculate_repo_age(self, created_date):
        """Calculate repository age in days."""
        try:
            if created_date == 'N/A' or not created_date:
                return 0
            created = datetime.strptime(created_date, '%Y-%m-%d')
            age = (datetime.now() - created).days
            return max(0, age)
        except:
            return 0
    
    def calculate_days_since_last_commit(self, repo_path):
        """Calculate days since last commit."""
        try:
            repo_path = Path(repo_path)
            result = subprocess.run(
                ['git', '-C', str(repo_path), 'log', '-1', '--format=%aI'],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                last_commit_date = result.stdout.strip()
                if last_commit_date:
                    # Parse ISO format date
                    last_commit = datetime.fromisoformat(last_commit_date.replace('Z', '+00:00'))
                    days = (datetime.now(last_commit.tzinfo) - last_commit).days
                    return max(0, days)
        except:
            pass
        return 0
    
    def count_deployments(self, repo_path):
        """Count deployment-related configuration files."""
        deployment_files = [
            'Dockerfile',
            'docker-compose.yml',
            'docker-compose.yaml',
            'kubernetes.yaml',
            'k8s.yaml',
            '.github/workflows',
            'Jenkinsfile',
            '.gitlab-ci.yml',
            'cloudbuild.yaml',
            '.circleci',
            'appveyor.yml',
            'azure-pipelines.yml',
            'terraform'
        ]
        count = 0
        try:
            repo_path = Path(repo_path)
            for item in deployment_files:
                path = repo_path / item
                if path.exists():
                    count += 1
        except:
            pass
        return count
    
    def count_tags(self, repo_path):
        """Count number of git tags."""
        try:
            repo_path = Path(repo_path)
            result = subprocess.run(
                ['git', '-C', str(repo_path), 'tag', '--list'],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                tags = [t.strip() for t in result.stdout.strip().split('\n') if t.strip()]
                return len(tags)
        except:
            pass
        return 0
    
    def create_report(self, results, report_file="clone_report.csv", append=False):
        """
        Create or append to a CSV report of cloned repositories.
        
        Args:
            results (list): List of result dictionaries from clone operations
            report_file (str): Output CSV file path
            append (bool): If True, append to existing file; if False, create/overwrite
            
        Returns:
            str: Path to the generated report
        """
        report_path = Path(report_file)
        
        if not results:
            print("❌ No results to report")
            return None
        
        try:
            # Check if file exists and append mode is enabled
            file_exists = report_path.exists()
            write_header = not (file_exists and append)
            
            # Open in append mode if file exists and append=True, otherwise write mode
            mode = 'a' if (file_exists and append) else 'w'
            
            with open(report_path, mode, newline='') as csvfile:
                fieldnames = [
                    'Timestamp',
                    'Repository',
                    'Owner',
                    'Repo Name',
                    'Status',
                    'Branch',
                    'URL',
                    'Local Path',
                    'Size',
                    'Clone Duration (sec)',
                    'Stars',
                    'Forks',
                    'Watchers',
                    'Language',
                    'Languages (All)',
                    'License',
                    'Created Date',
                    'Last Updated',
                    'Default Branch',
                    'Is Private',
                    'File Count',
                    'Directory Count',
                    'Has README',
                    'Has License',
                    'Has Tests',
                    'Has CI/CD',
                    'Has Documentation',
                    'Build Tool',
                    'Primary File Types',
                    'Feature Files',
                    'Step Definitions',
                    'Gherkin Scenarios',
                    'Gherkin Steps',
                    'Framework',
                    'Commit Count',
                    'Description',
                    'Activity',
                    'Releases',
                    'Contributors',
                    'Packages File',
                    'Code of Conduct',
                    'Security Policy',
                    'Custom Properties',
                    'Sponsor Count',
                    'Deployments',
                    'Used By',
                    'Branches',
                    'Pull Requests',
                    'Issues',
                    'Repo Age (days)',
                    'Days Since Last Commit',
                    'Tags Count',
                    'Error Message'
                ]
                
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                # Write header only if creating new file or not appending
                if write_header:
                    writer.writeheader()
                    if append and file_exists:
                        print(f"📋 Appending to existing report: {report_path}")
                    else:
                        print(f"📋 Creating new report: {report_path}")
                else:
                    print(f"📝 Appending to existing report: {report_path}")
                
                for result in results:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    
                    if result.get('success'):
                        # Successful clone
                        owner = result.get('owner', 'N/A')
                        repo = result.get('repo', 'N/A')
                        path = result.get('path', 'N/A')
                        branch = result.get('branch', 'N/A')
                        url = result.get('url', 'N/A')
                        
                        # Get directory size
                        try:
                            total_size = self._get_directory_size(path)
                            size_str = self._format_size(total_size)
                        except:
                            size_str = "N/A"
                        
                        # Get clone duration
                        clone_duration = result.get('clone_duration', 0)
                        
                        # GitHub metadata
                        metadata = result.get('metadata', {})
                        
                        # Repository analysis
                        analysis = result.get('analysis', {})
                        
                        # BDD analysis
                        bdd_analysis = result.get('bdd_analysis', {})
                        
                        # Git commits
                        commit_count = result.get('commit_count', 0)
                        
                        row = {
                            'Timestamp': timestamp,
                            'Repository': f"{owner}/{repo}",
                            'Owner': owner,
                            'Repo Name': repo,
                            'Status': '✅ SUCCESS',
                            'Branch': branch,
                            'URL': url,
                            'Local Path': path,
                            'Size': size_str,
                            'Clone Duration (sec)': f"{clone_duration:.2f}",
                            'Stars': metadata.get('stars', 'N/A'),
                            'Forks': metadata.get('forks', 'N/A'),
                            'Watchers': metadata.get('watchers', 'N/A'),
                            'Language': metadata.get('language', 'N/A'),
                            'Languages (All)': self.get_languages_with_percentages(owner, repo),
                            'License': metadata.get('license', 'N/A'),
                            'Created Date': metadata.get('created_at', 'N/A'),
                            'Last Updated': metadata.get('updated_at', 'N/A'),
                            'Default Branch': metadata.get('default_branch', 'N/A'),
                            'Is Private': 'Yes' if metadata.get('is_private') else 'No',
                            'File Count': analysis.get('file_count', 'N/A'),
                            'Directory Count': analysis.get('directory_count', 'N/A'),
                            'Has README': 'Yes' if analysis.get('has_readme') else 'No',
                            'Has License': 'Yes' if analysis.get('has_license') else 'No',
                            'Has Tests': 'Yes' if analysis.get('has_tests') else 'No',
                            'Has CI/CD': 'Yes' if analysis.get('has_ci_cd') else 'No',
                            'Has Documentation': 'Yes' if analysis.get('has_documentation') else 'No',
                            'Build Tool': analysis.get('build_tool', 'Unknown'),
                            'Primary File Types': ', '.join(analysis.get('primary_languages', [])) or 'N/A',
                            'Feature Files': bdd_analysis.get('feature_files', 0),
                            'Step Definitions': bdd_analysis.get('step_definitions', 0),
                            'Gherkin Scenarios': bdd_analysis.get('gherkin_scenarios', 0),
                            'Gherkin Steps': bdd_analysis.get('gherkin_steps', 0),
                            'Framework': bdd_analysis.get('framework', 'Unknown'),
                            'Commit Count': commit_count,
                            'Description': metadata.get('description', '')[:100],
                            # New columns (15 columns)
                            'Activity': self.get_activity_level(owner, repo),
                            'Releases': self.get_releases_count(owner, repo),
                            'Contributors': metadata.get('contributors', 'N/A'),
                            'Packages File': 'Yes' if self.has_packages_file(path) else 'No',
                            'Code of Conduct': 'Yes' if self.has_code_of_conduct(path) else 'No',
                            'Security Policy': 'Yes' if self.has_security_policy(path) else 'No',
                            'Custom Properties': self.count_custom_properties(path),
                            'Sponsor Count': self.get_sponsors_count(owner, repo),
                            'Deployments': self.count_deployments(path),
                            'Used By': self.get_network_usage_count(owner, repo),
                            'Branches': self.count_branches(owner, repo),
                            'Pull Requests': self.count_pull_requests(owner, repo),
                            'Issues': self.count_issues(owner, repo),
                            'Repo Age (days)': self.calculate_repo_age(metadata.get('created_at', 'N/A')),
                            'Days Since Last Commit': self.calculate_days_since_last_commit(path),
                            'Tags Count': self.count_tags(path),
                            'Error Message': 0
                        }
                    else:
                        # Failed clone
                        owner = result.get('owner', 'UNKNOWN')
                        repo = result.get('repo', 'UNKNOWN')
                        
                        row = {
                            'Timestamp': timestamp,
                            'Repository': f"{owner}/{repo}",
                            'Owner': owner,
                            'Repo Name': repo,
                            'Status': '❌ FAILED',
                            'Branch': result.get('branch', 'N/A'),
                            'URL': 'N/A',
                            'Local Path': '',
                            'Size': '',
                            'Clone Duration (sec)': '',
                            'Stars': '',
                            'Forks': '',
                            'Watchers': '',
                            'Language': '',
                            'Languages (All)': '',
                            'License': '',
                            'Created Date': '',
                            'Last Updated': '',
                            'Default Branch': '',
                            'Is Private': '',
                            'File Count': '',
                            'Directory Count': '',
                            'Has README': '',
                            'Has License': '',
                            'Has Tests': '',
                            'Has CI/CD': '',
                            'Has Documentation': '',
                            'Build Tool': '',
                            'Primary File Types': '',
                            'Feature Files': '',
                            'Step Definitions': '',
                            'Gherkin Scenarios': '',
                            'Gherkin Steps': '',
                            'Framework': '',
                            'Commit Count': '',
                            'Description': '',
                            # New columns (15 columns) - empty for failed clones
                            'Activity': '',
                            'Releases': '',
                            'Contributors': '',
                            'Packages File': '',
                            'Code of Conduct': '',
                            'Security Policy': '',
                            'Custom Properties': '',
                            'Sponsor Count': '',
                            'Deployments': '',
                            'Used By': '',
                            'Branches': '',
                            'Pull Requests': '',
                            'Issues': '',
                            'Repo Age (days)': '',
                            'Days Since Last Commit': '',
                            'Tags Count': '',
                            'Error Message': result.get('error', 'Unknown error')
                        }
                    
                    writer.writerow(row)
            
            if append and file_exists:
                print(f"\n✅ {len(results)} record(s) appended to: {report_path}")
            else:
                print(f"\n📊 Report saved: {report_path}")
            return str(report_path)
            
        except Exception as e:
            print(f"❌ Error creating report: {e}")
            return None
    
    def run(self, github_url, output_dir=None):
        """
        Main method to orchestrate the cloning process.
        
        Args:
            github_url (str): GitHub repository URL
            output_dir (str): Optional custom output directory
            
        Returns:
            dict: Result dictionary with status and details
        """
        
        print("=" * 65)
        print("🚀 GitHub Repository Cloner")
        print("=" * 65)
        
        # Step 1: Validate URL
        print("\n[1/5] Validating URL...")
        is_valid, url_info, error = self.validate_url(github_url)
        if not is_valid:
            print(f"{error}")
            return {"success": False, "error": error}
        
        url, branch, owner, repo = url_info
        print(f"✅ URL valid: {owner}/{repo}")
        if branch:
            print(f"   Specified branch: {branch}")
        
        # Step 2: Check repository exists
        print("\n[2/5] Checking repository...")
        exists, is_public, error = self.check_repository_exists(owner, repo)
        if not exists:
            print(f"{error}")
            return {
                "success": False,
                "error": error,
                "owner": owner,
                "repo": repo
            }
        
        access_type = "Public" if is_public else "Private"
        print(f"✅ Repository found ({access_type})")
        
        # Step 3: Fetch available branches
        print("\n[3/5] Fetching available branches...")
        branches, error = self.get_available_branches(url, owner, repo)
        if branches:
            print(f"✅ Found {len(branches)} branches")
        
        # Step 4: Validate and determine branch
        print("\n[4/5] Validating branch...")
        if branch:
            branch_valid, fallback_branch, branch_error = self.validate_branch(owner, repo, branch)
            if not branch_valid:
                if branch_error:
                    print(f"{branch_error}")
                branch = fallback_branch
                print(f"✅ Using branch: {branch}")
            else:
                print(f"✅ Branch '{branch}' validated")
        else:
            branch = "main" if "main" in branches else (branches[0] if branches else "main")
            print(f"✅ Using default branch: {branch}")
        
        # Step 5: Clone repository
        print("\n[5/5] Cloning repository...")
        success, repo_path, clone_error, clone_duration = self.clone_repository(url, branch, owner, repo, output_dir)
        
        print("\n" + "=" * 65)
        
        if success:
            # Collect metadata after successful clone
            print("\n📊 Collecting repository metadata...")
            
            # Get GitHub metadata
            metadata = self.get_repository_metadata(owner, repo)
            
            # Analyze repository structure
            analysis = self.analyze_repository(str(repo_path))
            
            # Analyze BDD content
            bdd_analysis = self.analyze_bdd_content(str(repo_path))
            
            # Count commits via GitHub API (local git count won't work with shallow clones)
            commit_count = self.count_git_commits(owner, repo)
            
            print("✅ Metadata collection complete")
            
            return {
                "success": True,
                "owner": owner,
                "repo": repo,
                "branch": branch,
                "path": str(repo_path),
                "url": url,
                "clone_duration": clone_duration,
                "metadata": metadata,
                "analysis": analysis,
                "bdd_analysis": bdd_analysis,
                "commit_count": commit_count
            }
        else:
            print(f"{clone_error}")
            return {
                "success": False,
                "error": clone_error,
                "owner": owner,
                "repo": repo,
                "branch": branch
            }


def main():
    """
    Main entry point for command-line usage with appending CSV report support.
    Clones repositories and appends results to a persistent main report.
    """
    
    print("\n" + "🔗 " * 16 + "\n")
    print("GitHub Repository Cloner with Incremental CSV Reporting\n".center(65))
    print("🔗 " * 16 + "\n")
    
    # Check for GitHub token
    github_token = os.environ.get('GITHUB_TOKEN')
    if github_token:
        print("✅ GitHub token detected from GITHUB_TOKEN environment variable")
        print("   Rate limit: 5000 requests/hour\n")
    else:
        print("⚠️  GitHub token not detected in GITHUB_TOKEN environment variable")
        print("   Rate limit: 60 requests/hour (may hit limits quickly)")
        token_input = input("\nEnter GitHub Personal Access Token (press Enter to skip): ").strip()
        if token_input:
            github_token = token_input
            print("✅ Token set. Rate limit: 5000 requests/hour\n")
        else:
            print("⚠️  Continuing without token (60 requests/hour limit)\n")
    
    print("Mode Selection:")
    print("  1. Clone single repository (append to main report)")
    print("  2. Clone multiple repositories from file (append to main report)")
    
    mode = input("\nChoose mode (1 or 2): ").strip()
    
    # Fixed report file (no timestamps - single persistent file)
    MAIN_REPORT = "clone_report.csv"
    
    if mode == "1":
        # Single repository mode
        github_url = input("\nEnter GitHub repository URL: ").strip()
        
        if not github_url:
            print("❌ No URL provided")
            sys.exit(1)
        
        # Optional: custom output directory
        custom_dir = input("Enter output directory (press Enter for default): ").strip()
        output_dir = custom_dir if custom_dir else None
        
        # Create cloner and run
        cloner = GitHubRepositoryCloner(output_dir=output_dir or "cloned_repos", github_token=github_token)
        result = cloner.run(github_url, output_dir)
        
        # Display result
        print("\n" + "=" * 65)
        print("📊 RESULT SUMMARY")
        print("=" * 65)
        
        if result["success"]:
            print(f"✅ Status: SUCCESS")
            print(f"   Repository: {result['owner']}/{result['repo']}")
            print(f"   Branch: {result['branch']}")
            print(f"   Location: {result['path']}")
        else:
            print(f"❌ Status: FAILED")
            print(f"   Error: {result.get('error', 'Unknown error')}")
            if 'owner' in result and 'repo' in result:
                print(f"   Repository: {result['owner']}/{result['repo']}")
        
        print("=" * 65)
        
        # Append to main report
        print("\n📋 Updating main report...")
        report_path = Path(MAIN_REPORT)
        append_mode = report_path.exists()  # Append if file exists, create if not
        report_path = cloner.create_report([result], MAIN_REPORT, append=append_mode)
        
        if report_path:
            print(f"✅ Main report: {os.path.abspath(report_path)}")
        
        print()
        
        return result["success"]
    
    elif mode == "2":
        # Batch mode - append each result to main report
        file_path = input("\nEnter path to file with repository URLs (one per line): ").strip()
        
        if not os.path.exists(file_path):
            print(f"❌ File not found: {file_path}")
            sys.exit(1)
        
        # Read URLs
        try:
            with open(file_path, 'r') as f:
                urls = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            
            if not urls:
                print("❌ No valid URLs found in file")
                sys.exit(1)
            
            print(f"\n✅ Found {len(urls)} repositories to clone")
            
        except Exception as e:
            print(f"❌ Error reading file: {e}")
            sys.exit(1)
        
        # Optional: custom output directory
        custom_dir = input("Enter output directory (press Enter for default): ").strip()
        output_dir = custom_dir if custom_dir else "cloned_repos"
        
        # Create cloner
        cloner = GitHubRepositoryCloner(output_dir=output_dir, github_token=github_token)
        
        # Clone all repositories
        print("\n" + "=" * 65)
        print(f"🚀 Starting batch clone of {len(urls)} repositories")
        print("=" * 65 + "\n")
        
        report_path = Path(MAIN_REPORT)
        
        for idx, url in enumerate(urls, 1):
            print(f"\n[{idx}/{len(urls)}] Processing: {url}")
            result = cloner.run(url, output_dir)
            
            # Append each result to main report (auto-detect append mode)
            append_mode = report_path.exists()  # Append if file exists, create if not
            cloner.create_report([result], MAIN_REPORT, append=append_mode)
            # Update report_path existence for next iteration
            report_path = Path(MAIN_REPORT)
        
        # Display summary
        print("\n\n" + "=" * 65)
        print("📊 BATCH COMPLETION SUMMARY")
        print("=" * 65)
        print(f"✅ All {len(urls)} repositories processed")
        print(f"📋 Main report location: {os.path.abspath(MAIN_REPORT)}")
        print("=" * 65 + "\n")
        
        return True
    
    else:
        print("❌ Invalid mode")
        sys.exit(1)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
