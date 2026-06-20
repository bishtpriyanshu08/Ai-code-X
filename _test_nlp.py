from natural_lang_parser import parse_natural_line

tests = [
    # Filler words
    ("bhai x mein 5 daal de",          "assign x=5"),
    ("yaar x aur y jodke z mein rakho","assign z=x+y"),
    # Hindi number words
    ("i ko ek se das tak chalao",       "for i 1 to 10"),
    ("paanch se das tak loop lao",      "for i 5 to 10"),
    # Wild word order
    ("5 x mein rakh do yaar",           "assign x=5"),
    ("z mein x aur y ka sum store kar", "assign z=x+y"),
    # Freeform print
    ("z bata yaar",                     "print z"),
    ("score ki value screen pe dikhao", "print score"),
    ("bhai z dikha de",                 "print z"),
    # Arithmetic variants
    ("x se y hatake result z mein daalo", "assign z=x-y"),
    ("a aur b ko milaao aur total mein rakh do", "assign total=a+b"),
    ("x ko y se gunakar ans mein daal", "assign ans=x*y"),
    # Conditions
    ("agar score zyada ho paanch se",   "if score>5"),
    ("jab x nahi barabar 0",            "if x!=0"),
    # End/else
    ("khatam",                          "end"),
    ("warna",                           "else"),
]

ok = fail = 0
for inp, desc in tests:
    r = parse_natural_line(inp)
    status = "OK  " if (r and r[0] != 'unsupported') else "FAIL"
    if status == "OK  ": ok += 1
    else: fail += 1
    print(f"[{status}] {inp[:45]:<46} => {r}")

print(f"\n{ok} passed, {fail} failed")
