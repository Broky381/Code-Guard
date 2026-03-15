# github_scanner.py
import os
import tempfile
import shutil
import stat
import errno
from git import Repo
from scanner import scan_directory
# ---


def handle_remove_readonly(func, path, exc):
    """
    Error handler for shutil.rmtree that attempts to change permissions
    and re-delete on errors.
    """
    excvalue = exc[1]
    if (func in (os.rmdir, os.remove, os.unlink) and
            excvalue.errno == errno.EACCES):
        os.chmod(path, stat.S_IRWXU | stat.S_IRWXG | stat.S_IRWXO)  # 0777
        func(path)
    else:
        raise
# ---


def clone_and_scan(repo_url, regex_rules, ast_rules, language_filter=None):
    """
    Clones a repository, scans it, and then cleans up the temporary directory.
    """
    temp_dir = tempfile.mkdtemp(prefix="codeguard_clone_")
    try:
        print(f"Cloning {repo_url} to {temp_dir}...")
        Repo.clone_from(repo_url, temp_dir)
        print("Clone successful. Scanning directory...")
        # Pass both rule sets to the scanner
        scan_results = scan_directory(
            temp_dir, regex_rules, ast_rules, language_filter=language_filter
        )
        
        print("Scan complete.")
        return scan_results

    except Exception as e:
        print(f"An error occurred during clone or scan: {e}")
        # Check if the error is due to the git command not being found
        if (
            "git" in str(e).lower()
            and ("not found" in str(e).lower() or "is not recognized" in str(e).lower())
        ):
            error_message = (
                "Error: Git command not found. Please ensure Git is installed"
                " and in your system's PATH."
            )
            print(error_message)
            return {"results": [], "scanned_content": {"error": error_message}}
        return {"results": [], "scanned_content": {"error": str(e)}}
    finally:
        # Ensure the temporary directory is always cleaned up
        if os.path.exists(temp_dir):
            print(f"Cleaning up temporary directory: {temp_dir}")
            shutil.rmtree(temp_dir, onerror=handle_remove_readonly)
# ---