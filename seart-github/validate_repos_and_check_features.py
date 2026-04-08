#!/usr/bin/env python3
"""
Validate SEART GitHub BDD repos and check for .feature files

Tasks:
1. Read CSV of repos (from SEART - cucumber keyword search)
2. For each repo, construct full GitHub URL
3. Validate URL is accessible (HTTP 200)
4. Check if repo contains .feature files using GitHub API
5. Generate validation report
"""

import os
import csv
import requests
import json
import time
from typing import List, Dict, Tuple, Optional
from urllib.parse import urljoin

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
API = "https://api.github.com"
INPUT_CSV = "seart-bdd-results.csv"
OUTPUT_CSV = "seart-bdd-validation-results.csv"
CHECKPOINT_FILE = ".validation_checkpoint.json"

def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "-", *a, flush=True)

def headers():
    if not GITHUB_TOKEN:
        raise SystemExit("ERROR: set GITHUB_TOKEN env var")
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "seart-bdd-validator/1.0",
    }

def is_repo_accessible(full_name: str) -> Tuple[bool, Optional[str]]:
    """
    Check if GitHub repo URL is accessible and returns repository URL
    Returns: (is_accessible, repo_url)
    """
    url = f"https://github.com/{full_name}"
    try:
        r = requests.head(url, timeout=10, allow_redirects=True)
        if r.status_code == 200:
            return True, url
        else:
            return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)

def check_feature_files(full_name: str) -> Tuple[bool, int, Optional[str]]:
    """
    Check if repo contains .feature files using GitHub API
    Returns: (has_features, count, error_msg)
    """
    owner, repo = full_name.split("/", 1)
    
    try:
        # Get default branch
        branch_url = f"{API}/repos/{owner}/{repo}"
        r = requests.get(branch_url, headers=headers(), timeout=10)
        if r.status_code != 200:
            return False, 0, f"Repo API error: {r.status_code}"
        
        repo_data = r.json()
        default_branch = repo_data.get("default_branch", "main")
        
        # Get tree recursively
        tree_url = f"{API}/repos/{owner}/{repo}/git/trees/{default_branch}"
        r = requests.get(tree_url, headers=headers(), params={"recursive": "1"}, timeout=10)
        if r.status_code != 200:
            return False, 0, f"Tree API error: {r.status_code}"
        
        tree_data = r.json()
        tree = tree_data.get("tree", [])
        
        # Count .feature files
        feature_count = sum(1 for node in tree if node.get("path", "").endswith(".feature"))
        
        if feature_count > 0:
            return True, feature_count, None
        else:
            return False, 0, "No .feature files found"
    
    except Exception as e:
        return False, 0, str(e)

def load_checkpoint() -> Optional[Dict]:
    """Load validation checkpoint"""
    if not os.path.exists(CHECKPOINT_FILE):
        return None
    try:
        with open(CHECKPOINT_FILE, "r") as f:
            ckpt = json.load(f)
        age_min = (time.time() - ckpt["timestamp"]) / 60
        log(f"Found checkpoint: {ckpt['processed']} repos processed {age_min:.1f} min ago")
        return ckpt
    except Exception as e:
        log(f"Checkpoint load failed: {e}")
        return None

def save_checkpoint(processed: int, total: int) -> None:
    """Save validation checkpoint"""
    ckpt = {
        "processed": processed,
        "total": total,
        "timestamp": time.time(),
    }
    with open(CHECKPOINT_FILE, "w") as f:
        json.dump(ckpt, f, indent=2)

