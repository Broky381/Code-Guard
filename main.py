# main.py
from scanner import load_rules, scan_project, scan_directory, load_config, calculate_risk_score, get_safe_files, build_scan_summary
import sys
import os

#-----------------------------------------------------------------------------------------------------------------------------------------------------

SEVERITY_LEVELS = {"Low": 1, "Medium": 2, "High": 3}

def main():
    if len(sys.argv) != 2:
        print("ใช้: python main.py [path_to_code_file_or_directory]")
        sys.exit(1)

    path_arg = sys.argv[1]
    if not os.path.exists(path_arg):
        print(f"Error: Path not found: {path_arg}")
        sys.exit(1)

    # Load config and rules
    config = load_config(path_arg)
    regex_rules, ast_rules = load_rules()

    scan_data = None
    if os.path.isdir(path_arg):
        print(f"Scanning directory: {path_arg}")
        scan_data = scan_directory(path_arg, regex_rules, ast_rules)
    elif os.path.isfile(path_arg):
        print(f"Scanning file and its imports: {path_arg}")
        scan_data = scan_project(path_arg, regex_rules, ast_rules)
    
    results = scan_data.get("results", [])
    scanned_content = scan_data.get("scanned_content", {})
    scan_data["security_score"] = calculate_risk_score(results)
    scan_data["safe_files"] = get_safe_files(scanned_content, results)
    scan_data["summary"] = build_scan_summary(results)

    if not results:
        print("\n✅ ไม่พบช่องโหว่ที่รู้จัก")
        sys.exit(0)

    print("\n[!] พบความเสี่ยง:")
    #-----------------------------------------------------------------------------------------------------------------------------------------------------
    results.sort(key=lambda x: (x['file_path'], x['line']))
    
    current_file = None
    max_severity_found = 0
    for r in results:
        if r['file_path'] != current_file:
            current_file = r['file_path']
            print(f"\n--- ไฟล์: {current_file} ---")
        
        severity = r.get('severity', 'Unknown')
        severity_level = SEVERITY_LEVELS.get(severity, 0)
        if severity_level > max_severity_found:
            max_severity_found = severity_level

        print(f"[Line {r['line']}] ({r.get('id', 'N/A')}/{severity}) {r['issue']}: {r['content']}")

    print(f"\nSecurity Score: {scan_data['security_score']}/100")
 #-----------------------------------------------------------------------------------------------------------------------------------------------------
    threshold_str = config.get('severity_threshold', 'High')
    threshold_level = SEVERITY_LEVELS.get(threshold_str, 3)

    print(f"\nScan complete. Highest severity found: {max_severity_found}. Threshold: {threshold_level}.")

    if max_severity_found >= threshold_level:
        print("Exiting with status 1 (issues found meeting or exceeding threshold).")
        sys.exit(1)
    else:
        print("Exiting with status 0 (no issues met threshold).")
        sys.exit(0)

if __name__ == "__main__":
    main()

#-----------------------------------------------------------------------------------------------------------------------------------------------------