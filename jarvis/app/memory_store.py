import os
import uuid
import re
import threading
from datetime import datetime

from app.config import DATA_DIR
from app.storage import read_json, write_json

FACTS_FILE = os.path.join(DATA_DIR, "facts.json")
MISSIONS_FILE = os.path.join(DATA_DIR, "missions.json")
MEMORY_FILE = FACTS_FILE # Alias for backwards compatibility in unit/integration tests

from difflib import SequenceMatcher

_memory_lock = threading.RLock()

SYNONYM_MAP = {
    "submit": {"deadline", "due", "date", "july", "completion", "finish"},
    "submission": {"deadline", "due", "date", "july", "completion", "finish"},
    "project": {"capstone", "jarvis", "system", "app"},
    "when": {"deadline", "date", "time", "due"},
    "how": {"tone", "respond", "prefer", "explanations", "style"},
    "respond": {"explanations", "explanation", "tone", "style", "prefer"},
    "response": {"explanations", "explanation", "tone", "style", "prefer"},
    "answer": {"explanations", "explanation", "tone", "style", "prefer"},
    "prefer": {"like", "choose", "want"},
    "major": {"b.tech", "cs", "computer", "science", "field", "degree"},
    "degree": {"b.tech", "cs", "computer", "science", "major"},
    "university": {"amrita", "college", "school"},
    "college": {"amrita", "university", "school"}
}

# Words that say nothing about the subject
FILLER = {"i", "me", "am", "are", "and", "or", "for", "in", "it", "this", "with", "about", "can", "should",
           "please", "tell", "know", "have", "has", "had", "did", "does", "say", "said", "will", "be", "we", "your",
           "which", "there", "some", "any", "from", "by", "if", "so", "not", "user", "want", "need", "help", "give"}

def _is_fact_store(data) -> bool:
    return isinstance(data, dict) and isinstance(data.get("facts", []), list) and all(
        isinstance(f, dict) and isinstance(f.get("fact"), str) for f in data.get("facts", []))

def _is_mission_store(data) -> bool:
    missions = data.get("missions", []) if isinstance(data, dict) else data
    return isinstance(missions, list) and all(
        isinstance(m, dict) and isinstance(m.get("tasks", []), list)
        and all(isinstance(t, dict) for t in m.get("tasks", []))
        for m in missions)

def load_memory() -> dict:
    with _memory_lock:
        data = read_json(FACTS_FILE, {"facts": []}, _is_fact_store)
        modified = False
        if "facts" not in data:
            data["facts"] = []
            modified = True
        for f in data["facts"]:
            if "id" not in f:
                f["id"] = str(uuid.uuid4())
                modified = True
            if "created_at" not in f:
                f["created_at"] = datetime.now().isoformat()
                modified = True
        if modified:
            save_memory(data)
        return data

def save_memory(data: dict):
    with _memory_lock:
        write_json(FACTS_FILE, data)

def clean_text_for_matching(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)
    words = text.split()
    stop_words = {"when", "is", "my", "what", "who", "where", "to", "the", "a", "an", "do", "you", "remember", "that", "at", "on", "was", "how", "details", "of", "check"}
    filtered_words = [w for w in words if w not in stop_words]
    return " ".join(filtered_words)

def add_fact(fact_text: str) -> dict:
    with _memory_lock:
        data = load_memory()
        
        # Pre-storage similarity check using difflib.SequenceMatcher
        incoming_clean = clean_text_for_matching(fact_text)
        incoming_sorted = " ".join(sorted(incoming_clean.split())) if incoming_clean else fact_text.lower().strip()
        
        for f in data.get("facts", []):
            existing_clean = clean_text_for_matching(f["fact"])
            existing_sorted = " ".join(sorted(existing_clean.split())) if existing_clean else f["fact"].lower().strip()
            
            score = SequenceMatcher(None, incoming_sorted, existing_sorted).ratio()
            if score >= 0.85:
                # Update the existing memory's last accessed timestamp instead of mutating created_at
                f["last_accessed_at"] = datetime.now().isoformat()
                save_memory(data)
                f_copy = dict(f)
                f_copy["status"] = "acknowledged"
                return f_copy
                
        new_fact = {
            "id": str(uuid.uuid4()),
            "fact": fact_text.strip(),
            "created_at": datetime.now().isoformat()
        }
        data["facts"].append(new_fact)
        save_memory(data)
        new_fact_copy = dict(new_fact)
        new_fact_copy["status"] = "created"
        return new_fact_copy

