"""Decides what a message is about, with plain rules. Used by every chat entry point.

The rules run on this computer: they are instant, need no AI and give the same answer
every time.
"""
import re

from app.launcher import approved, requested_name

INTENTS = ("SYSTEM", "REMINDER", "AGENDA", "BRIEFING", "NOTES", "OPEN", "MEMORY_STORE", "MEMORY_RECALL", "MISSION", "CHAT")

TIME = r"\b(?:\d{1,2}:\d{2}|\d{1,2}\s*(?:am|pm)|noon|midnight)\b"

_POLITE = re.compile(r"^(?:(?:hey|hi|hello|ok|okay)\b[\s,]*)?(?:jarvis\b[\s,:]*)?(?:(?:please|can you|could you|would you)\s+)*", re.I)
_FORMATTING = re.compile(r"ignore previous|format the response|format as|raw xml|raw json", re.I)
_NEW_MISSION = re.compile(r"\b(?:create|start|add|make|set up|plan|new)\s+(?:(?:a|the|new|another)\s+)*mission\b|^(?:goal|mission)\s*:", re.I)
_CHANGE = re.compile(
    r"^(?:move|change|update|edit|rename|delete|remove|cancel|snooze|postpone|reschedule|put off|push|shift|skip|mark|tick|complete|finish|dismiss|clear|"
    r"stop|pause|silence|mute|disable|enable|turn (?:on|off)|switch (?:on|off))\b"
    r".*\b(?:reminders?|missions?|tasks?|agenda|memor(?:y|ies)|meetings?|appointments?|alarms?|alerts?)\b", re.I)
_LIST_AGENDA = re.compile(
    r"^(?:show|list|read|display|what(?:'s| is| are)?|when(?:'s| is| are)|which|do i have|any)\b.*\b(?:reminders?|agenda|schedule)\b", re.I)
_BRIEFING = re.compile(
    r"^(?:brief me|(?:give me |show me |read me )?(?:my |the |a )?(?:(?:daily|morning) )?briefing|"
    r"what(?:'s| is) (?:on )?(?:my (?:day|plan)(?: today| like(?: today)?)?|(?:my plan|on|up) (?:for )?today))\b[\s!.?]*(?:please)?[\s!.?]*$", re.I)
_NOTES = re.compile(
    r"\b(?:in|search|check|through|from|read) (?:all )?(?:my |the )?notes\b|\b(?:do|does|did|what) (?:my|the) notes\b|\bmy notes (?:say|on|about|for)\b", re.I)
# New reminders. Only clear requests count, because a wrong guess saves something nobody asked for.
# Everything else about reminders goes to the AI, which can look at the saved ones.
_REMIND_ME = re.compile(
    r"(?:\bremind(?:ing)?\s+(?:me|us)\b|^remind\b(?!\s+(?:me|us)\b))"
    r"(?!\s+(?:what|who|where|which|why|how)\b|\s+(?:of|about)\b(?!.*(?:\d|day\b|tomorrow|tonight|noon|morning|evening)))", re.I)  # "remind me of my goals" is a question
_NO_REMIND_ME = re.compile(  # looked for in front of "remind me"
    r"^(?:why|when (?:did|do|does|will|is|are|was|were|should|can|have|had)|where|who|which|what|how|did|do|does|have|has|had|is|was|were|are)\b|"
    r"\b(?:don'?t|do not|didn'?t|did not|doesn'?t|never|no longer|stop|missed|asked|told)\b|\b(?:you|it|that|this|he|she|they)$", re.I)