def load_existing_results() -> Dict[str, Dict]:
    """Load already validated repos to avoid re-checking"""
    if not os.path.exists(OUTPUT_CSV):
        return {}
    
    results = {}
    try:
        with open(OUTPUT_CSV, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("name"):
                    results[row["name"]] = row
        log(f"Loaded {len(results)} existing validation results")
    except Exception as e:
        log(f"Failed to load existing results: {e}")
    
    return results

def read_input_csv() -> List[Dict]:
    """Read input CSV and extract repos"""
    repos = []
    try:
        with open(INPUT_CSV, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("name"):
                    repos.append(row)
        log(f"Loaded {len(repos)} repos from {INPUT_CSV}")
    except Exception as e:
        raise SystemExit(f"Failed to read {INPUT_CSV}: {e}")
    
    return repos

def write_output_csv(results: Dict[str, Dict]) -> None:
    """Write validation results to CSV"""
    if not results:
        log("No results to write")
        return
    
    # Get all unique field names
    fieldnames = set()
    for row in results.values():
        fieldnames.update(row.keys())
    fieldnames = sorted(list(fieldnames))
    
    try:
        with open(OUTPUT_CSV, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in results.values():
                writer.writerow(row)
        log(f"Wrote {len(results)} results to {OUTPUT_CSV}")
    except Exception as e:
        log(f"Failed to write output: {e}")

def main():
    if not GITHUB_TOKEN:
        raise SystemExit("ERROR: export GITHUB_TOKEN=...")
    
    log("Starting SEART BDD repos validation")
    log("Task: Validate URLs and check for .feature files")
    
    # Read input
    repos = read_input_csv()
    
    # Load existing results to resume
    results = load_existing_results()
    
    # Load checkpoint
    ckpt = load_checkpoint()
    start_idx = ckpt["processed"] if ckpt else 0
    
    log(f"Processing {len(repos)} repos (resuming from index {start_idx})")
    
    validated = 0
    has_features = 0
    no_features = 0
    inaccessible = 0
    
    for idx, repo_row in enumerate(repos):
        if idx < start_idx:
            continue
        
        full_name = repo_row.get("name", "").strip('"')
        if not full_name:
            continue
        
        # Check if already validated
        if full_name in results:
            res = results[full_name]
            log(f"[{idx+1}/{len(repos)}] CACHED {full_name}: accessible={res.get('is_accessible')}, features={res.get('feature_count')}")
            validated += 1
            if res.get("has_features") == "true":
                has_features += 1
            elif res.get("has_features") == "false" and res.get("is_accessible") == "true":
                no_features += 1
            continue
        
        # 1. Check if URL is accessible
        is_accessible, url_or_error = is_repo_accessible(full_name)
        
        result_row = {
            "name": full_name,
            "github_url": f"https://github.com/{full_name}",
            "is_accessible": "true" if is_accessible else "false",
            "accessibility_info": url_or_error if url_or_error else "OK",
            "validated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        
        if is_accessible:
            # 2. Check for .feature files
            has_features_flag, feature_count, feature_error = check_feature_files(full_name)
            result_row["has_features"] = "true" if has_features_flag else "false"
            result_row["feature_count"] = str(feature_count)
            result_row["feature_info"] = feature_error if feature_error else f"{feature_count} .feature files found"
            
            status = "✓ HAS FEATURES" if has_features_flag else "✗ NO FEATURES"
            log(f"[{idx+1}/{len(repos)}] {status:20} {full_name} ({feature_count} .feature files)")
            
            if has_features_flag:
                has_features += 1
            else:
                no_features += 1
        else:
            result_row["has_features"] = "unknown"
            result_row["feature_count"] = "0"
            result_row["feature_info"] = f"Repo not accessible: {url_or_error}"
            
            log(f"[{idx+1}/{len(repos)}] ✗ INACCESSIBLE {full_name} ({url_or_error})")
            inaccessible += 1
        
        results[full_name] = result_row
        validated += 1
        
        # Save progress periodically
        if validated % 10 == 0:
            save_checkpoint(idx + 1, len(repos))
            write_output_csv(results)
            log(f"Progress: {validated} validated, {has_features} with features, {inaccessible} inaccessible")
        
        # Rate limiting
        time.sleep(0.5)
    
    # Final save
    save_checkpoint(len(repos), len(repos))
    write_output_csv(results)
    
    log("=" * 60)
    log(f"VALIDATION COMPLETE")
    log(f"Total repos: {len(repos)}")
    log(f"Validated: {validated}")
    log(f"With .feature files: {has_features}")
    log(f"Without .feature files: {no_features}")
    log(f"Inaccessible: {inaccessible}")
    log(f"Results saved to: {OUTPUT_CSV}")
    log("=" * 60)

if __name__ == "__main__":
    main()