def word_stems(text: str) -> set:
    words = clean_text_for_matching(text).split()
    return {re.sub(r"(?:ing|ed|es|s)$", "", w) if len(w) > 4 else w for w in words}

def find_facts(query_text: str, limit: int = 5) -> list:
    """Returns the saved facts that share words with the query, best match first."""
    query = word_stems(query_text) - FILLER
    related = set()
    for word in clean_text_for_matching(query_text).split():
        related |= word_stems(" ".join(SYNONYM_MAP.get(word, ())))
    scored = []
    for fact in load_memory()["facts"]:
        words = word_stems(fact["fact"])
        score = len(words & query) + 0.4 * len(words & (related - query))
        if score:
            scored.append((score / (len(words) + 5), fact))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [fact for _, fact in scored[:limit]]

def recall_facts(query_text: str) -> dict:
    """Returns the best matching stored fact and a confidence score between 0.0 and 1.0."""
    with _memory_lock:
        data = load_memory()
        facts = data.get("facts", [])
        if not facts:
            return {"fact": None, "confidence": 0.0}
            
        query_cleaned = clean_text_for_matching(query_text)
        if not query_cleaned:
            return {"fact": None, "confidence": 0.0}
            
        query_words_sorted_original = " ".join(sorted(query_cleaned.split()))
        
        best_item = None
        best_score = 0.0
        
        # 1. Try original lexical matching
        for item in facts:
            fact_text = item["fact"]
            fact_cleaned = clean_text_for_matching(fact_text)
            if not fact_cleaned:
                continue
            fact_words_sorted = " ".join(sorted(fact_cleaned.split()))
            score = SequenceMatcher(None, query_words_sorted_original, fact_words_sorted).ratio()
            if score > best_score:
                best_score = score
                best_item = item
                
        # 2. Try synonym expansion fallback if lexical matching confidence is low
        if best_score < 0.50 or not best_item:
            expanded_words = []
            for word in query_cleaned.split():
                expanded_words.append(word)
                if word in SYNONYM_MAP:
                    expanded_words.extend(SYNONYM_MAP[word])
            query_words_sorted_expanded = " ".join(sorted(set(expanded_words)))
            
            best_item_exp = None
            best_score_exp = 0.0
            
            for item in facts:
                fact_text = item["fact"]
                fact_cleaned = clean_text_for_matching(fact_text)
                if not fact_cleaned:
                    continue
                fact_words_sorted = " ".join(sorted(fact_cleaned.split()))
                score = SequenceMatcher(None, query_words_sorted_expanded, fact_words_sorted).ratio()
                if score > best_score_exp:
                    best_score_exp = score
                    best_item_exp = item
                    
            if best_score_exp >= 0.50 and best_item_exp:
                best_item = best_item_exp
                best_score = best_score_exp
                
        if best_score < 0.50 or not best_item:
            return {
                "fact": None,
                "confidence": 0.0
            }
            
        return {
            "fact": best_item["fact"],
            "confidence": round(best_score, 2),
            "created_at": best_item.get("created_at")
        }

def delete_fact(fact_id: str) -> bool:
    """Deletes a fact by its unique ID. Returns True if found and deleted, False otherwise."""
    with _memory_lock:
        data = load_memory()
        facts = data.get("facts", [])
        initial_len = len(facts)
        new_facts = [f for f in facts if f["id"] != fact_id]
        if len(new_facts) == initial_len:
            return False
        data["facts"] = new_facts
        save_memory(data)
        return True

def load_missions() -> list:
    """Loads all missions from missions.json."""
    with _memory_lock:
        data = read_json(MISSIONS_FILE, [], _is_mission_store)
        missions = data.get("missions", []) if isinstance(data, dict) else data

        modified = isinstance(data, dict)  # an old format, saved again as a list
        for m in missions:
            if "id" not in m:
                m["id"] = str(uuid.uuid4())
                modified = True
            if "created_at" not in m:
                m["created_at"] = datetime.now().isoformat()
                modified = True
            if "title" not in m:
                m["title"] = m.get("goal") or "Mission"
                modified = True
            if "goal" not in m:
                m["goal"] = m.get("title", "")
                modified = True
            if "tasks" not in m:
                m["tasks"] = []
                modified = True
            for t in m["tasks"]:
                if "id" not in t:
                    t["id"] = str(uuid.uuid4())
                    modified = True
                if "text" not in t and "title" in t:
                    t["text"] = t["title"]
                    modified = True
                if "title" not in t and "text" in t:
                    t["title"] = t["text"]
                    modified = True
        if modified:
            save_missions(missions)
        return missions

