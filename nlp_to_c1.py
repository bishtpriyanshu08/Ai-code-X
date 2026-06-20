import subprocess
import tempfile
import os
import re

try:
    from natural_lang_parser import parse_natural_line as _nlp_parse
except ImportError:
    _nlp_parse = None

def _is_identifier(value):
    return re.match(r"^[a-zA-Z_]\w*$", value or "") is not None

def _escape_quotes(text):
    return text.replace('"', '\\"')

def _expand_hinglish_line(line):
    clean = re.sub(r"\s+", " ", line.lower().strip())
    commands = []

    # Example: "x ka value hai 5" / "x ka value 5"
    assign_hai_match = re.search(r"([a-z_]\w*)\s+ka\s+v\w*\s+(?:hai\s+)?(-?\d+)", clean)
    if assign_hai_match:
        var_name, number = assign_hai_match.groups()
        commands.append(f"put {number} in {var_name}")

    # Example: "yeh 5 x ki value ..."
    assign_match = re.search(r"(?:yeh|is)\s+(-?\d+)\s+([a-z_]\w*)\s+ki\s+v\w*", clean)
    first_var = None
    if assign_match:
        number, first_var = assign_match.groups()
        commands.append(f"put {number} in {first_var}")

    # Example: "... isko b ki value sai/se sum kro ..."
    sum_match = re.search(r"isko\s+([a-z_]\w*)\s+ki\s+v\w*\s+s(?:e|ai)\s+sum\s+kro", clean)
    if sum_match and first_var:
        second_var = sum_match.group(1)
        commands.append(f"set c to {first_var} + {second_var}")

    # Example: "... then c mai dono ka result do"
    result_match = re.search(r"([a-z_]\w*)\s+mai\s+dono\s+ka\s+result\s+do", clean)
    if commands and result_match:
        commands.append(f"print {result_match.group(1)}")

    # Example: "sum krdo x and y ka and store value in z"
    store_sum_match = re.search(
        r"sum\s+(?:krdo|kardo|kro)\s+([a-z_]\w*)\s+and\s+([a-z_]\w*)(?:\s+ka)?\s+and\s+store\s+value\s+in\s+([a-z_]\w*)",
        clean,
    )
    if store_sum_match:
        left, right, target = store_sum_match.groups()
        commands.append(f"set {target} to {left} + {right}")
        commands.append(f"print {target}")

    if commands:
        return commands

    # Generic Hinglish splitting by connectors.
    parts = re.split(r"\b(?:then|phir|fir)\b", clean)
    return [p.strip() for p in parts if p.strip()]

def _normalize_condition(cond):
    cond = cond.replace("greater than", ">")
    cond = cond.replace("less than", "<")
    cond = cond.replace("equals", "==")
    cond = cond.replace("is", "==")
    return cond.strip()

