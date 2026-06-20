import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
import tkinter.font as tkFont
from nlp_to_c1 import nlp_to_code, run_generated_code

# ─────────────────────── colour palette ──────────────────────────
BG_DARK      = "#0d1117"
BG_PANEL     = "#161b22"
BG_INPUT     = "#1c2330"
BG_CARD      = "#21262d"
ACCENT       = "#58a6ff"
ACCENT2      = "#3fb950"
ACCENT3      = "#f78166"
ACCENT4      = "#d2a8ff"
TEXT_PRIMARY = "#e6edf3"
TEXT_MUTED   = "#8b949e"
BORDER       = "#30363d"
BTN_HOVER    = "#1f6feb"
CHIP_BG      = "#21262d"
CHIP_FG      = "#58a6ff"

LANGUAGES = ["C", "Python", "Java", "JavaScript", "C++", "Rust"]

EXAMPLES_EN = [
    ("Add two numbers",
     'create a variable x with value 10\ncreate a variable y with value 20\nadd x and y and store the result in z\nshow z on screen'),
    ("If / Else",
     'let score be 7\nif score is greater than 5\nsay "You passed!"\notherwise\nsay "Try again"\nend'),
    ("Count 1 to 5",
     'for each number i from 1 to 5\nshow i\nend'),
    ("Hello World",
     'say "Hello, World!"'),
]

EXAMPLES_HI = [
    ("Do number jodo",
     'ek number banao jiska naam x ho aur value 10 ho\nek number banao jiska naam y ho aur value 5 ho\nx aur y ko jodo aur z mein rakh do\nz dikhao'),
    ("Agar condition",
     'x ki value 8 hai\nagar x 5 se bada ho\n"x bada hai" likho\nwarna\n"x chota hai" likho\nkhatam'),
    ("Loop chalao",
     'i ko 1 se 10 tak chalao\ni dikhao\nkhatam'),
    ("Subtract karo",
     'x ki value 15 hai\ny ki value 4 hai\nx se y hatao aur result z mein rakh do\nz ki value dikhao'),
]

# ─────────────────────── main logic ──────────────────────────────
def generate_and_compile():
    nlp_text = nlp_input.get("1.0", tk.END).strip()
    if not nlp_text:
        messagebox.showwarning("Input needed", "Please type some instructions first.")
        return

    lang = language_var.get()
    lines = nlp_text.split("\n")

    # status feedback
    status_var.set("⚙  Generating code…")
    root.update_idletasks()

    generated = nlp_to_code(lines, lang)
    output    = run_generated_code(lang, generated)

    code_output.config(state="normal")
    code_output.delete("1.0", tk.END)
    code_output.insert(tk.END, generated)
    code_output.config(state="disabled")

    run_output.config(state="normal")
    run_output.delete("1.0", tk.END)
    run_output.insert(tk.END, output)
    run_output.config(state="disabled")

    status_var.set(f"✅  Done — {lang} code generated")

def clear_all():
    nlp_input.delete("1.0", tk.END)
    code_output.config(state="normal")
    code_output.delete("1.0", tk.END)
    code_output.config(state="disabled")
    run_output.config(state="normal")
    run_output.delete("1.0", tk.END)
    run_output.config(state="disabled")
    status_var.set("Ready — type instructions above")

def insert_example(text):
    nlp_input.delete("1.0", tk.END)
    nlp_input.insert(tk.END, text)
    nlp_input.focus()

def copy_code():
    code = code_output.get("1.0", tk.END).strip()
    if code:
        root.clipboard_clear()
        root.clipboard_append(code)
        status_var.set("📋  Code copied to clipboard!")

# ─────────────────────── root window ────────────────────────────
root = tk.Tk()
root.title("AiCodeX  ·  Hinglish / Natural Language → Code Compiler")
root.geometry("1180x820")
root.minsize(900, 680)
root.configure(bg=BG_DARK)

# fonts
F_TITLE  = tkFont.Font(family="Segoe UI", size=20, weight="bold")
F_SUB    = tkFont.Font(family="Segoe UI", size=11)
F_LABEL  = tkFont.Font(family="Segoe UI", size=10, weight="bold")
F_CHIP   = tkFont.Font(family="Segoe UI", size=9)
F_CODE   = tkFont.Font(family="Consolas",  size=11)
F_BTN    = tkFont.Font(family="Segoe UI", size=11, weight="bold")
F_STATUS = tkFont.Font(family="Segoe UI", size=9)

# ─────────────────────── header bar ─────────────────────────────
header = tk.Frame(root, bg=BG_PANEL, pady=12)
header.pack(fill="x")

