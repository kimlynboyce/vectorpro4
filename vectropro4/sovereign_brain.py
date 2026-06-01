import json, os, re, hashlib
from datetime import datetime, timezone, timedelta

# ══════════════════════════════════════════════════════════════════════════════
# PATHS
# ══════════════════════════════════════════════════════════════════════════════
BRAIN_DIR = "vos_data"
MEMORY_FILE = os.path.join(BRAIN_DIR, "brain_memory.json")
MISFIRE_FILE = os.path.join(BRAIN_DIR, "brain_misfires.json")
INTENT_FILE = os.path.join(BRAIN_DIR, "brain_intents.json")
os.makedirs(BRAIN_DIR, exist_ok=True)

now_tt = lambda: (datetime.now(timezone.utc) - timedelta(hours=4)).replace(tzinfo=None)

# ══════════════════════════════════════════════════════════════════════════════
# MEMORY LAYER — what the brain knows about you
# ══════════════════════════════════════════════════════════════════════════════
DEFAULT_MEMORY = {
    "user_language": {}, # word → what it actually means to you
    "shorthand": {}, # "morning routine" → list of actions
    "preferences": {}, # "prefers health over finance when mood < 5"
    "corrections": [], # full correction history
    "intent_history": [], # last 50 intents with outcomes
    "drift_log": [], # weekly sync records
    "created": str(now_tt()),
    "last_updated": str(now_tt()),
    "total_interactions": 0,
    "total_corrections": 0,
}

def load_memory():
    try:
        if os.path.exists(MEMORY_FILE):
            with open(MEMORY_FILE) as f: return json.load(f)
    except: pass
    return DEFAULT_MEMORY.copy()

def save_memory(mem):
    mem["last_updated"] = str(now_tt())
    with open(MEMORY_FILE, "w") as f: json.dump(mem, f, indent=2)

def load_misfires():
    try:
        if os.path.exists(MISFIRE_FILE):
            with open(MISFIRE_FILE) as f: return json.load(f)
    except: pass
    return []

def save_misfires(misfires):
    with open(MISFIRE_FILE, "w") as f: json.dump(misfires, f, indent=2)

def load_intents():
    try:
        if os.path.exists(INTENT_FILE):
            with open(INTENT_FILE) as f: return json.load(f)
    except: pass
    return []

def save_intents(intents):
    with open(INTENT_FILE, "w") as f: json.dump(intents[-100:], f, indent=2) # keep last 100

