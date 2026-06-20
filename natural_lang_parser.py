"""
natural_lang_parser.py
──────────────────────
Converts free-form English / Hinglish sentences into IR tuples
compatible with nlp_to_c1's render functions.

IR nodes returned:
  ('assign',     var, expr)
  ('declare',    var)
  ('print_str',  text)
  ('print_expr', expr)
  ('if_start',   cond)
  ('else',)
  ('for_start',  var, start, end)
  ('end_block',)
  ('return',     val)
  ('unsupported', line)
"""

import re

# ── tiny helpers ─────────────────────────────────────────────────
def _norm(line: str) -> str:
    return re.sub(r'\s+', ' ', line.strip().lower())

_OP  = r'([a-z_]\w*|-?\d+(?:\.\d+)?)'   # operand: var or number
_VAR = r'([a-z_]\w*)'                    # variable identifier only

def _is_var(t):  return bool(t and re.match(r'^[a-z_]\w*$', t))
def _is_num(t):  return bool(t and re.match(r'^-?\d+(\.\d+)?$', t))

_QUOTED = re.compile(r'"([^"]*)"')

# ════════════════════════════════════════════════════════════════
# 1.  ASSIGNMENT / VARIABLE CREATION
# ════════════════════════════════════════════════════════════════
# Each entry → (val_first, pattern)
#   val_first=True  means groups are (value, var)
#   val_first=False means groups are (var, value)

_ASSIGN = [
    # "create/make/define a variable/number called/named X (and set it to / with value) V"
    (False, re.compile(
        r'(?:create|make|define|declare|initialize)\s+'
        r'(?:a\s+)?(?:variable|number|var|integer|int)?\s*'
        r'(?:called|named|as|with\s+name)?\s*'
        r'([a-z_]\w*)\s+'
        r'(?:and\s+)?(?:set\s+it\s+to|with\s+(?:a\s+)?value\s+of?|equals?\s+to?|=)\s+'
        r'(-?[\w.]+)'
    )),
    # "let X be/equal V"
    (False, re.compile(r'let\s+([a-z_]\w*)\s+(?:be|equal(?:s)?(?:\s+to)?|have\s+(?:the\s+)?value)\s+(-?[\w.]+)')),
    # "set X to V"
    (False, re.compile(r'set\s+([a-z_]\w*)\s+(?:to|=)\s+(-?[\w.]+)')),
    # "X = V"  (bare)
    (False, re.compile(r'^([a-z_]\w*)\s*=\s*(-?[\w.]+)$')),
    # "put/store/save V in X"
    (True,  re.compile(r'(?:put|store|save|place|keep)\s+(-?[\w.]+)\s+(?:in(?:to)?|inside|as)\s+([a-z_]\w*)')),
    # "assign V to X"
    (True,  re.compile(r'(?:assign|give)\s+(-?[\w.]+)\s+to\s+([a-z_]\w*)')),
    # "X should/will/must be V"
    (False, re.compile(r'([a-z_]\w*)\s+(?:should|will|must)\s+be\s+(-?[\w.]+)')),
    # ── Hinglish ──
    # "X mein V rakh/daal do"
    (False, re.compile(r'([a-z_]\w*)\s+(?:mein?|mai|me)\s+(-?[\w.]+)\s+(?:rakh|daal|dal|rakho|daalo|de\s+do|dedo)')),
    # "X ki value V"  /  "X ka value V"
    (False, re.compile(r'([a-z_]\w*)\s+k[ia]\s+(?:value|maan?|val)\s+(?:hai\s+|ho\s+)?(-?[\w.]+)')),
    # "X ko V kar/set karo"
    (False, re.compile(r'([a-z_]\w*)\s+ko\s+(-?[\w.]+)\s+(?:kar\s+do|karo|set\s+karo|rakho|dedo|de\s+do|bana\s+do)')),
    # "ek variable banao jiska naam X ho aur value V ho"
    (False, re.compile(
        r'(?:ek\s+)?(?:variable|number|num|var)?\s*(?:banao|bana|bnao)\s+'
        r'(?:jis(?:ka|ki|ke)\s+naam\s+)?([a-z_]\w*)\s+'
        r'(?:ho\s+)?(?:aur\s+)?(?:(?:jis(?:ki|ka)|uski)\s+)?value\s+'
        r'(-?[\w.]+)\s*(?:ho|hai|rakho)?'
    )),
    # "X naam ka variable banao aur value V"
    (False, re.compile(
        r'([a-z_]\w*)\s+naam\s+(?:ka\s+)?(?:variable|number|var)?\s*'
        r'(?:banao|bana)\s+(?:(?:aur|jiska)\s+)?(?:(?:uski\s+)?value)\s+(-?[\w.]+)'
    )),
    # ── Hinglish shorthand: "ek number x = 5" / "number x = 5" / "ek var x = 5"
    (False, re.compile(
        r'^(?:ek\s+)?(?:number|num|variable|var|integer|int)\s+([a-z_]\w*)\s*=\s*(-?[\w.]+)$'
    )),
    # "ek number x" alone (without value) → declare only; handled last
    # "V X mein daal do"  (value first)
    (True,  re.compile(r'^(-?[\w.]+)\s+([a-z_]\w*)\s+(?:mein?|mai)\s+(?:daal|rakh)')),
]

