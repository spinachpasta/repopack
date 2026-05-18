#!/usr/bin/env python3
import os
import argparse
import fnmatch
from pathlib import Path

# Built-in defaults for directories, artifacts, and binaries to always ignore
DEFAULT_IGNORE_PATTERNS = [
    ".git", ".svn", ".hg", "node_modules", "venv", ".venv", "env",
    "__pycache__", ".pytest_cache", ".mypy_cache", "coverage", ".tox",
    ".idea", ".vscode", "build", "dist", "target", "out",
    "*.pyc", "*.pyo", "*.pyd", "*.class", "*.jar", "*.war",
    "*.zip", "*.tar", "*.gz", "*.rar", "*.7z",
    "*.exe", "*.dll", "*.so", "*.dylib",
    "*.png", "*.jpg", "*.jpeg", "*.gif", "*.bmp", "*.ico", "*.svg", "*.webp",
    "*.mp3", "*.mp4", "*.avi", "*.mov", "*.wav",
    "*.db", "*.sqlite", "*.sqlite3",
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "*.min.js", "*.min.css"
]

def load_ignore_patterns(root_dir):
    """Loads patterns from .gitignore and combines them with defaults."""
    patterns = set(DEFAULT_IGNORE_PATTERNS)
    
    ignore_files = ['.gitignore', '.llmignore']
    for ignore_file in ignore_files:
        path = Path(root_dir) / ignore_file
        if path.is_file():
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        # Simplify gitignore patterns for standard fnmatch
                        if line.startswith('/'):
                            line = line[1:]
                        if line.endswith('/'):
                            line = line[:-1]
                        patterns.add(line)
    return list(patterns)

def should_ignore(path, root_dir, ignore_patterns):
    """Determines if a path matches any of the ignore patterns."""
    rel_path = os.path.relpath(path, root_dir)
    parts = rel_path.split(os.sep)
    
    # Check each directory part against patterns (e.g., matching 'node_modules')
    for part in parts:
        for pattern in ignore_patterns:
            if fnmatch.fnmatch(part, pattern):
                return True
                
    # Check the full relative path (e.g., matching '*.pyc')
    for pattern in ignore_patterns:
        if fnmatch.fnmatch(rel_path, pattern):
            return True
            
    return False

def is_binary_file(filepath):
    """Detect if a file is binary by reading its first 1024 bytes."""
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
            if b'\0' in chunk:
                return True
    except Exception:
        return True # If it can't be read, treat it as binary/unusable
    return False

def generate_tree(current_dir, root_dir, ignore_patterns, prefix=""):
    """Recursively generates a text-based directory tree."""
    tree_str = ""
    try:
        entries = sorted(os.listdir(current_dir))
    except PermissionError:
        return ""

    valid_entries = []
    for entry in entries:
        full_path = os.path.join(current_dir, entry)
        if not should_ignore(full_path, root_dir, ignore_patterns):
            valid_entries.append((entry, full_path))

    for i, (entry, full_path) in enumerate(valid_entries):
        is_last = (i == len(valid_entries) - 1)
        connector = "└── " if is_last else "├── "
        
        tree_str += f"{prefix}{connector}{entry}\n"
        
        if os.path.isdir(full_path):
            extension_prefix = "    " if is_last else "│   "
            tree_str += generate_tree(full_path, root_dir, ignore_patterns, prefix + extension_prefix)
            
    return tree_str

def collect_files(root_dir, ignore_patterns):
    """Walks the directory and returns a sorted list of all valid file paths."""
    file_paths = []
    for root, dirs, files in os.walk(root_dir):
        # Mutate dirs in-place to prevent os.walk from descending into ignored directories
        dirs[:] = [d for d in dirs if not should_ignore(os.path.join(root, d), root_dir, ignore_patterns)]
        
        for file in files:
            full_path = os.path.join(root, file)
            if not should_ignore(full_path, root_dir, ignore_patterns):
                if not is_binary_file(full_path):
                    file_paths.append(full_path)
    return sorted(file_paths)

def get_language(filename):
    """Infers markdown codeblock language from the file extension."""
    ext = os.path.splitext(filename)[1].lower()
    ext_map = {
        '.py': 'python', '.js': 'javascript', '.ts': 'typescript', '.html': 'html',
        '.css': 'css', '.json': 'json', '.md': 'markdown', '.sh': 'bash',
        '.yml': 'yaml', '.yaml': 'yaml', '.rs': 'rust', '.go': 'go',
        '.cpp': 'cpp', '.c': 'c', '.h': 'c', '.java': 'java', '.tsx': 'tsx',
        '.jsx': 'jsx', '.rb': 'ruby', '.php': 'php', '.sql': 'sql'
    }
    return ext_map.get(ext, '')

def main():
    parser = argparse.ArgumentParser(description="Pack a codebase into a single text file for LLM context.")
    parser.add_argument("directory", nargs="?", default=".", help="The directory to pack (defaults to current dir)")
    parser.add_argument("-o", "--output", default="codebase_pack.txt", help="Output file name (default: codebase_pack.txt)")
    parser.add_argument("-m", "--max-size", type=int, default=500_000, help="Max file size in bytes to include (default: 500KB)")
    
    args = parser.parse_args()
    
    root_dir = os.path.abspath(args.directory)
    if not os.path.isdir(root_dir):
        print(f"Error: Directory '{root_dir}' does not exist.")
        return

    output_abs_path = os.path.abspath(args.output)
    ignore_patterns = load_ignore_patterns(root_dir)
    
    output_lines = []
    output_lines.append(f"# Codebase Snapshot: {os.path.basename(root_dir)}\n")
    
    # 1. Generate Directory Tree
    output_lines.append("## Directory Structure\n")
    output_lines.append("```text")
    output_lines.append(f"{os.path.basename(root_dir)}/")
    output_lines.append(generate_tree(root_dir, root_dir, ignore_patterns).rstrip())
    output_lines.append("```\n")
    
    # 2. Append File Contents
    output_lines.append("## File Contents\n")
    files = collect_files(root_dir, ignore_patterns)
    
    packed_count = 0
    for file_path in files:
        # Prevent the script from packing its own output file in an infinite loop
        if file_path == output_abs_path:
            continue
            
        rel_path = os.path.relpath(file_path, root_dir)
        output_lines.append(f"### File: `{rel_path}`")
        output_lines.append(f"```{get_language(rel_path)}")
        
        try:
            if os.path.getsize(file_path) > args.max_size:
                output_lines.append(f"// File excluded: Exceeds {args.max_size / 1000}KB limit.")
            else:
                with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                    content = f.read()
                    output_lines.append(content)
                    if not content.endswith('\n'):
                        output_lines.append("")
                packed_count += 1
        except Exception as e:
            output_lines.append(f"// Error reading file: {str(e)}")
            
        output_lines.append("```\n")
        
    # 3. Write to Output
    final_output = "\n".join(output_lines)
    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(final_output)
        
    print(f"✅ Success! Packed {packed_count} files into '{args.output}'")

if __name__ == "__main__":
    main()