def _parse_to_ir(nlp_lines):
    ir = []
    variables = set()
    last_assigned_var = None
    assign_history = []

    def track_vars_in_expr(expr):
        for token in re.findall(r"[a-zA-Z_]\w*", expr or ""):
            if _is_identifier(token):
                variables.add(token)

    for line in nlp_lines:
        # ── Try the free-form natural-language parser first ──────────
        if _nlp_parse is not None:
            nlp_node = _nlp_parse(line)
            if nlp_node is not None and nlp_node[0] != 'unsupported':
                kind = nlp_node[0]
                if kind == 'assign':
                    _, var, val = nlp_node
                    variables.add(var)
                    track_vars_in_expr(val)
                    ir.append(nlp_node)
                    last_assigned_var = var
                    assign_history.append(var)
                elif kind == 'declare':
                    variables.add(nlp_node[1])
                    ir.append(nlp_node)
                elif kind in ('print_str', 'print_expr', 'if_start',
                              'else', 'end_block', 'return'):
                    if kind == 'print_expr':
                        track_vars_in_expr(nlp_node[1])
                    elif kind == 'if_start':
                        track_vars_in_expr(nlp_node[1])
                    ir.append(nlp_node)
                elif kind == 'for_start':
                    _, var, start, end = nlp_node
                    variables.add(var)
                    ir.append(nlp_node)
                continue   # handled — skip old parser for this line

        # ── Fallback: old keyword-based parser ───────────────────────
        expanded_lines = _expand_hinglish_line(line)
        for expanded_line in expanded_lines:
            line = expanded_line.lower().strip()
            if not line:
                continue

            if line.startswith("print "):
                content = line[6:].strip()
                if content.startswith('"') and content.endswith('"'):
                    ir.append(("print_str", content[1:-1]))
                else:
                    track_vars_in_expr(content)
                    ir.append(("print_expr", content))

            elif re.match(r"^[a-zA-Z_]\w*\s*=\s*.+$", line):
                # Supports direct syntax like: x=6, z=x-y
                var, val = line.split("=", 1)
                var = var.strip()
                val = val.strip()
                if _is_identifier(var):
                    variables.add(var)
                    track_vars_in_expr(val)
                    ir.append(("assign", var, val))
                    last_assigned_var = var
                    assign_history.append(var)

            elif line.startswith("declare int "):
                var_name = line[len("declare int "):].strip()
                if _is_identifier(var_name):
                    variables.add(var_name)
                    ir.append(("declare", var_name))

            elif line.startswith("create number "):
                var_name = line[len("create number "):].strip()
                if _is_identifier(var_name):
                    variables.add(var_name)
                    ir.append(("declare", var_name))

            elif line.startswith("set "):
                parts = line[len("set "):].split(" to ")
                if len(parts) == 2:
                    var, val = parts[0].strip(), parts[1].strip()
                    if _is_identifier(var):
                        variables.add(var)
                        track_vars_in_expr(val)
                        ir.append(("assign", var, val))
                        last_assigned_var = var
                        assign_history.append(var)

            elif line.startswith("put "):
                parts = line[len("put "):].split(" in ")
                if len(parts) == 2:
                    val, var = parts[0].strip(), parts[1].strip()
                    if _is_identifier(var):
                        variables.add(var)
                        track_vars_in_expr(val)
                        ir.append(("assign", var, val))
                        last_assigned_var = var
                        assign_history.append(var)

            elif line.startswith("isko "):
                # Example: "isko b ki value sai sum kro"
                match = re.match(r"isko\s+([a-z_]\w*)\s+ki\s+v\w*\s+s(?:e|ai)\s+sum\s+kro", line)
                if match and last_assigned_var:
                    second_var = match.group(1)
                    first_var = None
                    for prev in reversed(assign_history):
                        if prev != second_var:
                            first_var = prev
                            break
                    first_var = first_var or last_assigned_var
                    variables.add(second_var)
                    variables.add("c")
                    ir.append(("assign", "c", f"{first_var} + {second_var}"))
                    last_assigned_var = "c"
                    assign_history.append("c")

            elif re.match(r"([a-z_]\w*)\s+mai\s+dono\s+ka\s+result\s+do", line):
                target = re.match(r"([a-z_]\w*)\s+mai\s+dono\s+ka\s+result\s+do", line).group(1)
                variables.add(target)
                ir.append(("print_expr", target))

            elif line.startswith("if "):
                cond = _normalize_condition(line[3:])
                track_vars_in_expr(cond)
                ir.append(("if_start", cond))

            elif line == "else":
                ir.append(("else",))

            elif line == "end if":
                ir.append(("end_block",))

            elif line.startswith("loop from "):
                match = re.match(r'loop from (\w+) equals (\d+) to (\d+)', line)
                if match:
                    var, start, end = match.groups()
                    variables.add(var)
                    ir.append(("for_start", var, start, end))

            elif line.startswith("repeat from "):
                match = re.match(r'repeat from (\w+) = (\d+) to (\d+)', line)
                if match:
                    var, start, end = match.groups()
                    variables.add(var)
                    ir.append(("for_start", var, start, end))

            elif line == "end loop":
                ir.append(("end_block",))

            elif line == "end repeat":
                ir.append(("end_block",))

            elif line.startswith("return "):
                val = line[len("return "):].strip()
                track_vars_in_expr(val)
                ir.append(("return", val))

            else:
                ir.append(("unsupported", line))

    return ir, variables

def _render_c(ir, variables):
    lines = ["#include <stdio.h>", "", "int main() {"]
    declared = set()
    for var in sorted(variables):
        lines.append(f"    int {var};")
        declared.add(var)

    for node in ir:
        kind = node[0]
        if kind == "declare":
            if node[1] not in declared:
                lines.append(f"    int {node[1]};")
                declared.add(node[1])
        elif kind == "assign":
            lines.append(f"    {node[1]} = {node[2]};")
        elif kind == "print_str":
            text = node[1].replace('"', '\\"')
            lines.append(f'    printf("{text}\\n");')
        elif kind == "print_expr":
            lines.append(f'    printf("%d\\n", {node[1]});')
        elif kind == "if_start":
            lines.append(f"    if ({node[1]}) {{")
        elif kind == "else":
            lines.append("    } else {")
        elif kind == "for_start":
            lines.append(f"    for (int {node[1]} = {node[2]}; {node[1]} <= {node[3]}; {node[1]}++) {{")
        elif kind == "end_block":
            lines.append("    }")
        elif kind == "return":
            lines.append(f"    return {node[1]};")
        elif kind == "unsupported":
            lines.append(f"    // Unsupported instruction: {node[1]}")
    lines.append("    return 0;")
    lines.append("}")
    return "\n".join(lines)

