from nlp_to_c1 import nlp_to_code

print("=" * 60)
print("TEST 1 - English natural language")
print("=" * 60)
lines_en = [
    'create a variable x with value 10',
    'create a variable y with value 4',
    'add x and y and store the result in z',
    'show z on screen',
]
print("\n".join(f"  IN: {l}" for l in lines_en))
print("\n--- Generated C ---")
print(nlp_to_code(lines_en, "C"))
print("\n--- Generated Python ---")
print(nlp_to_code(lines_en, "Python"))

print()
print("=" * 60)
print("TEST 2 - Hinglish natural language")
print("=" * 60)
lines_hi = [
    'ek number banao jiska naam x ho aur value 15 ho',
    'ek number banao jiska naam y ho aur value 5 ho',
    'x se y hatao aur z mein rakh do',
    'z dikhao',
]
print("\n".join(f"  IN: {l}" for l in lines_hi))
print("\n--- Generated C ---")
print(nlp_to_code(lines_hi, "C"))

print()
print("=" * 60)
print("TEST 3 - If / else (English)")
print("=" * 60)
lines_if = [
    'let score be 7',
    'if score is greater than 5',
    'say "You passed!"',
    'otherwise',
    'say "Try again"',
    'end',
]
print("\n--- Generated Python ---")
print(nlp_to_code(lines_if, "Python"))

print()
print("=" * 60)
print("TEST 4 - Loop (Hinglish)")
print("=" * 60)
lines_loop = [
    'i ko 1 se 5 tak chalao',
    'i dikhao',
    'khatam',
]
print("\n--- Generated C ---")
print(nlp_to_code(lines_loop, "C"))
