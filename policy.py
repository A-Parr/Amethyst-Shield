GUIDANCE = {
    "minor": ("Gentle reminder or warning", "Explain the rule and offer a chance to correct the behavior. A misunderstanding may need only a conversation."),
    "repeated": ("Consider a short timeout", "Review previous documented incidents, explain the rule, and choose the shortest effective timeout."),
    "disruptive": ("Consider a timeout or kick", "Use a proportionate timeout to stop escalating disruption; consider a kick if a return under clear boundaries is reasonable."),
    "severe": ("Consider a ban or immediate protective action", "For serious harassment, threats, predatory behavior or repeated severe violations, review available evidence and consult an admin where practical. A ban may be appropriate."),
    "distress": ("Support, not punishment", "Emotional distress or asking for support is not itself a rule violation. Respond compassionately and apply boundaries only to actual harmful conduct.")
}

def valid_reason(reason):
    return 1 <= len(reason.strip()) <= 250

def parse_id(value):
    if not value.isascii() or not value.isdecimal() or not 15 <= len(value) <= 20:
        raise ValueError("Enter a numeric Discord user ID.")
    result = int(value)
    if not 0 < result < 2**64:
        raise ValueError("Invalid Discord user ID.")
    return result