def _try_assign(line):
    for val_first, pat in _ASSIGN:
        m = pat.search(line)
        if m:
            a, b = m.group(1), m.group(2)
            val, var = (a, b) if val_first else (b, a)
            if _is_var(var):
                return ('assign', var, val)
    return None


# ════════════════════════════════════════════════════════════════
# 2.  ARITHMETIC  (with result storage)
# ════════════════════════════════════════════════════════════════
# Each entry → (transform_fn, pattern)
# transform_fn(match) → (result_var, expr_str)

def _mk(r, expr_fn):
    """Shorthand: (lambda match: (result_group, expr), compiled_re)"""
    return (expr_fn, re.compile(r))

_ARITH = [
    # EN: add A and B and store in C
    _mk(r'(?:add|sum(?:\s+up)?)\s+' + _OP + r'\s+(?:and|with|to)\s+' + _OP +
        r'(?:\s+and)?\s+(?:store|save|put|keep)\s+(?:(?:the\s+)?(?:result|answer|sum)\s+)?(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} + {m.group(2)}')),

    # EN: find/calculate the sum of A and B and store in C
    _mk(r'(?:find|calculate|compute|get)\s+(?:the\s+)?sum\s+of\s+' + _OP + r'\s+and\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} + {m.group(2)}')),

    # EN: subtract B from A and store in C  → C = A - B
    _mk(r'subtract\s+' + _OP + r'\s+from\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(2)} - {m.group(1)}')),

    # EN: multiply A by B and store in C
    _mk(r'multiply\s+' + _OP + r'\s+(?:by|with|times)\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} * {m.group(2)}')),

    # EN: divide A by B and store in C
    _mk(r'divide\s+' + _OP + r'\s+(?:by|with)\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} / {m.group(2)}')),

    # EN: A plus B store in C
    _mk(_OP + r'\s+plus\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} + {m.group(2)}')),

    # EN: A minus B store in C
    _mk(_OP + r'\s+minus\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} - {m.group(2)}')),

    # EN: A times/multiplied by B store in C
    _mk(_OP + r'\s+(?:times|multiplied\s+by)\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} * {m.group(2)}')),

    # EN: A divided by B store in C
    _mk(_OP + r'\s+divided\s+by\s+' + _OP +
        r'\s+(?:and\s+)?(?:store|save|put)\s+(?:in(?:to)?|as)\s+' + _VAR,
        lambda m: (m.group(3), f'{m.group(1)} / {m.group(2)}')),

    # HI: A aur B ko jodo / add karo aur C mein rakh do
    _mk(_OP + r'\s+(?:aur|aor)\s+' + _OP +
        r'\s+(?:ko\s+)?(?:jodo?|jod\s+do|add\s+karo?|milao?)\s+'
        r'(?:aur\s+)?(?:(?:result|answer|sum)\s+)?' + _VAR +
        r'\s+(?:mein?|mai|me)\s+(?:rakh|daal|rakho|store\s+karo?)',
        lambda m: (m.group(3), f'{m.group(1)} + {m.group(2)}')),

    # HI: A aur B ka sum/jod nikalo aur C mein rakh do
    _mk(_OP + r'\s+(?:aur|aor)\s+' + _OP +
        r'\s+ka\s+(?:sum|jod|total|jor|addition)\s+(?:nikalo?|karo?)\s+'
        r'(?:aur\s+)?' + _VAR + r'\s+(?:mein?|mai|me)\s+(?:rakh|daal|rakho)',
        lambda m: (m.group(3), f'{m.group(1)} + {m.group(2)}')),

    # HI: A se B hatao/ghataao aur C mein rakh do  → C = A - B
    _mk(_OP + r'\s+(?:mein\s+se\s+|se\s+)' + _OP +
        r'\s+(?:hatao?|ghataao?|minus\s+karo?|kam\s+karo?)\s+'
        r'(?:aur\s+)?(?:result\s+)?' + _VAR + r'\s+(?:mein?|mai|me)\s+(?:rakh|daal|rakho)',
        lambda m: (m.group(3), f'{m.group(1)} - {m.group(2)}')),

    # HI: A ko B se guna karo aur C mein rakh do
    _mk(_OP + r'\s+(?:ko\s+)?' + _OP +
        r'\s+(?:se\s+)?(?:guna\s+karo?|multiply\s+karo?|times\s+karo?)\s+'
        r'(?:aur\s+)?' + _VAR + r'\s+(?:mein?|mai|me)\s+(?:rakh|daal|rakho)',
        lambda m: (m.group(3), f'{m.group(1)} * {m.group(2)}')),

    # HI: A ko B se divide / bhag karo aur C mein rakh do
    _mk(_OP + r'\s+(?:ko\s+)?' + _OP +
        r'\s+(?:se\s+)?(?:divide\s+karo?|bhag\s+do|bhaag\s+karo?)\s+'
        r'(?:aur\s+)?' + _VAR + r'\s+(?:mein?|mai|me)\s+(?:rakh|daal|rakho)',
        lambda m: (m.group(3), f'{m.group(1)} / {m.group(2)}')),
]