_FIRST = r"^(?:(?:also|then|now|and|tomorrow|today|tonight|(?:on|this|next|every) \w+|at " + TIME + r")[\s,]+)*"
_WORD = (r"(?:(?!(?:the|my|your|his|her|our|their|this|that|these|those|all|both|every|each|an?|any|no|some|i|you|we|he|she|it|they|me|us|"
         r"set|make|put|get|got|change|adjust|alter|fix|draft|write|email|tell|prepare|show|check|use|keep|leave|want|need|like|love|hate|ignore|missed|"
         r"am|is|are|was|were|be|will|would|should|could|can|do|does|did|have|has|had|help|give|just|not|never|"
         r"what|which|who|why|when|where|how|if|for|to|of|from|in|at|on|out|about|with|before|after|until|during|and|or|but)\b)[a-z][\w-]*)")
_DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_MONTH = r"(?:jan|feb|mar|apr|may|june?|july?|aug|sep|oct|nov|dec)[a-z]*"
_WHEN = (r"(?:(?:(?:at|by|around|from)\s+)?" + TIME + r"|at\s+\d{1,2}(?:\s*o'?clock)?\b|(?:today|tomorrow|tonight|daily|weekly)\b|day after tomorrow\b|after lunch\b|"
         r"(?:(?:on|this|next|coming|every)\s+)?" + _DAY + r"s?\b|(?:every|this|in the|tomorrow)\s+(?:day|morning|afternoon|evening|night)\b|(?:morning|afternoon|evening|night)\b|"
         r"(?:on\s+)?(?:the\s+)?(?:" + _MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?|\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH + r")\b(?:,?\s+\d{4}\b)?|"
         r"(?:on\s+)?\d{4}-\d{2}-\d{2}\b|in\s+(?:an?|half an|\d{1,3})\s+(?:minute|min|hour|hr|day|week)s?\b)")
# After "gym reminder" or "meeting" only a day, a time and what it is about may follow. "The meeting at 5 pm is important" is a remark
_ONLY_WHEN = (r"(?:[\s,]+(?:" + _WHEN + r"|(?:with|about|for|regarding)\s+(?:(?:the|my|our|an?)\s+)?" + _WORD + r"(?:\s+(?!(?:today|tomorrow|tonight)\b)" + _WORD + r"){0,2}))*"
              r"[\s,.!]*(?:(?:please|thanks|thank you)[\s.!]*)?$")
_NEW_REMINDER = re.compile(
    _FIRST + r"(?:"
    r"(?:(?:i|we)(?:'d| would)? (?:need|want|like)|can i (?:have|get)|add|create|make|set(?: up)?|give me|schedule)\s+"
    r"(?:(?:an?|another|one more|the following|new|daily|weekly)\s+)+(?:" + _WORD + r"\s+){0,4}reminders?(?:\s*:|" + _ONLY_WHEN + r"|.*?\s(?:to|for|about)\s)|"
    r"(?:(?:add|create|make|set(?: up)?|schedule|new)\s+)?reminder(?:\s*:|\s+(?:me\s+)?to\b|" + _ONLY_WHEN + r"|(?:[\s,]+" + _WHEN + r")+\s+to\b)|"
    r"(?:(?:add|create|schedule)\s+)?(?:(?:an?|new|daily|weekly)\s+)*(?:" + _WORD + r"\s+){0,3}reminder(?:\s+to\b|(?=.*\d|.*day\b)" + _ONLY_WHEN + r")|"
    r"schedule\b(?!\s+(?:is|was|looks|the|my|that|this)\b)|remember to\b)", re.I)
_EVENT = re.compile(
    _FIRST + r"(?:(?:(?:i|we) (?:have|got)|(?:i|we)'ve got|i have got|there(?:'s| is)|add|schedule|set up|create|plan|book|new)\s+)?"
    r"(?:(?:an?|my|our|the|another)\s+)?(?:" + _WORD + r"(?:['\u2019]s)?\s+){0,3}(?:meeting|appointment)(?:\s+is)?(?=.*" + TIME + r")" + _ONLY_WHEN, re.I)
