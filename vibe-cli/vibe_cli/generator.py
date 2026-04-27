import os
from rich.console import Console

console = Console()

class CodeGenerator:
    def __init__(self, output_dir='.'):
        self.output_dir = output_dir

    def write_files(self, files):
        for file_path, content in files.items():
            full_path = os.path.join(self.output_dir, file_path)
            
            # Create directories if they don't exist
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            try:
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                console.print(f"  [green]Created:[/green] {file_path}")
            except Exception as e:
                console.print(f"  [red]Failed to create {file_path}:[/red] {str(e)}")