# ── Power operations (square / cube) ─────────────────────────────
# These store the result BACK into the same variable (most natural interpretation)
# e.g. "square of x" → x = x * x
_POW_PATS = [
    # EN: "square of X" / "X squared"
    (2, re.compile(r'^(?:square(?:\s+of)?|find\s+(?:the\s+)?square\s+of)\s+([a-z_]\w*)$')),
    (2, re.compile(r'^([a-z_]\w*)\s+(?:squared|to\s+the\s+power\s+of\s+2|\^\s*2)$')),
    # HI: "X ka square" / "X ka square nikalo"
    (2, re.compile(r'^([a-z_]\w*)\s+ka\s+(?:square|varg)(?:\s+(?:nikalo?|karo?|nikaalo?))?$')),
    # EN: "cube of X" / "X cubed"
    (3, re.compile(r'^(?:cube(?:\s+of)?|find\s+(?:the\s+)?cube\s+of)\s+([a-z_]\w*)$')),
    (3, re.compile(r'^([a-z_]\w*)\s+(?:cubed|to\s+the\s+power\s+of\s+3|\^\s*3)$')),
    # HI: "X ka cube"
    (3, re.compile(r'^([a-z_]\w*)\s+ka\s+(?:cube|ghan)(?:\s+(?:nikalo?|karo?))?$')),
]

def _try_pow(line):
    for power, pat in _POW_PATS:
        m = pat.match(line)
        if m:
            var = m.group(1)
            if _is_var(var):
                expr = ' * '.join([var] * power)
                return ('assign', var, expr)
    return None

def _try_arith(line):
    for fn, pat in _ARITH:
        m = pat.search(line)
        if m:
            result_var, expr = fn(m)
            if _is_var(result_var):
                return ('assign', result_var, expr)
    return None


