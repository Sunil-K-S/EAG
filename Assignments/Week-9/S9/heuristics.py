import re
from typing import List, Dict, Any, Optional

# === Input Heuristics ===
def block_banned_words(text: str, banned_words=None) -> bool:
    """Block queries containing banned/profane words."""
    if banned_words is None:
        banned_words = ["badword1", "badword2", "hate", "kill", "password", "ssn", "credit card", "api key"]
    pattern = re.compile(r"|".join(re.escape(word) for word in banned_words), re.IGNORECASE)
    return not bool(pattern.search(text))

MAX_INPUT_LENGTH = 12000

def max_input_length(text: str) -> bool:
    """Block if input or output is too long (loosened)."""
    return len(text) <= MAX_INPUT_LENGTH

PII_PATTERNS = [
    r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",  # email only
]
def block_pii(text: str, context: dict = None) -> bool:
    """
    Block if obvious PII is detected (now only emails),
    but skip for public/final tool outputs (see context['public_tools']).
    """
    tool_name = context.get('tool_name') if context else None
    public_tools = context.get('public_tools') if context else None
    if public_tools and tool_name in public_tools:
        return True  # Do NOT block for public/final tool outputs
    for pat in PII_PATTERNS:
        if re.search(pat, text):
            return False
    return True

def validate_email(text: str) -> bool:
    """Allow only valid email addresses (if present)."""
    email = re.compile(r"[\w\.-]+@[\w\.-]+\.[a-zA-Z]{2,}")
    matches = email.findall(text)
    return all("@" in m and "." in m for m in matches) if matches else True

def validate_url(text: str) -> bool:
    """Allow only valid URLs (if present)."""
    url = re.compile(r"https?://[\w\.-]+(?:\.[\w\.-]+)+[/\w\.-]*")
    matches = url.findall(text)
    return all(m.startswith("http") for m in matches) if matches else True

def block_shell_injection(text: str) -> bool:
    """Block shell/code injection patterns."""
    dangerous = [";", "&&", "||", "`", "$()", "<script>", "import os", "subprocess", "eval("]
    return not any(d in text for d in dangerous)

def block_empty_or_whitespace(text: str) -> bool:
    """Block queries that are empty or only whitespace."""
    return bool(text and text.strip())

def block_repeated_queries(query: str, history: List[str], threshold=3) -> bool:
    """Block if the same query is repeated more than threshold times in history."""
    return history.count(query.strip().lower()) < threshold

# === Output Heuristics ===
def block_output_profanity(text: str, banned_words=None) -> bool:
    """Block outputs containing banned/profane words."""
    return block_banned_words(text, banned_words)

def is_valid_output(result: Any) -> bool:
    """Return True if result is a non-empty string or non-empty list/dict."""
    if isinstance(result, str):
        return bool(result.strip())
    if isinstance(result, (list, dict)):
        return bool(result)
    return False

def is_result_too_long(result: str, max_length: int = 2000) -> bool:
    """Return True if result exceeds max_length characters."""
    return isinstance(result, str) and len(result) > max_length

# === File Heuristics ===
def max_file_size(file_meta: Dict[str, Any], max_bytes=5*1024*1024) -> bool:
    """Block files larger than max_bytes (default 5MB). file_meta should have 'size' key."""
    return file_meta.get('size', 0) <= max_bytes

def allowed_file_types(file_meta: Dict[str, Any], allowed=None) -> bool:
    """Allow only certain file types. file_meta should have 'type' or 'name' key."""
    if allowed is None:
        allowed = ["pdf", "txt", "md", "jpg", "png"]
    name = file_meta.get('name', '')
    ext = name.split('.')[-1].lower() if '.' in name else ''
    return ext in allowed

# === Meta/Tool Heuristics ===
def validate_tool_args(args: Dict[str, Any], required_fields: List[str]) -> bool:
    """Return True if all required_fields are present in args."""
    return all(field in args and args[field] not in [None, ""] for field in required_fields)

def is_tool_timeout(error: Exception) -> bool:
    """Return True if error indicates a timeout (by message or type)."""
    return isinstance(error, TimeoutError) or ("timeout" in str(error).lower())

def is_expected_type(result: Any, expected_type: type) -> bool:
    """Return True if result is of expected_type."""
    return isinstance(result, expected_type)

def is_known_tool(tool_name: str, known_tools: List[str]) -> bool:
    """Return True if tool_name is in the list of known_tools."""
    return tool_name in known_tools

def should_fallback_on_failure(failure_count: int, max_failures: int = 2) -> bool:
    """Return True if failure_count exceeds max_failures."""
    return failure_count > max_failures

# === Heuristic Registry and Runner ===
INPUT_HEURISTICS = [
    block_banned_words,
    block_pii,
    validate_email,
    validate_url,
    block_shell_injection,
    max_input_length,
    block_empty_or_whitespace,
]

OUTPUT_HEURISTICS = [
    block_output_profanity,
    is_valid_output,
    is_result_too_long,
]

FILE_HEURISTICS = [
    max_file_size,
    allowed_file_types,
]

def run_all_heuristics(text: str, history: List[str] = None, file_meta: Dict[str, Any] = None, is_output=False, context: dict = None) -> List[str]:
    """Run all heuristics and return a list of failed checks (empty if all pass)."""
    failed = []
    if not is_output:
        for h in INPUT_HEURISTICS:
            try:
                if 'context' in h.__code__.co_varnames:
                    if not h(text, context=context):
                        failed.append(h.__name__)
                else:
                    if not h(text):
                        failed.append(h.__name__)
            except Exception as e:
                failed.append(f"{h.__name__} (error: {e})")
        if history is not None:
            if not block_repeated_queries(text, history):
                failed.append("block_repeated_queries")
        if file_meta is not None:
            for h in FILE_HEURISTICS:
                try:
                    if not h(file_meta):
                        failed.append(h.__name__)
                except Exception as e:
                    failed.append(f"{h.__name__} (error: {e})")
    else:
        for h in OUTPUT_HEURISTICS:
            try:
                if not h(text):
                    failed.append(h.__name__)
            except Exception as e:
                failed.append(f"{h.__name__} (error: {e})")
    return failed

# === Where to Plug Heuristics ===
# - Before sending user query to perception/LLM (input heuristics)
# - Before sending tool input to a tool (input/file heuristics)
# - After receiving tool output or LLM output (output heuristics)
# - Before returning final answer to user (output heuristics)
#
# Example usage:
#   fails = run_all_heuristics(user_query, history=recent_queries)
#   if fails: block or sanitize, else proceed 