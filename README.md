# TransLang — Programming Language Translator System

A complete 5-stage **Compiler & Multi-Target Programming Language Translator** built in pure Python (zero external dependencies) with an interactive **Web UI IDE**, **CLI**, **REPL**, **Three-Address Code (TAC) Optimizer & Virtual Machine**, and **VS Code one-click Run/Debug support**.

## Architecture (5 Compiler Stages)

1. **Lexical Analyzer (`translator/lexer.py`)** — Scans source `.tl` code into tokens with line/column tracking, comments (`//`, `#`, `/* ... */`), and string escapes.
2. **Syntax Analyzer (`translator/parser.py`)** — Recursive-descent parser building an Abstract Syntax Tree (`translator/ast_nodes.py`).
3. **Semantic Analyzer (`translator/semantic.py`)** — Scoped Symbol Table & static type checker (`int`, `float`, `bool`, `string`, `void`) with function signature verification.
4. **IR & Optimizer (`translator/ir.py`)** — Lowers AST to Three-Address Code (TAC) and performs **constant folding**, **temporary propagation**, and **unreachable code elimination**.
5. **Code Generator & TAC VM (`translator/codegen.py`, `translator/vm.py`)** — Translates validated ASTs into **Python**, **C**, **JavaScript**, or **Java**, and executes the TAC IR on a stack-frame Virtual Machine.

## Running in VS Code

Open this folder in VS Code (`File -> Open Folder...` -> select `complier design project`):

- **Press `F5`** (or go to **Run and Debug**) and pick:
  - `Run Translator Web UI` *(default — opens interactive browser IDE on `http://127.0.0.1:8000`)*
  - `Translate & Run Fibonacci (Python + Stages)`
  - `Translate Calculator to C`
  - `Interactive REPL`
  - `Run All Unit Tests`
- Or run via **Terminal -> Run Task...** (`Ctrl+Shift+B`).

## CLI Usage

```bash
# Start interactive Web UI IDE (default when no file is given)
python main.py

# Translate & run a file, printing all 5 compiler stages
python main.py examples/fibonacci.tl --target python --run --stages

# Translate to C, JavaScript, or Java
python main.py examples/calculator.tl --target c
python main.py examples/loops_and_logic.tl --target javascript
python main.py examples/fibonacci.tl --target java

# Start interactive REPL
python main.py --repl

# Run unit tests
python -m unittest discover -s tests -v
```