def _render_python(ir, _variables):
    lines = []
    indent = 0
    for node in ir:
        kind = node[0]
        pad = "    " * indent
        if kind == "declare":
            lines.append(f"{pad}{node[1]} = 0")
        elif kind == "assign":
            lines.append(f"{pad}{node[1]} = {node[2]}")
        elif kind == "print_str":
            lines.append(f'{pad}print("{_escape_quotes(node[1])}")')
        elif kind == "print_expr":
            lines.append(f"{pad}print({node[1]})")
        elif kind == "if_start":
            lines.append(f"{pad}if {node[1]}:")
            indent += 1
        elif kind == "else":
            indent = max(0, indent - 1)
            pad = "    " * indent
            lines.append(f"{pad}else:")
            indent += 1
        elif kind == "for_start":
            lines.append(f"{pad}for {node[1]} in range({node[2]}, {int(node[3]) + 1}):")
            indent += 1
        elif kind == "end_block":
            indent = max(0, indent - 1)
        elif kind == "return":
            lines.append(f"{pad}return {node[1]}")
        elif kind == "unsupported":
            lines.append(f"{pad}# Unsupported instruction: {node[1]}")
    return "\n".join(lines) or "print('No instructions')"

def _render_js(ir, _variables):
    lines = []
    indent = 0
    declared = set()
    for node in ir:
        kind = node[0]
        pad = "    " * indent
        if kind == "declare":
            if node[1] not in declared:
                lines.append(f"{pad}let {node[1]} = 0;")
                declared.add(node[1])
        elif kind == "assign":
            if node[1] not in declared:
                lines.append(f"{pad}let {node[1]};")
                declared.add(node[1])
            lines.append(f"{pad}{node[1]} = {node[2]};")
        elif kind == "print_str":
            lines.append(f'{pad}console.log("{_escape_quotes(node[1])}");')
        elif kind == "print_expr":
            lines.append(f"{pad}console.log({node[1]});")
        elif kind == "if_start":
            lines.append(f"{pad}if ({node[1]}) {{")
            indent += 1
        elif kind == "else":
            indent = max(0, indent - 1)
            lines.append(f"{'    ' * indent}}} else {{")
            indent += 1
        elif kind == "for_start":
            lines.append(f"{pad}for (let {node[1]} = {node[2]}; {node[1]} <= {node[3]}; {node[1]}++) {{")
            indent += 1
        elif kind == "end_block":
            indent = max(0, indent - 1)
            lines.append(f"{'    ' * indent}}}")
        elif kind == "return":
            lines.append(f"{pad}return {node[1]};")
        elif kind == "unsupported":
            lines.append(f"{pad}// Unsupported instruction: {node[1]}")
    return "\n".join(lines) or "console.log('No instructions');"

def _render_java(ir, variables):
    lines = [
        "public class Main {",
        "    public static void main(String[] args) {",
    ]
    for var in sorted(variables):
        lines.append(f"        int {var} = 0;")

    indent = 2
    for node in ir:
        kind = node[0]
        pad = "    " * indent
        if kind == "assign":
            lines.append(f"{pad}{node[1]} = {node[2]};")
        elif kind == "print_str":
            lines.append(f'{pad}System.out.println("{_escape_quotes(node[1])}");')
        elif kind == "print_expr":
            lines.append(f"{pad}System.out.println({node[1]});")
        elif kind == "if_start":
            lines.append(f"{pad}if ({node[1]}) {{")
            indent += 1
        elif kind == "else":
            indent = max(2, indent - 1)
            lines.append(f"{'    ' * indent}}} else {{")
            indent += 1
        elif kind == "for_start":
            lines.append(f"{pad}for (int {node[1]} = {node[2]}; {node[1]} <= {node[3]}; {node[1]}++) {{")
            indent += 1
        elif kind == "end_block":
            indent = max(2, indent - 1)
            lines.append(f"{'    ' * indent}}}")
        elif kind == "unsupported":
            lines.append(f"{pad}// Unsupported instruction: {node[1]}")

    lines.append("    }")
    lines.append("}")
    return "\n".join(lines)