# ══════════════════════════════════════════════════════════════════════════════
# INTENT TAXONOMY — what kinds of things you can mean
# ══════════════════════════════════════════════════════════════════════════════
INTENT_PATTERNS = {
    "health_log": {
        "keywords": ["water","glass","drank","drink","hydrate","sleep","slept","tired","fatigue",
                     "mood","feeling","energy","exhausted","sick","ill","headache","pain","ache",
                     "steps","walked","walk","weight","temp","temperature","heart","bpm","pulse",
                     "caffeine","coffee","tea","rest","nap","woke","wake","bed","morning",
                     "not feeling","head full","body weak","run down","under the weather",
                     "need rest","need sleep","feeling off","not myself","rough morning"],
        "action": "Log a health metric",
        "module": "VECTOR OS → Health",
        "category": "health",
    },
    "market_check": {
        "keywords": ["price","cost","how much","expensive","cheap","cheaper","afford","value",
                     "massy","namdevco","market","pricesmart","xtra foods","jta","persad",
                     "tomato","rice","flour","fish","carrot","pumpkin","pepper","grocery",
                     "provision","dasheen","cassava","plantain","banana","chicken","pork","beef",
                     "saltfish","salt fish","bake","bread","butter","cheese","milk","oil","sugar",
                     "going market","by the market","shop","shopping","supermarket","buy","purchase",
                     "pick up","grab","getting groceries","food prices","thing expensive",
                     "prices gone up","prices drop","sale","deal","budget shopping","weekly shop"],
        "action": "Check TT market prices",
        "module": "TT Market → Price Tracker",
        "category": "market",
    },
    "goal_update": {
        "keywords": ["goal","target","progress","achieve","working on","milestone","done","finished",
                     "complete","win","closer","stuck","behind","ahead","objective","aim","plan",
                     "moving forward","getting there","making progress","fell behind","back on track",
                     "small win","big win","almost there","not there yet","still working","grind",
                     "hustle","pushing through","stayed consistent","discipline","focus"],
        "action": "Update a goal or log progress",
        "module": "VECTOR OS → Goals",
        "category": "goals",
    },
    "decode_message": {
        "keywords": ["email","message","text","whatsapp","said","sent","wrote","replied","read",
                     "passive","aggressive","meaning","what did they mean","analyze","decode",
                     "what they really mean","read between the lines","something off","vibe wrong",
                     "tone weird","mixed signals","confusing message","not sure what they mean",
                     "interpret","subtext","between the lines","corporate speak","what you think",
                     "sounds wrong","red flag","what do u think they mean"],
        "action": "Decode a message through the Transparency Engine",
        "module": "Transparency Engine",
        "category": "transparency",
    },
    "financial_check": {
        "keywords": ["money","bill","salary","spend","spent","budget","afford","cost","ttec","wasa",
                     "bmobile","digicel","internet","debt","asset","worth","financial","cash",
                     "broke","tight","thing tight","funds low","funds good","payday","pay day",
                     "invoice","payment","owe","owes","collect","client not paying","late payment",
                     "deposit","savings","stash","rent","mortgage","loan","credit","bank","account",
                     "balance","overdraft","tax","vat","income","revenue","profit","loss","expense"],
        "action": "Review finances or log a bill",
        "module": "VECTOR OS → Finances or TT Market → Bills",
        "category": "finance",
    },
    "log_thought": {
        "keywords": ["thinking","thought","feeling","mind","stressed","anxious","happy","frustrated",
                     "excited","worried","idea","realized","noticed","wondering","reflecting",
                     "processing","overwhelmed","grateful","proud","disappointed","confused",
                     "uncertain","clarity","insight","aha moment","something hit me","just realized",
                     "been thinking","keep thinking","cant stop thinking","heavy","weight on me",
                     "head full","lot on my mind","need to vent","need to process","deep thought",
                     "mindset","perspective","mental","emotional","feeling some way"],
        "action": "Log a thought or mood entry",
        "module": "VECTOR OS → Mind",
        "category": "mind",
    },
    "task_action": {
        "keywords": ["task","todo","remind","do","need to","have to","must","should","schedule",
                     "meeting","deadline","appointment","urgent","priority","follow up","check on",
                     "call","email","send","submit","deliver","complete by","due","overdue",
                     "dont forget","remember to","on my list","add to list","pending","backlog",
                     "waiting on","blocked","next step","action item","to get done","errands",
                     "run an errand","thing to do","things to handle","need to handle"],
        "action": "Add or update a task",
        "module": "VECTOR OS → Tasks",
        "category": "tasks",
    },
    "decision_help": {
        "keywords": ["decide","decision","choice","should i","options","pros","cons","weighing",
                     "torn","not sure","thinking about","considering","risk","move forward","dilemma",
                     "which one","either or","go or no go","worth it","not worth it","risky",
                     "safe bet","gut feeling","instinct","second guess","overthinking",
                     "what would you do","advice","opinion","thoughts on","makes sense",
                     "on the fence","leaning toward","not convinced","need to decide","time to decide"],
        "action": "Run a decision analysis",
        "module": "VECTOR OS → Decisions",
        "category": "decisions",
    },
    "idea_capture": {
        "keywords": ["idea","concept","what if","imagine","could we","build","create","invention",
                     "thought of","came to me","brainstorm","vision","plan","possibility","potential",
                     "spark","just thought","random thought","hear me out","something interesting",
                     "new concept","new approach","different angle","innovative","creative",
                     "startup","business idea","product idea","feature idea","improvement","solution",
                     "opportunity","gap in the market","untapped","nobody doing this","could work"],
        "action": "Capture an idea",
        "module": "VECTOR OS → Ideas",
        "category": "ideas",
    },
    "weather_check": {
        "keywords": ["weather","rain","hot","cold","temperature","outside","forecast","umbrella",
                     "humid","wind","sun","cloud","storm","drizzle","showers","thunder","lightning",
                     "go out","going outside","wet","dry","heat","cool down","breeze","heavy rain",
                     "it raining","it hot","it cold","what the weather","how the weather","nice day",
                     "rough weather","hurricane","tropical","wet season","dry season","flooding"],
        "action": "Check the weather",
        "module": "Command Center → Weather or TT Market → Weather",
        "category": "weather",
    },
    "crm_action": {
        "keywords": ["client","project","service","invoice","customer","follow up","proposal",
                     "contract","meeting","quote","business","deal","account","lead","prospect",
                     "new client","lost client","client problem","client complaint","deliverable",
                     "milestone","scope","payment due","outstanding","collection","retainer",
                     "partnership","collaboration","vendor","supplier","negotiation","close deal",
                     "sign contract","onboard","offboard","feedback","review","rating","testimonial"],
        "action": "Manage a client, project or service",
        "module": "Service Management",
        "category": "crm",
    },
    "search": {
        "keywords": ["search","find","look up","google","what is","who is","where","how to",
                     "news","article","read","show me","tell me about","information on","research",
                     "learn about","find out","check","verify","confirm","fact check","latest on",
                     "update on","what happened","current","recent","today in","breaking"],
        "action": "Search for information",
        "module": "Command Center → Search",
        "category": "search",
    },
    "receipt_scan": {
        "keywords": ["receipt","scan","scanned","total","bill","spent at","grocery bill",
                     "how much spent","shopping total","paid at","checkout","sync receipt",
                     "log receipt","upload receipt","take photo","photo of receipt","picture of bill"],
        "action": "Scan or log a grocery receipt",
        "module": "Service Management → Receipt Scanner",
        "category": "market",
    },
    "invoice_generate": {
        "keywords": ["invoice","generate invoice","make invoice","create invoice","send invoice",
                     "receipt for client","bill client","charge client","payment request",
                     "professional receipt","official receipt","download invoice"],
        "action": "Generate a professional invoice",
        "module": "Service Management → Invoice Generator",
        "category": "crm",
    },
}

