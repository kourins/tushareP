import os
import sys
import json
import subprocess
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent.parent  # /tushareP

def run():
    logging.info(">>> Starting Docker Project Deployment to Server <<<")
    
    config_path = PROJECT_ROOT / "shared_config" / "app_config.json"
    if not config_path.exists():
        logging.error(f"Config file not found: {config_path}")
        sys.exit(1)
        
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)
        
    # docker_deploy_target を設定から取得（なければ server の配信先から推測）
    deploy_target = config.get("docker_deploy_target")
    if not deploy_target:
        servers = config.get("dist_targets", {}).get("server", [])
        if servers:
            server_str = servers[0]
            # 例: kourins99@100.108.54.85:/home/kourins99/Desktop/project/yukizou/data
            if ":" in server_str:
                host_part, path_part = server_str.split(":", 1)
                # /home/kourins99/Desktop/project/yukizou/data -> /home/kourins99/Desktop/project
                project_base = Path(path_part).parent.parent
                # 推測した配置先: /home/kourins99/Desktop/project/tushareP
                deploy_target = f"{host_part}:{project_base}/tushareP"
            else:
                logging.error("Invalid server target format for guessing deploy path.")
                sys.exit(1)
        else:
            logging.error("No valid deployment target found in config.")
            sys.exit(1)
            
    logging.info(f"Deployment Target: {deploy_target}")
    
    # rsync の対象から除外するリスト
    excludes = [
        "venv",
        "env",
        ".git",
        "__pycache__",
        "*.pyc",
        ".DS_Store",
        ".ipynb_checkpoints",
        # データと設定は大容量だったり秘匿性があるため配布時は対象外にし、別途管理とする
        "shared_data",
        "node_modules",
        ".next",
        ".static"
    ]
    
    rsync_cmd = ["rsync", "-avz", "--delete"]
    for ex in excludes:
        rsync_cmd.extend(["--exclude", ex])
        
    rsync_cmd.extend([str(PROJECT_ROOT) + "/", deploy_target])
    
    logging.info("1. Synchronizing files to server via rsync...")
    try:
        subprocess.run(rsync_cmd, check=True)
        logging.info("  -> Rsync completed successfully.")
    except subprocess.CalledProcessError as e:
        logging.error(f"  -> Rsync failed: {e}")
        sys.exit(1)
        
    # SSH でコンテナのビルドと起動を実行
    host_part, dest_path = deploy_target.split(":", 1)
    ssh_cmd = [
        "ssh", host_part,
        f"mkdir -p {dest_path} && cd {dest_path} && docker compose build && docker compose up -d"
    ]
    
    logging.info("2. Building and starting Docker containers on server...")
    try:
        subprocess.run(ssh_cmd, check=True)
        logging.info("  -> Docker containers started successfully.")
    except subprocess.CalledProcessError as e:
        logging.error(f"  -> Docker deployment failed: {e}")
        sys.exit(1)
        
    logging.info(">>> Docker Project Deployment Completed <<<")

if __name__ == "__main__":
    run()