def _render_cpp(ir, variables):
    lines = ["#include <iostream>", "using namespace std;", "", "int main() {"]
    declared = set()
    for var in sorted(variables):
        lines.append(f"    int {var} = 0;")
        declared.add(var)

    indent = 1
    for node in ir:
        kind = node[0]
        pad = "    " * indent
        if kind == "declare":
            if node[1] not in declared:
                lines.append(f"{pad}int {node[1]} = 0;")
                declared.add(node[1])
        elif kind == "assign":
            lines.append(f"{pad}{node[1]} = {node[2]};")
        elif kind == "print_str":
            text = node[1].replace('"', '\\"')
            lines.append(f'{pad}cout << "{text}" << endl;')
        elif kind == "print_expr":
            lines.append(f"{pad}cout << {node[1]} << endl;")
        elif kind == "if_start":
            lines.append(f"{pad}if ({node[1]}) {{")
            indent += 1
        elif kind == "else":
            indent = max(1, indent - 1)
            lines.append(f"{'    ' * indent}}} else {{")
            indent += 1
        elif kind == "for_start":
            lines.append(f"{pad}for (int {node[1]} = {node[2]}; {node[1]} <= {node[3]}; {node[1]}++) {{")
            indent += 1
        elif kind == "end_block":
            indent = max(1, indent - 1)
            lines.append(f"{'    ' * indent}}}")
        elif kind == "return":
            lines.append(f"{pad}return {node[1]};")
        elif kind == "unsupported":
            lines.append(f"{pad}// Unsupported instruction: {node[1]}")
    lines.append("    return 0;")
    lines.append("}")
    return "\n".join(lines)


def _render_rust(ir, variables):
    lines = ["fn main() {"]
    declared = set()
    # declare all variables as mutable with initial value 0
    for var in sorted(variables):
        lines.append(f"    let mut {var}: i64 = 0;")
        declared.add(var)

    def _rust_expr(expr):
        """Keep expression as-is; variables are already declared i64."""
        return expr

    for node in ir:
        kind = node[0]
        pad = "    "
        if kind == "declare":
            if node[1] not in declared:
                lines.append(f"{pad}let mut {node[1]}: i64 = 0;")
                declared.add(node[1])
        elif kind == "assign":
            lines.append(f"{pad}{node[1]} = {_rust_expr(node[2])};")
        elif kind == "print_str":
            text = node[1].replace('"', '\\"')
            lines.append(f'{pad}println!("{text}");')
        elif kind == "print_expr":
            lines.append(f"{pad}println!(\"{{}}\", {node[1]});")
        elif kind == "if_start":
            lines.append(f"{pad}if {node[1]} {{")
        elif kind == "else":
            lines.append(f"{pad}}} else {{")
        elif kind == "for_start":
            var, start, end = node[1], node[2], node[3]
            if var not in declared:
                # for-loop variable needs no prior declaration
                pass
            lines.append(f"{pad}for {var} in {start}..={end} {{")
        elif kind == "end_block":
            lines.append(f"{pad}}}")
        elif kind == "return":
            lines.append(f"{pad}return;")
        elif kind == "unsupported":
            lines.append(f"{pad}// Unsupported instruction: {node[1]}")
    lines.append("}")
    return "\n".join(lines)


def nlp_to_code(nlp_lines, language):
    ir, variables = _parse_to_ir(nlp_lines)
    language = (language or "C").lower()
    if language == "c":
        return _render_c(ir, variables)
    if language == "python":
        return _render_python(ir, variables)
    if language in ("javascript", "js"):
        return _render_js(ir, variables)
    if language == "java":
        return _render_java(ir, variables)
    if language in ("c++", "cpp"):
        return _render_cpp(ir, variables)
    if language == "rust":
        return _render_rust(ir, variables)
    return _render_c(ir, variables)

def nlp_to_c(nlp_lines):
    return nlp_to_code(nlp_lines, "c")

def compile_and_run_c(c_code):
    try:
        with tempfile.NamedTemporaryFile(suffix=".c", mode="w", delete=False, encoding="utf-8") as cfile:
            cfile.write(c_code)
            cfilename = cfile.name

        exe_file = cfilename[:-2] + (".exe" if os.name == "nt" else "")

        compile_process = subprocess.run(
            ["gcc", cfilename, "-o", exe_file], capture_output=True, text=True
        )
        if compile_process.returncode != 0:
            return f"Compilation Error:\n{compile_process.stderr}"

        run_process = subprocess.run([exe_file], capture_output=True, text=True)
        if run_process.returncode != 0:
            return f"Runtime Error:\n{run_process.stderr}"

        return run_process.stdout or "Program executed successfully with no output."
    except Exception as e:
        return f"Error: {e}"

def run_generated_code(language, code):
    language = (language or "C").lower()
    if language == "c":
        return compile_and_run_c(code)

    if language == "python":
        try:
            run_process = subprocess.run(
                ["python", "-c", code], capture_output=True, text=True
            )
            if run_process.returncode != 0:
                return f"Runtime Error:\n{run_process.stderr}"
            return run_process.stdout or "Program executed successfully with no output."
        except Exception as e:
            return f"Error: {e}"

    return f"Execution for {language.title()} is not enabled yet. Code generation is ready."
