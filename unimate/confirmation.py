"""Deterministic approval policy for canonical pending proposals."""
import re

from .runtime import UniMateError


SHORT_APPROVALS = {"approve", "confirm", "yes, approve it", "yes, create it"}
SHORT_REJECTIONS = {"cancel", "reject", "no, cancel it", "no, reject it",
                    "do not create it", "don't create it"}
CONFIRMATION_START = re.compile(
    r"^(?:i\s+approve|i\s+do\s+not|i\s+don't|approve|confirm|yes|reject|no|do\s+not|don't)\b"
    r"|^cancel\s+(?:create|apply)\b", re.I)


def normalized(value, terminal_period=True):
    """Case-fold and normalize whitespace without removing meaningful punctuation."""
    result = " ".join(value.strip().split()).casefold()
    if terminal_period and result.endswith("."):
        result = result[:-1].rstrip()
    return result


def resolve_confirmation(message, proposals):
    """Return an approve/reject decision, None, or fail closed for unsafe confirmation text."""
    value = normalized(message)
    proposals = list(proposals)
    active = [proposal for proposal in proposals if proposal.get("active", True)]
    if value in SHORT_APPROVALS:
        if not active:
            raise UniMateError("No proposal is awaiting approval.")
        if len(active) != 1:
            return {"action": "clarify", "message":
                    "Multiple proposals await approval. Which one should I apply? Use its displayed full confirmation."}
        return {"action": "approve", "proposal": active[0], "mode": "short"}
    if value == "yes":
        return {"action": "clarify", "message":
                "'Yes' alone is not authorization. Say 'approve' or use the displayed full confirmation."}
    if value in SHORT_REJECTIONS:
        if not active:
            raise UniMateError("No proposal is awaiting cancellation.")
        if len(active) != 1:
            return {"action": "clarify", "message":
                    "Multiple proposals await approval. Which one should I cancel? Use CANCEL followed by its displayed confirmation."}
        return {"action": "reject", "proposal": active[0], "mode": "short"}

    matches = []
    for proposal in proposals:
        confirmation = normalized(proposal["confirmation"])
        approvals = {f"i approve {confirmation}", f"approve {confirmation}", f"confirm {confirmation}"}
        rejections = {f"cancel {confirmation}", f"reject {confirmation}"}
        if value in approvals:
            matches.append(("approve", proposal))
        elif value in rejections and proposal.get("active", True):
            matches.append(("reject", proposal))
    if len(matches) == 1:
        return {"action": matches[0][0], "proposal": matches[0][1], "mode": "full"}
    if len(matches) > 1:
        raise UniMateError("The confirmation matches multiple proposals. Generate a fresh proposal.")
    if CONFIRMATION_START.match(message.strip()):
        raise UniMateError("The confirmation is conditional, negative, stale, ambiguous, or does not match a pending proposal.")
    return None