tk.Label(header, text="⚡ AiCodeX", font=F_TITLE,
         bg=BG_PANEL, fg=ACCENT).pack(side="left", padx=20)
tk.Label(header, text="  Natural Language & Hinglish  →  Real Code",
         font=F_SUB, bg=BG_PANEL, fg=TEXT_MUTED).pack(side="left")

# ─────────────────────── main body (two columns) ────────────────
body = tk.Frame(root, bg=BG_DARK)
body.pack(fill="both", expand=True, padx=14, pady=(10, 4))

# ══════════════════ LEFT PANEL ═══════════════════════════════════
left = tk.Frame(body, bg=BG_DARK)
left.pack(side="left", fill="both", expand=True, padx=(0, 6))

# ── input card
in_card = tk.Frame(left, bg=BG_PANEL, bd=0, highlightthickness=1,
                   highlightbackground=BORDER)
in_card.pack(fill="both", expand=True)

tk.Label(in_card, text="📝  Your Instructions",
         font=F_LABEL, bg=BG_PANEL, fg=ACCENT, pady=6).pack(anchor="w", padx=10)

hint = (
    "Type naturally — English or Hinglish, one instruction per line.\n"
    "e.g.  \"create a variable x with value 5\"   |   \"x aur y ko jodo aur z mein rakh do\""
)
tk.Label(in_card, text=hint, font=F_CHIP,
         bg=BG_PANEL, fg=TEXT_MUTED, justify="left", wraplength=460).pack(anchor="w", padx=10)

nlp_input = scrolledtext.ScrolledText(
    in_card, width=52, height=14, font=F_CODE,
    bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=ACCENT,
    selectbackground=BTN_HOVER, bd=0, relief="flat",
    padx=10, pady=8
)
nlp_input.pack(fill="both", expand=True, padx=10, pady=(6, 4))

# ── language selector row
ctrl_row = tk.Frame(in_card, bg=BG_PANEL)
ctrl_row.pack(fill="x", padx=10, pady=(0, 10))

tk.Label(ctrl_row, text="Output Language:", font=F_LABEL,
         bg=BG_PANEL, fg=TEXT_MUTED).pack(side="left", padx=(0, 6))

language_var = tk.StringVar(value="C")
lang_menu = ttk.Combobox(ctrl_row, textvariable=language_var,
                         values=LANGUAGES, state="readonly", width=14,
                         font=F_SUB)
lang_menu.pack(side="left", padx=(0, 14))

# style the combobox
style = ttk.Style()
style.theme_use("default")
style.configure("TCombobox",
    fieldbackground=BG_INPUT, background=BG_CARD,
    foreground=TEXT_PRIMARY, arrowcolor=ACCENT,
    selectbackground=BTN_HOVER, selectforeground=TEXT_PRIMARY,
    bordercolor=BORDER, lightcolor=BG_PANEL, darkcolor=BG_PANEL)
style.map("TCombobox",
    fieldbackground=[("readonly", BG_INPUT)],
    foreground=[("readonly", TEXT_PRIMARY)],
    selectbackground=[("readonly", BTN_HOVER)])

# action buttons
def _btn(parent, text, cmd, fg, bg, hbg):
    b = tk.Button(parent, text=text, command=cmd,
                  font=F_BTN, fg=fg, bg=bg, activeforeground=fg,
                  activebackground=hbg, relief="flat", bd=0,
                  cursor="hand2", padx=12, pady=5)
    b.pack(side="left", padx=3)
    b.bind("<Enter>", lambda e: b.config(bg=hbg))
    b.bind("<Leave>", lambda e: b.config(bg=bg))
    return b

_btn(ctrl_row, "▶  Generate", generate_and_compile, "#0d1117", ACCENT, BTN_HOVER)
_btn(ctrl_row, "🗑  Clear",    clear_all,            TEXT_MUTED, BG_CARD, BORDER)

# ─────────────── Example chips section ───────────────────────────
chips_frame = tk.Frame(left, bg=BG_DARK)
chips_frame.pack(fill="x", pady=(8, 0))