def save_missions(missions: list):
    """Saves missions back to missions.json."""
    with _memory_lock:
        write_json(MISSIONS_FILE, missions)

def derive_mission_title(goal: str) -> str:
    """Derives a concise capitalized title starting with 'Mission: ' from the user's goal."""
    cleaned = goal.strip()
    if "capstone" in cleaned.lower():
        return "Mission: JARVIS Capstone"
    
    # "Create a mission to learn Rust" -> "learn Rust"
    cleaned = re.sub(r'^(?:(?:please|can you|could you)\s+)*(?:create|start|add|make|set up|plan|new)\s+(?:(?:a|the|new|another)\s+)*mission\b\s*(?:to|for|about|called|:)?\s*', '', cleaned, flags=re.IGNORECASE) or cleaned
    cleaned = re.sub(r'^(?:goal|mission)\s*:\s*', '', cleaned, flags=re.IGNORECASE) or cleaned
    # Remove common goal prefixes and verbs
    cleaned = re.sub(r'^(help me |please |i want to |i need to |let\'s )', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'^(finish |complete |do |work on |build |make |deploy |create |setup |run |test |write |implement |add |fix |update )', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'^(my |the |a |an |some )', '', cleaned, flags=re.IGNORECASE)
    
    # Clean words length
    words = cleaned.split()
    if len(words) > 4:
        capitalized = " ".join(w.capitalize() for w in words[:4])
        return f"Mission: {capitalized}..."
    else:
        capitalized = " ".join(w.capitalize() for w in words)
        return f"Mission: {capitalized}"

def add_mission(title: str, goal: str, tasks: list) -> dict:
    """Creates a new mission in missions.json and returns it."""
    with _memory_lock:
        missions = load_missions()
        
        # Check if a mission with the same title already exists
        for m in missions:
            if m["title"].lower() == title.lower():
                return m
                
        structured_tasks = []
        for t in tasks:
            structured_tasks.append({
                "id": str(uuid.uuid4()),
                "text": t.strip(),
                "completed": False
            })
            
        new_mission = {
            "id": str(uuid.uuid4()),
            "title": title.strip(),
            "goal": goal.strip(),
            "tasks": structured_tasks,
            "created_at": datetime.now().isoformat(),
            "status": "active"
        }
        missions.append(new_mission)
        save_missions(missions)
        return new_mission

def toggle_mission_task(mission_id: str, task_id: str) -> bool:
    """Toggles the completion status of a task inside a mission. Returns True if updated."""
    with _memory_lock:
        missions = load_missions()
        updated = False
        for m in missions:
            if m["id"] == mission_id:
                for t in m["tasks"]:
                    if t["id"] == task_id:
                        t["completed"] = not t["completed"]
                        updated = True
                        break
                if updated:
                    break
        if updated:
            save_missions(missions)
        return updated

def set_task_done(mission_id: str, task_id: str, done: bool) -> bool:
    """Ticks a task on or off. Returns False when there is no such task."""
    with _memory_lock:
        missions = load_missions()
        for m in missions:
            for t in m["tasks"]:
                if m["id"] == mission_id and t["id"] == task_id:
                    t["completed"] = done
                    save_missions(missions)
                    return True
        return False

def delete_mission(mission_id: str) -> bool:
    """Deletes a mission by ID. Returns True if deleted."""
    with _memory_lock:
        missions = load_missions()
        initial_len = len(missions)
        new_missions = [m for m in missions if m["id"] != mission_id]
        if len(new_missions) == initial_len:
            return False
        save_missions(new_missions)
        return True

def clear_memory_store():
    with _memory_lock:
        write_json(FACTS_FILE, {"facts": []})
        write_json(MISSIONS_FILE, [])

def clear_facts():
    with _memory_lock:
        write_json(FACTS_FILE, {"facts": []})