# ════════════════════════════════════════════════════════════════
# 3.  PRINT
# ════════════════════════════════════════════════════════════════
_PRINT_PATS = [
    # prefix: "print/show/display/output X"
    re.compile(r'^(?:print|show|display|output|echo|log)\s+(?:the\s+(?:value\s+of\s+|result\s+of\s+)?)?(.+)'),
    # "say/write/speak X"
    re.compile(r'^(?:say|write|speak|type)\s+(.+)'),
    # "show/display X on screen"
    re.compile(r'(?:show|display|print|put)\s+(.+?)\s+on(?:\s+the)?\s+screen'),
    # HI suffix: "X dikhao / print karo / ko screen pe dikhao"
    re.compile(r'^(.+?)\s+(?:ko\s+)?(?:dikhao?|dikha\s+do|print\s+karo?|show\s+karo?|batao?|screen\s+(?:pe|par)\s+(?:dikhao?|show\s+karo?|print\s+karo?))$'),
    # "screen pe/par X likho/dikhao"
    re.compile(r'screen\s+(?:pe|par|pr)\s+(?:likho?|dikhao?|print\s+karo?)\s+(.+)'),
    # "X likho" / "X likh do"
    re.compile(r'^(.+?)\s+(?:likho?|likh\s+do)$'),
    # "X ki value dikhao/batao"
    re.compile(r'^(.+?)\s+ki\s+value\s+(?:dikhao?|batao?|print\s+karo?|show\s+karo?)$'),
]

# words that should NOT be treated as a print target
_PRINT_NOISE = re.compile(r'\b(?:karo|rakho|dalo|jodo|hatao|guna|divide|banao)\b')

def _try_print(line):
    for pat in _PRINT_PATS:
        m = pat.search(line)
        if m:
            content = m.group(1).strip()
            content = re.sub(r'\s+(?:bhi|ko|please|ji)$', '', content).strip()
            if _PRINT_NOISE.search(content):
                continue
            qm = _QUOTED.match(content)
            if qm:
                return ('print_str', qm.group(1))
            if content.startswith(("'", '"')):
                return ('print_str', content.strip("'\""))
            if content:
                return ('print_expr', content)
    return None


# ════════════════════════════════════════════════════════════════
# 4.  CONDITIONS  (IF / ELSE / END)
# ════════════════════════════════════════════════════════════════
_CMP_TABLE = [
    # must be ordered longest → shortest to avoid partial matches
    (r'greater\s+than\s+or\s+equal(?:\s+to)?',   '>='),
    (r'less\s+than\s+or\s+equal(?:\s+to)?',       '<='),
    (r'greater\s+than|more\s+than|bigger\s+than|larger\s+than', '>'),
    (r'less\s+than|fewer\s+than|smaller\s+than|lower\s+than',   '<'),
    (r'not\s+equal\s+to|not\s+equals?',           '!='),
    (r'equal(?:s)?\s+to|equals?|==',              '=='),
    (r'se\s+bada\s+(?:hai\s+)?ya\s+barabar',      '>='),
    (r'se\s+chota\s+(?:hai\s+)?ya\s+barabar',     '<='),
    (r'se\s+bada|se\s+zyada',                      '>'),
    (r'se\s+chota|se\s+kam',                       '<'),
    (r'ke\s+barabar\s+nahi?',                      '!='),
    (r'ke\s+barabar',                              '=='),
    (r'\bnahi?\s+(?:hai|hoga|ho)\b',               '!= 0'),
    (r'\bhai\b|\bho\b',                            '=='),  # last resort
]

def _normalize_cond(cond: str) -> str:
    for pattern, op in _CMP_TABLE:
        cond = re.sub(r'\b' + pattern + r'\b', f' {op} ', cond, flags=re.IGNORECASE)
    cond = re.sub(r'\s+', ' ', cond).strip()
    # Remove stray trailing "then" / "toh" / "to"
    cond = re.sub(r'\s+(?:then|toh|to|ho|hai)$', '', cond).strip()
    return cond

_IF_EN  = re.compile(r'^(?:if|check\s+(?:if|whether)|when)\s+(?:the\s+(?:value\s+of\s+)?)?(.+)')
_IF_HI  = re.compile(r'^(?:agar|jab|jab\s+bhi|check\s+karo\s+(?:ki|ke|agar)?)\s+(.+?)(?:\s+(?:ho|hai|hoga|toh|to))?\s*$')