def make_chip_section(parent, title, color, examples):
    grp = tk.Frame(parent, bg=BG_DARK)
    grp.pack(fill="x", pady=3)
    tk.Label(grp, text=title, font=F_CHIP, bg=BG_DARK, fg=color).pack(anchor="w")
    row = tk.Frame(grp, bg=BG_DARK)
    row.pack(fill="x")
    for label, code in examples:
        chip = tk.Button(
            row, text=label, font=F_CHIP,
            fg=color, bg=CHIP_BG,
            activeforeground="#ffffff", activebackground=BTN_HOVER,
            relief="flat", bd=0, cursor="hand2",
            padx=8, pady=3,
            command=lambda c=code: insert_example(c)
        )
        chip.pack(side="left", padx=3, pady=2)
        chip.bind("<Enter>", lambda e, b=chip, c=color: b.config(bg=c, fg="#0d1117"))
        chip.bind("<Leave>", lambda e, b=chip, c=color: b.config(bg=CHIP_BG, fg=c))

make_chip_section(chips_frame,
    "🇬🇧  English (natural) →", ACCENT2, EXAMPLES_EN)
make_chip_section(chips_frame,
    "🇮🇳  Hinglish (apni bhasha) →", ACCENT4, EXAMPLES_HI)

# ── syntax quick-ref
ref_card = tk.Frame(left, bg=BG_PANEL, bd=0, highlightthickness=1,
                    highlightbackground=BORDER)
ref_card.pack(fill="x", pady=(8, 0))

ref_title = tk.Label(ref_card, text="📖  Quick syntax reference",
                     font=F_LABEL, bg=BG_PANEL, fg=ACCENT3, pady=4)
ref_title.pack(anchor="w", padx=10)

REF = [
    ("Create var",    'create a variable x with value 5   |  let x be 0'),
    ("Hinglish var",  'ek number banao jiska naam x ho aur value 5 ho'),
    ("Assign",        'x ki value 10 hai   |   x mein 10 rakh do'),
    ("Add",           'add x and y and store the result in z'),
    ("Subtract",      'subtract y from x and save in z'),
    ("Hinglish add",  'x aur y ko jodo aur z mein rakh do'),
    ("Print",         'show z   |   z dikhao   |   say "Hello"'),
    ("If",            'if x is greater than 5  |  agar x 5 se bada ho'),
    ("Else",          'otherwise   |   warna'),
    ("Loop",          'for each number i from 1 to 10  |  i ko 1 se 10 tak chalao'),
    ("End",           'end   |   khatam   |   bas'),
]
for key, val in REF:
    row2 = tk.Frame(ref_card, bg=BG_PANEL)
    row2.pack(fill="x", padx=10, pady=1)
    tk.Label(row2, text=f"{key:12}", font=F_CHIP,
             bg=BG_PANEL, fg=ACCENT3, width=12, anchor="w").pack(side="left")
    tk.Label(row2, text=val, font=F_CODE,
             bg=BG_PANEL, fg=TEXT_PRIMARY).pack(side="left")

# pad at bottom
tk.Label(ref_card, text="", bg=BG_PANEL, height=1).pack()

# ══════════════════ RIGHT PANEL ═══════════════════════════════════
right = tk.Frame(body, bg=BG_DARK)
right.pack(side="left", fill="both", expand=True, padx=(6, 0))

def out_card(parent, title, color, height):
    card = tk.Frame(parent, bg=BG_PANEL, bd=0,
                    highlightthickness=1, highlightbackground=BORDER)
    card.pack(fill="both", expand=True, pady=(0, 8))
    hdr = tk.Frame(card, bg=BG_PANEL)
    hdr.pack(fill="x")
    tk.Label(hdr, text=title, font=F_LABEL,
             bg=BG_PANEL, fg=color, pady=6).pack(side="left", padx=10)
    txt = scrolledtext.ScrolledText(
        card, height=height, font=F_CODE,
        bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=ACCENT,
        selectbackground=BTN_HOVER, bd=0, relief="flat",
        padx=10, pady=8, state="disabled"
    )
    txt.pack(fill="both", expand=True, padx=10, pady=(0, 10))
    return card, txt, hdr

code_card, code_output, code_hdr = out_card(right, "💻  Generated Code", ACCENT, 18)
run_card,  run_output,  run_hdr  = out_card(right, "🖥  Program Output", ACCENT2, 10)

# copy button inside code card header
_btn(code_hdr, "📋 Copy", copy_code, TEXT_MUTED, BG_CARD, BORDER)

# ─────────────────────── status bar ─────────────────────────────
status_var = tk.StringVar(value="Ready — type instructions above or click an example chip")
status_bar = tk.Label(root, textvariable=status_var,
                      font=F_STATUS, bg=BG_PANEL, fg=TEXT_MUTED,
                      anchor="w", padx=14, pady=5,
                      bd=0, highlightthickness=1,
                      highlightbackground=BORDER)
status_bar.pack(fill="x", side="bottom")

root.mainloop()
