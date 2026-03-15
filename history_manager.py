# history_manager.py
import os
import json
from datetime import datetime
import sys
#-----------------------------------------------------------------------------------------------------------------------------------------------------
# Determine the base path for data storage, works for dev and for PyInstaller
if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

HISTORY_DIR = os.path.join(application_path, 'history')

def setup_history():
    """Create the history directory if it doesn't exist."""
    if not os.path.exists(HISTORY_DIR):
        os.makedirs(HISTORY_DIR)
#-----------------------------------------------------------------------------------------------------------------------------------------------------
def save_scan(project_name, scan_data, scan_function_name, scan_args, scan_kwargs, scan_id_to_overwrite=None):
    """
    Saves a scan result. Overwrites if scan_id_to_overwrite is provided, otherwise creates a new file.
    """
    setup_history()
    now = datetime.now()

    # Update metadata to the current scan time, including kwargs
    scan_data['_metadata'] = {
        'project_name': project_name,
        'timestamp_iso': now.isoformat(),
        'scan_function_name': scan_function_name,
        'scan_args': scan_args,
        'scan_kwargs': scan_kwargs
    }

    if scan_id_to_overwrite:
        filename = scan_id_to_overwrite
    else:
        timestamp_str = now.strftime("%Y%m%d_%H%M%S")
        safe_project_name = "".join(c for c in project_name if c.isalnum() or c in (' ', '_')).rstrip()
        filename = f"{safe_project_name}_{timestamp_str}.json"
    
    filepath = os.path.join(HISTORY_DIR, filename)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(scan_data, f, indent=4)
    return filepath
#-----------------------------------------------------------------------------------------------------------------------------------------------------
def list_scans():
    """
    Lists all available scans, reading metadata from JSON files for robustness.
    """
    setup_history()
    scans = []
    for filename in sorted(os.listdir(HISTORY_DIR), reverse=True):
        if not filename.endswith('.json'):
            continue

        filepath = os.path.join(HISTORY_DIR, filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            metadata = data.get('_metadata')
            if metadata and 'project_name' in metadata and 'timestamp_iso' in metadata:
                project_name = metadata['project_name']
                scan_time = datetime.fromisoformat(metadata['timestamp_iso']).strftime("%Y-%m-%d %H:%M:%S")
            else:
                raise ValueError("Metadata not found, falling back to filename parsing.")

        except (json.JSONDecodeError, ValueError, KeyError):
            try:
                parts = filename.replace('.json', '').split('_')
                project_name = " ".join(parts[:-1]) if len(parts) > 1 else parts[0]
                timestamp_str = parts[-1]
                scan_time = datetime.strptime(timestamp_str, "%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
            except (IndexError, ValueError):
                project_name = filename.replace('.json', '')
                scan_time = "Unknown date"

        scans.append({
            "id": filename,
            "project_name": project_name,
            "timestamp": scan_time
        })
    return scans
#-----------------------------------------------------------------------------------------------------------------------------------------------------
def load_scan(scan_id):
    """
    Loads a specific scan result from a JSON file.
    """
    setup_history()
    filepath = os.path.join(HISTORY_DIR, scan_id)
    if not os.path.exists(filepath):
        return None
    with open(filepath, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return None
#-----------------------------------------------------------------------------------------------------------------------------------------------------
def delete_scan(scan_id):
    """
    Deletes a specific scan result file.
    """
    setup_history()
    filepath = os.path.join(HISTORY_DIR, scan_id)
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            return True
        return False
    except OSError as e:
        print(f"Error deleting scan file {scan_id}: {e}")
        return False
#-----------------------------------------------------------------------------------------------------------------------------------------------------