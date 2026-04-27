import os
import shutil
import logging
import subprocess
import sys
from pathlib import Path
import json

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent

# 配信元のファイル (デフォルト設定)
DEFAULT_FILES = ["analysis.duckdb", "db_dictionary.json"]

def run():
    target_mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    logging.info(f">>> Starting Distribution Process (Target: {target_mode}) <<<")
    
    config_path = PROJECT_ROOT.parent / "shared_config" / "app_config.json"
    dist_config = {}
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            dist_config = json.load(f)
            
    # 配布対象ファイルの取得
    file_names = dist_config.get("dist_target_files", DEFAULT_FILES)
    if not file_names:
        file_names = DEFAULT_FILES
    
    data_dir = PROJECT_ROOT.parent / "shared_data"
    files_to_distribute = [data_dir / f for f in file_names]
    
    target_strs = []
    dist_targets = dist_config.get("dist_targets", {})
    
    if target_mode in ("local", "all"):
        target_strs.extend(dist_targets.get("local", []))
        
    if target_mode in ("server", "all"):
        target_strs.extend(dist_targets.get("server", []))
        
    # フォールバック (以前の定義がある場合に対応)
    if "dist_target_paths" in dist_config and not target_strs:
        target_strs = dist_config.get("dist_target_paths", [])
        
    if not target_strs:
        logging.warning(f"No destinations configured for target '{target_mode}'. Skipping distribution.")
        return
    
    for target_str in target_strs:
        target_str = target_str.strip()
        logging.info(f"Target distribution: {target_str}")
        
        # SCP宛先かどうかの判定 (文字列に ':' が含まれている簡単なチェック)
        is_scp = ":" in target_str
        
        if not is_scp:
            # ローカルへのコピー処理
            target_dir = Path(target_str)
            target_dir.mkdir(parents=True, exist_ok=True)
            
            for file_path in files_to_distribute:
                if file_path.exists():
                    dest_path = target_dir / file_path.name
                    try:
                        shutil.copy2(file_path, dest_path)
                        logging.info(f"  Copied (Local): {file_path.name} -> {dest_path}")
                    except Exception as e:
                        logging.error(f"  Failed to copy {file_path.name}: {e}")
                else:
                    logging.warning(f"  Source file not found: {file_path}")
        else:
            # SCP転送処理
            # 宛先パスの整形（末尾に / が無ければ付与しておくことでディレクトリ指定として扱う）
            dest_prefix = target_str if target_str.endswith("/") else f"{target_str}/"
            
            for file_path in files_to_distribute:
                if file_path.exists():
                    try:
                        cmd = ["scp", str(file_path), dest_prefix]
                        logging.info(f"  Starting SCP: {file_path.name} -> {dest_prefix}")
                        
                        # SCP実行
                        result = subprocess.run(cmd, capture_output=True, text=True)
                        
                        if result.returncode == 0:
                            logging.info(f"  Success (SCP): {file_path.name}")
                        else:
                            logging.error(f"  Failed (SCP) {file_path.name}: {result.stderr.strip()}")
                    except Exception as e:
                        logging.error(f"  Error during SCP {file_path.name}: {e}")
                else:
                    logging.warning(f"  Source file not found: {file_path}")
                
    logging.info(">>> Distribution Process Completed <<<")

if __name__ == "__main__":
    run()
