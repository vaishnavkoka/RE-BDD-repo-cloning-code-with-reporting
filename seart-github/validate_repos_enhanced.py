#!/usr/bin/env python3
"""
Enhanced SEART GitHub BDD Repositories Validator

Features:
- Accept both CSV and JSON input files
- Validate GitHub connection before processing
- Show progress with tqdm
- Full error handling and retry logic
- Comprehensive logging
- Resume capability with checkpointing
"""

import os
import csv
import json
import sys
import time
import requests
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from tqdm import tqdm
from urllib.parse import urlparse

# Configuration
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
GITHUB_API = "https://api.github.com"
GITHUB_WEB = "https://github.com"
OUTPUT_CSV = "seart-bdd-validation-results.csv"
OUTPUT_JSON = "seart-bdd-validation-results.json"
CHECKPOINT_FILE = ".validation_checkpoint.json"
MAX_RETRIES = 3
RETRY_DELAY = 1  # seconds

class GitHubValidator:
    """Validates GitHub repositories and checks for .feature files"""
    
    def __init__(self, token: str = None):
        if not token:
            raise SystemExit("❌ ERROR: Set GITHUB_TOKEN environment variable")
        self.token = token
        self.session = requests.Session()
        self.session.headers.update(self._headers())
        self.validated_repos = set()
        self.results = {}
        self.stats = {
            "total": 0,
            "validated": 0,
            "with_features": 0,
            "without_features": 0,
            "inaccessible": 0,
            "errors": 0,
        }
    
    def _headers(self) -> Dict[str, str]:
        """Return GitHub API headers"""
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "seart-bdd-validator/2.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
    
    def validate_github_connection(self) -> bool:
        """
        Validate connection to GitHub API
        Returns: True if connection successful, False otherwise
        """
        try:
            response = self.session.get(f"{GITHUB_API}/rate_limit", timeout=10)
            if response.status_code == 200:
                data = response.json()
                remaining = data["resources"]["core"]["remaining"]
                limit = data["resources"]["core"]["limit"]
                print(f"✅ GitHub API connection successful")
                print(f"   Rate limit: {remaining}/{limit} requests remaining")
                return True
            else:
                print(f"❌ GitHub API returned status {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Failed to connect to GitHub API: {e}")
            return False
    
    def is_repo_accessible(self, full_name: str) -> Tuple[bool, str]:
        """
        Check if GitHub repo is accessible
        Returns: (is_accessible, status_message)
        """
        url = f"{GITHUB_WEB}/{full_name}"
        try:
            for attempt in range(MAX_RETRIES):
                try:
                    response = self.session.head(
                        url, 
                        timeout=10, 
                        allow_redirects=True
                    )
                    if response.status_code == 200:
                        return True, "OK"
                    elif response.status_code == 404:
                        return False, "HTTP 404 - Not Found"
                    elif response.status_code == 410:
                        return False, "HTTP 410 - Gone (Deleted)"
                    else:
                        return False, f"HTTP {response.status_code}"
                except requests.Timeout:
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(RETRY_DELAY)
                        continue
                    return False, "Connection Timeout"
                except requests.RequestException as e:
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(RETRY_DELAY)
                        continue
                    return False, f"Request Error: {str(e)[:50]}"
            return False, "Failed after retries"
        except Exception as e:
            return False, f"Unexpected error: {str(e)[:50]}"
    
    def check_feature_files(self, full_name: str) -> Tuple[bool, int, str]:
        """
        Check if repo contains .feature files using GitHub API
        Returns: (has_features, count, message)
        Retries on 403 (rate limit) errors
        """
        owner, repo = full_name.split("/", 1)
        
        try:
            # Get default branch with retry on 403
            repo_url = f"{GITHUB_API}/repos/{owner}/{repo}"
            for attempt in range(MAX_RETRIES):
                response = self.session.get(repo_url, timeout=10)
                
                if response.status_code == 403:
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(RETRY_DELAY * 2)  # Wait longer for rate limit
                        continue
                    return False, 0, "API error: 403 (rate limit)"
                elif response.status_code == 404:
                    return False, 0, "Repository not found via API"
                elif response.status_code != 200:
                    return False, 0, f"API error: {response.status_code}"
                break
            
            repo_data = response.json()
            default_branch = repo_data.get("default_branch", "main")
            
            # Get tree recursively with retry on 403
            tree_url = f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/{default_branch}"
            for attempt in range(MAX_RETRIES):
                response = self.session.get(
                    tree_url,
                    params={"recursive": "1"},
                    timeout=10
                )
                
                if response.status_code == 403:
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(RETRY_DELAY * 2)  # Wait longer for rate limit
                        continue
                    return False, 0, "Tree API error: 403 (rate limit)"
                elif response.status_code == 404:
                    return False, 0, "Branch not found"
                elif response.status_code != 200:
                    return False, 0, f"Tree API error: {response.status_code}"
                break
            
            tree_data = response.json()
            tree = tree_data.get("tree", [])
            
            # Count .feature files
            feature_count = sum(
                1 for node in tree 
                if node.get("path", "").endswith(".feature")
            )
            
            if feature_count > 0:
                return True, feature_count, f"{feature_count} .feature files found"
            else:
                return False, 0, "No .feature files found"
        
        except requests.Timeout:
            return False, 0, "API request timeout"
        except requests.RequestException as e:
            return False, 0, f"Request error: {str(e)[:50]}"
        except Exception as e:
            return False, 0, f"Error: {str(e)[:50]}"
    
    def validate_repo(self, full_name: str) -> Dict:
        """
        Validate a single repository
        Returns: validation result dictionary
        """
        # Check if already validated
        if full_name in self.validated_repos:
            return self.results.get(full_name, {})
        
        result = {
            "name": full_name,
            "github_url": f"{GITHUB_WEB}/{full_name}",
            "validated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        
        # Check accessibility
        is_accessible, accessibility_msg = self.is_repo_accessible(full_name)
        result["is_accessible"] = "true" if is_accessible else "false"
        result["accessibility_info"] = accessibility_msg
        
        if is_accessible:
            # Check for feature files
            has_features, feature_count, feature_msg = self.check_feature_files(full_name)
            result["has_features"] = "true" if has_features else "false"
            result["feature_count"] = str(feature_count)
            result["feature_info"] = feature_msg
            
            if has_features:
                self.stats["with_features"] += 1
            else:
                self.stats["without_features"] += 1
        else:
            result["has_features"] = "unknown"
            result["feature_count"] = "0"
            result["feature_info"] = f"Inaccessible: {accessibility_msg}"
            self.stats["inaccessible"] += 1
        
        self.results[full_name] = result
        self.validated_repos.add(full_name)
        self.stats["validated"] += 1
        
        return result
    
    def load_input_file(self, filepath: str) -> List[str]:
        """
        Load repositories from CSV or JSON file
        Returns: List of repo names (owner/repo format)
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            raise FileNotFoundError(f"Input file not found: {filepath}")
        
        repos = []
        
        if filepath.suffix.lower() == ".json":
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            # Handle different JSON structures
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and "name" in item:
                        repos.append(item["name"].strip('"'))
                    elif isinstance(item, str):
                        repos.append(item.strip('"'))
            elif isinstance(data, dict):
                if "repositories" in data:
                    for repo in data["repositories"]:
                        if isinstance(repo, dict):
                            repos.append(repo.get("name", "").strip('"'))
                        else:
                            repos.append(str(repo).strip('"'))
        
        elif filepath.suffix.lower() == ".csv":
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Try common column names
                    repo_name = row.get("name")
                    if not repo_name:
                        repo_name = row.get("repository")
                    if not repo_name and len(row) > 0:
                        repo_name = list(row.values())[1]  # Second column
                    
                    if repo_name:
                        repos.append(repo_name.strip('"'))
        else:
            raise ValueError(f"Unsupported file format: {filepath.suffix}")
        
        return repos
    
    def load_checkpoint(self) -> Optional[Dict]:
        """Load validation checkpoint if it exists"""
        if not Path(CHECKPOINT_FILE).exists():
            return None
        
        try:
            with open(CHECKPOINT_FILE, "r") as f:
                ckpt = json.load(f)
            return ckpt
        except Exception as e:
            print(f"⚠️  Could not load checkpoint: {e}")
            return None
    
    def save_checkpoint(self, processed: int, total: int):
        """Save validation progress checkpoint"""
        ckpt = {
            "processed": processed,
            "total": total,
            "timestamp": time.time(),
            "validated_repos": list(self.validated_repos),
        }
        with open(CHECKPOINT_FILE, "w") as f:
            json.dump(ckpt, f, indent=2)
    
    def load_existing_results(self):
        """Load existing validation results to avoid re-processing"""
        if Path(OUTPUT_CSV).exists():
            try:
                with open(OUTPUT_CSV, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        if row.get("name"):
                            self.results[row["name"]] = row
                            self.validated_repos.add(row["name"])
                print(f"✅ Loaded {len(self.validated_repos)} existing results from {OUTPUT_CSV}")
                return len(self.validated_repos)
            except Exception as e:
                print(f"⚠️  Could not load existing results: {e}")
        return 0
    
    def write_output(self, format: str = "csv", csv_filename: str = None, json_filename: str = None):
        """Save validation results to CSV and/or JSON with custom filenames"""
        if not self.results:
            print("⚠️  No results to save")
            return
        
        csv_file = csv_filename or OUTPUT_CSV
        json_file = json_filename or OUTPUT_JSON
        
        # Column order: sno, github_url, then others
        base_fieldnames = [
            "github_url",
            "name",
            "has_features",
            "feature_count",
            "feature_info",
            "is_accessible",
            "accessibility_info",
            "validated_at",
        ]
        
        # Save as CSV
        if format in ["csv", "both"]:
            try:
                with open(csv_file, "w", encoding="utf-8", newline="") as f:
                    # Write CSV with sno column
                    csv_writer = csv.writer(f)
                    # Write header with sno
                    csv_writer.writerow(["sno"] + base_fieldnames)
                    # Write data with serial numbers
                    for idx, row in enumerate(sorted(self.results.values(), key=lambda r: r["name"]), 1):
                        row_data = [str(idx)] + [row.get(field, "") for field in base_fieldnames]
                        csv_writer.writerow(row_data)
                print(f"✅ Saved {len(self.results)} results to {csv_file}")
            except Exception as e:
                print(f"❌ Failed to write CSV: {e}")
        
        # Save as JSON
        if format in ["json", "both"]:
            try:
                results_with_sno = []
                for idx, row in enumerate(sorted(self.results.values(), key=lambda r: r["name"]), 1):
                    row_copy = row.copy()
                    row_copy["sno"] = str(idx)
                    results_with_sno.append(row_copy)
                
                with open(json_file, "w", encoding="utf-8") as f:
                    json.dump(results_with_sno, f, indent=2, ensure_ascii=False)
                print(f"✅ Saved {len(self.results)} results to {json_file}")
            except Exception as e:
                print(f"❌ Failed to write JSON: {e}")
    
    def process_repositories(self, repos: List[str], resume: bool = True):
        """
        Process all repositories with progress bar
        """
        if not repos:
            print("❌ No repositories to process")
            return
        
        self.stats["total"] = len(repos)
        
        # Load existing results if resuming
        if resume:
            existing = self.load_existing_results()
            repos_to_process = [r for r in repos if r not in self.validated_repos]
        else:
            repos_to_process = repos
        
        if not repos_to_process:
            print(f"✅ All {len(repos)} repositories already validated!")
            return
        
        print(f"\n📊 Processing {len(repos_to_process)} repositories")
        print(f"   (Total in dataset: {len(repos)})\n")
        
        # Process with tqdm progress bar
        with tqdm(
            repos_to_process,
            desc="Validating",
            unit="repo",
            ncols=100,
            leave=True,
        ) as pbar:
            for idx, full_name in enumerate(pbar):
                clean_name = full_name.strip('"').strip()
                
                if not clean_name or "/" not in clean_name:
                    pbar.set_postfix({"status": "invalid format"})
                    continue
                
                # Validate repo
                result = self.validate_repo(clean_name)
                
                # Update progress bar with status
                status_icon = {
                    "true": "✓",
                    "false": "✗",
                    "unknown": "?",
                }.get(result.get("has_features"), "?")
                
                features = result.get("feature_count", "0")
                accessible = result.get("is_accessible", "false")
                
                pbar.set_postfix({
                    "features": features,
                    "accessible": accessible[0].upper(),
                    "status": status_icon,
                })
                
                # Save checkpoint every 25 repos
                if (idx + 1) % 25 == 0:
                    self.save_checkpoint(self.stats["validated"], self.stats["total"])
                
                # Rate limiting
                time.sleep(0.3)
        
        # Final checkpoint
        self.save_checkpoint(self.stats["total"], self.stats["total"])


def interactive_file_selection() -> Tuple[str, str, bool, str, str]:
    """
    Interactive CLI to get user input for file, output format, resume option, and output filenames
    Returns: (input_file, output_format, resume, csv_filename, json_filename)
    """
    print("\n" + "="*70)
    print("📋 INPUT FILE SELECTION")
    print("="*70)
    
    # Get input file
    while True:
        input_file = input("\n📂 Enter path to input file (CSV or JSON): ").strip()
        if not input_file:
            print("   ❌ File path cannot be empty. Try again.")
            continue
        
        input_path = Path(input_file)
        if not input_path.exists():
            print(f"   ❌ File not found: {input_file}. Try again.")
            continue
        
        if input_path.suffix.lower() not in [".csv", ".json"]:
            print(f"   ❌ Unsupported format: {input_path.suffix}. Use .csv or .json")
            continue
        
        print(f"   ✅ File found: {input_path.name}")
        break
    
    # Get output format
    print("\n📄 OUTPUT FORMAT")
    print("   1. CSV only")
    print("   2. JSON only")
    print("   3. Both CSV and JSON")
    
    while True:
        output_choice = input("\n   Select output format (1-3, default=1): ").strip() or "1"
        if output_choice in ["1", "2", "3"]:
            output_map = {"1": "csv", "2": "json", "3": "both"}
            output_format = output_map[output_choice]
            print(f"   ✅ Output format: {output_format}")
            break
        print("   ❌ Invalid choice. Enter 1, 2, or 3.")
    
    # Get output filenames
    csv_filename = OUTPUT_CSV
    json_filename = OUTPUT_JSON
    
    if output_format in ["csv", "both"]:
        csv_input = input(f"\n📄 CSV filename (default: {OUTPUT_CSV}): ").strip()
        if csv_input:
            csv_filename = csv_input if csv_input.endswith(".csv") else csv_input + ".csv"
            print(f"   ✅ CSV filename: {csv_filename}")
    
    if output_format in ["json", "both"]:
        json_input = input(f"📄 JSON filename (default: {OUTPUT_JSON}): ").strip()
        if json_input:
            json_filename = json_input if json_input.endswith(".json") else json_input + ".json"
            print(f"   ✅ JSON filename: {json_filename}")
    
    # Get resume option
    print("\n🔄 RESUME OPTION")
    while True:
        resume_choice = input("   Resume from checkpoint if available? (y/n, default=y): ").strip().lower() or "y"
        if resume_choice in ["y", "yes", "n", "no"]:
            resume = resume_choice in ["y", "yes"]
            print(f"   ✅ Resume: {resume}")
            break
        print("   ❌ Invalid choice. Enter y or n.")
    
    return str(input_path), output_format, resume, csv_filename, json_filename


def main():
    """Main entry point with interactive CLI"""
    
    # Validate GitHub token
    if not GITHUB_TOKEN:
        print("\n" + "="*70)
        print("❌ ERROR: GITHUB_TOKEN not set")
        print("="*70)
        print("\nTo set your GitHub token:")
        print("  export GITHUB_TOKEN='your_github_personal_access_token'")
        print("\nThen run this script again:")
        print("  python3 validate_repos_enhanced.py")
        sys.exit(1)
    
    # Initialize validator
    print("\n" + "="*70)
    print("🔍 SEART GitHub BDD Repository Validator v2.0")
    print("="*70)
    
    validator = GitHubValidator(GITHUB_TOKEN)
    
    # Validate GitHub connection
    print("\n📡 Checking GitHub API connection...")
    if not validator.validate_github_connection():
        sys.exit(1)
    
    # Get interactive input
    try:
        input_file, output_format, resume, csv_filename, json_filename = interactive_file_selection()
    except KeyboardInterrupt:
        print("\n\n❌ Cancelled by user")
        sys.exit(1)
    
    # Load input file
    print(f"\n📂 Loading repositories from: {input_file}")
    try:
        repos = validator.load_input_file(input_file)
        print(f"✅ Loaded {len(repos)} repositories")
    except Exception as e:
        print(f"❌ Error loading input file: {e}")
        sys.exit(1)
    
    # Confirm before processing
    print(f"\n⏳ Ready to validate {len(repos)} repositories")
    confirm = input("   Proceed? (y/n, default=y): ").strip().lower() or "y"
    if confirm not in ["y", "yes"]:
        print("❌ Cancelled by user")
        sys.exit(0)
    
    # Process repositories
    try:
        validator.process_repositories(repos, resume=resume)
    except KeyboardInterrupt:
        print("\n⚠️  Interrupted by user. Saving checkpoint...")
        validator.save_checkpoint(validator.stats["validated"], validator.stats["total"])
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error during validation: {e}")
        sys.exit(1)
    
    # Save results
    print("\n💾 Saving results...")
    validator.write_output(format=output_format, csv_filename=csv_filename, json_filename=json_filename)
    
    # Print statistics
    print("\n" + "="*70)
    print("📈 VALIDATION SUMMARY")
    print("="*70)
    print(f"Total repositories:        {validator.stats['total']}")
    print(f"Successfully validated:    {validator.stats['validated']}")
    print(f"  ✓ With .feature files:   {validator.stats['with_features']}")
    print(f"  ✗ Without .feature files: {validator.stats['without_features']}")
    print(f"  ? Inaccessible:          {validator.stats['inaccessible']}")
    print("="*70 + "\n")
    
    print("✅ Validation complete!")


if __name__ == "__main__":
    main()