# Tone detection
URGENT_SIGNALS = ["asap","urgent","now","immediately","quick","fast","right now","emergency"]
CASUAL_SIGNALS = ["maybe","whenever","at some point","eventually","no rush","chill","relax"]
NEGATIVE_SIGNALS = ["frustrated","annoyed","tired of","sick of","can't","won't","fail","wrong","broken"]
POSITIVE_SIGNALS = ["great","love","excited","happy","works","perfect","yes","good","nice"]

# ══════════════════════════════════════════════════════════════════════════════
# CONTEXT READER — reads SOVEREIGN data to inform interpretation
# ══════════════════════════════════════════════════════════════════════════════
def read_context(session_state):
    """Pulls live context from SOVEREIGN's existing data layers."""
    ctx = {}
    try:
        h = session_state.get("health", {})
        ctx["mood"] = h.get("mood", 5)
        ctx["sleep"] = h.get("sleep_hrs", 7)
        ctx["water"] = h.get("water", 0)
        ctx["water_goal"] = h.get("hydration_goal", 8)
        ctx["low_mood"] = ctx["mood"] <= 3
        ctx["sleep_debt"] = ctx["sleep"] < 6
        ctx["dehydrated"] = ctx["water"] < ctx["water_goal"] * 0.5
        ctx["overwhelmed"] = ctx["low_mood"] or ctx["sleep_debt"]
    except: pass

    try:
        goals = session_state.get("goals", [])
        ctx["active_goals"] = [g["name"] for g in goals if g.get("status") == "Active"]
        ctx["stalled_goals"] = [g["name"] for g in goals if g.get("status") == "Active" and g.get("progress", 0) < 15]
        ctx["has_goals"] = len(ctx["active_goals"]) > 0
    except: pass

    try:
        decisions = session_state.get("decisions", [])
        ctx["pending_decisions"] = [d["title"] for d in decisions if d.get("recommendation") in ["THINK MORE","PROCEED WITH CAUTION"]]
    except: pass

    try:
        brain_data = session_state.get("tt_conv", {})
        nd = brain_data.get("namdevco", {})
        massy = brain_data.get("massy", {})
        spikes = []
        for item, logs in {**nd, **massy}.items():
            if len(logs) >= 2:
                curr, prev = logs[-1]["price"], logs[-2]["price"]
                if prev > 0 and abs((curr-prev)/prev) > 0.12:
                    spikes.append(item)
        ctx["market_spikes"] = spikes
    except: pass

    return ctx

