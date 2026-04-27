import ollama
import re

class CodingAgent:
    def __init__(self, model='qwen2.5-coder:3b'):
        self.model = model
        self.history = []
        self.system_prompt_base = """
        You are an expert software engineer. 
        You are in a chat session with a user to design and build an application.
        """
        
        self.code_gen_rules = """
        CRITICAL RULES FOR CODE GENERATION:
        1. For EVERY file you create, you MUST start with the exact line 'FILE: path/to/file.ext' 
           immediately followed by the code in a triple-backtick block.
        2. Example:
           FILE: main.py
           ```python
           print("hello")
           ```
        3. Provide all necessary files.
        4. Do not include ANY other conversational text when outputting code.
        """

    def chat(self, user_input, is_generation=False):
        """Standard chat interaction."""
        if not self.history:
            system_msg = self.system_prompt_base
            if is_generation:
                system_msg += self.code_gen_rules
            self.history.append({"role": "system", "content": system_msg})
        
        self.history.append({"role": "user", "content": user_input})
        
        response = ollama.chat(
            model=self.model,
            messages=self.history
        )
        
        assistant_msg = response['message']
        self.history.append(assistant_msg)
        
        return assistant_msg['content']

    def preview_response(self, user_input):
        """Preview generated code before writing to files"""
        response = self.chat(user_input, is_generation=True)
        files = self._parse_response(response)
        if not files:
            files = self._parse_response_flexible(response)
        return files

    def generate(self, prompt):
        """One-shot generation (legacy/standalone)."""
        system_prompt = self.system_prompt_base + self.code_gen_rules
        
        response = ollama.generate(
            model=self.model,
            system=system_prompt,
            prompt=prompt
        )
        
        raw_response = response['response']
        parsed_files = self._parse_response(raw_response)
        
        if not parsed_files:
            # Fallback parsing for more flexible format
            parsed_files = self._parse_response_flexible(raw_response)
            
        return parsed_files

    def _parse_response(self, text):
        files = {}
        
        # 1. Find all triple-backtick blocks
        # This matches ```[lang]\n[content]\n```
        block_pattern = r"```[a-z]*\n(.*?)\n```"
        blocks = re.finditer(block_pattern, text, re.DOTALL)
        
        for match in blocks:
            full_block_content = match.group(1)
            
            # 2. For each block, find the filename
            # Look for FILE: marker outside preceding the block
            # or FILE: marker as the first line inside the block
            
            # Case A: FILE: marker in the first 2 lines of the block (common for qwen)
            filename_match = re.search(r"(?:#|//|--|/\*|^)\s*FILE:\s*([^\n\*]+)", full_block_content, re.IGNORECASE | re.MULTILINE)
            
            if not filename_match:
                # Case B: Look in the text immediately BEFORE this block
                start_index = match.start()
                preceding_text = text[max(0, start_index-100):start_index]
                filename_match = re.search(r"FILE:\s*([^\n]+)", preceding_text, re.IGNORECASE)
                
            if filename_match:
                filename = filename_match.group(1).strip()
                # Remove the filename line from the content if it was inside
                clean_content = re.sub(r"(?:#|//|--|/\*|^)\s*FILE:\s*[^\n]+\n?", "", full_block_content, flags=re.IGNORECASE | re.MULTILINE).strip()
                files[filename] = clean_content
                
        return files
    
    def _parse_response_flexible(self, text):
        # Already improved _parse_response is more robust, keeping this as simple fallback
        return self._parse_response(text)
