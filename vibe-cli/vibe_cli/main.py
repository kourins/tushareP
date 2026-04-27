import click
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.markdown import Markdown
from .agent import CodingAgent
from .generator import CodeGenerator

console = Console()

@click.group()
def cli():
    """vibe-cli: Create applications with local LLMs via Ollama."""
    pass

@cli.command()
@click.option('--model', default='qwen2.5-coder:3b', help='Ollama model to use')
@click.option('--output-dir', default='.', help='Directory to generate code in')
def chat(model, output_dir):
    """Start an interactive chat session to design and build your app."""
    agent = CodingAgent(model=model)
    generator = CodeGenerator(output_dir=output_dir)
    
    console.print(Panel("[bold green]Vibe Chat Mode[/bold green]\nType your requirements. Type [bold cyan]'create'[/bold cyan] to generate files, or [bold red]'exit'[/bold red] to quit.", title="Welcome"))

    while True:
        user_input = Prompt.ask("\n[bold blue]You[/bold blue]")
        
        if user_input.lower() in ['exit', 'quit']:
            break
            
        if user_input.lower() == 'create':
            console.print("[bold yellow]Generating files based on our conversation...[/bold yellow]")
            # We send a special trigger to the agent to output the final code
            response = agent.chat("Perfect. Now, please generate the full source code for the application we discussed, following the FILE: rules.", is_generation=True)
            files = agent._parse_response(response)
            if not files:
                 files = agent._parse_response_flexible(response)
            
            if files:
                generator.write_files(files)
                console.print(f"\n[bold green]Success![/bold green] Generated {len(files)} files.")
            else:
                console.print("[bold red]Error:[/bold red] Could not parse any files from the response.")
                console.print(Panel(Markdown(response), title="Agent Response"))
            continue

        with console.status("[bold yellow]Vibe is thinking...[/bold yellow]"):
            response = agent.chat(user_input)
        
        console.print(f"\n[bold magenta]Vibe[/bold magenta]:")
        console.print(Markdown(response))

@cli.command()
@click.argument('prompt')
@click.option('--model', default='qwen2.5-coder:3b', help='Ollama model to use')
@click.option('--output-dir', default='.', help='Directory to generate code in')
def create(prompt, model, output_dir):
    """Create a new application based on the given prompt."""
    console.print(f"[bold green]Vibe Check:[/bold green] Creating app with model '[cyan]{model}[/cyan]'...")
    
    agent = CodingAgent(model=model)
    generator = CodeGenerator(output_dir=output_dir)
    try:
        with console.status("[bold yellow]Generating code...[/bold yellow]"):
            files = agent.generate(prompt)
        
        if files:
            console.print(f"\n[bold green]Success![/bold green] Generated {len(files)} files.")
            generator.write_files(files)
        else:
            console.print("[bold red]Error:[/bold red] No files generated. Check the prompt or model.")
            
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")

@cli.command()
@click.option('--model', default='qwen2.5-coder:3b', help='Ollama model to use')
@click.option('--output-dir', default='.', help='Directory to generate code in')
def refine(model, output_dir):
    """Interactively refine an existing application."""
    agent = CodingAgent(model=model)
    generator = CodeGenerator(output_dir=output_dir)
    
    console.print(Panel("[bold green]Vibe Refine Mode[/bold green]\n"
                       "Type your refinement requests. Type [bold cyan]'preview'[/bold cyan] to see changes, "
                       "[bold cyan]'apply'[/bold cyan] to save, or [bold red]'exit'[/bold red] to quit.", 
                       title="Refine Mode"))
    
    while True:
        user_input = Prompt.ask("\n[bold blue]Refinement Request[/bold blue]")
        
        if user_input.lower() in ['exit', 'quit']:
            break
            
        if user_input.lower() == 'preview':
            files = agent.preview_response("Show me the updated code with all changes we've discussed")
            console.print(Panel("\n".join(files.keys()), title="Files to be updated"))
            continue
            
        if user_input.lower() == 'apply':
            files = agent.preview_response("Generate all files with our latest changes")
            if files:
                generator.write_files(files)
                console.print(f"\n[bold green]Applied changes to {len(files)} files.[/bold green]")
            else:
                console.print("[bold red]Error:[/bold red] No changes to apply")
            continue
            
        with console.status("[bold yellow]Processing refinement...[/bold yellow]"):
            response = agent.chat(user_input)
        
        console.print(f"\n[bold magenta]Vibe[/bold magenta]:")
        console.print(Markdown(response))

if __name__ == '__main__':
    cli()