# ══════════════════════════════════════════════════════════════════════════════
# INTENT ENGINE — the core interpreter
# ══════════════════════════════════════════════════════════════════════════════
def interpret_intent(raw_input: str, session_state=None, memory=None):
    """
    Takes raw user input and returns a structured intent object with:
    - What the system thinks you mean
    - Confidence score (0-100)
    - Context used to reach that interpretation
    - Contradiction flags
    - Metadata tags
    - Suggested next steps
    """
    if memory is None: memory = load_memory()
    text = raw_input.lower().strip()
    words = re.findall(r'\b\w+\b', text)
    ctx = read_context(session_state) if session_state else {}

    # ── Check user's personal language first ──
    personal_override = None
    for phrase, meaning in memory.get("user_language", {}).items():
        if phrase.lower() in text:
            personal_override = meaning
            break

    # ── Check shorthand commands ──
    shorthand_match = None
    for short, expansion in memory.get("shorthand", {}).items():
        if short.lower() in text:
            shorthand_match = {"trigger": short, "expands_to": expansion}
            break

    # ── Score each intent pattern ──
    scores = {}
    for intent_name, pattern in INTENT_PATTERNS.items():
        hits = sum(1 for kw in pattern["keywords"] if kw in text)
        if hits > 0:
            scores[intent_name] = hits

    # ── Pick best match ──
    best_intent = None
    best_score = 0
    if scores:
        best_intent = max(scores, key=scores.get)
        best_score = scores[best_intent]

    # ── Confidence calculation ──
    confidence = 0
    reasoning = []

    if personal_override:
        confidence += 40
        reasoning.append(f"You've used similar phrasing before and corrected the system to mean: '{personal_override}'")

    if best_intent and best_score > 0:
        kw_count = len(INTENT_PATTERNS[best_intent]["keywords"])
        kw_conf = min(50, int((best_score / kw_count) * 150))
        confidence += kw_conf
        reasoning.append(f"Matched {best_score} keyword(s) for intent '{best_intent}'")

    if shorthand_match:
        confidence += 20
        reasoning.append(f"Shorthand command detected: '{shorthand_match['trigger']}'")

    # Context boosts
    if best_intent == "health_log" and (ctx.get("dehydrated") or ctx.get("sleep_debt")):
        confidence += 10
        reasoning.append("Context: health metrics show you may need to log something")

    if best_intent == "market_check" and ctx.get("market_spikes"):
        confidence += 10
        reasoning.append(f"Context: active price spikes detected in {', '.join(ctx.get('market_spikes', [])[:2])}")

    if best_intent == "decision_help" and ctx.get("pending_decisions"):
        confidence += 10
        reasoning.append(f"Context: you have {len(ctx.get('pending_decisions', []))} unresolved decision(s)")

    # Length and specificity
    if len(words) > 10: confidence += 5; reasoning.append("Detailed input — more signal to work with")
    if len(words) < 3: confidence -= 10; reasoning.append("Very short input — less context to interpret")

    confidence = max(0, min(100, confidence))

    # ── Tone detection ──
    tone = "neutral"
    if any(w in text for w in URGENT_SIGNALS): tone = "urgent"
    elif any(w in text for w in NEGATIVE_SIGNALS): tone = "frustrated"
    elif any(w in text for w in POSITIVE_SIGNALS): tone = "positive"
    elif any(w in text for w in CASUAL_SIGNALS): tone = "casual"

    # ── Metadata tags ──
    tags = []
    if tone == "urgent": tags.append("URGENT")
    if tone == "frustrated": tags.append("SENTIMENT-DRIVEN")
    if ctx.get("overwhelmed"): tags.append("SIMPLIFIED-MODE")
    if best_intent: tags.append(INTENT_PATTERNS[best_intent]["category"].upper())
    if shorthand_match: tags.append("SHORTHAND")

    # ── Contradiction detection ──
    contradictions = []
    if best_intent == "financial_check":
        active = ctx.get("active_goals", [])
        fin_goals = [g for g in active if any(w in g.lower() for w in ["save","money","budget","financial","debt"])]
        if fin_goals:
            contradictions.append(f"You have a financial goal '{fin_goals[0]}' — does this action support or conflict with it?")

    if best_intent == "market_check" and ctx.get("overwhelmed"):
        contradictions.append("Your mood and sleep data suggest you're running low. Market research can wait — is this urgent?")

    # ── Suggested next steps ──
    next_steps = []
    if best_intent:
        next_steps.append(f"Go to {INTENT_PATTERNS[best_intent]['module']}")
    if ctx.get("dehydrated"):
        next_steps.append("Log water intake — you're below 50% of your daily goal")
    if ctx.get("stalled_goals"):
        next_steps.append(f"Update progress on '{ctx['stalled_goals'][0]}'")
    if ctx.get("pending_decisions"):
        next_steps.append(f"Resolve pending decision: '{ctx['pending_decisions'][0][:40]}'")

    # ── Build intent object ──
    intent_id = hashlib.md5(f"{raw_input}{str(now_tt())}".encode()).hexdigest()[:8]

    result = {
        "id": intent_id,
        "raw_input": raw_input,
        "timestamp": str(now_tt()),
        "interpreted_as": INTENT_PATTERNS[best_intent]["action"] if best_intent else "Unknown intent",
        "module": INTENT_PATTERNS[best_intent]["module"] if best_intent else "Unknown",
        "category": INTENT_PATTERNS[best_intent]["category"] if best_intent else "unknown",
        "confidence": confidence,
        "needs_confirm": confidence < 80,
        "tone": tone,
        "tags": tags,
        "reasoning": reasoning,
        "contradictions": contradictions,
        "next_steps": next_steps[:3],
        "shorthand": shorthand_match,
        "personal_override":personal_override,
        "context_used": {k:v for k,v in ctx.items() if v},
        "confirmed": None, # filled in after user confirms/corrects
        "correction": None, # filled in if user corrects
        "outcome": None, # filled in after execution
    }

    return result