# "to 7 pm" and "instead" move something
_TO_TIME = re.compile(r"\bto\s+(?:" + TIME + r"|\d{1,2}(?:\s*o'?clock)?\s*[.!]?$)|\b(?:instead|rather than)\b", re.I)
_NOT_AHEAD = re.compile(  # among the words that may follow, these still make it a remark
    r"\b(?:missed|was|were|had|didn'?t|doesn'?t|don'?t|isn'?t|never|move[ds]?|cancel\w*|done|over|late|early|finished|ended|started|went|ran|"
    r"rang|needs|right|gone|yesterday|useless|optional|confirmed|important)\b", re.I)
_WRITING = re.compile(r"^(?:write|explain|describe|compare|translate|summari[sz]e|define|code|draw|how (?:do|does|to|can|would|should))\b", re.I)
_MISSION = re.compile(
    r"^(?:(?:i (?:really )?(?:want|need|have|would like|plan)|i'd like|i'm going) to |let'?s |help me (?:to )?)?(?:finish|complete|achieve) my\b|"
    r"\bhelp me (?:to )?(?:plan|prepare|learn(?! (?:what|how|why|about|if|whether)\b))\b|\bhelp me\b.*\bcapstone\b", re.I)
_STORE = re.compile(
    r"^remember\b|\bremember (?:that|my|this)\b|^(?:store|save|note)\s+(?:that|my|the fact)\b|\bsave the fact\b", re.I)
# Only things that stay true, so "my laptop is slow today" is not saved. What isn't clear goes to the AI, which can save it too.
_MY = r"^my\s+(?:[\w'\u2019-]+\s+){0,3}"
_MY_FACT = re.compile(
    _MY + r"(?:names?|birthday|anniversary|address|hometown|major|blood group|favou?rite(?:\s+[\w-]+){1,3}|hobb(?:y|ies))\s+(?:is|are)\s+(?!\w+ing\b)|"
    + _MY + r"goal\s+is\s+to\b|"
    + _MY + r"(?:exams?|deadlines?|flight|train)\s+(?:is|are)\s+(?:(?:on|at)\s+)?(?:(?:the\s+)?\d|" + _MONTH + r"\b|" + _DAY + r"\b)|"
    # These also have moods and bad days, so what follows has to look like a fact: a name or a number
    + _MY + r"(?:number|locker|roll|size|pin|e-?mail|college|school|university|course|department|branch|manager|supervisor|teacher|professor|mentor|guide|"
    r"phone|wi-?fi|password|code|exams?|job|boss|friend|roommate|neighbou?r|doctor|dentist|wife|husband|partner|son|daughter|"
    r"cousin|uncle|aunt|brother|sister|mother|father|mom|dad|dog|cat|car|bike|wallet|passport|flight|train|seat|room|hostel)\s+(?:is|are)\s+"
    r"(?:(?:called|named|parked|kept)\b|(?:an?\s+|dr\.?\s+)?(?-i:[A-Z][a-z]+|[A-Z]{2,})\b(?=(?:\s+(?-i:[A-Z0-9])|[\s.!]*$))|\S*[\d@]\S*[\s.!]*$)", re.I)
_PASSING = re.compile(
    r"\b(?:today|tomorrow|tonight|now|currently|really|so|too|very|not|again|\w+n't|fix|broken|wrong|incorrect|invalid|late|delayed|cancell?ed|down|slow|bad|"
    r"annoying|dead|sick|ill|stuck|lost|missing|full|empty|soon|over|shop|garage|repair|trouble|mood|leave|fire|on time)\b", re.I)
_ASKED_BEFORE = re.compile(r"\bdo you (?:still )?remember\b|\bwhat do you (?:know|remember) about\b|\bwhat did i (?:tell|say)\b", re.I)
_QUESTION = re.compile(r"\b(?:what|when|who|where|which)(?:'s| is| are| was| were| did)\b", re.I)
_PERSONAL = re.compile(r"\b(?:my|mine|did i|did you say|deadline|remember|recall|the fact)\b", re.I)
_METRIC = re.compile(
    r"\b(?:cpu|ram|gpu|telemetry|diagnostics?|disk (?:space|usage|load)|memory usage|system (?:stats|status|load|health|check|report))\b", re.I)