_ELSE_RE = re.compile(
    r'^(?:else|otherwise|warna|nahi\s+toh?|agar\s+nahi[n]?|iske\s+alawa)$'
)
_END_RE = re.compile(
    r'^(?:end(?:\s+(?:if|loop|repeat|block|for))?'
    r'|khatam|bas|done|finish(?:ed)?|loop\s+khatam|if\s+khatam)$'
)

def _try_if(line):
    for pat in (_IF_EN, _IF_HI):
        m = pat.match(line)
        if m:
            cond = _normalize_cond(m.group(1))
            return ('if_start', cond)
    return None

def _try_else(line):
    return ('else',) if _ELSE_RE.match(line) else None

def _try_end(line):
    return ('end_block',) if _END_RE.match(line) else None


# ════════════════════════════════════════════════════════════════
# 5.  LOOPS
# ════════════════════════════════════════════════════════════════
_LOOP_PATS = [
    # "loop/repeat from i equals 1 to 10"  (old syntax — keep for compat)
    re.compile(r'(?:loop|repeat)\s+from\s+([a-z_]\w*)\s+(?:equals?|=)\s+(\d+)\s+to\s+(\d+)'),
    # "repeat from i = 1 to 10"
    re.compile(r'repeat\s+from\s+([a-z_]\w*)\s*=\s*(\d+)\s+to\s+(\d+)'),
    # "loop/for from 1 to 10"  — var defaults to 'i'
    re.compile(r'(?:loop|for|repeat)\s+(?:from\s+)?(\d+)\s+to\s+(\d+)'),
    # "for each number/i from 1 to 10" / "for i from 1 to 10"
    re.compile(r'for(?:\s+each(?:\s+number|\s+value)?)?\s+([a-z_]\w*)\s+(?:from|=)\s+(\d+)\s+to\s+(\d+)'),
    # "for i in range 1 to 10"
    re.compile(r'for\s+([a-z_]\w*)\s+in\s+range\s+(\d+)\s+to\s+(\d+)'),
    # HI: "i ko 1 se 10 tak chalao" / "1 se 10 tak loop chalao"
    re.compile(r'([a-z_]\w*)\s+ko\s+(\d+)\s+se\s+(\d+)\s+tak\s+(?:chalao?|ghoomao?)'),
    re.compile(r'(\d+)\s+se\s+(?:lekar\s+)?(\d+)\s+tak\s+(?:loop\s+chalao?|repeat\s+karo?|ghoomao?)'),
    # HI: "i 1 se 10 tak" (minimal)
    re.compile(r'([a-z_]\w*)\s+(\d+)\s+se\s+(\d+)\s+tak'),
]

def _try_loop(line):
    for pat in _LOOP_PATS:
        m = pat.search(line)
        if m:
            groups = m.groups()
            if len(groups) == 3:
                v, s, e = groups
                if not _is_var(v):          # could be (start, end) with no var
                    return ('for_start', 'i', v, e)
                return ('for_start', v, s, e)
            elif len(groups) == 2:          # no var captured
                s, e = groups
                return ('for_start', 'i', s, e)
    return None


# ════════════════════════════════════════════════════════════════
# 6.  KEYWORD-INTENT FALLBACK  (handles ANY Hinglish word order)
# ════════════════════════════════════════════════════════════════

# --- Stem sets: a word matches if it STARTS WITH any stem ----------
_S_ADD   = ('jod','add','plus','mila','jor','sum','total','addition')
_S_SUB   = ('hata','ghata','minus','subtract','nikal','differ','reduce','ghatao')
_S_MUL   = ('guna','multipl','product','times','gunakaro')
_S_DIV   = ('divid','bhag','taqseem','division')
_S_STORE = ('mein','me','mai','andar','rakh','daal','dal','store','save','put',
            'keep','into','dedo','denaa')
_S_PRINT = ('dikhao','dikha','batao','bata','likho','likh','bolo','bol',
            'print','show','display','output','write','say','speak','type','log')