# ══════════════════════════════════════════════════════════════════════════════
# FEEDBACK LOOP — what happens after the user confirms or corrects
# ══════════════════════════════════════════════════════════════════════════════
def confirm_intent(intent: dict, confirmed: bool, correction: str = None):
    """
    Call this when the user confirms or corrects the interpretation.
    Updates memory so the brain learns.
    """
    memory = load_memory()
    misfires = load_misfires()
    intents = load_intents()

    intent["confirmed"] = confirmed
    intent["correction"] = correction
    intent["outcome"] = "confirmed" if confirmed else "corrected"

    memory["total_interactions"] += 1

    if not confirmed and correction:
        # Log the misfire
        memory["total_corrections"] += 1
        misfire = {
            "id": intent["id"],
            "timestamp": str(now_tt()),
            "raw_input": intent["raw_input"],
            "interpreted": intent["interpreted_as"],
            "correction": correction,
            "confidence": intent["confidence"],
        }
        misfires.append(misfire)

        # Update personal language model
        # Extract key phrases from the raw input and map to correction
        words = re.findall(r'\b\w{4,}\b', intent["raw_input"].lower())
        for word in words[:3]: # learn from top 3 meaningful words
            if word not in memory["user_language"]:
                memory["user_language"][word] = correction
            # If same word has been corrected 3+ times, reinforce strongly
            correction_count = sum(1 for m in misfires if word in m.get("raw_input","").lower())
            if correction_count >= 3:
                memory["user_language"][word] = correction

    # Add to intent history
    memory["intent_history"].append({
        "timestamp": intent["timestamp"],
        "input": intent["raw_input"][:60],
        "category": intent["category"],
        "confidence": intent["confidence"],
        "confirmed": confirmed,
    })
    memory["intent_history"] = memory["intent_history"][-50:] # keep last 50

    intents.append(intent)
    save_memory(memory)
    save_misfires(misfires)
    save_intents(intents)

    return intent