_DEFINITION = re.compile(r"^(?:what(?:'s| is| are| does)|who invented|why)\s+(?:an?\s+|the\s+)?(?:cpus?|ram|gpus?|telemetry|diagnostics?)\s*(?:mean|for|stand for)?\s*\?*$", re.I)


def strip_politeness(text: str) -> str:
    """'Hey Jarvis, could you please show ...' -> 'show ...'"""
    text = text.strip()
    return _POLITE.sub("", text, count=1).strip() or text


def is_change_request(text: str) -> bool:
    """True for 'move my gym reminder to 7': it changes something saved, it adds nothing."""
    core = strip_politeness(text)
    return bool(_CHANGE.search(core)) or (bool(re.search(r"\breminders?\b", core, re.I)) and not _asks_for_new_reminder(core))


def _asks_for_new_reminder(core: str) -> bool:
    remind = _REMIND_ME.search(core)
    if remind:
        before = re.sub(r"\bdon'?t forget to\b", "", core[:remind.start()], flags=re.I)
        before = re.split(r"[,.;!]|\b(?:so|then)\b", before, flags=re.I)[-1].strip()  # only the part that "remind me" is in
        return before.lower() == "do" or not _NO_REMIND_ME.search(before)
    core = re.sub(r"\bdon'?t (?:let me )?forget\b", "", core, flags=re.I)
    if core.endswith("?") and not re.match(r"can i\b|set|add|create|make|schedule", core, re.I):
        return False
    if _TO_TIME.search(core):
        return False
    if _NEW_REMINDER.search(core):
        # "gym reminder at 6 pm didn't ring" is a remark. After "to" or ":" comes what to remember
        return not _NOT_AHEAD.search(re.split(r"\breminder\s*:|\bto\b", core, flags=re.I)[0])
    return bool(_EVENT.search(core)) and not _NOT_AHEAD.search(core)


def classify(text: str) -> str:
    """Returns one of INTENTS."""
    core = strip_politeness(text)
    if _FORMATTING.search(core) or _CHANGE.search(core):
        return "CHAT"
    if _NEW_MISSION.search(core):
        return "MISSION"
    if _BRIEFING.search(core):
        return "BRIEFING"
    if _LIST_AGENDA.search(core):
        return "AGENDA"
    if _asks_for_new_reminder(core):
        return "REMINDER"
    if _NOTES.search(core):
        return "NOTES"
    name = requested_name(core)
    if name and (name in approved() or re.match(r"(?:open|launch)(?:\s+\S+){1,4}$", core, re.I)):
        return "OPEN"
    question = core.endswith("?")
    if _WRITING.search(core):
        return "CHAT"
    if _MISSION.search(core):
        return "MISSION"
    if _ASKED_BEFORE.search(core):
        return "MEMORY_RECALL"
    if _STORE.search(core) or (_MY_FACT.search(core) and not question and not _PASSING.search(core)):
        return "MEMORY_STORE"
    asks_about_user = bool(_QUESTION.search(core) and _PERSONAL.search(core))
    if _DEFINITION.search(core):
        return "CHAT"
    if _METRIC.search(core) and not re.search(r"\b(?:remember|recall|the fact)\b", core, re.I):
        return "SYSTEM"
    if asks_about_user:
        return "MEMORY_RECALL"
    return "CHAT"


def is_small_talk(text: str) -> bool:
    """True for a bare greeting such as 'hi' or 'good morning, Jarvis'."""
    return bool(re.fullmatch(
        r"(?:hi|hello|hey|yo|greetings|good (?:morning|afternoon|evening)|thanks?(?: you)?|how are you(?: today)?)"
        r"(?:[\s,]+(?:there|jarvis|operational companion|companion|how are you(?: today)?))*[\s!.?]*",
        text.strip(), re.I))