_S_IF    = ('agar','jab','check','if','when','condition','dekho','dekh')
_S_ELSE  = ('warna','varna','otherwise','else','nahin_to','nahi_to','doosra')
_S_END   = ('khatam','bas','end','done','finish','complet','hogaya','stop','bahar','over')
_S_LOOP  = ('loop','repeat','chalao','chalo','ghoomao','ghumo','ghuma','har',
            'each','every','baar','bar','range','iterate','tak')
_S_GT    = ('bada','zyada','greater','more','above','bara','badaa','jyada')
_S_LT    = ('chota','chhota','kam','less','fewer','below','smaller')
_S_EQ    = ('barabar','equal','same','jitna','jaisa')
_S_NEQ   = ('nahi','nahin','not','different','alag','unequal')
_S_SQ    = ('square','squared','varg','power2')
_S_CUBE  = ('cube','cubed','ghan','power3')

# Hindi number words
_HI_NUMS = {
    'ek':'1','do':'2','teen':'3','char':'4','paanch':'5',
    'chhe':'6','saat':'7','aath':'8','nau':'9','das':'10',
    'gyarah':'11','barah':'12','bees':'20','tees':'30',
    'pachaas':'50','sau':'100',
    'one':'1','two':'2','three':'3','four':'4','five':'5',
    'six':'6','seven':'7','eight':'8','nine':'9','ten':'10',
}

# All stop words — these are NOT variable names
_STOPS = set(
    list(_S_ADD)+list(_S_SUB)+list(_S_MUL)+list(_S_DIV)+list(_S_STORE)+
    list(_S_PRINT)+list(_S_IF)+list(_S_ELSE)+list(_S_END)+list(_S_LOOP)+
    list(_S_GT)+list(_S_LT)+list(_S_EQ)+list(_S_NEQ)+list(_S_SQ)+list(_S_CUBE)
) | {
    'the','a','an','is','are','was','were','be','been','to','from','with',
    'by','on','at','for','of','and','or','but','it','i','we','he','she',
    'they','you','my','your','this','that','what','which','who','how',
    'aur','ya','jo','jab','tab','toh','ko','se','ka','ki','ke','ab','ek',
    'mai','mein','me','hum','tum','woh','yeh','yaar','bhai','ji','please',
    'zara','abhi','phir','fir','then','uski','uska','jis','kya',
    'number','num','var','variable','integer','int','float','value',
    'naam','name','called','named','result','answer','dono','sab',
}

def _has(words, stems):
    """True if any word starts with any stem."""
    return any(w.startswith(s) for w in words for s in stems)

def _get_nums(line):
    nums = re.findall(r'-?\d+(?:\.\d+)?', line)
    for w, n in _HI_NUMS.items():
        if re.search(r'\b' + w + r'\b', line):
            nums.append(n)
    return nums

def _pot_vars(words):
    """Words that could be variable names."""
    out = []
    for w in words:
        if w in _STOPS:
            continue
        if len(w) == 1:          # single letter: always a var
            out.append(w)
        elif re.match(r'^[a-z][a-z0-9_]{0,11}$', w) and not w.isdigit():
            out.append(w)
    return out

def _store_target(line, pvars):
    """Find result variable: the one appearing after mein/into/store/in."""
    for pat in (
        re.compile(r'(?:mein?|mai|me|into|in|andar)\s+([a-z_]\w*)'),
        re.compile(r'(?:store|save|put|keep)\s+(?:in(?:to)?\s+)?([a-z_]\w*)'),
        re.compile(r'([a-z_]\w*)\s+(?:mein?|mai|me)\s+(?:rakh|daal|stor|sav)'),
    ):
        for m in pat.finditer(line):
            v = m.group(1)
            if v in pvars:
                return v
    return pvars[-1] if pvars else None

def _assign_target(line, pvars):
    """Find variable being assigned to."""
    m = re.search(r'([a-z_]\w*)\s*=', line)
    if m and m.group(1) in pvars:
        return m.group(1)
    m = re.search(r'(?:set|let|banao|bana|create|make|define)\s+(?:a\s+)?(?:variable|number|var\s+)?([a-z_]\w*)', line)
    if m and m.group(1) in pvars:
        return m.group(1)
    m = re.search(r'([a-z_]\w*)\s+(?:mein?|me|mai|ko)\s+\S', line)
    if m and m.group(1) in pvars:
        return m.group(1)
    return pvars[0] if pvars else None