# ══════════════════════════════════════════════════════════════════════════════
# SHORTHAND TRAINER — teach the brain your shortcuts
# ══════════════════════════════════════════════════════════════════════════════
def add_shorthand(trigger: str, expansion: str):
    memory = load_memory()
    memory["shorthand"][trigger.lower().strip()] = expansion
    save_memory(memory)

def add_preference(preference: str):
    memory = load_memory()
    key = hashlib.md5(preference.encode()).hexdigest()[:8]
    memory["preferences"][key] = {"text": preference, "added": str(now_tt())}
    save_memory(memory)

# ══════════════════════════════════════════════════════════════════════════════
# BRAIN STATS — for the weekly sync
# ══════════════════════════════════════════════════════════════════════════════
def get_brain_stats():
    memory = load_memory()
    misfires = load_misfires()
    intents = load_intents()

    total = memory.get("total_interactions", 0)
    corrected= memory.get("total_corrections", 0)
    accuracy = round(((total - corrected) / total * 100), 1) if total > 0 else 0

    # Most common categories
    cats = {}
    for i in intents:
        c = i.get("category","unknown")
        cats[c] = cats.get(c, 0) + 1
    top_cats = sorted(cats.items(), key=lambda x: x[1], reverse=True)[:3]

    # Most common misfires
    misfire_patterns = {}
    for m in misfires:
        cat = m.get("interpreted","unknown")
        misfire_patterns[cat] = misfire_patterns.get(cat, 0) + 1

    return {
        "total_interactions": total,
        "total_corrections": corrected,
        "accuracy_pct": accuracy,
        "personal_words": len(memory.get("user_language", {})),
        "shorthands": len(memory.get("shorthand", {})),
        "top_categories": top_cats,
        "misfire_patterns": misfire_patterns,
        "last_updated": memory.get("last_updated","Never"),
    }

# ══════════════════════════════════════════════════════════════════════════════
# SIMPLIFIED MODE — when overwhelmed, strip everything back
# ══════════════════════════════════════════════════════════════════════════════
def is_simplified_mode(session_state):
    ctx = read_context(session_state)
    return ctx.get("overwhelmed", False)

def get_simplified_message(session_state):
    ctx = read_context(session_state)
    msgs = []
    if ctx.get("low_mood"): msgs.append(f"Mood is at {ctx.get('mood')}/10")
    if ctx.get("sleep_debt"): msgs.append(f"Only {ctx.get('sleep')}h sleep logged")
    if ctx.get("dehydrated"): msgs.append(f"Water at {ctx.get('water')}/{ctx.get('water_goal')} glasses")
    return " · ".join(msgs) if msgs else "Systems running lean today"

# ══════════════════════════════════════════════════════════════════════════════
# WEEKLY DRIFT SYNC
# ══════════════════════════════════════════════════════════════════════════════
def run_drift_sync(corrections: list):
    """
    User reviews and corrects what the brain thinks it knows.
    Call this during the weekly sync session.
    """
    memory = load_memory()
    sync_record = {
        "timestamp": str(now_tt()),
        "corrections": corrections,
        "words_before": len(memory.get("user_language", {})),
    }
    for old_meaning, new_meaning in corrections:
        for word, meaning in memory["user_language"].items():
            if meaning == old_meaning:
                memory["user_language"][word] = new_meaning
    sync_record["words_after"] = len(memory.get("user_language", {}))
    memory["drift_log"].append(sync_record)
    save_memory(memory)
    return sync_record

