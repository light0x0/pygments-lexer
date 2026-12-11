# pygments-with

<!-- PyPI badges — uncomment once the package is published to PyPI:
[![PyPI](https://img.shields.io/pypi/v/pygments-with)](https://pypi.org/project/pygments-with/)
[![Python versions](https://img.shields.io/pypi/pyversions/pygments-with)](https://pypi.org/project/pygments-with/)
-->
[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Pygments](https://pygments.org/) lexer for the [With programming language](https://github.com/withlang-dev/with).

With is a systems programming language with ownership checking, seamless C
interoperability, and first-class regular expressions. This package adds syntax
highlighting for With to every Pygments-based tool, including Sphinx, MkDocs,
Jupyter `nbconvert`, and the `pygmentize` command line.

Installing the package registers the `with` lexer with Pygments automatically —
no configuration is required. Files with the `.with` extension are recognized
out of the box.


## Installation

> Not yet published to PyPI — install from source for now. A `pip install pygments-with`
> release is planned; this section will be updated when it lands.

```bash
git clone https://github.com/withlang-dev/pygments-with
cd pygments-with
```

<!-- Uncomment once published to PyPI:
```bash
pip install pygments-with
```
-->

Then create a virtual environment and install:

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

### Windows (CMD)

```cmd
py -m venv .venv
.venv\Scripts\activate.bat
pip install .
```

### Windows (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
```

## Usage

### Command line

```bash
pygmentize -l with samples/sample.with 
pygmentize -l with -f html -o example.html samples/sample.with 
```

### Python

```python
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter

code = 'fn main(): let x: i32 = 42'
lexer = get_lexer_by_name("with")
print(highlight(code, lexer, HtmlFormatter()))
```

## Supported syntax

- Keywords, contextual declaration words, and primitive, standard-library, and FFI types
- String literals: plain, interpolated (`f"…"`), raw (`r#"…"#`), multiline, and C strings (`c"…"`)
- Character and byte literals, labels, and escape sequences
- Regular-expression literals (`/pattern/flags`) and capture references (`$0`, `$name`)
- Numeric literals with type suffixes, separators, and exponent notation
- Attributes (`@[…]`), the full operator set, and line and documentation comments

## Development

```bash
git clone https://github.com/withlang-dev/pygments-with
cd pygments-with
pip install -e .
python -m unittest discover -s tests
```

## License

[MIT](LICENSE)