def _cond_from_kw(line, pvars, nums):
    """Build a condition from keyword detection."""
    var = pvars[0] if pvars else 'x'
    val = nums[0] if nums else (pvars[1] if len(pvars) > 1 else '0')
    words = re.findall(r'[a-z_]\w*', line)
    neg = _has(words, _S_NEQ)
    if _has(words, _S_GT):
        return f'{var} {"<=" if neg else ">"} {val}'
    if _has(words, _S_LT):
        return f'{var} {">=" if neg else "<"} {val}'
    if _has(words, _S_EQ):
        return f'{var} {"!=" if neg else "=="} {val}'
    return f'{var} != {val}' if neg else f'{var} == {val}'

def _keyword_parse(raw: str):
    """Last-resort: detect intent from keywords anywhere in the sentence."""
    line = _norm(raw)
    # Strip pure filler words
    for filler in ('bhai','yaar','ji','please','zara','dost','yar','boss'):
        line = re.sub(r'\b' + filler + r'\b', ' ', line)
    line = re.sub(r'\s+', ' ', line).strip()

    quoted  = re.findall(r'"([^"]*)"', line)
    clean   = _QUOTED.sub('QUOTED', line)
    words   = re.findall(r'[a-z_]\w*', clean)
    nums    = _get_nums(line)
    pvars   = _pot_vars(words)

    # ── End ──
    if _has(words, _S_END) and not pvars:
        return ('end_block',)
    # ── Else ──
    if _has(words, _S_ELSE) and not pvars:
        return ('else',)
    # ── Square / Cube ──
    if _has(words, _S_SQ) and pvars:
        v = pvars[0]; return ('assign', v, f'{v} * {v}')
    if _has(words, _S_CUBE) and pvars:
        v = pvars[0]; return ('assign', v, f'{v} * {v} * {v}')
    # ── Loop ──
    if _has(words, _S_LOOP) and len(nums) >= 2:
        lv = next((v for v in pvars if len(v)==1), 'i')
        return ('for_start', lv, nums[0], nums[1])
    # ── If ──
    if _has(words, _S_IF) and (pvars or nums):
        cond = _cond_from_kw(line, pvars, nums)
        if cond: return ('if_start', cond)
    # ── Print ──
    if _has(words, _S_PRINT):
        if quoted:   return ('print_str', quoted[0])
        if pvars:    return ('print_expr', pvars[-1])
        if nums:     return ('print_expr', nums[0])
    # ── Arithmetic ──
    op = None
    if   _has(words, _S_ADD): op = '+'
    elif _has(words, _S_SUB): op = '-'
    elif _has(words, _S_MUL): op = '*'
    elif _has(words, _S_DIV): op = '/'
    if op and len(pvars) >= 2:
        res = _store_target(line, pvars)
        ops = [v for v in pvars if v != res]
        if res and len(ops) >= 2:
            l, r = ops[0], ops[1]
            if op == '-' and 'from' in words: l, r = r, l
            return ('assign', res, f'{l} {op} {r}')
        if res and ops and nums:
            return ('assign', res, f'{ops[0]} {op} {nums[0]}')
    # ── Assignment ──
    if pvars and (nums or quoted):
        var = _assign_target(line, pvars)
        if var:
            val = nums[0] if nums else f'"{quoted[0]}"'
            return ('assign', var, val)
    return None


# ════════════════════════════════════════════════════════════════
# 7.  PUBLIC API
# ════════════════════════════════════════════════════════════════
def parse_natural_line(raw_line: str):
    """
    Parse one free-form English / Hinglish instruction.
    Returns an IR tuple, or None if nothing matched.
    """
    line = _norm(raw_line)
    if not line:
        return None

    # Priority: specific regex first → keyword fallback last
    return (
        _try_end(line)      or
        _try_else(line)     or
        _try_loop(line)     or
        _try_if(line)       or
        _try_pow(line)      or
        _try_arith(line)    or
        _try_assign(line)   or
        _try_print(line)    or
        _keyword_parse(line) or   # ← catches ANY remaining Hinglish
        None
    )
