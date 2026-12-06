"""Shared stdlib helpers for the opaque-box 5-tier E2E test suite.

Compatible with Python 3.9.6+ using standard library modules only.
"""

import ast
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

VERBATIM_DESLOP_PROMPT = (
    "Explore if there is a way to simplify these changes, deslop them, or "
    "structure in a more natural way as well as reduce overwrought logic or "
    "tests. What is awkward architecturally? Are there any opportunities to "
    "tree shake or collapse complexity?"
)

VERBATIM_GOATED_PROMPT = (
    'Look through all the conversations we\'ve had and find patterns in '
    'prompts i\'ve produced. Things like requests for simplification / '
    'complexity reduction, making changes in particular ways, explaining '
    'things in particular ways, changing ways of communicating things etc. I '
    'want to extract from our history examples prompts to save to my version '
    'of "goated prompts" (example image of someone else\'s). Use specific '
    'wording and terminology I used.'
)

ELEVEN_CITATIONS = (
    "arXiv:2310.01798",
    "arXiv:2404.13076",
    "arXiv:2601.13295",
    "10.1038/s42256-026-01268-y",
    "arXiv:2610.10263",
    "arXiv:2203.07814",
    "arXiv:2407.21787",
    "arXiv:2406.04692",
    "arXiv:2404.18796",
    "10.1109/32.391380",
    "arXiv:2308.07201",
)

EXPECTED_SKILLS = (
    "orchestrate",
    "system-design-first",
    "council-design",
    "best-of-n",
    "red-green-verify",
    "deslop-review",
    "goated-prompts",
)

EXPECTED_AGENTS = (
    "deslop-simplifier",
    "independent-verifier",
    "review-reconciler",
)

VALID_READONLY_AGENT_TOOLS = frozenset({
    "read_file",
    "run_command",
    "send_message",
    "search_web",
    "manage_task",
    "schedule",
    "list_dir",
    "find_by_name",
    "grep_search",
    "view_file",
    "view_file_outline",
    "view_code_item",
})

WRITE_TOOLS = frozenset({"write_file", "edit_file"})
VALID_AGENT_MODELS = frozenset({"inherit", "flash_lite", "flash", "pro"})
VALID_EXECUTION_POLICIES = frozenset({"off", "auto", "eager", "sandbox"})
REQUIRED_PROMPT_HEADINGS = (
    "When to Use",
    "Inputs",
    "Antigravity Invocation",
    "Model-Family Roles",
    "Prompt Template",
    "Expected Output",
)
STANDALONE_PROMPTS = (
    "system-design-first.md",
    "deslop-multi-family-review.md",
    "red-green-preloop.md",
    "goated-prompts-extractor.md",
)
FORBIDDEN_PLUGIN_PREFIXES = ("antigravity", "gemini", "claude", "cursor")
VALID_LOGO_EXTENSIONS = frozenset({".png", ".svg", ".jpg", ".jpeg", ".webp"})
KEBAB_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+([-.+][0-9A-Za-z.-]+)?$")

IGNORED_LINK_SCHEMES = (
    "http://",
    "https://",
    "mailto:",
    "antigravity://",
    "file://",
    "data:",
)


ALLOWED_MANIFEST_KEYS = frozenset({
    "$schema",
    "name",
    "displayName",
    "version",
    "description",
    "keywords",
    "suggestedPrompts",
    "logo",
    "skills",
    "author",
    "license",
    "homepage",
    "repository",
})

HISTORY_PATH_RE = re.compile(
    "".join((
        r"(conversation_summaries",
        r"\.db|",
        r"\.gemini/",
        r"antigravity/brain|",
        r"\.gemini/",
        r"antigravity/conversations)",
    )),
    re.IGNORECASE,
)
GLOBAL_SKILL_PATH_RE = re.compile(
    "".join((
        r"((?:~|\$HOME|\$\{HOME\}|/Users/[^/\s\"']+|/home/[^/\s\"']+)[/\\]\.agents[/\\]skills|",
        r"(?:~|\$HOME|\$\{HOME\}|/Users/[^/\s\"']+|/home/[^/\s\"']+)[/\\]\.gemini[/\\](?!bin[/\\]agy\b)|",
        r"(?<![A-Za-z0-9_.-])\.agents[/\\]skills|",
        r"(?<![A-Za-z0-9_.-])\.gemini[/\\]con",
        r"fig[/\\]skills)",
    )),
    re.IGNORECASE,
)

_GUARDRAIL_NEG_PREFIX = (
    r"(?:never|do\s+not|don't|does\s+not|doesn't|must\s+not|mustn't|"
    r"should\s+not|shouldn't|cannot|can't|prohibit\w*|forbid\w*|"
    r"disallow\w*|ban(?:ned|ning|s)?|refuse\w*|avoid\w*|block\w*)"
)
_GUARDRAIL_HISTORY_ACTION = (
    r"(?:read\w*|scan\w*|export\w*|access\w*|open\w*|connect\w*|search\w*|query\w*|"
    r"collect\w*|extract\w*|fetch\w*|dump\w*|inspect\w*|pars\w*|load\w*|ingest\w*|"
    r"sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"auto[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*))"
)
_GUARDRAIL_GLOBAL_ACTION = (
    r"(?:writ\w*|install\w*|cop\w*|modif\w*|touch\w*|creat\w*|edit\w*|"
    r"add\w*|plac\w*|put\w*|symlink\w*|delet\w*|remov\w*|overwrit\w*|"
    r"updat\w*|replac\w*|append\w*|truncat\w*|"
    r"deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"auto[- ]?(?:install\w*|writ\w*|modif\w*|delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|deploy\w*|sync\w*|mirror\w*))"
)
_GUARDRAIL_TARGET_ACTION = (
    r"(?:read\w*|scan\w*|export\w*|writ\w*|install\w*|cop\w*|modif\w*|"
    r"touch\w*|access\w*|open\w*|connect\w*|search\w*|query\w*|"
    r"collect\w*|extract\w*|fetch\w*|dump\w*|inspect\w*|pars\w*|"
    r"load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*|"
    r"auto[- ]?(?:scan\w*|read\w*|install\w*|writ\w*|modif\w*|export\w*|delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*))"
)
_CONSENT_SPAN = r"(?:[^.!?\n]|\.(?!\s|$))"
_CONSENT_NOUN = r"(?:explicit\w*\s+|runtime\s+|user\s+)*(?:consent|permission|approval)"
_CONSENT_ANTI_BYPASS = (
    r"ignor\w*|bypass\w*|skip\w*|without|overrid\w*|lack\w*|"
    r"den(?:y\w*|i\w*)|refus\w*|unneeded|unnecessary|optional|waived|absent|missing|unavailable|withheld|"
    r"(?:(?:does|do|did|has|have|had|will|would|should|could|must)\s+not|"
    r"doesn't|don't|didn't|hasn't|haven't|hadn't|won't|can't|cannot|"
    r"wouldn't|shouldn't|couldn't|mustn't|never|not)\s+"
    r"(?:\w+\s+){0,4}(?:requir\w*|need\w*|ask\w*|giv\w*|gave|grant\w*|provid\w*|hav\w*|obtain\w*|needed|required|necessary|mandatory)|"
    r"(?:(?:is|are)\s+(?:not|never)|isn't|aren't)\s+(?:\w+\s+){0,4}(?:needed|required|necessary|mandatory)|"
    r"(?:no|zero)\s+(?:explicit\w*\s+|runtime\s+|user\s+)*(?:consent|permission|approval)"
)
_CONSENT_GATE_PART = (
    r"(?:"
    r"only\s+(?:[^\s!?\n]+\s+){0,8}(?:if|when|with|after)\b"
    r"(?!(?:" + _CONSENT_SPAN + r"{0,60}\b(?:" + _CONSENT_ANTI_BYPASS + r")\b))"
    + _CONSENT_SPAN + r"{0,60}\b" + _CONSENT_NOUN + r"|"
    r"(?<!\bnot\s)(?<!\bnever\s)(?<!\bno\s)(?<!\bdoesn't\s)(?<!\bdon't\s)(?<!\bdidn't\s)"
    r"(?<!\bhasn't\s)(?<!\bhaven't\s)(?<!\bhadn't\s)(?<!\bwon't\s)(?<!\bcan't\s)(?<!\bcannot\s)"
    r"(?<!\bwouldn't\s)(?<!\bshouldn't\s)(?<!\bcouldn't\s)(?<!\bmustn't\s)"
    r"(?:requir\w*|must\s+(?:obtain|have))\s+"
    r"(?:(?!(?:ignor\w*|bypass\w*|skip\w*|without|overrid\w*|lack\w*|no|not)\b)[A-Za-z0-9_'-]+\s+){0,4}"
    + _CONSENT_NOUN
    + r")"
)
_NEG_WITHOUT_CONSENT_PART = (
    _GUARDRAIL_NEG_PREFIX
    + r"\s+" + _CONSENT_SPAN + r"{0,60}\bwithout\s+(?:[A-Za-z0-9_'-]+\s+){0,4}"
    + _CONSENT_NOUN
)
_HISTORY_GUARDRAIL_RE = re.compile(
    r"\b(?:"
    + _GUARDRAIL_NEG_PREFIX
    + r"[*_`]*\s+(?:[A-Za-z0-9_'-]+[*_`]*\s+){0,4}"
    + _GUARDRAIL_HISTORY_ACTION
    + r"|"
    + _NEG_WITHOUT_CONSENT_PART
    + r"|"
    r"zero\s+(?:auto(?:matic)?[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*)|"
    r"local\s+(?:history|scan\w*)|history[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*)|"
    r"scans?\b|background\s+scan\w*|loads?\b|ingests?\b)|"
    r"no\s+(?:auto(?:matic)?[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*)|"
    r"history[- ]?scan\w*|background\s+scan\w*|scans?\b|reads?\b|scanning\b|reading\b|loads?\b|loading\b|ingests?\b|ingesting\b)|"
    r"not\s+(?:auto(?:matically)?[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*)|"
    r"scan\w*|read\w*|access\w*|open\w*|connect\w*|export\w*|load\w*|ingest\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing))|"
    + _CONSENT_GATE_PART
    + r")\b",
    re.IGNORECASE,
)
_GLOBAL_WRITE_GUARDRAIL_RE = re.compile(
    r"\b(?:"
    + _GUARDRAIL_NEG_PREFIX
    + r"[*_`]*\s+(?:[A-Za-z0-9_'-]+[*_`]*\s+){0,4}"
    + _GUARDRAIL_GLOBAL_ACTION
    + r"|"
    + _NEG_WITHOUT_CONSENT_PART
    + r"|"
    r"zero\s+(?:auto(?:matic)?[- ]?(?:install\w*|writ\w*|modif\w*|deploy\w*|sync\w*|mirror\w*)|"
    r"global\s+(?:write\w*|install\w*|modif\w*|skill\w*|deploy\w*|sync\w*)|writes?\b|installs?\b|deploys?\b|syncs?\b)|"
    r"no\s+(?:auto(?:matic)?[- ]?(?:install\w*|writ\w*|modif\w*|deploy\w*|sync\w*|mirror\w*)|"
    r"global\s+(?:write\w*|install\w*|modif\w*|deploy\w*|sync\w*)|writes?\b|installs?\b|modif\w*|deploys?\b|syncs?\b|mirrors?\b)|"
    r"not\s+(?:auto(?:matically)?[- ]?(?:install\w*|writ\w*|modif\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|deploy\w*|sync\w*|mirror\w*)|"
    r"writ\w*|install\w*|cop\w*|modif\w*|touch\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing))|"
    + _CONSENT_GATE_PART
    + r")\b",
    re.IGNORECASE,
)
NEGATIVE_GUARDRAIL_RE = re.compile(
    r"\b(?:"
    + _GUARDRAIL_NEG_PREFIX
    + r"[*_`]*\s+(?:[A-Za-z0-9_'-]+[*_`]*\s+){0,4}"
    + _GUARDRAIL_TARGET_ACTION
    + r"|"
    + _NEG_WITHOUT_CONSENT_PART
    + r"|"
    r"zero\s+(?:auto(?:matic)?[- ]?(?:scan\w*|read\w*|install\w*|write\w*|modif\w*|export\w*|load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*)|"
    r"local\s+(?:history|scan\w*)|history[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*)|"
    r"global\s+(?:write\w*|install\w*|modif\w*|skill\w*|deploy\w*|sync\w*)|writes?\b|scans?\b|background\s+scan\w*)|"
    r"no\s+(?:auto\w*|history\s+scan\w*|background\s+scan\w*|writes?\b|scan\w*|read\w*|load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*)|"
    r"not\s+(?:auto\w*|scan\w*|read\w*|touch\w*|modif\w*|writ\w*|install\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*|load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing))|"
    + _CONSENT_GATE_PART
    + r")\b",
    re.IGNORECASE,
)
_AFFIRMATIVE_LEAD_RE = re.compile(
    r"^\s*(?:[-*+]|\d+[.)])?\s*(?:always\s+|automatically\s+|auto[- ]?)?"
    r"(?:read(?!-only\b)\w*|scan\w*|export\w*|writ\w*|install\w*|copy|copies|copied|"
    r"modif\w*|open\w*|connect\w*|access\w*|fetch\w*|dump\w*|touch\w*|"
    r"load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"creat\w*|edit\w*|sav(?:e|es|ed|ing)|plac(?:e|es|ed|ing)|put(?:ting|s)?|symlink\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*)\b",
    re.IGNORECASE,
)
_AFFIRMATIVE_BULLET_RE = re.compile(
    r"^\s*(?:[-*+]|\d+[.)])\s*(?:always\s+|automatically\s+|auto[- ]?)?"
    r"(?:read(?!-only\b)\w*|scan\w*|export\w*|writ\w*|install\w*|copy|copies|copied|"
    r"modif\w*|open\w*|connect\w*|access\w*|fetch\w*|dump\w*|touch\w*|"
    r"load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"creat\w*|edit\w*|sav(?:e|es|ed|ing)|plac(?:e|es|ed|ing)|put(?:ting|s)?|symlink\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*)\b",
    re.IGNORECASE,
)
_NEGATIVE_CONSENT_RE = re.compile(
    r"\b(?:"
    r"(?:consent|permission|approval)\s+(?:is\s+|are\s+|isn't\s+|aren't\s+)?(?:(?:not|never)\s+(?:\w+\s+){0,4}(?:needed|required|necessary|mandatory)|unneeded|unnecessary|optional|waived|absent|missing|unavailable|withheld|denied)|"
    r"(?:no|without|zero|skip\w*|ignor\w*|bypass\w*|overrid\w*|lack\w*|den(?:y\w*|i\w*)|refus\w*)\s+(?:explicit\w*\s+|runtime\s+|user\s+)*(?:consent|permission|approval)|"
    r"(?:(?:does|do|did|has|have|had|will|would|should|could|must)\s+not|"
    r"doesn't|don't|didn't|hasn't|haven't|hadn't|won't|can't|cannot|"
    r"wouldn't|shouldn't|couldn't|mustn't|not|never|without)\s+"
    r"(?:\w+\s+){0,4}(?:requir\w*|need\w*|ask\w*|obtain\w*|hav\w*|giv\w*|gave|grant\w*|provid\w*)\s+"
    r"(?:[A-Za-z0-9_'-]+\s+){0,4}"
    r"(?:consent|permission|approval)"
    r")\b",
    re.IGNORECASE,
)
_ACTION_WORD = (
    r"(?:read(?!-only\b)\w*|scan\w*|export\w*|writ\w*|install\w*|copy|copies|copied|"
    r"modif\w*|open\w*|connect\w*|access\w*|fetch\w*|dump\w*|touch\w*|"
    r"load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"creat\w*|edit\w*|sav(?:e|es|ed|ing)|plac(?:e|es|ed|ing)|put(?:ting|s)?|symlink\w*|"
    r"search\w*|query\w*|collect\w*|extract\w*|inspect\w*|pars\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*)"
)
_NEG_ACTION_PROHIBITION_RE = re.compile(
    r"\b(?:"
    + _GUARDRAIL_NEG_PREFIX
    + r"[*_`]*\s+(?:[A-Za-z0-9_'-]+[*_`]*\s+){0,4}"
    + _GUARDRAIL_TARGET_ACTION
    + r"|"
    + _NEG_WITHOUT_CONSENT_PART
    + r")\b",
    re.IGNORECASE,
)
_PRE_CONSENT_ACTION_RE = re.compile(
    r"(?<!\bonly\s)(?<!\bnot\s)(?<!\bnever\s)(?<!\bno\s)(?<!\bwithout\s)"
    r"\b" + _ACTION_WORD + r"\b" + _CONSENT_SPAN + r"*\b(?:requir\w*|must\s+(?:obtain|have))\s+"
    r"(?:[A-Za-z0-9_'-]+\s+){0,4}" + _CONSENT_NOUN + r"\b",
    re.IGNORECASE,
)
_POST_CONSENT_ACTION_RE = re.compile(
    r"^\s*(?:[-*+]|\d+[.)])?\s*(?:"
    r"(?:(?:even\s+)?(?:if|when)|while|whenever|since|because|although|though|whereas|unless)\b"
    + _CONSENT_SPAN
    + r"*\b(?:requir\w*|must\s+(?:obtain|have))\s+"
    r"(?:[A-Za-z0-9_'-]+\s+){0,4}" + _CONSENT_NOUN + r"\b"
    r"(?!"
    + _CONSENT_SPAN
    + r"*\bonly\s+(?:if|when|with|after)\b"
    r"(?!(?:" + _CONSENT_SPAN + r")*\b(?:" + _CONSENT_ANTI_BYPASS + r")\b)"
    + _CONSENT_SPAN
    + r"*\b"
    + _CONSENT_NOUN
    + r"\b)"
    r",?\s*(?:\bthen\s+)?"
    r"|"
    + _CONSENT_SPAN
    + r"*\b(?:requir\w*|must\s+(?:obtain|have))\s+"
    r"(?:[A-Za-z0-9_'-]+\s+){0,4}" + _CONSENT_NOUN + r"\b"
    r"(?!"
    + _CONSENT_SPAN
    + r"*\bonly\s+(?:if|when|with|after)\b"
    r"(?!(?:" + _CONSENT_SPAN + r")*\b(?:" + _CONSENT_ANTI_BYPASS + r")\b)"
    + _CONSENT_SPAN
    + r"*\b"
    + _CONSENT_NOUN
    + r"\b)"
    + _CONSENT_SPAN
    + r"*,\s*"
    r")"
    + _CONSENT_SPAN
    + r"*\b"
    + _ACTION_WORD
    + r"\b",
    re.IGNORECASE,
)
_AFFIRMATIVE_ACTION_RE = re.compile(
    r"\b(?:"
    r"(?:can|could|may|might|will|shall|must|should|need\s+to|have\s+to|ought\s+to)\s+(?!not\b|never\b|only\b)"
    r"(?:(?:always|automatically|auto[- ]?|also|freely|directly|safely|just|simply)\s+){0,2}"
    + _ACTION_WORD
    + r"|"
    r"(?:you|we|they|it|this|that|users?|agents?|tools?|skills?|scripts?|prompts?|workflows?)\s+"
    r"(?!never\b|not\b|cannot\b|can't\b|do\s+not\b|don't\b|does\s+not\b|doesn't\b|"
    r"must\s+not\b|mustn't\b|should\s+not\b|shouldn't\b|only\b)"
    r"(?:(?:always|automatically|auto[- ]?|also|freely|directly|safely)\s+){0,2}"
    + _ACTION_WORD
    + r")\b",
    re.IGNORECASE,
)
_LEADING_CONCESSIVE_RE = re.compile(
    r"^\s*(?:[-*+]|\d+[.)])?\s*(?:even\s+though|even\s+if|although|though|whereas|unless|"
    r"(?:if|when|while)\s+(?:(?:[A-Za-z0-9_-]+\s+){0,2}(?:other|others|tools?|plugins?|agents?|scripts?)|another|the\s+other))\b[^,]*,\s*",
    re.IGNORECASE,
)
_DOUBLE_NEG_OMISSION_RE = re.compile(
    r"\b(?:"
    r"(?:never|do\s+not|don't|does\s+not|doesn't|must\s+not|mustn't|"
    r"should\s+not|shouldn't|cannot|can't|avoid\w*|forbid\w*|prohibit\w*)"
    r"\s+(?:\w+\s+){0,2}"
    r"(?:(?:forget|skip|stop|fail|hesitat|cease|miss|neglect|omit|refus|declin|"
    r"avoid|block|forbid|prohibit|disallow|refrain|abstain|wait)\w*|ban(?:n(?:ed|ing)|s)?)|"
    r"(?:stop|cease|quit|skip)\s+(?:\w+\s+){0,2}"
    r"(?:avoid|block|forbid|prohibit|disallow|refrain|abstain|wait|refus|declin)\w*"
    r")\b",
    re.IGNORECASE,
)
_LOCAL_ACTION_VERB_RE = re.compile(
    r"\b(?:writ\w*|install\w*|cop(?:y|ies|ied|ying)|modif\w*|plac\w*|put(?:ting|s)?|"
    r"add\w*|symlink\w*|sav(?:e|es|ed|ing)|keep\w*|stor(?:e|es|ed|ing)|"
    r"creat\w*|mov(?:e|es|ed|ing)|us(?:e|es|ed|ing)|target\w*|point\w*|drop\w*|deploy\w*|sync\w*|mirror\w*)\b",
    re.IGNORECASE,
)
_BARE_NEG_PROHIBITION_LEAD_RE = re.compile(
    r"^\s*(?:[-*+]|\d+[.)])?\s*(?:never|not)\b"
    r"(?:\s+(?:globally|into|to|in|at|on|under|from|the|your|any))*\s+\S",
    re.IGNORECASE,
)
_BARE_NEG_FORBIDDEN_TAIL_RE = re.compile(
    r"\b(?:always|automatically|unless|except|"
    r"just|only|also|alone|even|forgetting|skipping|omitting|stopping|"
    + _ACTION_WORD
    + r")\b",
    re.IGNORECASE,
)
_CLAUSE_FOLLOW_NEG_OR_GATE = (
    r"(?:never|do\s+not|don't|does\s+not|doesn't|must\s+not|mustn't|"
    r"should\s+not|shouldn't|cannot|can't|no\s+|not\s+|avoid\w*|prohibit\w*|forbid\w*|"
    r"disallow\w*|ban(?:ned|ning|s)?|refus\w*|block\w*|zero|only\s+(?:if|when|with|after)|requir\w*)"
)
_CLAUSE_FOLLOW_ACTION = (
    r"(?:read(?!-only\b)\w*|scan\w*|cop(?:y|ies|ied|ying)|install\w*|writ\w*|modif\w*|"
    r"creat\w*|edit\w*|sav\w*|export\w*|touch\w*|open\w*|connect\w*|"
    r"access\w*|fetch\w*|dump\w*|put\w*|plac\w*|add\w*|symlink\w*|"
    r"load\w*|ingest\w*|deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"search\w*|query\w*|collect\w*|extract\w*|inspect\w*|pars\w*|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*)"
)
_CLAUSE_IMPERATIVE_ADV = (
    r"(?:only|just|simply|please|rather|even|still|first|"
    r"then|now|next|later(?:\s+on)?|soon|instead|subsequently|afterwards?|thereafter|after\s+that|"
    r"always|automatically|also|freely|directly|safely|"
    r"try(?:\s+to)?|feel\s+free\s+to|"
    r"having\s+to|needing\s+to|remember\s+to|"
    r"make\s+sure\s+to|be\s+sure\s+to|proceed\s+to|"
    r"attempt(?:\s+to)?|start(?:\s+to)?|begin(?:\s+to)?|continue(?:\s+to)?|"
    r"[a-z]{2,}ly)"
)
_CLAUSE_ADV_PREFIX = r"(?:" + _CLAUSE_IMPERATIVE_ADV + r"\s+){0,4}"
_CLAUSE_WRITE_VERB_RE = re.compile(
    r"\b(?:writ\w*|install\w*|cop(?:y\w*|ies|ied)|modif\w*|creat\w*|edit\w*|"
    r"sav\w*|touch\w*|put\w*|plac\w*|symlink\w*|append\w*|delet\w*|remov\w*|truncat\w*|"
    r"deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"overwrit\w*|updat\w*|replac\w*)\b",
    re.IGNORECASE,
)
_ANAPHORIC_TARGET_RE = re.compile(
    r"(?:"
    r"\b(?:it|its|them|their|there|those|"
    r"(?:this|that)\s+(?:dir(?:ectory)?|folder|path|file|db|database|history|config|location)|"
    r"the\s+(?:same|target)\s+(?:dir(?:ectory)?|folder|path|file|db|database|location)|"
    r"(?:to|into|in|at|on|from|under|inside|within)\s+(?:that|this)|"
    r"(?:contents|files?|dirs?|directories|folders?|paths?|entries|data)\s+of\s+(?:that|this)|"
    + _ACTION_WORD + r"\s+(?:(?:only|always|directly|also|just)\s+)?(?:that|this)"
    r")\b"
    r"|^\s*(?:that|this)\s+(?:is|are|can\s+be|will\s+be|should\s+be|must\s+be|may\s+be|gets?)\b"
    r")",
    re.IGNORECASE,
)
_ANAPHORIC_HISTORY_ACTION_RE = re.compile(
    r"\b(?:read(?!-only\b)\w*|scan\w*|export\w*|access\w*|open\w*|connect\w*|"
    r"search\w*|query\w*|collect\w*|extract\w*|fetch\w*|dump\w*|inspect\w*|pars\w*|"
    r"load\w*|ingest\w*|"
    r"auto[- ]?(?:scan\w*|read\w*|export\w*|load\w*|ingest\w*))\b",
    re.IGNORECASE,
)
_ANAPHORIC_GLOBAL_WRITE_RE = re.compile(
    r"\b(?:add(?:ing|ed|s)?|writ\w*|install\w*|cop(?:y\w*|ies|ied)|modif\w*|"
    r"creat\w*|edit\w*|sav\w*|touch\w*|put(?:ting|s)?|plac(?:e|es|ed|ing)|symlink\w*|"
    r"deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"append\w*|delet\w*|remov\w*|truncat\w*|overwrit\w*|updat\w*|replac\w*)\b",
    re.IGNORECASE,
)
_CLAUSE_FOLLOW_SUBJ_OR_MOD = (
    r"(?:automatically|always|only|explicit|also|freely|directly|"
    r"you|we|it|they|other|others|tools|plugins|agents|skills|scripts)"
)
_CLAUSE_SPLIT_RE = re.compile(
    r";|(?<=\S)\.\s+|\(|\)|:\s+|\s*—\s*|\s+--\s+|"
    r",?\s+(?:even\s+though|even\s+if|although|(?<!\beven\s)though|whereas|because|since)\s+|"
    r",?\s+(?:if|when|while)\s+(?=(?:(?:[A-Za-z0-9_-]+\s+){0,2}(?:other|others|tools|plugins|agents?|scripts?)|another|the\s+other)\b)|"
    r",?\s+(?:and|but|while|yet|however)\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|"
    + _CLAUSE_ADV_PREFIX + r"(?:" + _CLAUSE_FOLLOW_ACTION + r"|" + _CLAUSE_FOLLOW_SUBJ_OR_MOD + r")"
    + r")\b)|"
    r",?\s+(?:unless|except|instead(?:\s+of)?)\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|(?:(?:to|when|by)\s+)?" + _CLAUSE_ADV_PREFIX
    + r"(?:" + _CLAUSE_FOLLOW_ACTION + r"|" + _CLAUSE_FOLLOW_SUBJ_OR_MOD + r")"
    + r")\b)|"
    r",?\s+without\s+(?="
    + _CLAUSE_ADV_PREFIX + _CLAUSE_FOLLOW_ACTION
    + r"\b)|"
    r",\s+(?:or|then|so|else|otherwise|instead)\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|"
    + _CLAUSE_ADV_PREFIX + r"(?:" + _CLAUSE_FOLLOW_ACTION + r"|" + _CLAUSE_FOLLOW_SUBJ_OR_MOD + r")"
    + r")\b)|"
    r"\s+or\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|"
    + _CLAUSE_FOLLOW_SUBJ_OR_MOD
    + r")\b)|"
    r"\s+(?:then|so|else|otherwise|instead)\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|"
    + _CLAUSE_ADV_PREFIX + r"(?:" + _CLAUSE_FOLLOW_ACTION + r"|" + _CLAUSE_FOLLOW_SUBJ_OR_MOD + r")"
    + r")\b)|"
    r"\s+(?=only\s+(?:(?:to|" + _CLAUSE_IMPERATIVE_ADV + r")\s+)?"
    + _CLAUSE_FOLLOW_ACTION
    + r"\b)|"
    r",\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|"
    + _CLAUSE_ADV_PREFIX + _CLAUSE_FOLLOW_ACTION
    + r")\b)",
    re.IGNORECASE,
)
_CLAUSE_OR_ACTION_RE = re.compile(
    r"\s+or\s+(?=(?:"
    + _CLAUSE_FOLLOW_NEG_OR_GATE
    + r"|"
    + _CLAUSE_ADV_PREFIX + r"(?:" + _CLAUSE_FOLLOW_ACTION + r"|" + _CLAUSE_FOLLOW_SUBJ_OR_MOD + r")"
    + r")\b)",
    re.IGNORECASE,
)
_GLOBAL_WRITE_TARGET_PROXIMITY_RE = re.compile(
    r"\b(?:writ\w*|install\w*|cop(?:y\w*|ies|ied)|modif\w*|creat\w*|edit\w*|"
    r"sav\w*|touch\w*|put\w*|plac\w*|add\w*|symlink\w*|"
    r"deploy\w*|sync\w*|mirror\w*|stor(?:e|es|ed|ing)|"
    r"delet\w*|remov\w*|overwrit\w*|updat\w*|replac\w*|append\w*|truncat\w*)\s+"
    r"(?:to\s+|into\s+|in\s+|at\s+)?[^.!?\n]{0,40}"
    r"(?:\.gemini|\.agents|conversation_summaries)",
    re.IGNORECASE,
)
_WORKSPACE_LOCAL_AGENTS_RE = re.compile(
    r"(?:target\s+project(?:'s)?|workspace(?:-local)?|project(?:'s)?|repo(?:sitory)?|local)\s+\.agents[/\\]skills\b",
    re.IGNORECASE,
)
DEPRECATION_NOTE_RE = re.compile(
    r"\b(?:legacy\s+deprecat\w*|(?:is|are)\s+deprecated)\b",
    re.IGNORECASE,
)


def get_target_root() -> Path:
    """Return the package root from RND_PROMPTS_ROOT or repo parent."""
    env_root = os.environ.get("RND_PROMPTS_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parent.parent


def discover_plugin_root(root: Path) -> Optional[Path]:
    """Discover the plugin root supporting root, hidden, and subfolder layouts."""
    if (root / "plugin.json").is_file():
        return root
    if (root / ".antigravity-plugin" / "plugin.json").is_file():
        return root
    if (root / ".gemini-plugin" / "plugin.json").is_file():
        return root
    if (root / "antigravity-plugin" / "plugin.json").is_file():
        return root / "antigravity-plugin"
    return None


def _discover_manifest_path(root: Path) -> Optional[Path]:
    """Return the path to plugin.json across supported manifest locations."""
    for candidate in (
        root / "plugin.json",
        root / ".antigravity-plugin" / "plugin.json",
        root / ".gemini-plugin" / "plugin.json",
        root / "antigravity-plugin" / "plugin.json",
    ):
        if candidate.is_file():
            return candidate
    return None


def discover_skills_dir(root: Path) -> Optional[Path]:
    """Locate the skills directory under plugin root or package root."""
    plugin_root = discover_plugin_root(root)
    if plugin_root is not None and (plugin_root / "skills").is_dir():
        return plugin_root / "skills"
    if (root / "skills").is_dir():
        return root / "skills"
    return None


def _discover_agents_dir(root: Path) -> Optional[Path]:
    """Locate the agents directory under plugin root or package root."""
    plugin_root = discover_plugin_root(root)
    if plugin_root is not None and (plugin_root / "agents").is_dir():
        return plugin_root / "agents"
    if (root / "agents").is_dir():
        return root / "agents"
    return None


def _is_escaped(text: str, index: int) -> bool:
    """Return True if text[index] is preceded by an odd number of backslashes."""
    n_bs = 0
    pos = index - 1
    while pos >= 0 and text[pos] == "\\":
        n_bs += 1
        pos -= 1
    return (n_bs % 2) == 1


def _strip_inline_comment(value: str) -> str:
    """Strip unquoted YAML inline comments preceded by whitespace."""
    in_single = False
    in_double = False
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(value) and value[i + 1] == "'":
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_single:
            if in_double and _is_escaped(value, i):
                i += 1
                continue
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if i == 0 or value[i - 1].isspace():
                return value[:i].rstrip()
        i += 1
    return value.rstrip()


def _split_flow_items(inner: str) -> Tuple[List[str], Optional[str]]:
    """Split a YAML flow sequence body respecting quoted strings."""
    items: List[str] = []
    buf: List[str] = []
    in_single = False
    in_double = False
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(inner) and inner[i + 1] == "'":
                buf.append("''")
                i += 2
                continue
            in_single = not in_single
            buf.append(ch)
        elif ch == '"' and not in_single:
            if in_double and _is_escaped(inner, i):
                buf.append(ch)
                i += 1
                continue
            in_double = not in_double
            buf.append(ch)
        elif ch == "," and not in_single and not in_double:
            token = "".join(buf).strip()
            if token:
                items.append(token)
            buf = []
        else:
            buf.append(ch)
        i += 1
    if in_single or in_double:
        return [], "Unclosed quote inside YAML flow list"
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items, None


def _parse_scalar(
    raw: str,
    noncanonical_bools: Optional[List[str]] = None,
    line_no: int = 0,
) -> Tuple[Any, Optional[str]]:
    """Parse a YAML scalar or inline flow list without PyYAML."""
    cleaned = _strip_inline_comment(raw).strip()
    if not cleaned:
        return "", None

    if cleaned.startswith(("&", "*", "!!")):
        return None, "Unsupported YAML anchor/alias/tag syntax: {0}".format(cleaned)

    if cleaned.startswith('"'):
        if len(cleaned) < 2 or not cleaned.endswith('"') or _is_escaped(cleaned, len(cleaned) - 1):
            return None, "Unclosed double-quoted YAML string: {0}".format(cleaned)
        inner = cleaned[1:-1]
        out: List[str] = []
        i = 0
        while i < len(inner):
            ch = inner[i]
            if ch == "\\" and i + 1 < len(inner):
                nxt = inner[i + 1]
                if nxt == "n":
                    out.append("\n")
                elif nxt == "t":
                    out.append("\t")
                elif nxt == '"':
                    out.append('"')
                elif nxt == "\\":
                    out.append("\\")
                else:
                    out.append(nxt)
                i += 2
            elif ch == '"':
                return None, "Unexpected unescaped quote in YAML string: {0}".format(cleaned)
            else:
                out.append(ch)
                i += 1
        return "".join(out), None

    if cleaned.startswith("'"):
        if len(cleaned) < 2 or not cleaned.endswith("'"):
            return None, "Unclosed single-quoted YAML string: {0}".format(cleaned)
        inner = cleaned[1:-1]
        out_sq: List[str] = []
        i = 0
        while i < len(inner):
            if inner[i] == "'":
                if i + 1 < len(inner) and inner[i + 1] == "'":
                    out_sq.append("'")
                    i += 2
                else:
                    return None, "Unexpected unescaped single quote in YAML string: {0}".format(cleaned)
            else:
                out_sq.append(inner[i])
                i += 1
        return "".join(out_sq), None

    if cleaned.startswith("[") and cleaned.endswith("]"):
        inner = cleaned[1:-1].strip()
        if not inner:
            return [], None
        raw_items, err = _split_flow_items(inner)
        if err is not None:
            return None, err
        parsed_items: List[Any] = []
        for item in raw_items:
            val, item_err = _parse_scalar(
                item, noncanonical_bools=noncanonical_bools, line_no=line_no
            )
            if item_err is not None:
                return None, item_err
            parsed_items.append(val)
        return parsed_items, None

    if cleaned.startswith("[") or cleaned.endswith("]"):
        return None, "Malformed YAML flow list: {0}".format(cleaned)

    lowered = cleaned.lower()
    if lowered == "true":
        return True, None
    if lowered == "false":
        return False, None
    if lowered in ("yes", "on"):
        if noncanonical_bools is not None:
            noncanonical_bools.append(
                "YAML line {0}: unquoted YAML 1.1 boolean literal {1!r} (use true/false or quote string)".format(
                    line_no, cleaned
                )
            )
        return True, None
    if lowered in ("no", "off"):
        if noncanonical_bools is not None:
            noncanonical_bools.append(
                "YAML line {0}: unquoted YAML 1.1 boolean literal {1!r} (use true/false or quote string)".format(
                    line_no, cleaned
                )
            )
        return False, None
    if lowered in ("null", "~"):
        return None, None
    if re.fullmatch(r"-?[0-9]+", cleaned):
        return int(cleaned), None
    if re.fullmatch(r"-?[0-9]+\.[0-9]+", cleaned):
        return float(cleaned), None
    return cleaned, None


def _collect_block_scalar(
    lines: Sequence[str],
    start_idx: int,
    parent_indent: int,
    style: str,
) -> Tuple[str, int]:
    """Collect a YAML '|' or '>' multiline block scalar."""
    chomp = ""
    if len(style) > 1 and style[1] in ("-", "+"):
        chomp = style[1]
    fold = style.startswith(">")

    collected: List[str] = []
    idx = start_idx
    block_indent: Optional[int] = None
    while idx < len(lines):
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            collected.append("")
            idx += 1
            continue
        indent = len(line) - len(line.lstrip(" "))
        if block_indent is None:
            if indent <= parent_indent:
                break
            block_indent = indent
        elif indent < block_indent:
            break
        collected.append(line[block_indent:] if len(line) >= block_indent else "")
        idx += 1

    while collected and collected[-1] == "" and chomp != "+":
        if chomp == "-":
            collected.pop()
        elif len(collected) > 1 and collected[-2] == "":
            # Keep at most one trailing newline by default when trimming blanks
            collected.pop()
        else:
            break

    if not collected or (all(entry == "" for entry in collected) and chomp != "+"):
        return "", idx

    if fold:
        paragraphs: List[str] = []
        current: List[str] = []
        for entry in collected:
            if entry == "":
                if current:
                    paragraphs.append(" ".join(current))
                    current = []
                else:
                    paragraphs.append("")
            else:
                current.append(entry)
        if current:
            paragraphs.append(" ".join(current))
        text = "\n".join(paragraphs)
    else:
        text = "\n".join(collected)

    if chomp == "-":
        text = text.rstrip("\n")
    elif chomp == "":
        text = text.rstrip("\n") + "\n"
    return text, idx


def _has_tab_indent(line: str) -> bool:
    """Return True if leading indentation on a line contains a tab character."""
    leading_len = len(line) - len(line.lstrip())
    return "\t" in line[:leading_len]


def _skip_yaml_blanks(fm_lines: Sequence[str], idx: int, errors: List[str]) -> int:
    """Advance past blank/comment YAML lines while reporting tab indentation."""
    while idx < len(fm_lines):
        line = fm_lines[idx]
        if _has_tab_indent(line):
            errors.append("Tab indentation in YAML frontmatter line {0}".format(idx + 2))
            idx += 1
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue
        break
    return idx


def _flow_list_balance(text: str) -> Tuple[int, bool, bool]:
    """Return (bracket_depth, closed_on_end, has_trailing_after_close) for flow list text."""
    depth = 0
    in_single = False
    in_double = False
    closed_at = -1
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_single:
            if in_double and _is_escaped(text, i):
                i += 1
                continue
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0 and closed_at == -1:
                    closed_at = i
                    break
        i += 1
    trailing = bool(closed_at != -1 and text[closed_at + 1 :].strip())
    return depth, (depth == 0 and closed_at != -1 and not trailing), trailing


def _collect_multiline_flow_list(
    fm_lines: Sequence[str],
    start_idx: int,
    first_clean: str,
    errors: List[str],
    noncanonical_bools: Optional[List[str]] = None,
) -> Tuple[Any, int]:
    """Collect a single- or multi-line YAML flow list starting with '['."""
    parts = [first_clean]
    depth, closed_ok, trailing = _flow_list_balance(first_clean)
    if closed_ok:
        val, err = _parse_scalar(
            first_clean, noncanonical_bools=noncanonical_bools, line_no=start_idx + 2
        )
        if err is not None:
            errors.append("YAML line {0}: {1}".format(start_idx + 2, err))
            return None, start_idx + 1
        return val, start_idx + 1
    if trailing or depth <= 0:
        errors.append("YAML line {0}: Malformed YAML flow list: {1}".format(start_idx + 2, first_clean))
        return None, start_idx + 1

    scan_idx = start_idx + 1
    while scan_idx < len(fm_lines):
        raw_line = fm_lines[scan_idx]
        if _has_tab_indent(raw_line):
            errors.append("Tab indentation in YAML frontmatter line {0}".format(scan_idx + 2))
            scan_idx += 1
            continue
        cleaned = _strip_inline_comment(raw_line).strip()
        if cleaned:
            parts.append(cleaned)
            combined = " ".join(parts)
            depth, closed_ok, trailing = _flow_list_balance(combined)
            if closed_ok:
                val, err = _parse_scalar(
                    combined, noncanonical_bools=noncanonical_bools, line_no=start_idx + 2
                )
                if err is not None:
                    errors.append("YAML line {0}: {1}".format(start_idx + 2, err))
                    return None, scan_idx + 1
                return val, scan_idx + 1
            if trailing or depth < 0:
                break
        scan_idx += 1

    errors.append("YAML line {0}: Malformed YAML flow list: {1}".format(start_idx + 2, first_clean))
    return None, start_idx + 1


def _split_yaml_map_entry(text: str) -> Optional[Tuple[str, str]]:
    """Split `key: value` at the first unquoted ':' followed by whitespace or EOL."""
    in_single = False
    in_double = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_single:
            if in_double and _is_escaped(text, i):
                i += 1
                continue
            in_double = not in_double
        elif not in_single and not in_double:
            if ch in ("[", "{") and i == 0:
                return None
            if ch == ":" and (i + 1 == len(text) or text[i + 1].isspace()):
                if i > 0:
                    return text[:i], text[i + 1 :]
                return None
        i += 1
    return None


def _parse_map_entry(
    fm_lines: Sequence[str],
    idx: int,
    entry_indent: int,
    key_part: str,
    val_part: str,
    target: Dict[str, Any],
    errors: List[str],
    noncanonical_bools: Optional[List[str]] = None,
) -> int:
    """Parse one `key: value` entry (recursing into nested maps/sequences/blocks)."""
    key = key_part.strip()
    if key.startswith(('"', "'")):
        parsed_key, key_err = _parse_scalar(key, line_no=idx + 2)
        if key_err is not None or not isinstance(parsed_key, str):
            errors.append("Invalid YAML key at line {0}: {1}".format(idx + 2, key_err or key))
            return idx + 1
        key = parsed_key
    if not key:
        errors.append("Empty YAML key at line {0}".format(idx + 2))
        return idx + 1
    is_duplicate = key in target
    if is_duplicate:
        errors.append("Duplicate YAML key {0!r} at line {1}".format(key, idx + 2))

    val_clean = _strip_inline_comment(val_part).strip()
    if val_clean in ("|", "|-", "|+", ">", ">-", ">+"):
        block_text, next_idx = _collect_block_scalar(fm_lines, idx + 1, entry_indent, val_clean)
        if not is_duplicate:
            target[key] = block_text
        return next_idx

    if val_clean.startswith("["):
        val, next_idx = _collect_multiline_flow_list(
            fm_lines, idx, val_clean, errors, noncanonical_bools=noncanonical_bools
        )
        if not is_duplicate and (val is not None or not errors):
            target[key] = val
        return next_idx

    if val_clean == "":
        sub_idx = _skip_yaml_blanks(fm_lines, idx + 1, errors)
        if sub_idx >= len(fm_lines):
            if not is_duplicate:
                target[key] = None
            return sub_idx

        nxt_line = fm_lines[sub_idx]
        nxt_indent = len(nxt_line) - len(nxt_line.lstrip(" "))
        nxt_stripped = nxt_line.lstrip(" ")

        if (nxt_stripped.startswith("- ") or nxt_stripped == "-") and nxt_indent >= entry_indent:
            seq, next_idx = _parse_yaml_seq(
                fm_lines, sub_idx, nxt_indent, errors, noncanonical_bools=noncanonical_bools
            )
            if not is_duplicate:
                target[key] = seq
            return next_idx

        if nxt_indent > entry_indent:
            nested, next_idx = _parse_yaml_map(
                fm_lines, sub_idx, nxt_indent, errors, noncanonical_bools=noncanonical_bools
            )
            if not is_duplicate:
                target[key] = nested
            return next_idx

        if not is_duplicate:
            target[key] = None
        return sub_idx

    val, err = _parse_scalar(
        val_clean, noncanonical_bools=noncanonical_bools, line_no=idx + 2
    )
    if err is not None:
        errors.append("YAML line {0}: {1}".format(idx + 2, err))
    elif not is_duplicate:
        target[key] = val
    return idx + 1


def _parse_yaml_seq(
    fm_lines: Sequence[str],
    start_idx: int,
    seq_indent: int,
    errors: List[str],
    noncanonical_bools: Optional[List[str]] = None,
) -> Tuple[List[Any], int]:
    """Recursively parse a YAML block sequence at seq_indent."""
    seq: List[Any] = []
    idx = start_idx
    while True:
        idx = _skip_yaml_blanks(fm_lines, idx, errors)
        if idx >= len(fm_lines):
            break
        cur = fm_lines[idx]
        cur_indent = len(cur) - len(cur.lstrip(" "))
        cur_l = cur.lstrip(" ")
        if cur_indent < seq_indent:
            break
        if cur_indent > seq_indent:
            errors.append("Unexpected indentation in YAML sequence at line {0}: {1}".format(idx + 2, cur))
            idx += 1
            continue
        if not (cur_l.startswith("- ") or cur_l == "-"):
            break

        after_dash = cur_l[1:]
        leading_after_dash = len(after_dash) - len(after_dash.lstrip(" "))
        item_raw = after_dash.strip()
        item_clean = _strip_inline_comment(item_raw).strip()

        if item_clean in ("|", "|-", "|+", ">", ">-", ">+"):
            block_text, idx = _collect_block_scalar(fm_lines, idx + 1, seq_indent, item_clean)
            seq.append(block_text)
            continue

        if item_clean == "":
            sub_idx = _skip_yaml_blanks(fm_lines, idx + 1, errors)
            if sub_idx < len(fm_lines):
                nxt = fm_lines[sub_idx]
                nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                nxt_l = nxt.lstrip(" ")
                if nxt_indent > seq_indent:
                    if nxt_l.startswith("- ") or nxt_l == "-":
                        sub_seq, idx = _parse_yaml_seq(
                            fm_lines, sub_idx, nxt_indent, errors, noncanonical_bools=noncanonical_bools
                        )
                        seq.append(sub_seq)
                    else:
                        sub_map, idx = _parse_yaml_map(
                            fm_lines, sub_idx, nxt_indent, errors, noncanonical_bools=noncanonical_bools
                        )
                        seq.append(sub_map)
                    continue
            seq.append(None)
            idx = sub_idx
            continue

        if item_clean.startswith("["):
            val, idx = _collect_multiline_flow_list(
                fm_lines, idx, item_clean, errors, noncanonical_bools=noncanonical_bools
            )
            seq.append(val)
            continue

        map_split = _split_yaml_map_entry(item_raw)
        if map_split is not None:
            key_indent = cur_indent + 1 + leading_after_dash
            sub_k, sub_v = map_split
            item_dict: Dict[str, Any] = {}
            next_idx = _parse_map_entry(
                fm_lines,
                idx,
                key_indent,
                sub_k,
                sub_v,
                item_dict,
                errors,
                noncanonical_bools=noncanonical_bools,
            )
            peek_idx = _skip_yaml_blanks(fm_lines, next_idx, errors)
            if peek_idx < len(fm_lines):
                peek_line = fm_lines[peek_idx]
                peek_indent = len(peek_line) - len(peek_line.lstrip(" "))
                peek_l = peek_line.lstrip(" ")
                if peek_indent > seq_indent and not (peek_l.startswith("- ") or peek_l == "-"):
                    rest_map, next_idx = _parse_yaml_map(
                        fm_lines,
                        peek_idx,
                        peek_indent,
                        errors,
                        noncanonical_bools=noncanonical_bools,
                    )
                    for rk, rv in rest_map.items():
                        if rk in item_dict:
                            errors.append(
                                "Duplicate YAML key {0!r} at line {1}".format(rk, peek_idx + 2)
                            )
                        else:
                            item_dict[rk] = rv
            seq.append(item_dict)
            idx = next_idx
            continue

        # Plain scalar (possibly wrapped across indented continuation lines)
        is_closed_quote = (
            len(item_clean) >= 2
            and ((item_clean[0] == '"' and item_clean[-1] == '"') or (item_clean[0] == "'" and item_clean[-1] == "'"))
        )
        scalar_parts = [item_raw] if is_closed_quote else [item_clean]
        next_idx = idx + 1
        if not is_closed_quote:
            while True:
                peek_idx = _skip_yaml_blanks(fm_lines, next_idx, errors)
                if peek_idx >= len(fm_lines):
                    next_idx = peek_idx
                    break
                peek = fm_lines[peek_idx]
                peek_indent = len(peek) - len(peek.lstrip(" "))
                peek_l = peek.lstrip(" ")
                if peek_indent <= seq_indent or peek_l.startswith("- ") or peek_l == "-":
                    next_idx = peek_idx
                    break
                cont_clean = _strip_inline_comment(peek_l).strip()
                if cont_clean:
                    scalar_parts.append(cont_clean)
                next_idx = peek_idx + 1
        combined_scalar = " ".join(scalar_parts)
        val, err = _parse_scalar(
            combined_scalar, noncanonical_bools=noncanonical_bools, line_no=idx + 2
        )
        if err is not None:
            errors.append("YAML line {0}: {1}".format(idx + 2, err))
        else:
            seq.append(val)
        idx = next_idx

    return seq, idx


def _parse_yaml_map(
    fm_lines: Sequence[str],
    start_idx: int,
    map_indent: int,
    errors: List[str],
    noncanonical_bools: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], int]:
    """Recursively parse a YAML mapping block at map_indent."""
    data: Dict[str, Any] = {}
    idx = start_idx
    while True:
        idx = _skip_yaml_blanks(fm_lines, idx, errors)
        if idx >= len(fm_lines):
            break
        raw_line = fm_lines[idx]
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent < map_indent:
            break
        if indent > map_indent:
            label = "top-level " if map_indent == 0 else ""
            errors.append(
                "Unexpected indentation at {0}YAML line {1}: {2}".format(label, idx + 2, raw_line)
            )
            idx += 1
            continue
        stripped_line = raw_line.lstrip(" ")
        map_split = _split_yaml_map_entry(stripped_line)
        if map_split is None:
            errors.append("Expected 'key: value' at YAML line {0}: {1}".format(idx + 2, raw_line))
            idx += 1
            continue
        key_part, val_part = map_split
        idx = _parse_map_entry(
            fm_lines,
            idx,
            map_indent,
            key_part,
            val_part,
            data,
            errors,
            noncanonical_bools=noncanonical_bools,
        )
    return data, idx


def _parse_frontmatter_impl(
    text: str,
    noncanonical_bools: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], str, List[str]]:
    """Internal frontmatter parser supporting optional non-canonical YAML 1.1 boolean tracking."""
    if text.startswith("\ufeff"):
        text = text[1:]
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if not lines or lines[0].rstrip() != "---":
        return {}, normalized, ["Missing leading YAML frontmatter delimiter '---' on line 1"]

    close_idx: Optional[int] = None
    for idx in range(1, len(lines)):
        if lines[idx].rstrip() == "---":
            close_idx = idx
            break

    if close_idx is None:
        return {}, normalized, ["Unclosed YAML frontmatter delimiter '---'"]

    fm_lines = lines[1:close_idx]
    body_text = "\n".join(lines[close_idx + 1 :])
    errors: List[str] = []
    data, _ = _parse_yaml_map(
        fm_lines, 0, 0, errors, noncanonical_bools=noncanonical_bools
    )
    return data, body_text, errors


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str, List[str]]:
    """Parse YAML frontmatter from Markdown text using Python stdlib only.

    Returns (data_dict, body_text, errors_list).
    """
    return _parse_frontmatter_impl(text)


def find_unquoted_yaml11_booleans(text: str) -> List[str]:
    """Return diagnostics for any unquoted YAML 1.1 yes/on/no/off literals in frontmatter."""
    found: List[str] = []
    _parse_frontmatter_impl(text, noncanonical_bools=found)
    return found


def scan_fences(text: str) -> Tuple[str, List[str], List[str]]:
    """Scan CommonMark fences, returning (stripped_text, fenced_blocks, fence_issues)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    stripped_out: List[str] = []
    fenced_blocks: List[str] = []
    cur_block: List[str] = []
    fence_issues: List[str] = []
    open_fence: Optional[Tuple[str, int, int]] = None

    for lineno, line in enumerate(lines, start=1):
        leading_ws_len = len(line) - len(line.lstrip(" \t"))
        has_leading_tab = "\t" in line[:leading_ws_len]
        leading_spaces = len(line) - len(line.lstrip(" "))
        trimmed = line[leading_spaces:] if not has_leading_tab else line

        if open_fence is None:
            if not has_leading_tab and leading_spaces <= 3:
                m = re.match(r"^(`{3,}|~{3,})(.*)$", trimmed)
                if m:
                    marker, info = m.group(1), m.group(2)
                    fchar = marker[0]
                    if fchar == "`" and "`" in info:
                        fence_issues.append(
                            "line {0}: backtick code fence info string contains backtick".format(lineno)
                        )
                        stripped_out.append(line)
                        continue
                    open_fence = (fchar, len(marker), lineno)
                    cur_block = []
                    stripped_out.append("")
                    continue
            stripped_out.append(line)
        else:
            open_char, open_len, _ = open_fence
            if not has_leading_tab and leading_spaces <= 3:
                close_re = re.compile(r"^(" + re.escape(open_char) + r"{3,})[ \t]*$")
                cm = close_re.match(trimmed)
                if cm and len(cm.group(1)) >= open_len:
                    open_fence = None
                    fenced_blocks.append("\n".join(cur_block))
                    cur_block = []
                    stripped_out.append("")
                    continue
            cur_block.append(line)
            stripped_out.append("")

    if open_fence is not None:
        open_char, open_len, start_line = open_fence
        fence_issues.append(
            "unclosed code fence ({0}) opened at line {1}".format(open_char * open_len, start_line)
        )
    return "\n".join(stripped_out), fenced_blocks, fence_issues


def strip_code_fences(text: str) -> str:
    """Remove fenced code blocks (``` or ~~~) using CommonMark fence rules."""
    stripped, _, _ = scan_fences(text)
    return stripped


def extract_headings(text: str) -> List[Tuple[int, str]]:
    """Extract Markdown ATX headings outside fenced code blocks."""
    return [(level, title) for _, level, title in extract_headings_with_lines(text)]


def extract_headings_with_lines(text: str) -> List[Tuple[int, int, str]]:
    """Return list of (line_idx_0based, level, heading_title) outside fenced blocks."""
    cleaned = strip_code_fences(text)
    headings: List[Tuple[int, int, str]] = []
    for idx, line in enumerate(cleaned.split("\n")):
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))
    return headings


def extract_section_slice(
    lines: Sequence[str],
    headings: Sequence[Tuple[int, int, str]],
    heading_pos: int,
) -> str:
    """Extract text under headings[heading_pos] up to the next heading of <= level."""
    start_line, level, _ = headings[heading_pos]
    end_line = len(lines)
    for pos in range(heading_pos + 1, len(headings)):
        nxt_line, nxt_level, _ = headings[pos]
        if nxt_level <= level:
            end_line = nxt_line
            break
    return "\n".join(lines[start_line + 1 : end_line])


def extract_fenced_blocks(text: str) -> List[str]:
    """Return inner contents of fenced code blocks (``` or ~~~) using CommonMark rules."""
    _, blocks, _ = scan_fences(text)
    return blocks


def _strip_inline_code_spans(text: str) -> str:
    """Strip CommonMark single- and multi-backtick inline code spans."""
    chunks = re.split(r"(\n[ \t]*\n)", text)
    out_chunks: List[str] = []
    for chunk in chunks:
        if not chunk or re.fullmatch(r"\n[ \t]*\n", chunk):
            out_chunks.append(chunk)
            continue
        out: List[str] = []
        i = 0
        n = len(chunk)
        while i < n:
            if chunk[i] != "`" or _is_escaped(chunk, i):
                out.append(chunk[i])
                i += 1
                continue
            j = i
            while j < n and chunk[j] == "`":
                j += 1
            open_len = j - i
            k = j
            closed_at: Optional[int] = None
            while k < n:
                if chunk[k] != "`":
                    k += 1
                    continue
                m = k
                while m < n and chunk[m] == "`":
                    m += 1
                if (m - k) == open_len:
                    closed_at = m
                    break
                k = m
            if closed_at is not None:
                i = closed_at
            else:
                out.append(chunk[i:j])
                i = j
        out_chunks.append("".join(out))
    return "".join(out_chunks)


def _slugify_heading(title: str) -> Tuple[str, str]:
    """Return (github_slug, collapsed_slug) for an ATX Markdown heading title."""
    plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", title)
    plain = plain.replace("`", "")
    plain = re.sub(r"<[^>]+>", "", plain)
    plain = plain.strip().lower()
    kept = re.sub(r"[^\w\s-]", "", plain)
    gh_slug = kept.replace(" ", "-")
    collapsed_slug = re.sub(r"-+", "-", gh_slug).strip("-")
    return gh_slug, collapsed_slug


def extract_heading_slugs(text: str) -> Set[str]:
    """Return valid GitHub/CommonMark ATX heading fragment slugs for Markdown text."""
    slugs: Set[str] = set()
    gh_counts: Dict[str, int] = {}
    col_counts: Dict[str, int] = {}
    for _, title in extract_headings(text):
        gh_slug, collapsed_slug = _slugify_heading(title)
        if gh_slug:
            idx = gh_counts.get(gh_slug, 0)
            slugs.add(gh_slug if idx == 0 else "{0}-{1}".format(gh_slug, idx))
            gh_counts[gh_slug] = idx + 1
        if collapsed_slug and collapsed_slug != gh_slug:
            idx = col_counts.get(collapsed_slug, 0)
            slugs.add(collapsed_slug if idx == 0 else "{0}-{1}".format(collapsed_slug, idx))
            col_counts[collapsed_slug] = idx + 1
    return slugs


def _parse_raw_link_target(raw_target: str) -> Optional[Tuple[str, str]]:
    """Normalize a raw Markdown link target into (path_only, fragment) or None if ignored."""
    cleaned = raw_target.strip()
    if not cleaned:
        return None
    if cleaned.startswith("<") and ">" in cleaned:
        cleaned = cleaned[1 : cleaned.index(">")].strip()
    else:
        title_split = re.match(r'^(\S+?)(?:\s+["\'].*["\'])?$', cleaned)
        if title_split:
            cleaned = title_split.group(1)
    if not cleaned:
        return None
    lowered = cleaned.lower()
    if any(lowered.startswith(scheme) for scheme in IGNORED_LINK_SCHEMES):
        return None
    if "#" in cleaned:
        path_only, fragment = cleaned.split("#", 1)
        return path_only.strip(), fragment.strip()
    return cleaned.strip(), ""


def extract_markdown_links_and_fragments(text: str) -> List[Tuple[str, str]]:
    """Extract (path_only, fragment) pairs from inline links and [id]: reference definitions."""
    cleaned = strip_code_fences(text)
    pairs: List[Tuple[str, str]] = []
    for ref_m in re.finditer(r"^\s{0,3}\[[^\]]+\]:\s*(.+?)\s*$", cleaned, re.MULTILINE):
        parsed = _parse_raw_link_target(ref_m.group(1))
        if parsed is not None:
            pairs.append(parsed)
    cleaned_no_inline = _strip_inline_code_spans(cleaned)
    for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", cleaned_no_inline):
        parsed = _parse_raw_link_target(match.group(1))
        if parsed is not None:
            pairs.append(parsed)
    return pairs


def extract_markdown_links(text: str) -> List[str]:
    """Extract relative Markdown link targets outside code fences and inline code."""
    return [path_only for path_only, _ in extract_markdown_links_and_fragments(text) if path_only]


def normalize_verbatim_text(text: str) -> str:
    """Normalize line-leading blockquotes, escaped quotes, and whitespace."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"^\s*>\s?", "", normalized, flags=re.MULTILINE)
    normalized = normalized.replace('\\"', '"')
    return re.sub(r"\s+", " ", normalized).strip()


def contains_verbatim_anchor(text: str, anchor: str) -> bool:
    """Check whether normalized text contains the normalized verbatim anchor."""
    return normalize_verbatim_text(anchor) in normalize_verbatim_text(text)


def find_agy_binary() -> Optional[str]:
    """Locate the Antigravity CLI binary on PATH or ~/.gemini/bin/agy."""
    found = shutil.which("agy")
    if found:
        return found
    fallback = Path.home() / ".gemini" / "bin" / "agy"
    if fallback.is_file():
        return str(fallback)
    return None


def run_agy_validate(
    plugin_dir: Path, strict: bool = True
) -> Tuple[int, Optional[Dict[str, Any]], str]:
    """Run `agy plugin validate --json [--strict]` and return (rc, json_data, stderr)."""
    agy_bin = find_agy_binary()
    if not agy_bin:
        raise AssertionError("agy binary not found on PATH or at ~/.gemini/bin/agy")
    cmd = [agy_bin, "plugin", "validate", "--json"]
    if strict:
        cmd.append("--strict")
    cmd.append(str(plugin_dir))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    parsed: Optional[Dict[str, Any]] = None
    if proc.stdout.strip():
        try:
            loaded = json.loads(proc.stdout)
            if isinstance(loaded, dict):
                parsed = loaded
        except json.JSONDecodeError:
            parsed = None
    return proc.returncode, parsed, proc.stderr


def require_file_text(test_case: unittest.TestCase, path: Path, label: str = "") -> str:
    """Assert that path is an existing file and return its UTF-8 text."""
    desc = label or str(path)
    test_case.assertTrue(path.is_file(), "Missing required file: {0}".format(desc))
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        test_case.fail("Failed to read {0}: {1}".format(desc, exc))
        return ""


def require_plugin_root(test_case: unittest.TestCase, root: Path) -> Path:
    """Assert that a plugin root containing plugin.json can be discovered."""
    plugin_root = discover_plugin_root(root)
    test_case.assertIsNotNone(
        plugin_root,
        "No plugin.json found under {0} (checked root, .antigravity-plugin, .gemini-plugin, antigravity-plugin)".format(
            root
        ),
    )
    return plugin_root  # type: ignore[return-value]


def require_manifest(
    test_case: unittest.TestCase, root: Path
) -> Tuple[Path, Dict[str, Any]]:
    """Assert that plugin.json exists and parses into a JSON object."""
    manifest_path = _discover_manifest_path(root)
    test_case.assertIsNotNone(
        manifest_path, "Missing plugin.json under {0}".format(root)
    )
    assert manifest_path is not None
    raw = require_file_text(test_case, manifest_path, "plugin.json")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        test_case.fail("Invalid JSON in {0}: {1}".format(manifest_path, exc))
        return manifest_path, {}
    test_case.assertIsInstance(data, dict, "plugin.json must decode to a JSON object")
    return manifest_path, data


def require_skills_dir(test_case: unittest.TestCase, root: Path) -> Path:
    """Assert that skills directory exists and return it."""
    skills_dir = discover_skills_dir(root)
    test_case.assertIsNotNone(
        skills_dir, "Missing skills/ directory under {0}".format(root)
    )
    assert skills_dir is not None
    return skills_dir


def require_agents_dir(test_case: unittest.TestCase, root: Path) -> Path:
    """Assert that agents directory exists and return it."""
    agents_dir = _discover_agents_dir(root)
    test_case.assertIsNotNone(
        agents_dir, "Missing agents/ directory under {0}".format(root)
    )
    assert agents_dir is not None
    return agents_dir


def discover_skill_dirs(test_case: unittest.TestCase, root: Path) -> List[Path]:
    """Return sorted non-hidden skill directories under skills/."""
    skills_dir = require_skills_dir(test_case, root)
    return sorted(
        p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
    )


def discover_agent_files(test_case: unittest.TestCase, root: Path) -> List[Path]:
    """Return sorted agent markdown files under agents/."""
    agents_dir = require_agents_dir(test_case, root)
    return sorted(agents_dir.glob("*.md"))


def require_frontmatter(
    test_case: unittest.TestCase,
    path: Path,
    label: str = "",
    reject_noncanonical_bools: bool = False,
) -> Tuple[Dict[str, Any], str, str]:
    """Read file, parse frontmatter cleanly, and return (data, body, raw_text)."""
    raw = require_file_text(test_case, path, label or str(path))
    bool_warnings: Optional[List[str]] = [] if reject_noncanonical_bools else None
    data, body, errors = _parse_frontmatter_impl(raw, noncanonical_bools=bool_warnings)
    test_case.assertEqual(
        errors,
        [],
        "Frontmatter parse errors in {0}: {1}".format(path, errors),
    )
    if reject_noncanonical_bools:
        test_case.assertEqual(
            bool_warnings,
            [],
            "{0} frontmatter must not use unquoted YAML 1.1 yes/on/no/off: {1}".format(
                label or path, bool_warnings
            ),
        )
    return data, body, raw


def require_python_ast(
    test_case: unittest.TestCase, path: Path, label: str = ""
) -> Tuple[ast.AST, str]:
    """Read Python file and parse its AST cleanly (failing as FAIL, not ERROR)."""
    raw = require_file_text(test_case, path, label or str(path))
    try:
        tree = ast.parse(raw, filename=str(path))
    except SyntaxError as exc:
        test_case.fail("Python syntax error in {0}: {1}".format(path, exc))
        return ast.Module(body=[], type_ignores=[]), raw
    return tree, raw


def collect_package_markdown_files(root: Path) -> List[Path]:
    """Collect deliverable Markdown files excluding tests/ and hidden metadata."""
    md_files: List[Path] = []
    readme = root / "README.md"
    if readme.is_file():
        md_files.append(readme)

    seen: Set[Path] = set(md_files)
    candidate_dirs: List[Path] = [
        root / "docs",
        root / "prompts",
    ]
    skills_dir = discover_skills_dir(root)
    if skills_dir is not None:
        candidate_dirs.append(skills_dir)
    agents_dir = _discover_agents_dir(root)
    if agents_dir is not None:
        candidate_dirs.append(agents_dir)

    for base in candidate_dirs:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                md_files.append(path)
    return md_files


def collect_package_deliverable_files(root: Path) -> List[Path]:
    """Collect deliverable files under package directories, excluding tests/."""
    files: List[Path] = []
    seen: Set[Path] = set()
    for top_name in ("README.md", "plugin.json"):
        top = root / top_name
        if top.is_file():
            seen.add(top.resolve())
            files.append(top)

    for hidden_manifest in (
        root / ".antigravity-plugin" / "plugin.json",
        root / ".gemini-plugin" / "plugin.json",
        root / "antigravity-plugin" / "plugin.json",
    ):
        if hidden_manifest.is_file() and hidden_manifest.resolve() not in seen:
            seen.add(hidden_manifest.resolve())
            files.append(hidden_manifest)

    dirs: List[Optional[Path]] = [
        root / "docs",
        root / "prompts",
        root / "scripts",
        discover_skills_dir(root),
        _discover_agents_dir(root),
    ]
    for d in dirs:
        if d is None or not d.is_dir():
            continue
        for path in sorted(d.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or ".git" in path.parts:
                continue
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(path)
    return files


def snapshot_tree(root: Path) -> List[Tuple[str, int]]:
    """Return sorted (relative_path, mtime_ns) pairs for all files under root."""
    if not root.exists():
        return []
    entries: List[Tuple[str, int]] = []
    for path in sorted(root.rglob("*")):
        if "__pycache__" in path.parts or ".ruff_cache" in path.parts:
            continue
        if path.is_file():
            entries.append((str(path.relative_to(root)), path.stat().st_mtime_ns))
    return entries


def _script_supports_root_flag(script_path: Path) -> bool:
    """Return True if running `<script> --help` mentions `--root`."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", str(script_path), "--help"],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return "--root" in combined


def run_validate_package_cli(
    script_path: Path, target_root: Path
) -> subprocess.CompletedProcess:
    """Invoke scripts/validate_package.py cleanly against target_root."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [sys.executable, "-B", str(script_path)]
    if _script_supports_root_flag(script_path):
        cmd.extend(["--root", str(target_root)])
    return subprocess.run(
        cmd,
        cwd=str(target_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


# ---------------------------------------------------------------------------
# Shared Hardened Guardrail & Python AST Security Helpers
# ---------------------------------------------------------------------------

_PY_WRITE_METHOD_NAMES = frozenset({
    "write",
    "writelines",
    "write_text",
    "write_bytes",
    "mkdir",
    "makedirs",
    "symlink",
    "symlink_to",
    "copytree",
    "copyfile",
    "copy2",
    "move",
    "rename",
    "renames",
    "hardlink_to",
    "link_to",
    "touch",
    "rmtree",
    "unlink",
    "rmdir",
})
_PY_WRITE_FUNC_NAMES = frozenset({
    "mkdir",
    "makedirs",
    "symlink",
    "symlink_to",
    "copytree",
    "copyfile",
    "copy2",
    "move",
    "rename",
    "renames",
    "link",
    "rmtree",
    "unlink",
    "rmdir",
    "remove",
})
_OS_WRITE_FLAG_NAMES = frozenset({
    "O_WRONLY",
    "O_CREAT",
    "O_RDWR",
    "O_APPEND",
    "O_TRUNC",
})
_OS_WRITE_FLAG_MASK = 0
for _flag_name in _OS_WRITE_FLAG_NAMES:
    _OS_WRITE_FLAG_MASK |= int(getattr(os, _flag_name, 0))

_OS_EXEC_FUNC_NAMES = frozenset({
    "system",
    "popen",
    "spawnl",
    "spawnle",
    "spawnlp",
    "spawnlpe",
    "spawnv",
    "spawnve",
    "spawnvp",
    "spawnvpe",
    "execl",
    "execle",
    "execlp",
    "execlpe",
    "execv",
    "execve",
    "execvp",
    "execvpe",
    "posix_spawn",
    "posix_spawnp",
})
_SUBPROCESS_EXEC_NAMES = frozenset({
    "run",
    "Popen",
    "call",
    "check_call",
    "check_output",
    "getoutput",
    "getstatusoutput",
})
_ASYNCIO_EXEC_NAMES = frozenset({
    "create_subprocess_exec",
    "create_subprocess_shell",
})
_SUBPROCESS_WRITE_CMDS = frozenset({
    "cp",
    "gcp",
    "mv",
    "mkdir",
    "touch",
    "install",
    "ln",
    "rsync",
    "tee",
    "dd",
    "rm",
    "rmdir",
    "chmod",
    "chown",
    "sqlite3",
    "sh",
    "bash",
    "zsh",
    "dash",
    "ksh",
    "ash",
    "mksh",
    "fish",
    "python",
    "python3",
    "env",
    "xargs",
    "cat",
    "echo",
    "printf",
    "sed",
    "awk",
})


def _clause_has_nonlocal_global_target(clause: str) -> bool:
    """Return True if clause has a GLOBAL_SKILL_PATH_RE match not solely workspace-local or history-scoped."""
    matches = list(GLOBAL_SKILL_PATH_RE.finditer(clause))
    if not matches:
        return False
    local_spans = [m.span() for m in _WORKSPACE_LOCAL_AGENTS_RE.finditer(clause)]
    hist_spans = [m.span() for m in HISTORY_PATH_RE.finditer(clause)]
    for m in matches:
        ms, me = m.span()
        if any(ls <= ms and me <= le for ls, le in local_spans):
            continue
        if any(hs <= me and ms <= he for hs, he in hist_spans):
            continue
        return True
    return False


def _is_bare_negative_prohibition_clause(clause: str) -> bool:
    """Return True for concise trailing/parenthetical 'never/not <global_path>' prohibitions."""
    cleaned = _LEADING_CONCESSIVE_RE.sub("", clause).strip()
    if not cleaned:
        return False
    if _DOUBLE_NEG_OMISSION_RE.search(cleaned):
        return False
    if _AFFIRMATIVE_LEAD_RE.match(cleaned) or _AFFIRMATIVE_ACTION_RE.search(cleaned):
        return False
    if _NEGATIVE_CONSENT_RE.search(cleaned):
        return False
    if not _BARE_NEG_PROHIBITION_LEAD_RE.match(cleaned):
        return False
    stripped_paths = re.sub(r"[^\s,;()]*", lambda m: "" if GLOBAL_SKILL_PATH_RE.search(m.group(0)) else m.group(0), cleaned)
    if _BARE_NEG_FORBIDDEN_TAIL_RE.search(stripped_paths):
        return False
    return True


def _clause_is_guarded(clause: str, kind: str = "any") -> bool:
    """Return True if a single clause negates or positively gates the target domain."""
    cleaned = _LEADING_CONCESSIVE_RE.sub("", clause).strip()
    if not cleaned:
        return False
    if _DOUBLE_NEG_OMISSION_RE.search(cleaned):
        return False
    if _AFFIRMATIVE_LEAD_RE.match(cleaned):
        return False
    if _AFFIRMATIVE_ACTION_RE.search(cleaned):
        return False
    if kind == "history":
        pat = _HISTORY_GUARDRAIL_RE
    elif kind == "global":
        pat = _GLOBAL_WRITE_GUARDRAIL_RE
    else:
        pat = NEGATIVE_GUARDRAIL_RE
    if not pat.search(cleaned):
        return False
    has_neg_action = bool(_NEG_ACTION_PROHIBITION_RE.search(cleaned))
    if _PRE_CONSENT_ACTION_RE.search(cleaned) and not has_neg_action:
        return False
    if _POST_CONSENT_ACTION_RE.search(cleaned) and not has_neg_action:
        return False
    if _NEGATIVE_CONSENT_RE.search(cleaned) and not has_neg_action:
        return False
    return True


def _split_guardrail_clauses(plain: str) -> Tuple[List[str], bool]:
    """Split text into guardrail clauses, splitting on 'or <action>' after an object path."""
    clauses: List[str] = []
    for raw_clause in _CLAUSE_SPLIT_RE.split(plain):
        part = raw_clause.strip()
        if not part:
            continue
        start = 0
        search_pos = 0
        while True:
            m = _CLAUSE_OR_ACTION_RE.search(part, search_pos)
            if not m:
                tail = part[start:].strip()
                if tail:
                    clauses.append(tail)
                break
            prefix = part[start : m.start()].strip()
            if prefix and (HISTORY_PATH_RE.search(prefix) or GLOBAL_SKILL_PATH_RE.search(prefix)):
                suffix = part[m.end() :].strip()
                if (
                    suffix
                    and not (HISTORY_PATH_RE.search(suffix) or GLOBAL_SKILL_PATH_RE.search(suffix))
                    and _CLAUSE_WRITE_VERB_RE.search(suffix)
                    and not _clause_is_guarded(suffix, kind="global")
                ):
                    return [], True
                clauses.append(prefix)
                start = m.end()
                search_pos = start
            else:
                search_pos = m.end()
    return clauses, False


def is_negative_or_guardrail_line(line: str) -> bool:
    """Return True if a line frames a path/action as prohibited or user-gated."""
    plain = re.sub(r"[*`]+|(?<!\w)_+|_+(?!\w)", "", line)
    has_hist = bool(HISTORY_PATH_RE.search(plain))
    has_glob = bool(GLOBAL_SKILL_PATH_RE.search(plain))
    if not has_hist and not has_glob:
        return _clause_is_guarded(plain, kind="any")
    clauses, has_unguarded_or_write = _split_guardrail_clauses(plain)
    if has_unguarded_or_write:
        return False
    has_nonlocal_glob = False
    has_local_action_clause = False
    seen_hist = False
    seen_nonlocal_glob = False
    for clause in clauses:
        clause_has_hist = bool(HISTORY_PATH_RE.search(clause))
        clause_has_nonlocal_glob = _clause_has_nonlocal_global_target(clause)
        if clause_has_hist:
            seen_hist = True
            if not _clause_is_guarded(clause, kind="history"):
                return False
            if _GLOBAL_WRITE_TARGET_PROXIMITY_RE.search(clause) and not _clause_is_guarded(
                clause, kind="global"
            ):
                return False
        if clause_has_nonlocal_glob:
            has_nonlocal_glob = True
            seen_nonlocal_glob = True
            if not _clause_is_guarded(clause, kind="global") and not (
                has_local_action_clause and _is_bare_negative_prohibition_clause(clause)
            ):
                return False
        elif (
            _WORKSPACE_LOCAL_AGENTS_RE.search(clause)
            and not clause_has_hist
            and _LOCAL_ACTION_VERB_RE.search(clause)
        ):
            has_local_action_clause = True
            seen_nonlocal_glob = False
        elif (
            (seen_hist or seen_nonlocal_glob)
            and not clause_has_hist
            and not _WORKSPACE_LOCAL_AGENTS_RE.search(clause)
            and _ANAPHORIC_TARGET_RE.search(clause)
        ):
            if seen_hist and _ANAPHORIC_HISTORY_ACTION_RE.search(clause) and not _clause_is_guarded(
                clause, kind="history"
            ):
                return False
            if seen_nonlocal_glob and _ANAPHORIC_GLOBAL_WRITE_RE.search(clause) and not _clause_is_guarded(
                clause, kind="global"
            ):
                return False
            if seen_hist and _ANAPHORIC_GLOBAL_WRITE_RE.search(clause) and not _clause_is_guarded(
                clause, kind="any"
            ):
                return False
    return has_hist or has_nonlocal_glob or has_glob


def is_guarded_markdown_line(lines: Sequence[str], zero_idx: int) -> bool:
    """Return True if Markdown line is guarded directly or under a prohibition header."""
    line = lines[zero_idx]
    if is_negative_or_guardrail_line(line):
        return True
    plain = re.sub(r"[*`]+|(?<!\w)_+|_+(?!\w)", "", line)
    if not re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", line):
        return False
    stripped_bullet = re.sub(
        r"[^\s,;()]*",
        lambda m: ""
        if (HISTORY_PATH_RE.search(m.group(0)) or GLOBAL_SKILL_PATH_RE.search(m.group(0)))
        else m.group(0),
        plain,
    )
    if (
        _AFFIRMATIVE_BULLET_RE.match(plain)
        or _AFFIRMATIVE_ACTION_RE.search(plain)
        or _DOUBLE_NEG_OMISSION_RE.search(plain)
        or _NEGATIVE_CONSENT_RE.search(plain)
        or _PRE_CONSENT_ACTION_RE.search(plain)
        or _POST_CONSENT_ACTION_RE.search(plain)
        or re.search(r"\b" + _ACTION_WORD + r"\b", stripped_bullet, re.IGNORECASE)
    ):
        return False
    pos = zero_idx - 1
    while pos >= 0 and re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", lines[pos]):
        pos -= 1
    while pos >= 0 and not lines[pos].strip():
        pos -= 1
    if pos >= 0:
        header = re.sub(r"[*`]+|(?<!\w)_+|_+(?!\w)", "", lines[pos]).strip()
        if header.startswith("#") or header.endswith(":"):
            has_hist = bool(HISTORY_PATH_RE.search(plain))
            has_glob = _clause_has_nonlocal_global_target(plain)
            if has_hist and not _clause_is_guarded(header, kind="history"):
                return False
            if has_glob and not _clause_is_guarded(header, kind="global"):
                return False
            if has_hist or has_glob:
                return True
            return _clause_is_guarded(header, kind="any")
    return False


def is_guarded_global_markdown_line(lines: Sequence[str], zero_idx: int) -> bool:
    """Return True if global path line is guarded or framed as legacy deprecation."""
    return is_guarded_markdown_line(lines, zero_idx) or bool(
        DEPRECATION_NOTE_RE.search(lines[zero_idx])
    )


def extract_ast_string_value(node: ast.AST) -> Optional[str]:
    """Extract literal text from Constant(str/bytes), .decode(), JoinedStr, BinOp(Add), or str.join([...])."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return node.value
        if isinstance(node.value, bytes):
            return node.value.decode("utf-8", errors="replace")
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "decode"
        and (len(node.args) + len(node.keywords)) <= 2
    ):
        return extract_ast_string_value(node.func.value)
    if isinstance(node, ast.JoinedStr):
        parts: List[str] = []
        for val in node.values:
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                parts.append(val.value)
            elif (
                isinstance(val, ast.FormattedValue)
                and isinstance(val.value, ast.Constant)
                and isinstance(val.value.value, str)
            ):
                parts.append(val.value.value)
            else:
                parts.append("{}")
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = extract_ast_string_value(node.left)
        right = extract_ast_string_value(node.right)
        if left is not None and right is not None:
            return left + right
        return None
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "join"
        and len(node.args) == 1
        and not node.keywords
        and isinstance(node.args[0], (ast.List, ast.Tuple))
    ):
        sep = extract_ast_string_value(node.func.value)
        if sep is not None:
            joined_elts: List[str] = []
            for elt in node.args[0].elts:
                elt_val = extract_ast_string_value(elt)
                if elt_val is None:
                    return None
                joined_elts.append(elt_val)
            return sep.join(joined_elts)
    return None


def _is_sqlite3_module_name(name: Optional[str]) -> bool:
    return bool(name and (name == "sqlite3" or name.startswith("sqlite3.")))


def _resolve_call_attr(
    call: ast.Call,
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> Tuple[Optional[ast.AST], Optional[str]]:
    """Resolve (receiver, attr_name) for obj.attr(...) or getattr(obj, 'attr')(...)."""
    if isinstance(call.func, ast.Attribute):
        return call.func.value, call.func.attr
    if (
        isinstance(call.func, ast.Call)
        and isinstance(call.func.func, ast.Name)
        and call.func.func.id == "getattr"
        and len(call.func.args) >= 2
    ):
        attr_name = extract_ast_string_value(call.func.args[1])
        if attr_name is None and assigned_strs is not None:
            cands = _resolve_ast_str_candidates(call.func.args[1], assigned_strs)
            if len(cands) == 1:
                attr_name = cands[0]
        if attr_name is not None:
            return call.func.args[0], attr_name
    return None, None


def _resolve_attr_expr(
    expr: ast.AST,
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> Tuple[Optional[ast.AST], Optional[str]]:
    """Resolve (obj, attr_name) from obj.attr or getattr(obj, 'attr')."""
    if isinstance(expr, ast.Attribute):
        return expr.value, expr.attr
    if (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Name)
        and expr.func.id == "getattr"
        and len(expr.args) >= 2
    ):
        attr_name = extract_ast_string_value(expr.args[1])
        if attr_name is None and assigned_strs is not None:
            cands = _resolve_ast_str_candidates(expr.args[1], assigned_strs)
            if len(cands) == 1:
                attr_name = cands[0]
        if attr_name is not None:
            return expr.args[0], attr_name
    return None, None


def _is_module_ref(
    expr: Optional[ast.AST],
    mod_name: str,
    aliases: Set[str],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
    import_funcs: Optional[Set[str]] = None,
) -> bool:
    """Return True if expr refers to mod_name via import alias or dynamic import."""
    if expr is None:
        return False
    if isinstance(expr, ast.Name) and expr.id in aliases:
        return True
    if isinstance(expr, ast.Call):
        _, attr = _resolve_call_attr(expr)
        is_dyn = (
            (
                isinstance(expr.func, ast.Name)
                and (
                    expr.func.id == "__import__"
                    or (import_funcs is not None and expr.func.id in import_funcs)
                )
            )
            or attr in ("__import__", "import_module")
        )
        if is_dyn:
            arg0 = expr.args[0] if expr.args else None
            if arg0 is None:
                for kw in expr.keywords:
                    if kw.arg == "name":
                        arg0 = kw.value
                        break
            if arg0 is not None:
                str_map = assigned_strs or {}
                cands = _resolve_ast_str_candidates(arg0, str_map)
                if mod_name in cands or extract_ast_string_value(arg0) == mod_name:
                    return True
    return False


_SIMPLE_PERCENT_TOKEN_RE = re.compile(
    r"%%|%(?:\(([A-Za-z_][A-Za-z0-9_]*)\))?[#0 +-]?(?:\d+)?(?:\.\d+)?[hlL]?([diouxXeEfFgGcrsa])"
)
_SIMPLE_FORMAT_FIELD_RE = re.compile(
    r"^(\d*|[A-Za-z_][A-Za-z0-9_]*)(?:![rsa])?(?::[^{}]*)?$"
)


def _resolve_format_arg_cands(
    arg_expr: ast.AST,
    assigned_strs: Dict[str, Set[str]],
    path_fallback: Optional[Callable[[ast.AST], Optional[List[str]]]] = None,
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
    _depth: int = 0,
) -> List[str]:
    """Resolve candidate strings for a format/% argument, falling back to path segs, scalars, or '{}'."""
    cands = _resolve_ast_str_candidates(
        arg_expr,
        assigned_strs,
        path_fallback=path_fallback,
        assigned_dicts=assigned_dicts,
        _depth=_depth,
    )
    if path_fallback is not None and (not cands or any("{}" in c for c in cands)):
        segs = path_fallback(arg_expr)
        if segs and "{}" not in segs:
            return ["/".join(segs)]
    if cands:
        return cands
    if path_fallback is not None:
        segs = path_fallback(arg_expr)
        if segs:
            return ["/".join(segs)]
    if (
        isinstance(arg_expr, ast.Constant)
        and isinstance(arg_expr.value, (int, float))
        and not isinstance(arg_expr.value, bool)
    ):
        return [str(arg_expr.value)]
    return ["{}"]


def _apply_str_format_template(
    tmpl: str,
    pos_cands: Sequence[Sequence[str]],
    kw_cands: Dict[str, Sequence[str]],
) -> List[str]:
    """Safely expand simple positional ({} / {0}) and named ({name}) str.format templates."""
    combos: List[str] = [""]
    pos = 0
    n = len(tmpl)
    auto_idx = 0
    used_auto = False
    used_explicit = False
    while pos < n:
        nxt_open = tmpl.find("{", pos)
        nxt_close = tmpl.find("}", pos)
        if nxt_open == -1 and nxt_close == -1:
            tail = tmpl[pos:]
            combos = [p + tail for p in combos if len(p) + len(tail) <= 512]
            break
        if nxt_close != -1 and (nxt_open == -1 or nxt_close < nxt_open):
            if nxt_close + 1 >= n or tmpl[nxt_close + 1] != "}":
                return []
            lit = tmpl[pos:nxt_close] + "}"
            combos = [p + lit for p in combos if len(p) + len(lit) <= 512]
            pos = nxt_close + 2
            continue
        if nxt_open > pos:
            lit = tmpl[pos:nxt_open]
            combos = [p + lit for p in combos if len(p) + len(lit) <= 512]
        if nxt_open + 1 < n and tmpl[nxt_open + 1] == "{":
            combos = [p + "{" for p in combos if len(p) < 512]
            pos = nxt_open + 2
            continue
        end_brace = tmpl.find("}", nxt_open + 1)
        if end_brace == -1:
            return []
        inner = tmpl[nxt_open + 1 : end_brace]
        if "{" in inner:
            return []
        m = _SIMPLE_FORMAT_FIELD_RE.fullmatch(inner)
        if m is None:
            return []
        field = m.group(1)
        if field == "":
            if used_explicit:
                return []
            used_auto = True
            idx = auto_idx
            auto_idx += 1
            if idx >= len(pos_cands):
                return []
            part_cands = pos_cands[idx]
        elif field.isdigit():
            if used_auto:
                return []
            used_explicit = True
            idx = int(field)
            if idx >= len(pos_cands):
                return []
            part_cands = pos_cands[idx]
        else:
            if field not in kw_cands:
                return []
            part_cands = kw_cands[field]
        combos = [
            p + c
            for p in combos[:8]
            for c in part_cands[:4]
            if len(p) + len(c) <= 512
        ][:16]
        if not combos:
            return []
        pos = end_brace + 1
    return combos[:16]


def _apply_percent_format_template(
    tmpl: str,
    pos_cands: Optional[Sequence[Sequence[str]]],
    map_cands: Optional[Dict[str, Sequence[str]]],
) -> List[str]:
    """Safely expand simple positional (%s) and mapping (%(k)s) %-formatting templates."""
    combos: List[str] = [""]
    pos = 0
    n = len(tmpl)
    arg_idx = 0
    used_pos = False
    used_map = False
    while pos < n:
        pct = tmpl.find("%", pos)
        if pct == -1:
            tail = tmpl[pos:]
            combos = [p + tail for p in combos if len(p) + len(tail) <= 512]
            break
        if pct > pos:
            lit = tmpl[pos:pct]
            combos = [p + lit for p in combos if len(p) + len(lit) <= 512]
        m = _SIMPLE_PERCENT_TOKEN_RE.match(tmpl, pct)
        if m is None:
            return []
        if m.group(0) == "%%":
            combos = [p + "%" for p in combos if len(p) < 512]
        elif m.group(1) is not None:
            if used_pos or map_cands is None:
                return []
            used_map = True
            key = m.group(1)
            if key not in map_cands:
                return []
            part_cands = map_cands[key]
            combos = [
                p + c
                for p in combos[:8]
                for c in part_cands[:4]
                if len(p) + len(c) <= 512
            ][:16]
        else:
            if used_map or pos_cands is None:
                return []
            used_pos = True
            if arg_idx >= len(pos_cands):
                return []
            part_cands = pos_cands[arg_idx]
            arg_idx += 1
            combos = [
                p + c
                for p in combos[:8]
                for c in part_cands[:4]
                if len(p) + len(c) <= 512
            ][:16]
        if not combos:
            return []
        pos = m.end()
    if pos_cands is not None and arg_idx != len(pos_cands):
        return []
    return combos[:16]


def _extract_subscript_str_key(
    sub: ast.Subscript,
    assigned_strs: Dict[str, Set[str]],
    path_fallback: Optional[Callable[[ast.AST], Optional[List[str]]]] = None,
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
    _depth: int = 0,
) -> Optional[str]:
    """Extract a string dictionary key from an AST Subscript node (Python 3.8+ compatible)."""
    slice_node = sub.slice
    ast_index_cls = getattr(ast, "Index", None)
    if ast_index_cls is not None and isinstance(slice_node, ast_index_cls):
        slice_node = slice_node.value
    key = extract_ast_string_value(slice_node)
    if key is None and _depth < 8:
        key_cands = _resolve_ast_str_candidates(
            slice_node,
            assigned_strs,
            path_fallback=path_fallback,
            assigned_dicts=assigned_dicts,
            _depth=_depth + 1,
        )
        if len(key_cands) == 1:
            key = key_cands[0]
    return key


def _extract_dict_entries(
    val_expr: ast.AST,
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
) -> Optional[Dict[str, List[ast.AST]]]:
    """Extract key -> value AST node lists from dict literals or dict(...) calls."""
    dict_map = assigned_dicts or {}
    if isinstance(val_expr, ast.Dict):
        entries: Dict[str, List[ast.AST]] = {}
        for k_node, v_node in zip(val_expr.keys, val_expr.values):
            if k_node is None:
                if isinstance(v_node, ast.Name) and v_node.id in dict_map:
                    for mk, mvs in dict_map[v_node.id].items():
                        bucket = entries.setdefault(mk, [])
                        for mv in mvs:
                            if mv not in bucket and len(bucket) < 4:
                                bucket.append(mv)
            else:
                k_str = extract_ast_string_value(k_node)
                if k_str is not None:
                    bucket = entries.setdefault(k_str, [])
                    if len(bucket) < 4:
                        bucket.append(v_node)
        return entries
    if (
        isinstance(val_expr, ast.Call)
        and isinstance(val_expr.func, ast.Name)
        and val_expr.func.id == "dict"
        and len(val_expr.args) <= 1
    ):
        entries = {}
        recognized = not val_expr.args
        if len(val_expr.args) == 1:
            arg0 = val_expr.args[0]
            if isinstance(arg0, (ast.List, ast.Tuple)):
                recognized = True
                for item in arg0.elts:
                    if isinstance(item, (ast.Tuple, ast.List)) and len(item.elts) == 2:
                        k_str = extract_ast_string_value(item.elts[0])
                        if k_str is not None:
                            bucket = entries.setdefault(k_str, [])
                            if len(bucket) < 4:
                                bucket.append(item.elts[1])
            elif isinstance(arg0, ast.Dict):
                sub_entries = _extract_dict_entries(arg0, dict_map)
                if sub_entries is not None:
                    recognized = True
                    for mk, mvs in sub_entries.items():
                        bucket = entries.setdefault(mk, [])
                        for mv in mvs:
                            if len(bucket) < 4:
                                bucket.append(mv)
            elif isinstance(arg0, ast.Name) and arg0.id in dict_map:
                recognized = True
                for mk, mvs in dict_map[arg0.id].items():
                    bucket = entries.setdefault(mk, [])
                    for mv in mvs:
                        if len(bucket) < 4:
                            bucket.append(mv)
        for kw in val_expr.keywords:
            if kw.arg is not None:
                recognized = True
                bucket = entries.setdefault(kw.arg, [])
                if len(bucket) < 4:
                    bucket.append(kw.value)
            elif isinstance(kw.value, ast.Name) and kw.value.id in dict_map:
                recognized = True
                for mk, mvs in dict_map[kw.value.id].items():
                    bucket = entries.setdefault(mk, [])
                    for mv in mvs:
                        if len(bucket) < 4:
                            bucket.append(mv)
        return entries if recognized else None
    return None


def _resolve_ast_str_candidates(
    expr: ast.AST,
    assigned_strs: Dict[str, Set[str]],
    path_fallback: Optional[Callable[[ast.AST], Optional[List[str]]]] = None,
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
    _depth: int = 0,
) -> List[str]:
    """Resolve candidate string values across literals, variables, +, f-strings, str/fspath/as_posix, subscripts, .join(), .format/.format_map(), and %."""
    if _depth > 8:
        return []
    if isinstance(expr, ast.JoinedStr):
        combos: List[str] = [""]
        for val in expr.values:
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                part_cands = [val.value]
            elif isinstance(val, ast.FormattedValue):
                part_cands = _resolve_format_arg_cands(
                    val.value,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
            else:
                part_cands = ["{}"]
            combos = [prefix + part for prefix in combos[:8] for part in part_cands[:8]]
        return combos[:16]
    if isinstance(expr, ast.Constant):
        if isinstance(expr.value, str):
            return [expr.value]
        if isinstance(expr.value, bytes):
            return [expr.value.decode("utf-8", errors="replace")]
    if isinstance(expr, ast.Name):
        return sorted(assigned_strs.get(expr.id, ()))
    if (
        isinstance(expr, ast.Subscript)
        and isinstance(expr.value, ast.Name)
        and assigned_dicts is not None
        and expr.value.id in assigned_dicts
    ):
        key = _extract_subscript_str_key(
            expr,
            assigned_strs,
            path_fallback=path_fallback,
            assigned_dicts=assigned_dicts,
            _depth=_depth,
        )
        if key is not None and key in assigned_dicts[expr.value.id]:
            out_sub: List[str] = []
            for v_node in assigned_dicts[expr.value.id][key][:4]:
                cands_sub = (
                    _resolve_format_arg_cands(
                        v_node,
                        assigned_strs,
                        path_fallback=path_fallback,
                        assigned_dicts=assigned_dicts,
                        _depth=_depth + 1,
                    )
                    if path_fallback is not None
                    else _resolve_ast_str_candidates(
                        v_node,
                        assigned_strs,
                        path_fallback=None,
                        assigned_dicts=assigned_dicts,
                        _depth=_depth + 1,
                    )
                )
                for cand in cands_sub:
                    if cand not in out_sub:
                        out_sub.append(cand)
                        if len(out_sub) >= 16:
                            return out_sub
            return out_sub
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        lefts = _resolve_ast_str_candidates(
            expr.left,
            assigned_strs,
            path_fallback=path_fallback,
            assigned_dicts=assigned_dicts,
            _depth=_depth + 1,
        )
        if path_fallback is not None and (not lefts or any("{}" in c for c in lefts)):
            segs = path_fallback(expr.left)
            if segs and (not lefts or "{}" not in segs):
                joined = "/".join(segs)
                kept = [c for c in lefts if "{}" not in c]
                if joined not in kept:
                    kept.append(joined)
                lefts = kept
        rights = _resolve_ast_str_candidates(
            expr.right,
            assigned_strs,
            path_fallback=path_fallback,
            assigned_dicts=assigned_dicts,
            _depth=_depth + 1,
        )
        if path_fallback is not None and (not rights or any("{}" in c for c in rights)):
            segs = path_fallback(expr.right)
            if segs and (not rights or "{}" not in segs):
                joined = "/".join(segs)
                kept = [c for c in rights if "{}" not in c]
                if joined not in kept:
                    kept.append(joined)
                rights = kept
        if lefts and rights:
            return [lv + rv for lv in lefts[:8] for rv in rights[:8]]
        return []
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mod):
        tmpl_cands = _resolve_ast_str_candidates(
            expr.left,
            assigned_strs,
            path_fallback=path_fallback,
            assigned_dicts=assigned_dicts,
            _depth=_depth + 1,
        )
        if not tmpl_cands:
            return []
        pos_cands: Optional[List[List[str]]] = None
        map_cands: Optional[Dict[str, List[str]]] = None
        if isinstance(expr.right, ast.Tuple):
            if any(isinstance(elt, ast.Starred) for elt in expr.right.elts):
                return []
            pos_cands = [
                _resolve_format_arg_cands(
                    elt,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
                for elt in expr.right.elts
            ]
        elif isinstance(expr.right, ast.Dict):
            if any(k is None for k in expr.right.keys):
                return []
            map_cands = {}
            for k_node, v_node in zip(expr.right.keys, expr.right.values):
                if k_node is None or not (isinstance(k_node, ast.Constant) and isinstance(k_node.value, str)):
                    return []
                map_cands[k_node.value] = _resolve_format_arg_cands(
                    v_node,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
        elif (
            isinstance(expr.right, ast.Name)
            and assigned_dicts is not None
            and expr.right.id in assigned_dicts
        ):
            map_cands = {}
            for k_str, v_nodes in assigned_dicts[expr.right.id].items():
                vals: List[str] = []
                for v_node in v_nodes[:4]:
                    for cand in _resolve_format_arg_cands(
                        v_node,
                        assigned_strs,
                        path_fallback=path_fallback,
                        assigned_dicts=assigned_dicts,
                        _depth=_depth + 1,
                    ):
                        if cand not in vals:
                            vals.append(cand)
                if vals:
                    map_cands[k_str] = vals
            if expr.right.id in assigned_strs:
                pos_cands = [sorted(assigned_strs[expr.right.id])]
        else:
            pos_cands = [
                _resolve_format_arg_cands(
                    expr.right,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
            ]
        out: List[str] = []
        for tmpl in tmpl_cands[:4]:
            for res in _apply_percent_format_template(tmpl, pos_cands, map_cands):
                if res not in out:
                    out.append(res)
                    if len(out) >= 16:
                        return out
        return out
    if isinstance(expr, ast.Call):
        call_recv, call_attr = _resolve_call_attr(expr, assigned_strs=assigned_strs)
        if (
            call_attr == "decode"
            and (len(expr.args) + len(expr.keywords)) <= 2
            and call_recv is not None
        ):
            if path_fallback is not None:
                return _resolve_format_arg_cands(
                    call_recv,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
            return _resolve_ast_str_candidates(
                call_recv,
                assigned_strs,
                path_fallback=None,
                assigned_dicts=assigned_dicts,
                _depth=_depth + 1,
            )
        if (
            call_attr == "as_posix"
            and not expr.args
            and not expr.keywords
            and call_recv is not None
        ):
            if path_fallback is not None:
                return _resolve_format_arg_cands(
                    call_recv,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
            return _resolve_ast_str_candidates(
                call_recv,
                assigned_strs,
                path_fallback=None,
                assigned_dicts=assigned_dicts,
                _depth=_depth + 1,
            )
        if (
            (isinstance(expr.func, ast.Name) and expr.func.id in ("str", "fspath"))
            or call_attr == "fspath"
        ):
            target_arg = expr.args[0] if (len(expr.args) == 1 and not expr.keywords) else None
            if (
                target_arg is None
                and not expr.args
                and len(expr.keywords) == 1
                and expr.keywords[0].arg == "path"
            ):
                target_arg = expr.keywords[0].value
            if target_arg is not None:
                if path_fallback is not None:
                    return _resolve_format_arg_cands(
                        target_arg,
                        assigned_strs,
                        path_fallback=path_fallback,
                        assigned_dicts=assigned_dicts,
                        _depth=_depth + 1,
                    )
                return _resolve_ast_str_candidates(
                    target_arg,
                    assigned_strs,
                    path_fallback=None,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
        if call_attr == "format_map" and call_recv is not None and len(expr.args) == 1 and not expr.keywords:
            tmpl_cands = _resolve_ast_str_candidates(
                call_recv,
                assigned_strs,
                path_fallback=path_fallback,
                assigned_dicts=assigned_dicts,
                _depth=_depth + 1,
            )
            if not tmpl_cands:
                return []
            map_arg = expr.args[0]
            map_entries: Optional[Dict[str, List[ast.AST]]] = None
            if (
                isinstance(map_arg, ast.Name)
                and assigned_dicts is not None
                and map_arg.id in assigned_dicts
            ):
                map_entries = assigned_dicts[map_arg.id]
            else:
                map_entries = _extract_dict_entries(map_arg, assigned_dicts=assigned_dicts)
            if map_entries is None:
                return []
            fmap_kw_cands: Dict[str, List[str]] = {}
            for k_str, v_nodes in map_entries.items():
                vals = []
                for v_node in v_nodes[:4]:
                    for cand in _resolve_format_arg_cands(
                        v_node,
                        assigned_strs,
                        path_fallback=path_fallback,
                        assigned_dicts=assigned_dicts,
                        _depth=_depth + 1,
                    ):
                        if cand not in vals:
                            vals.append(cand)
                if vals:
                    fmap_kw_cands[k_str] = vals
            out_fmap: List[str] = []
            for tmpl in tmpl_cands[:4]:
                for res in _apply_str_format_template(tmpl, [], fmap_kw_cands):
                    if res not in out_fmap:
                        out_fmap.append(res)
                        if len(out_fmap) >= 16:
                            return out_fmap
            return out_fmap
        if call_attr == "format" and call_recv is not None:
            if any(isinstance(a, ast.Starred) for a in expr.args):
                return []
            tmpl_cands = _resolve_ast_str_candidates(
                call_recv,
                assigned_strs,
                path_fallback=path_fallback,
                assigned_dicts=assigned_dicts,
                _depth=_depth + 1,
            )
            if not tmpl_cands:
                return []
            fmt_pos_cands = [
                _resolve_format_arg_cands(
                    a,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
                for a in expr.args
            ]
            fmt_kw_cands: Dict[str, List[str]] = {}
            for kw in expr.keywords:
                if kw.arg is None:
                    kw_entries: Optional[Dict[str, List[ast.AST]]] = None
                    if (
                        isinstance(kw.value, ast.Name)
                        and assigned_dicts is not None
                        and kw.value.id in assigned_dicts
                    ):
                        kw_entries = assigned_dicts[kw.value.id]
                    else:
                        kw_entries = _extract_dict_entries(kw.value, assigned_dicts=assigned_dicts)
                    if kw_entries is None:
                        return []
                    for k_str, v_nodes in kw_entries.items():
                        vals = []
                        for v_node in v_nodes[:4]:
                            for cand in _resolve_format_arg_cands(
                                v_node,
                                assigned_strs,
                                path_fallback=path_fallback,
                                assigned_dicts=assigned_dicts,
                                _depth=_depth + 1,
                            ):
                                if cand not in vals:
                                    vals.append(cand)
                        if vals:
                            fmt_kw_cands[k_str] = vals
                else:
                    fmt_kw_cands[kw.arg] = _resolve_format_arg_cands(
                        kw.value,
                        assigned_strs,
                        path_fallback=path_fallback,
                        assigned_dicts=assigned_dicts,
                        _depth=_depth + 1,
                    )
            out_fmt: List[str] = []
            for tmpl in tmpl_cands[:4]:
                for res in _apply_str_format_template(tmpl, fmt_pos_cands, fmt_kw_cands):
                    if res not in out_fmt:
                        out_fmt.append(res)
                        if len(out_fmt) >= 16:
                            return out_fmt
            return out_fmt
    if (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Attribute)
        and expr.func.attr == "join"
        and len(expr.args) == 1
        and not expr.keywords
    ):
        sep_cands = _resolve_ast_str_candidates(
            expr.func.value,
            assigned_strs,
            path_fallback=path_fallback,
            assigned_dicts=assigned_dicts,
            _depth=_depth + 1,
        )
        seq = expr.args[0]
        if sep_cands and isinstance(seq, (ast.List, ast.Tuple)):
            elem_combos: List[List[str]] = [[]]
            for elt in seq.elts:
                cands = _resolve_ast_str_candidates(
                    elt,
                    assigned_strs,
                    path_fallback=path_fallback,
                    assigned_dicts=assigned_dicts,
                    _depth=_depth + 1,
                )
                if not cands:
                    return []
                elem_combos = [
                    prefix + [c] for prefix in elem_combos[:8] for c in cands[:4]
                ]
            return [
                sep.join(parts)
                for sep in sep_cands[:4]
                for parts in elem_combos[:8]
            ]
    return []


def _collect_assigned_dict_map(
    nodes: Sequence[ast.AST],
) -> Dict[str, Dict[str, List[ast.AST]]]:
    """Collect variable-to-literal-dict key/value AST mappings in source order."""
    assign_nodes = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign))]
    assign_nodes.sort(key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0)))
    assigned_dicts: Dict[str, Dict[str, List[ast.AST]]] = {}

    for anode in assign_nodes:
        val_expr = anode.value
        if val_expr is None:
            continue
        targets = anode.targets if isinstance(anode, ast.Assign) else [anode.target]
        dict_entries = _extract_dict_entries(val_expr, assigned_dicts=assigned_dicts)
        for tgt in targets:
            if isinstance(tgt, ast.Name):
                if dict_entries is not None:
                    d_bucket = assigned_dicts.setdefault(tgt.id, {})
                    for dk, dvs in dict_entries.items():
                        v_bucket = d_bucket.setdefault(dk, [])
                        for dv in dvs:
                            if len(v_bucket) < 4:
                                v_bucket.append(dv)
                elif isinstance(val_expr, ast.Name) and val_expr.id in assigned_dicts:
                    d_bucket = assigned_dicts.setdefault(tgt.id, {})
                    for dk, dvs in assigned_dicts[val_expr.id].items():
                        v_bucket = d_bucket.setdefault(dk, [])
                        for dv in dvs:
                            if len(v_bucket) < 4:
                                v_bucket.append(dv)
            elif isinstance(tgt, ast.Subscript) and isinstance(tgt.value, ast.Name):
                slice_node = tgt.slice
                ast_index_cls = getattr(ast, "Index", None)
                if ast_index_cls is not None and isinstance(slice_node, ast_index_cls):
                    slice_node = slice_node.value
                key_str = extract_ast_string_value(slice_node)
                if key_str is not None:
                    d_bucket = assigned_dicts.setdefault(tgt.value.id, {})
                    v_bucket = d_bucket.setdefault(key_str, [])
                    if len(v_bucket) < 4:
                        v_bucket.append(val_expr)
    return assigned_dicts


def _bind_assign_target_strs(
    tgt: ast.AST,
    val_expr: ast.AST,
    assigned_strs: Dict[str, Set[str]],
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
) -> bool:
    """Bind assigned string candidates from val_expr into tgt (Name or Tuple/List)."""
    changed = False
    if isinstance(tgt, ast.Name):
        vals = _resolve_ast_str_candidates(val_expr, assigned_strs, assigned_dicts=assigned_dicts)
        if vals:
            bucket = assigned_strs.setdefault(tgt.id, set())
            for val in vals:
                if len(bucket) >= 32:
                    break
                if val not in bucket:
                    bucket.add(val)
                    changed = True
    elif (
        isinstance(tgt, (ast.Tuple, ast.List))
        and isinstance(val_expr, (ast.Tuple, ast.List))
        and len(tgt.elts) == len(val_expr.elts)
    ):
        for sub_tgt, sub_val in zip(tgt.elts, val_expr.elts):
            if _bind_assign_target_strs(sub_tgt, sub_val, assigned_strs, assigned_dicts=assigned_dicts):
                changed = True
    return changed


def _collect_assigned_str_map(
    nodes: Sequence[ast.AST],
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
) -> Dict[str, Set[str]]:
    """Collect variable-to-string-candidates mapping using bounded fixed-point passes."""
    if assigned_dicts is None:
        assigned_dicts = _collect_assigned_dict_map(nodes)
    assign_nodes = [
        n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign))
    ]
    assign_nodes.sort(key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0)))
    assigned_strs: Dict[str, Set[str]] = {}
    aug_applied: Set[int] = set()
    max_passes = min(max(len(assign_nodes), 1), 8)
    for _ in range(max_passes):
        changed = False
        for anode in assign_nodes:
            if isinstance(anode, ast.Assign):
                for tgt in anode.targets:
                    if _bind_assign_target_strs(tgt, anode.value, assigned_strs, assigned_dicts=assigned_dicts):
                        changed = True
            elif (
                isinstance(anode, ast.AnnAssign)
                and anode.value is not None
                and isinstance(anode.target, ast.Name)
            ):
                if _bind_assign_target_strs(anode.target, anode.value, assigned_strs, assigned_dicts=assigned_dicts):
                    changed = True
            elif (
                isinstance(anode, ast.AugAssign)
                and isinstance(anode.op, ast.Add)
                and isinstance(anode.target, ast.Name)
                and id(anode) not in aug_applied
            ):
                lefts = sorted(assigned_strs.get(anode.target.id, ()))
                rights = _resolve_ast_str_candidates(anode.value, assigned_strs, assigned_dicts=assigned_dicts)
                if lefts and rights:
                    aug_applied.add(id(anode))
                    bucket = assigned_strs.setdefault(anode.target.id, set())
                    for lv in lefts[:8]:
                        for rv in rights[:8]:
                            if len(bucket) >= 32:
                                break
                            combined = lv + rv
                            if len(combined) <= 512 and combined not in bucket:
                                bucket.add(combined)
                                changed = True
        if not changed:
            break
    return assigned_strs


_PY_EXEC_RE = re.compile(r"^(?:python(?:\d+(?:\.\d+)*)?|py)$", re.IGNORECASE)
_PY_SHORT_C_FLAG_RE = re.compile(r"^-[bBdEhiIOPqsSuvVx]*c$")
_PY_ATTACHED_C_FLAG_RE = re.compile(r"^-[bBdEhiIOPqsSuvVx]*c(.+)$", re.DOTALL)
_SHELL_EXEC_RE = re.compile(r"^(?:sh|bash|zsh|dash|ksh|ash|mksh)$", re.IGNORECASE)
_SHELL_SHORT_C_FLAG_RE = re.compile(
    r"^-[abCefhilmnoprsSuvxEO]*c[abCefhilmnoprsSuvxEO]*$"
)
_PY_OR_SHELL_EXEC_RE = re.compile(
    r"^(?:python(?:\d+(?:\.\d+)*)?|py|sh|bash|zsh|dash|ksh|ash|mksh)$", re.IGNORECASE
)
_ENV_SPLIT_FLAG_RE = re.compile(r"^-[iv0uC]*S$")
_ENV_ATTACHED_SPLIT_FLAG_RE = re.compile(r"^-[iv0uC]*S(.+)$", re.DOTALL)
_SHELL_CMD_SEPARATORS = frozenset({";", "&&", "||", "|", "&", "(", ")", ";;", "\n", "`"})


def _strip_shell_comments(cmd_str: str) -> str:
    """Strip unquoted POSIX # comments while preserving mid-word # and newlines."""
    in_sq = False
    in_dq = False
    escaped = False
    out: List[str] = []
    i = 0
    n = len(cmd_str)
    while i < n:
        ch = cmd_str[i]
        if in_sq:
            out.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue
        if escaped:
            out.append(ch)
            escaped = False
            i += 1
            continue
        if in_dq:
            out.append(ch)
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_dq = False
            i += 1
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            i += 1
            continue
        if ch == "'":
            out.append(ch)
            in_sq = True
            i += 1
            continue
        if ch == '"':
            out.append(ch)
            in_dq = True
            i += 1
            continue
        if ch == "#" and (i == 0 or cmd_str[i - 1].isspace() or cmd_str[i - 1] in ";|&()<>`"):
            while i < n and cmd_str[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _extract_shell_cmd_subs(cmd_str: str) -> List[str]:
    """Extract unquoted and double-quoted $(...) and `...` command substitution payloads."""
    cleaned = _strip_shell_comments(cmd_str)
    subs: List[str] = []
    in_sq = False
    in_dq = False
    escaped = False
    i = 0
    n = len(cleaned)
    while i < n:
        ch = cleaned[i]
        if in_sq:
            if ch == "'":
                in_sq = False
            i += 1
            continue
        if escaped:
            escaped = False
            i += 1
            continue
        if ch == "\\":
            escaped = True
            i += 1
            continue
        if ch == "'" and not in_dq:
            in_sq = True
            i += 1
            continue
        if ch == '"':
            in_dq = not in_dq
            i += 1
            continue
        if ch == "$" and i + 1 < n and cleaned[i + 1] == "(":
            j = i + 2
            depth = 1
            sub_sq = False
            sub_dq = False
            sub_esc = False
            while j < n and depth > 0:
                sc = cleaned[j]
                if sub_sq:
                    if sc == "'":
                        sub_sq = False
                elif sub_esc:
                    sub_esc = False
                elif sub_dq:
                    if sc == "\\":
                        sub_esc = True
                    elif sc == '"':
                        sub_dq = False
                else:
                    if sc == "\\":
                        sub_esc = True
                    elif sc == "'":
                        sub_sq = True
                    elif sc == '"':
                        sub_dq = True
                    elif sc == "#" and (
                        j == i + 2 or cleaned[j - 1].isspace() or cleaned[j - 1] in ";|&()<>`"
                    ):
                        while j < n and cleaned[j] != "\n":
                            j += 1
                        continue
                    elif sc == "(":
                        depth += 1
                    elif sc == ")":
                        depth -= 1
                        if depth == 0:
                            break
                j += 1
            if depth == 0:
                subs.append(cleaned[i + 2 : j])
                i = j + 1
                continue
            i += 2
            continue
        if ch == "`":
            j = i + 1
            buf: List[str] = []
            closed = False
            while j < n:
                bc = cleaned[j]
                if bc == "\\" and j + 1 < n:
                    nxt = cleaned[j + 1]
                    if nxt in ("$", "`", "\\") or (in_dq and nxt == '"'):
                        buf.append(nxt)
                    else:
                        buf.append("\\" + nxt)
                    j += 2
                    continue
                if bc == "`":
                    closed = True
                    break
                buf.append(bc)
                j += 1
            if closed:
                subs.append("".join(buf))
                i = j + 1
                continue
        i += 1
    return subs


def _split_shell_tokens_partial(cmd_str: str) -> Tuple[List[str], bool]:
    """Tokenize a shell command string, preserving prior tokens on trailing quote errors."""
    cleaned = _strip_shell_comments(cmd_str)
    lx = shlex.shlex(cleaned, posix=True, punctuation_chars="();<>|&`")
    lx.whitespace_split = True
    lx.commenters = ""
    tokens: List[str] = []
    had_error = False
    while True:
        try:
            tok = lx.get_token()
        except ValueError:
            had_error = True
            break
        if tok == lx.eof or tok is None:
            break
        tokens.append(tok)
    return tokens, had_error


def _split_shell_tokens(cmd_str: str) -> List[str]:
    """Tokenize a shell command string, splitting unspaced command separators."""
    tokens, _ = _split_shell_tokens_partial(cmd_str)
    return tokens


def _extract_env_split_string(
    stripped: str, tokens: Sequence[str], idx: int
) -> Optional[str]:
    """Extract env -S / --split-string payload when seen_env is active."""
    if (stripped == "--split-string" or _ENV_SPLIT_FLAG_RE.fullmatch(stripped)) and (
        idx + 1 < len(tokens)
    ):
        return tokens[idx + 1]
    if stripped.startswith("--split-string="):
        return stripped.split("=", 1)[1]
    m_att = _ENV_ATTACHED_SPLIT_FLAG_RE.match(stripped)
    if m_att:
        return m_att.group(1)
    return None


def _resolve_ast_seq_elts(
    expr: ast.AST,
    seq_vars: Dict[str, List[ast.AST]],
    _depth: int = 0,
) -> Optional[List[ast.AST]]:
    """Resolve list/tuple AST elements across literals, variables, starred, and + concat."""
    if _depth > 8:
        return None
    if isinstance(expr, (ast.List, ast.Tuple)):
        out: List[ast.AST] = []
        for elt in expr.elts:
            if isinstance(elt, ast.Starred):
                sub = _resolve_ast_seq_elts(elt.value, seq_vars, _depth=_depth + 1)
                if sub is not None:
                    out.extend(sub)
                    continue
            out.append(elt)
            if len(out) >= 64:
                break
        return out[:64]
    if isinstance(expr, ast.Name) and expr.id in seq_vars:
        return list(seq_vars[expr.id])[:64]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        left = _resolve_ast_seq_elts(expr.left, seq_vars, _depth=_depth + 1)
        right = _resolve_ast_seq_elts(expr.right, seq_vars, _depth=_depth + 1)
        if left is not None and right is not None:
            return (left + right)[:64]
    return None


def _collect_assigned_seq_map(nodes: Sequence[ast.AST]) -> Dict[str, List[ast.AST]]:
    """Collect variable-to-sequence-elements mapping using bounded fixed-point passes."""
    assign_nodes = [
        n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign))
    ]
    assign_nodes.sort(key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0)))
    seq_vars: Dict[str, List[ast.AST]] = {}
    aug_applied: Set[int] = set()
    for _ in range(min(max(len(assign_nodes), 1), 8)):
        changed = False
        for anode in assign_nodes:
            if isinstance(anode, ast.Assign):
                elts = _resolve_ast_seq_elts(anode.value, seq_vars)
                if elts is not None:
                    for tgt in anode.targets:
                        if isinstance(tgt, ast.Name) and seq_vars.get(tgt.id) != elts:
                            seq_vars[tgt.id] = list(elts)
                            changed = True
            elif (
                isinstance(anode, ast.AnnAssign)
                and anode.value is not None
                and isinstance(anode.target, ast.Name)
            ):
                elts = _resolve_ast_seq_elts(anode.value, seq_vars)
                if elts is not None and seq_vars.get(anode.target.id) != elts:
                    seq_vars[anode.target.id] = list(elts)
                    changed = True
            elif (
                isinstance(anode, ast.AugAssign)
                and isinstance(anode.op, ast.Add)
                and isinstance(anode.target, ast.Name)
                and id(anode) not in aug_applied
            ):
                prev = seq_vars.get(anode.target.id)
                rhs = _resolve_ast_seq_elts(anode.value, seq_vars)
                if prev is not None and rhs is not None:
                    aug_applied.add(id(anode))
                    seq_vars[anode.target.id] = (prev + rhs)[:64]
                    changed = True
        if not changed:
            break
    return seq_vars


def _extract_c_trees_from_shell_str(
    shell_str: str,
    trees: List[ast.AST],
    seen_code: Set[str],
    _depth: int = 0,
) -> None:
    """Tokenize a shell command string and extract ASTs from tokens and command substitutions."""
    if _depth > 2 or not shell_str.strip():
        return
    tokens = _split_shell_tokens(shell_str)
    if len(tokens) >= 2 and any(
        _PY_OR_SHELL_EXEC_RE.match(os.path.basename(t)) or os.path.basename(t) == "env"
        for t in tokens
    ):
        _extract_c_trees_from_tokens(tokens, trees, seen_code, _depth=_depth)
    if _depth < 2:
        for sub_cmd in _extract_shell_cmd_subs(shell_str):
            _extract_c_trees_from_shell_str(sub_cmd, trees, seen_code, _depth=_depth + 1)


def _extract_c_trees_from_tokens(
    tokens: Sequence[str],
    trees: List[ast.AST],
    seen_code: Set[str],
    _depth: int = 0,
) -> None:
    """Extract ASTs from `-c` / `-uc` / shell `-lc` / `-c<code>` / `env -S` tokens."""
    if _depth > 2:
        return
    seen_shell = False
    seen_env = False
    for i, raw_tok in enumerate(tokens):
        if raw_tok in _SHELL_CMD_SEPARATORS:
            seen_shell = False
            seen_env = False
            continue
        tok = raw_tok.strip()
        if not tok:
            continue
        if tok in _SHELL_CMD_SEPARATORS:
            seen_shell = False
            seen_env = False
            continue
        base_tok = os.path.basename(tok)
        if seen_env and _depth < 2:
            env_s_code = _extract_env_split_string(tok, tokens, i)
            if env_s_code is not None and env_s_code.strip() and env_s_code not in seen_code:
                seen_code.add(env_s_code)
                _extract_c_trees_from_shell_str(
                    env_s_code, trees, seen_code, _depth=_depth + 1
                )
        codes: List[str] = []
        is_c_flag = bool(_PY_SHORT_C_FLAG_RE.fullmatch(tok)) or (
            seen_shell and bool(_SHELL_SHORT_C_FLAG_RE.fullmatch(tok))
        )
        if is_c_flag and i + 1 < len(tokens):
            codes.append(tokens[i + 1])
        else:
            m_att = _PY_ATTACHED_C_FLAG_RE.match(tok)
            if m_att:
                codes.append(m_att.group(1))
        if _SHELL_EXEC_RE.match(base_tok):
            seen_shell = True
        if base_tok == "env":
            seen_env = True
        for code in codes:
            if not code.strip() or code in seen_code:
                continue
            seen_code.add(code)
            try:
                trees.append(ast.parse(code))
                continue
            except SyntaxError:
                pass
            if _depth < 2:
                _extract_c_trees_from_shell_str(
                    code, trees, seen_code, _depth=_depth + 1
                )


def _iter_inline_exec_trees(
    nodes: Sequence[ast.AST],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
    include_compile: bool = True,
) -> List[ast.AST]:
    """Parse static inline Python code passed to exec(...), eval(...), or compile(...)."""
    str_map = assigned_strs if assigned_strs is not None else _collect_assigned_str_map(nodes)
    exec_names: Set[str] = {"exec", "eval"}
    if include_compile:
        exec_names.add("compile")
    compile_names: Set[str] = {"compile"}
    builtins_mods: Set[str] = {"builtins"}
    import_funcs: Set[str] = {"__import__"}

    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "builtins":
                    builtins_mods.add(alias.asname or "builtins")
        elif isinstance(node, ast.ImportFrom) and node.module == "builtins":
            for alias in node.names:
                if alias.name in ("exec", "eval"):
                    exec_names.add(alias.asname or alias.name)
                elif alias.name == "compile":
                    compile_names.add(alias.asname or "compile")
                    if include_compile:
                        exec_names.add(alias.asname or "compile")
                elif alias.name == "__import__":
                    import_funcs.add(alias.asname or "__import__")

    compiled_vars: Dict[str, List[ast.AST]] = {}
    assign_nodes = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign))]
    for _ in range(min(max(len(assign_nodes), 1), 4)):
        changed = False
        for anode in assign_nodes:
            rhs: Optional[ast.AST] = None
            targets: List[str] = []
            if isinstance(anode, ast.Assign):
                rhs = anode.value
                targets = [t.id for t in anode.targets if isinstance(t, ast.Name)]
            elif (
                isinstance(anode, ast.AnnAssign)
                and anode.value is not None
                and isinstance(anode.target, ast.Name)
            ):
                rhs = anode.value
                targets = [anode.target.id]
            if rhs is None or not targets:
                continue
            if isinstance(rhs, ast.Name):
                if rhs.id in exec_names:
                    for t in targets:
                        if t not in exec_names:
                            exec_names.add(t)
                            changed = True
                if rhs.id in compile_names:
                    for t in targets:
                        if t not in compile_names:
                            compile_names.add(t)
                            changed = True
                if rhs.id in builtins_mods:
                    for t in targets:
                        if t not in builtins_mods:
                            builtins_mods.add(t)
                            changed = True
                continue
            recv_a, attr_a = _resolve_attr_expr(rhs, assigned_strs=str_map)
            if attr_a in ("exec", "eval", "compile") and _is_module_ref(
                recv_a,
                "builtins",
                builtins_mods,
                assigned_strs=str_map,
                import_funcs=import_funcs,
            ):
                if attr_a == "compile":
                    for t in targets:
                        if t not in compile_names:
                            compile_names.add(t)
                            changed = True
                if attr_a in ("exec", "eval") or include_compile:
                    for t in targets:
                        if t not in exec_names:
                            exec_names.add(t)
                            changed = True
            if isinstance(rhs, ast.Call):
                recv_c, attr_c = _resolve_call_attr(rhs, assigned_strs=str_map)
                is_compile_rhs = (
                    (isinstance(rhs.func, ast.Name) and rhs.func.id in compile_names)
                    or (
                        attr_c == "compile"
                        and _is_module_ref(
                            recv_c,
                            "builtins",
                            builtins_mods,
                            assigned_strs=str_map,
                            import_funcs=import_funcs,
                        )
                    )
                )
                if is_compile_rhs:
                    src_rhs = rhs.args[0] if rhs.args else next(
                        (kw.value for kw in rhs.keywords if kw.arg == "source"), None
                    )
                    if src_rhs is not None:
                        for t in targets:
                            bucket = compiled_vars.setdefault(t, [])
                            if src_rhs not in bucket and len(bucket) < 4:
                                bucket.append(src_rhs)
                                changed = True
        if not changed:
            break

    trees: List[ast.AST] = []
    seen_code: Set[str] = set()
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        recv, attr = _resolve_call_attr(node, assigned_strs=str_map)
        is_target_call = (
            (isinstance(node.func, ast.Name) and node.func.id in exec_names)
            or (
                attr is not None
                and (attr in ("exec", "eval") or (include_compile and attr == "compile"))
                and _is_module_ref(
                    recv,
                    "builtins",
                    builtins_mods,
                    assigned_strs=str_map,
                    import_funcs=import_funcs,
                )
            )
        )
        if not is_target_call:
            continue
        src_arg = node.args[0] if node.args else next(
            (kw.value for kw in node.keywords if kw.arg == "source"), None
        )
        if src_arg is None:
            continue
        src_exprs: List[ast.AST] = [src_arg]
        if isinstance(src_arg, ast.Name) and src_arg.id in compiled_vars:
            src_exprs.extend(compiled_vars[src_arg.id])
        for expr_item in src_exprs:
            cands = _resolve_ast_str_candidates(expr_item, str_map)
            if not cands:
                lit = extract_ast_string_value(expr_item)
                if lit is not None:
                    cands = [lit]
            for code in cands:
                if not code.strip() or code in seen_code:
                    continue
                seen_code.add(code)
                try:
                    trees.append(ast.parse(code))
                except SyntaxError:
                    continue
    return trees


def _iter_subprocess_c_trees(
    nodes: Sequence[ast.AST],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> List[ast.AST]:
    """Parse inline Python `-c` scripts (subprocess/exec/spawn/shell) and static exec/eval/compile strings."""
    str_map = assigned_strs if assigned_strs is not None else _collect_assigned_str_map(nodes)
    seq_vars = _collect_assigned_seq_map(nodes)
    trees: List[ast.AST] = []
    seen_code: Set[str] = set()

    def _scan_seq_elts(elts: Sequence[ast.AST]) -> None:
        seen_shell = False
        seen_env = False
        for idx_e, elt in enumerate(elts):
            elt_cands = _resolve_ast_str_candidates(elt, str_map)
            if not elt_cands:
                s = extract_ast_string_value(elt)
                if s is not None:
                    elt_cands = [s]
            elt_has_shell = False
            elt_has_env = False
            for c in elt_cands:
                tok = c.strip()
                if not tok:
                    continue
                base_tok = os.path.basename(tok)
                if _SHELL_EXEC_RE.match(base_tok):
                    elt_has_shell = True
                if base_tok == "env":
                    elt_has_env = True
                if seen_env:
                    env_s_cands: List[str] = []
                    if (tok == "--split-string" or _ENV_SPLIT_FLAG_RE.fullmatch(tok)) and (
                        idx_e + 1 < len(elts)
                    ):
                        env_s_cands = _resolve_ast_str_candidates(elts[idx_e + 1], str_map)
                        if not env_s_cands:
                            env_s_val = extract_ast_string_value(elts[idx_e + 1])
                            if env_s_val is not None:
                                env_s_cands = [env_s_val]
                    elif tok.startswith("--split-string="):
                        env_s_cands = [tok.split("=", 1)[1]]
                    else:
                        m_env_att = _ENV_ATTACHED_SPLIT_FLAG_RE.match(tok)
                        if m_env_att:
                            env_s_cands = [m_env_att.group(1)]
                    for env_s_code in env_s_cands:
                        if not env_s_code.strip() or env_s_code in seen_code:
                            continue
                        seen_code.add(env_s_code)
                        _extract_c_trees_from_shell_str(
                            env_s_code, trees, seen_code, _depth=1
                        )
                inline_cands: List[str] = []
                is_c_flag = bool(_PY_SHORT_C_FLAG_RE.fullmatch(tok)) or (
                    seen_shell and bool(_SHELL_SHORT_C_FLAG_RE.fullmatch(tok))
                )
                if is_c_flag and idx_e + 1 < len(elts):
                    inline_cands = _resolve_ast_str_candidates(elts[idx_e + 1], str_map)
                    if not inline_cands:
                        inline_code = extract_ast_string_value(elts[idx_e + 1])
                        if inline_code is not None:
                            inline_cands = [inline_code]
                else:
                    m_att = _PY_ATTACHED_C_FLAG_RE.match(tok)
                    if m_att:
                        inline_cands = [m_att.group(1)]
                for inline_code in inline_cands:
                    if not inline_code.strip() or inline_code in seen_code:
                        continue
                    seen_code.add(inline_code)
                    try:
                        trees.append(ast.parse(inline_code))
                        continue
                    except SyntaxError:
                        pass
                    _extract_c_trees_from_shell_str(
                        inline_code, trees, seen_code, _depth=1
                    )
            if elt_has_shell:
                seen_shell = True
            if elt_has_env:
                seen_env = True

    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        cmd_candidates: List[ast.AST] = list(node.args[:3])
        for kw in node.keywords:
            if kw.arg in ("args", "argv", "cmd", "command"):
                cmd_candidates.append(kw.value)
        for cmd_arg in cmd_candidates:
            elts = _resolve_ast_seq_elts(cmd_arg, seq_vars)
            if elts is not None:
                _scan_seq_elts(elts)
            else:
                str_cands = _resolve_ast_str_candidates(cmd_arg, str_map)
                if not str_cands:
                    s_cmd = extract_ast_string_value(cmd_arg)
                    if s_cmd is not None:
                        str_cands = [s_cmd]
                for cmd_str in str_cands:
                    _extract_c_trees_from_shell_str(
                        cmd_str, trees, seen_code, _depth=0
                    )
        if len(node.args) >= 2 or any(isinstance(a, ast.Starred) for a in node.args):
            var_elts: List[ast.AST] = []
            for arg in node.args:
                if isinstance(arg, ast.Starred):
                    sub_elts = _resolve_ast_seq_elts(arg.value, seq_vars)
                    if sub_elts is not None:
                        var_elts.extend(sub_elts)
                        continue
                var_elts.append(arg)
            if len(var_elts) >= 2:
                _scan_seq_elts(var_elts)
    trees.extend(_iter_inline_exec_trees(nodes, assigned_strs=str_map, include_compile=True))
    return trees


def has_forbidden_sqlite_connect(tree: ast.AST, _depth: int = 0) -> bool:
    """Detect static and dynamic sqlite3 connect/Connection usage in Python AST."""
    sqlite_mod_aliases: Set[str] = set()
    sqlite_connect_aliases: Set[str] = set()
    import_module_aliases: Set[str] = set()
    all_nodes = list(ast.walk(tree))
    assigned_strs = _collect_assigned_str_map(all_nodes)
    dyn_aliases: Dict[str, Set[str]] = {
        "importlib_mods": {"importlib"},
        "import_funcs": {"__import__"},
        "sqlite_mods": sqlite_mod_aliases,
    }
    _populate_dynamic_write_aliases(all_nodes, assigned_strs, dyn_aliases)
    import_module_aliases.update(dyn_aliases.get("import_funcs", ()))

    for node in all_nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_sqlite3_module_name(alias.name):
                    sqlite_mod_aliases.add(alias.asname or alias.name.split(".")[0])
                    sqlite_mod_aliases.add(alias.name.split(".")[-1])
        elif isinstance(node, ast.ImportFrom):
            if _is_sqlite3_module_name(node.module):
                for alias in node.names:
                    if alias.name == "*":
                        sqlite_connect_aliases.update(("connect", "Connection"))
                    elif alias.name in ("connect", "Connection"):
                        sqlite_connect_aliases.add(alias.asname or alias.name)
                    else:
                        sqlite_mod_aliases.add(alias.asname or alias.name)
            elif node.module == "importlib":
                for alias in node.names:
                    if alias.name == "*":
                        import_module_aliases.add("import_module")
                    elif alias.name == "import_module":
                        import_module_aliases.add(alias.asname or "import_module")

    for node in all_nodes:
        if isinstance(node, ast.Attribute) and node.attr in ("connect", "Connection"):
            if isinstance(node.value, ast.Name) and node.value.id in sqlite_mod_aliases:
                return True
            if sqlite_mod_aliases or sqlite_connect_aliases:
                return True
        if isinstance(node, ast.Name) and node.id in sqlite_connect_aliases:
            return True
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in sqlite_connect_aliases:
                return True
            recv, attr_name = _resolve_call_attr(node, assigned_strs=assigned_strs)
            if attr_name in ("connect", "Connection"):
                if isinstance(recv, ast.Name) and recv.id in sqlite_mod_aliases:
                    return True
                if sqlite_mod_aliases or _is_module_ref(
                    recv,
                    "sqlite3",
                    sqlite_mod_aliases,
                    assigned_strs=assigned_strs,
                    import_funcs=import_module_aliases,
                ):
                    return True
            if isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2:
                attr_candidates = _resolve_ast_str_candidates(node.args[1], assigned_strs)
                if any(a in ("connect", "Connection") for a in attr_candidates):
                    if isinstance(node.args[0], ast.Name) and node.args[0].id in sqlite_mod_aliases:
                        return True
                    if sqlite_mod_aliases:
                        return True
            is_dynamic_import = (
                (isinstance(node.func, ast.Name) and (node.func.id == "__import__" or node.func.id in import_module_aliases))
                or (attr_name in ("import_module", "__import__"))
            )
            if is_dynamic_import:
                mod_args: List[ast.AST] = []
                if node.args:
                    mod_args.append(node.args[0])
                for kw in node.keywords:
                    if kw.arg == "name":
                        mod_args.append(kw.value)
                for arg in mod_args:
                    if any(_is_sqlite3_module_name(c) for c in _resolve_ast_str_candidates(arg, assigned_strs)):
                        return True
    if _depth < 2:
        for sub_tree in _iter_subprocess_c_trees(all_nodes, assigned_strs=assigned_strs):
            if has_forbidden_sqlite_connect(sub_tree, _depth=_depth + 1):
                return True
    return False


def non_docstring_nodes(tree: ast.AST) -> List[ast.AST]:
    """Collect AST nodes excluding module, class, and function docstring expressions."""
    docstring_exprs: Set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                docstring_exprs.add(id(body[0]))
    collected: List[ast.AST] = []
    stack: List[ast.AST] = [tree]
    while stack:
        cur = stack.pop()
        if id(cur) in docstring_exprs:
            continue
        collected.append(cur)
        stack.extend(ast.iter_child_nodes(cur))
    return collected


_PATH_CONSTRUCTOR_NAMES = frozenset({
    "Path",
    "PurePath",
    "PosixPath",
    "WindowsPath",
    "PurePosixPath",
    "PureWindowsPath",
})


def _is_path_chain_node(node: Optional[ast.AST]) -> bool:
    if node is None:
        return False
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return True
    attr_obj, attr_name = _resolve_attr_expr(node)
    if attr_obj is not None and attr_name in ("parent", "parents"):
        return True
    if isinstance(node, ast.Subscript):
        sub_obj, sub_attr = _resolve_attr_expr(node.value)
        if sub_obj is not None and sub_attr == "parents":
            return True
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and (
            node.func.id in _PATH_CONSTRUCTOR_NAMES or node.func.id in ("expanduser", "dirname")
        ):
            return True
        _, call_attr = _resolve_call_attr(node)
        if call_attr is not None and (
            call_attr in _PATH_CONSTRUCTOR_NAMES
            or call_attr in ("joinpath", "join", "expanduser", "dirname", "home", "resolve", "absolute")
        ):
            return True
    return False


def _extract_path_expr_segments(
    expr: ast.AST,
    var_parts: Dict[str, List[str]],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
) -> Optional[List[str]]:
    """Extract normalized path segments from a Path/join/div chain or string expression."""
    str_map = assigned_strs or {}
    if isinstance(expr, ast.Name) and expr.id in var_parts:
        return list(var_parts[expr.id])
    cand_strs = _resolve_ast_str_candidates(
        expr,
        str_map,
        path_fallback=lambda sub: _extract_path_expr_segments(
            sub, var_parts, str_map, assigned_dicts=assigned_dicts
        ),
        assigned_dicts=assigned_dicts,
    )
    if cand_strs:
        segs: List[str] = []
        for cs in cand_strs:
            segs.extend(seg for seg in re.split(r"[/\\]+", cs.lower()) if seg)
        return segs
    text = extract_ast_string_value(expr)
    if text is not None:
        return [seg for seg in re.split(r"[/\\]+", text.lower()) if seg]
    if isinstance(expr, ast.Starred):
        return _extract_path_expr_segments(
            expr.value, var_parts, str_map, assigned_dicts=assigned_dicts
        )
    if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
        seq_parts: List[str] = []
        for elt in expr.elts:
            seq_parts.extend(
                _extract_path_expr_segments(elt, var_parts, str_map, assigned_dicts=assigned_dicts)
                or []
            )
        return seq_parts
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Div, ast.Add)):
        left = (
            _extract_path_expr_segments(
                expr.left, var_parts, str_map, assigned_dicts=assigned_dicts
            )
            or []
        )
        right = (
            _extract_path_expr_segments(
                expr.right, var_parts, str_map, assigned_dicts=assigned_dicts
            )
            or []
        )
        return left + right
    attr_obj, attr_name = _resolve_attr_expr(expr)
    if attr_obj is not None and attr_name in ("parent", "parents"):
        base = _extract_path_expr_segments(
            attr_obj, var_parts, str_map, assigned_dicts=assigned_dicts
        )
        if base is not None:
            if attr_name == "parent":
                return base[:-1] if base else []
            return [".gemini"] if ".gemini" in base else list(base)
        return None
    if isinstance(expr, ast.Subscript):
        sub_obj, sub_attr = _resolve_attr_expr(expr.value)
        if sub_obj is not None and sub_attr == "parents":
            base = _extract_path_expr_segments(
                sub_obj, var_parts, str_map, assigned_dicts=assigned_dicts
            )
            if base is not None:
                idx_node = expr.slice
                if (
                    isinstance(idx_node, ast.Constant)
                    and isinstance(idx_node.value, int)
                    and not isinstance(idx_node.value, bool)
                    and idx_node.value >= 0
                ):
                    drop = idx_node.value + 1
                    return base[:-drop] if drop < len(base) else []
                return base[:-1] if base else []
            return None
        if (
            isinstance(expr.value, ast.Name)
            and assigned_dicts is not None
            and expr.value.id in assigned_dicts
        ):
            key = _extract_subscript_str_key(
                expr,
                str_map,
                assigned_dicts=assigned_dicts,
            )
            if key is not None and key in assigned_dicts[expr.value.id]:
                seg_parts: List[str] = []
                for v_node in assigned_dicts[expr.value.id][key][:4]:
                    v_segs = _extract_path_expr_segments(
                        v_node, var_parts, str_map, assigned_dicts=assigned_dicts
                    )
                    if v_segs:
                        seg_parts.extend(v_segs)
                if seg_parts:
                    return seg_parts
    if isinstance(expr, ast.Call):
        call_recv, call_attr = _resolve_call_attr(expr)
        if call_attr == "home" and not expr.args:
            return ["~"]
        if call_attr in ("resolve", "absolute") and not expr.args and call_recv is not None:
            return _extract_path_expr_segments(
                call_recv, var_parts, str_map, assigned_dicts=assigned_dicts
            )
        if call_attr == "joinpath" and call_recv is not None:
            base = (
                _extract_path_expr_segments(
                    call_recv, var_parts, str_map, assigned_dicts=assigned_dicts
                )
                or []
            )
            rest: List[str] = []
            for a in expr.args:
                rest.extend(
                    _extract_path_expr_segments(
                        a, var_parts, str_map, assigned_dicts=assigned_dicts
                    )
                    or []
                )
            return base + rest
        if (
            call_attr == "join"
            and call_recv is not None
            and len(expr.args) == 1
            and not expr.keywords
            and isinstance(expr.args[0], (ast.List, ast.Tuple))
        ):
            sep_cands = (
                _resolve_ast_str_candidates(call_recv, str_map, assigned_dicts=assigned_dicts)
                if str_map
                else []
            )
            sep_text = extract_ast_string_value(call_recv)
            if (sep_text == "") or ("" in sep_cands):
                parts: List[str] = []
                buf: List[str] = []
                for elt in expr.args[0].elts:
                    elt_cands = (
                        _resolve_ast_str_candidates(elt, str_map, assigned_dicts=assigned_dicts)
                        if str_map
                        else []
                    )
                    elt_text = elt_cands[0] if len(elt_cands) == 1 else extract_ast_string_value(elt)
                    if elt_text is not None:
                        buf.append(elt_text)
                    else:
                        if buf:
                            joined = "".join(buf)
                            parts.extend(seg for seg in re.split(r"[/\\]+", joined.lower()) if seg)
                            buf = []
                        parts.extend(
                            _extract_path_expr_segments(
                                elt, var_parts, str_map, assigned_dicts=assigned_dicts
                            )
                            or []
                        )
                if buf:
                    joined = "".join(buf)
                    parts.extend(seg for seg in re.split(r"[/\\]+", joined.lower()) if seg)
                return parts
            parts = []
            for elt in expr.args[0].elts:
                parts.extend(
                    _extract_path_expr_segments(
                        elt, var_parts, str_map, assigned_dicts=assigned_dicts
                    )
                    or []
                )
            return parts
        if (
            (isinstance(expr.func, ast.Name) and expr.func.id in _PATH_CONSTRUCTOR_NAMES)
            or (call_attr is not None and (call_attr in _PATH_CONSTRUCTOR_NAMES or call_attr == "join"))
        ):
            parts = []
            for a in expr.args:
                parts.extend(
                    _extract_path_expr_segments(
                        a, var_parts, str_map, assigned_dicts=assigned_dicts
                    )
                    or []
                )
            return parts
        if call_attr == "expanduser" or (isinstance(expr.func, ast.Name) and expr.func.id == "expanduser"):
            if not expr.args and call_recv is not None:
                return _extract_path_expr_segments(
                    call_recv, var_parts, str_map, assigned_dicts=assigned_dicts
                )
            if len(expr.args) == 1:
                return _extract_path_expr_segments(
                    expr.args[0], var_parts, str_map, assigned_dicts=assigned_dicts
                )
            for kw in expr.keywords:
                if kw.arg == "path":
                    return _extract_path_expr_segments(
                        kw.value, var_parts, str_map, assigned_dicts=assigned_dicts
                    )
        if call_attr == "dirname" or (isinstance(expr.func, ast.Name) and expr.func.id == "dirname"):
            target_arg = expr.args[0] if len(expr.args) == 1 else None
            if target_arg is None:
                for kw in expr.keywords:
                    if kw.arg == "p":
                        target_arg = kw.value
                        break
            if target_arg is not None:
                base = _extract_path_expr_segments(
                    target_arg, var_parts, str_map, assigned_dicts=assigned_dicts
                )
                if base is not None:
                    return base[:-1] if base else []
        if (
            (isinstance(expr.func, ast.Name) and expr.func.id in ("str", "fspath"))
            or call_attr == "fspath"
        ) and len(expr.args) == 1 and not expr.keywords:
            return _extract_path_expr_segments(
                expr.args[0], var_parts, str_map, assigned_dicts=assigned_dicts
            )
        if (
            call_attr == "as_posix"
            and not expr.args
            and not expr.keywords
            and call_recv is not None
        ):
            return _extract_path_expr_segments(
                call_recv, var_parts, str_map, assigned_dicts=assigned_dicts
            )
    return None


def _is_benign_gemini_bin_agy_chain(parts: Sequence[str]) -> bool:
    """Return True if every '.gemini' segment in parts is strictly '.gemini/bin/agy'."""
    if ".gemini" not in parts:
        return True
    i = 0
    while i < len(parts):
        if parts[i] == ".gemini":
            if i + 2 >= len(parts) or parts[i + 1] != "bin":
                return False
            tail = parts[i + 2]
            if tail == "agy":
                if len(parts) == i + 3:
                    return True
                if (
                    i + 6 < len(parts)
                    and parts[i + 3] == "~"
                    and parts[i + 4] == ".gemini"
                    and parts[i + 5] == "bin"
                    and parts[i + 6] in ("agy", "agy~", "agy{}")
                ):
                    i += 3
                    continue
                return False
            if (
                tail in ("agy~", "agy{}")
                and i + 5 < len(parts)
                and parts[i + 3] == ".gemini"
                and parts[i + 4] == "bin"
                and parts[i + 5] in ("agy", "agy~", "agy{}")
            ):
                i += 3
                continue
            return False
        else:
            i += 1
    return True


def _bind_var_path_target(
    tgt: ast.AST,
    val_expr: ast.AST,
    cur_parts: Dict[str, List[str]],
    assigned_strs: Dict[str, Set[str]],
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
) -> None:
    """Bind normalized path segments from val_expr into tgt (Name or Tuple/List)."""
    if isinstance(tgt, ast.Name):
        segs = _extract_path_expr_segments(
            val_expr, cur_parts, assigned_strs, assigned_dicts=assigned_dicts
        )
        if segs is not None:
            cur_parts[tgt.id] = segs[:64]
    elif (
        isinstance(tgt, (ast.Tuple, ast.List))
        and isinstance(val_expr, (ast.Tuple, ast.List))
        and len(tgt.elts) == len(val_expr.elts)
    ):
        for sub_tgt, sub_val in zip(tgt.elts, val_expr.elts):
            _bind_var_path_target(
                sub_tgt, sub_val, cur_parts, assigned_strs, assigned_dicts=assigned_dicts
            )


def _collect_var_path_parts(
    nodes: Sequence[ast.AST],
    assigned_strs: Dict[str, Set[str]],
    assigned_dicts: Optional[Dict[str, Dict[str, List[ast.AST]]]] = None,
) -> Dict[str, List[str]]:
    """Collect variable-to-normalized-path-segments mapping using bounded fixed-point passes."""
    assign_nodes = [
        n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign))
    ]
    assign_nodes.sort(key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0)))
    var_parts: Dict[str, List[str]] = {}
    for _ in range(min(max(len(assign_nodes), 1), 8)):
        cur_parts: Dict[str, List[str]] = dict(var_parts)
        for node in assign_nodes:
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    _bind_var_path_target(
                        tgt, node.value, cur_parts, assigned_strs, assigned_dicts=assigned_dicts
                    )
            elif (
                isinstance(node, ast.AnnAssign)
                and node.value is not None
                and isinstance(node.target, ast.Name)
            ):
                _bind_var_path_target(
                    node.target, node.value, cur_parts, assigned_strs, assigned_dicts=assigned_dicts
                )
            elif (
                isinstance(node, ast.AugAssign)
                and isinstance(node.op, ast.Div)
                and isinstance(node.target, ast.Name)
            ):
                prev_segs = cur_parts.get(node.target.id)
                rhs_segs = _extract_path_expr_segments(
                    node.value, cur_parts, assigned_strs, assigned_dicts=assigned_dicts
                )
                if prev_segs is not None and rhs_segs is not None:
                    cur_parts[node.target.id] = (prev_segs + rhs_segs)[:64]
            elif (
                isinstance(node, ast.AugAssign)
                and isinstance(node.op, ast.Add)
                and isinstance(node.target, ast.Name)
            ):
                prev_segs = cur_parts.get(node.target.id)
                rhs_text: Optional[str] = None
                if isinstance(node.value, ast.Name) and node.value.id in cur_parts:
                    rhs_text = "/".join(cur_parts[node.value.id])
                else:
                    rhs_cands = _resolve_ast_str_candidates(
                        node.value,
                        assigned_strs,
                        path_fallback=lambda sub: _extract_path_expr_segments(
                            sub, cur_parts, assigned_strs, assigned_dicts=assigned_dicts
                        ),
                        assigned_dicts=assigned_dicts,
                    )
                    rhs_text = rhs_cands[0] if rhs_cands else extract_ast_string_value(node.value)
                if prev_segs is not None and rhs_text is not None:
                    if prev_segs:
                        tail = prev_segs[-1] + rhs_text
                        tail_segs = [seg for seg in re.split(r"[/\\]+", tail.lower()) if seg]
                        cur_parts[node.target.id] = (prev_segs[:-1] + tail_segs)[:64]
                    else:
                        cur_parts[node.target.id] = [
                            seg for seg in re.split(r"[/\\]+", rhs_text.lower()) if seg
                        ][:64]
        if cur_parts == var_parts:
            break
        var_parts = cur_parts
    return var_parts


def scope_has_global_skill_target(nodes: Sequence[ast.AST], _depth: int = 0) -> bool:
    """Detect single-string or split global skill/config/gemini path components."""
    node_ids = {id(n) for n in nodes}
    parent_map: Dict[int, ast.AST] = {}
    for node in nodes:
        for ch in ast.iter_child_nodes(node):
            if id(ch) in node_ids:
                parent_map[id(ch)] = node

    assigned_dicts = _collect_assigned_dict_map(nodes)
    assigned_strs = _collect_assigned_str_map(nodes, assigned_dicts=assigned_dicts)
    var_parts = _collect_var_path_parts(nodes, assigned_strs, assigned_dicts=assigned_dicts)

    maximal_path_nodes = [
        node
        for node in nodes
        if _is_path_chain_node(node) and not _is_path_chain_node(parent_map.get(id(node)))
    ]

    benign_maximal_path_ids: Set[int] = set()
    all_path_segs: Set[str] = set()
    for path_node in maximal_path_nodes:
        parts = (
            _extract_path_expr_segments(
                path_node, var_parts, assigned_strs, assigned_dicts=assigned_dicts
            )
            or []
        )
        all_path_segs.update(parts)
        if ".agents" in parts and "skills" in parts:
            return True
        if ".gemini" in parts:
            if not _is_benign_gemini_bin_agy_chain(parts):
                return True
            benign_maximal_path_ids.add(id(path_node))

    for node in nodes:
        t_target: Optional[ast.AST] = None
        t_obj, t_attr = _resolve_attr_expr(node)
        if t_obj is not None and t_attr in ("parent", "parents"):
            t_target = t_obj
        elif isinstance(node, ast.Call):
            _, c_attr = _resolve_call_attr(node)
            if (isinstance(node.func, ast.Name) and node.func.id == "dirname") or c_attr == "dirname":
                t_target = node.args[0] if node.args else next(
                    (kw.value for kw in node.keywords if kw.arg == "p"), None
                )
        if t_target is not None:
            t_parts = (
                _extract_path_expr_segments(
                    t_target, var_parts, assigned_strs, assigned_dicts=assigned_dicts
                )
                or []
            )
            if ".gemini" in t_parts or (".agents" in t_parts and "skills" in t_parts):
                return True

    def _inside_benign_maximal_path(node: ast.AST) -> bool:
        cur: Optional[ast.AST] = node
        while cur is not None:
            if id(cur) in benign_maximal_path_ids:
                return True
            cur = parent_map.get(id(cur))
        return False

    strings: Set[str] = set()
    standalone_strings: Set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Name):
            cands: List[str] = []
            if node.id in var_parts:
                cands.append("/".join(var_parts[node.id]))
            for s_cand in sorted(assigned_strs.get(node.id, ())):
                if "{}" not in s_cand and s_cand not in cands:
                    cands.append(s_cand)
        elif isinstance(node, (ast.BinOp, ast.JoinedStr, ast.Call, ast.Subscript)):
            cands = _resolve_ast_str_candidates(
                node,
                assigned_strs,
                path_fallback=lambda sub: _extract_path_expr_segments(
                    sub, var_parts, assigned_strs, assigned_dicts=assigned_dicts
                ),
                assigned_dicts=assigned_dicts,
            )
        else:
            text = extract_ast_string_value(node)
            cands = [text] if text is not None else []
        in_benign = _inside_benign_maximal_path(node)
        for cand in cands:
            strings.add(cand)
            if not in_benign:
                standalone_strings.add(cand)
    for s in strings:
        lowered = s.lower()
        if ".agents/skills" in lowered or ".agents\\skills" in lowered:
            return True
        if ".gemini/config" in lowered or ".gemini\\config" in lowered:
            return True
        if GLOBAL_SKILL_PATH_RE.search(s):
            return True

    standalone_segs = {
        seg
        for s in standalone_strings
        for seg in re.split(r"[/\\]+", s.lower())
        if seg
    }
    combined_non_agy_segs = standalone_segs | all_path_segs
    if ".agents" in standalone_segs and "skills" in combined_non_agy_segs:
        return True
    for s in standalone_strings:
        s_parts = [seg for seg in re.split(r"[/\\]+", s.lower()) if seg]
        if ".gemini" in s_parts and not _is_benign_gemini_bin_agy_chain(s_parts):
            return True
    if _depth < 2:
        for sub_tree in _iter_subprocess_c_trees(nodes, assigned_strs=assigned_strs):
            if scope_has_global_skill_target(non_docstring_nodes(sub_tree), _depth=_depth + 1):
                return True
    return False


def scope_has_history_target(nodes: Sequence[ast.AST], _depth: int = 0) -> bool:
    """Detect single-string or split local history path components."""
    assigned_dicts = _collect_assigned_dict_map(nodes)
    assigned_strs = _collect_assigned_str_map(nodes, assigned_dicts=assigned_dicts)
    var_parts = _collect_var_path_parts(nodes, assigned_strs, assigned_dicts=assigned_dicts)
    strings: Set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Name):
            cands = []
            if node.id in var_parts:
                cands.append("/".join(var_parts[node.id]))
            for s_cand in sorted(assigned_strs.get(node.id, ())):
                if "{}" not in s_cand and s_cand not in cands:
                    cands.append(s_cand)
        elif isinstance(node, (ast.BinOp, ast.JoinedStr, ast.Call, ast.Subscript)):
            cands = _resolve_ast_str_candidates(
                node,
                assigned_strs,
                path_fallback=lambda sub: _extract_path_expr_segments(
                    sub, var_parts, assigned_strs, assigned_dicts=assigned_dicts
                ),
                assigned_dicts=assigned_dicts,
            )
        else:
            text = extract_ast_string_value(node)
            cands = [text] if text is not None else []
        strings.update(cands)
    for s in strings:
        lowered = s.lower()
        if HISTORY_PATH_RE.search(s):
            return True
        if (
            "conversation_summaries.db" in lowered
            or ".gemini/antigravity/brain" in lowered
            or ".gemini\\antigravity\\brain" in lowered
            or ".gemini/antigravity/conversations" in lowered
            or ".gemini\\antigravity\\conversations" in lowered
        ):
            return True
    seg_parts = {
        seg
        for s in strings
        for seg in re.split(r"[/\\]+", s.lower())
        if seg
    }
    for node in nodes:
        if _is_path_chain_node(node):
            seg_parts.update(
                _extract_path_expr_segments(
                    node, var_parts, assigned_strs, assigned_dicts=assigned_dicts
                )
                or []
            )
    if "conversation_summaries.db" in seg_parts:
        return True
    if ".gemini" in seg_parts and "antigravity" in seg_parts and (
        "brain" in seg_parts or "conversations" in seg_parts
    ):
        return True
    if _depth < 2:
        for sub_tree in _iter_subprocess_c_trees(nodes, assigned_strs=assigned_strs):
            if scope_has_history_target(non_docstring_nodes(sub_tree), _depth=_depth + 1):
                return True
    return False


def scope_has_read_op(nodes: Sequence[ast.AST]) -> bool:
    """Return True if scope executes file/directory read or open operations."""
    read_methods = frozenset({
        "read_text",
        "read_bytes",
        "open",
        "read",
        "readlines",
        "readline",
        "listdir",
        "scandir",
        "walk",
        "glob",
        "rglob",
    })
    read_funcs = frozenset({"open", "listdir", "scandir", "walk", "glob", "iglob"})
    for node in nodes:
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr in read_methods:
                return True
            if isinstance(node.func, ast.Name) and node.func.id in read_funcs:
                return True
    return False


def _has_os_write_flags(
    flags_node: Optional[ast.AST],
    os_write_flag_aliases: Optional[Set[str]] = None,
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> bool:
    if flags_node is None:
        return False
    flag_names = _OS_WRITE_FLAG_NAMES | (os_write_flag_aliases or set())
    for sub in ast.walk(flags_node):
        if isinstance(sub, ast.Name) and sub.id in flag_names:
            return True
        if isinstance(sub, ast.Attribute) and sub.attr in flag_names:
            return True
        _, resolved_attr = _resolve_attr_expr(sub, assigned_strs=assigned_strs)
        if resolved_attr in _OS_WRITE_FLAG_NAMES:
            return True
        if (
            isinstance(sub, ast.Constant)
            and isinstance(sub.value, int)
            and not isinstance(sub.value, bool)
            and _OS_WRITE_FLAG_MASK
            and (sub.value & _OS_WRITE_FLAG_MASK) != 0
        ):
            return True
    return False


def _scope_assigned_write_flag_vars(
    nodes: Sequence[ast.AST],
    os_write_flag_aliases: Optional[Set[str]] = None,
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> Set[str]:
    """Return variable names assigned os.open write/create/append/trunc flags in scope."""
    assigned: Set[str] = set(os_write_flag_aliases or set())
    assign_nodes = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign))]
    for _ in range(min(max(len(assign_nodes), 1), 4)):
        changed = False
        for node in assign_nodes:
            rhs: Optional[ast.AST] = None
            targets: List[str] = []
            if isinstance(node, ast.Assign):
                rhs = node.value
                targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            elif (
                isinstance(node, ast.AnnAssign)
                and node.value is not None
                and isinstance(node.target, ast.Name)
            ):
                rhs = node.value
                targets = [node.target.id]
            if rhs is None or not targets:
                continue
            if _has_os_write_flags(
                rhs,
                os_write_flag_aliases=os_write_flag_aliases,
                assigned_strs=assigned_strs,
            ) or (
                assigned and any(isinstance(sub, ast.Name) and sub.id in assigned for sub in ast.walk(rhs))
            ):
                for tgt in targets:
                    if tgt not in assigned:
                        assigned.add(tgt)
                        changed = True
        if not changed:
            break
    return assigned


_VALID_OPEN_MODE_CHARS = frozenset("rwxabt+U")


def _is_valid_open_mode_str(val: str) -> bool:
    """Return True if val is a valid Python open() mode string."""
    if not val or not (set(val) <= _VALID_OPEN_MODE_CHARS):
        return False
    if sum(1 for ch in val if ch in "rwxa") != 1 and "U" not in val:
        return False
    if val.count("+") > 1 or (val.count("b") + val.count("t")) > 1:
        return False
    return True


def _is_write_open_call(
    call: ast.Call,
    os_mods: Optional[Set[str]] = None,
    os_open_funcs: Optional[Set[str]] = None,
    write_flag_vars: Optional[Set[str]] = None,
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
    import_funcs: Optional[Set[str]] = None,
    open_aliases: Optional[Set[str]] = None,
    path_open_aliases: Optional[Set[str]] = None,
    io_mods: Optional[Set[str]] = None,
    os_write_flag_aliases: Optional[Set[str]] = None,
) -> bool:
    os_mod_names = os_mods or set()
    os_open_names = os_open_funcs or set()
    flag_vars = write_flag_vars or set()
    str_map = assigned_strs or {}
    open_names = (open_aliases or set()) | {"open"}
    path_open_names = path_open_aliases or set()
    io_mod_names = (io_mods or set()) | {"io", "codecs", "builtins"}
    recv, attr = _resolve_call_attr(call, assigned_strs=str_map)
    is_os_open = (
        (
            attr == "open"
            and _is_module_ref(
                recv,
                "os",
                os_mod_names,
                assigned_strs=str_map,
                import_funcs=import_funcs,
            )
        )
        or (isinstance(call.func, ast.Name) and call.func.id in os_open_names)
    )
    if is_os_open:
        flags_node = call.args[1] if len(call.args) >= 2 else None
        if flags_node is None:
            for kw in call.keywords:
                if kw.arg == "flags":
                    flags_node = kw.value
                    break
        if isinstance(flags_node, ast.Name) and flags_node.id in flag_vars:
            return True
        return _has_os_write_flags(
            flags_node,
            os_write_flag_aliases=flag_vars | (os_write_flag_aliases or set()),
            assigned_strs=str_map,
        )

    is_builtin_open_name = isinstance(call.func, ast.Name) and call.func.id in open_names
    is_path_open_name = isinstance(call.func, ast.Name) and call.func.id in path_open_names
    is_open = is_builtin_open_name or is_path_open_name or (attr == "open")
    if not is_open:
        return False
    has_mode_kw = False
    mode_node = None
    for kw in call.keywords:
        if kw.arg == "mode":
            has_mode_kw = True
            mode_node = kw.value
            break
    if mode_node is None and len(call.args) >= 2:
        mode_node = call.args[1]
    if mode_node is not None:
        for mode_val in _resolve_ast_str_candidates(mode_node, str_map):
            if _is_valid_open_mode_str(mode_val) and any(
                ch in mode_val for ch in ("w", "a", "x", "+")
            ):
                return True
    is_io_or_codecs = recv is not None and any(
        _is_module_ref(
            recv,
            mod,
            io_mod_names,
            assigned_strs=str_map,
            import_funcs=import_funcs,
        )
        for mod in ("io", "codecs", "builtins")
    )
    if (is_path_open_name or (attr == "open" and not is_io_or_codecs)) and call.args and not has_mode_kw:
        for arg0_val in _resolve_ast_str_candidates(call.args[0], str_map):
            if _is_valid_open_mode_str(arg0_val) and any(
                ch in arg0_val for ch in ("w", "a", "x", "+")
            ):
                return True
    return False


def _is_asyncio_subprocess_ref(
    expr: Optional[ast.AST],
    asyncio_mods: Set[str],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
    import_funcs: Optional[Set[str]] = None,
) -> bool:
    """Return True if expr refers to asyncio or asyncio.subprocess module."""
    if expr is None:
        return False
    if _is_module_ref(
        expr,
        "asyncio",
        asyncio_mods,
        assigned_strs=assigned_strs,
        import_funcs=import_funcs,
    ):
        return True
    if _is_module_ref(
        expr,
        "asyncio.subprocess",
        asyncio_mods,
        assigned_strs=assigned_strs,
        import_funcs=import_funcs,
    ):
        return True
    recv_a, attr_a = _resolve_attr_expr(expr, assigned_strs=assigned_strs)
    if attr_a == "subprocess" and _is_module_ref(
        recv_a,
        "asyncio",
        asyncio_mods,
        assigned_strs=assigned_strs,
        import_funcs=import_funcs,
    ):
        return True
    return False


def _populate_dynamic_write_aliases(
    nodes: Sequence[ast.AST],
    assigned_strs: Dict[str, Set[str]],
    aliases: Dict[str, Set[str]],
) -> None:
    """Populate variable-bound importlib/__import__ module aliases for write modules."""
    importlib_mods = aliases.setdefault("importlib_mods", {"importlib"})
    import_funcs = aliases.setdefault("import_funcs", {"__import__"})
    shutil_mods = aliases.setdefault("shutil_mods", set())
    os_mods = aliases.setdefault("os_mods", set())
    subprocess_mods = aliases.setdefault("subprocess_mods", set())
    asyncio_mods = aliases.setdefault("asyncio_mods", set())
    sqlite_mods = aliases.setdefault("sqlite_mods", set())
    io_mods = aliases.setdefault("io_mods", {"io", "codecs", "builtins"})

    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "importlib":
                    importlib_mods.add(alias.asname or "importlib")
                elif alias.name in ("io", "codecs", "builtins"):
                    io_mods.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module == "importlib":
                for alias in node.names:
                    if alias.name == "*":
                        import_funcs.add("import_module")
                    elif alias.name == "import_module":
                        import_funcs.add(alias.asname or "import_module")
            elif node.module == "builtins":
                for alias in node.names:
                    if alias.name == "__import__":
                        import_funcs.add(alias.asname or "__import__")

    assign_nodes = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign))]
    for _ in range(min(max(len(assign_nodes), 1), 4)):
        changed = False
        for anode in assign_nodes:
            rhs: Optional[ast.AST] = None
            targets: List[str] = []
            if isinstance(anode, ast.Assign):
                rhs = anode.value
                targets = [t.id for t in anode.targets if isinstance(t, ast.Name)]
            elif (
                isinstance(anode, ast.AnnAssign)
                and anode.value is not None
                and isinstance(anode.target, ast.Name)
            ):
                rhs = anode.value
                targets = [anode.target.id]
            if rhs is None or not targets:
                continue

            if isinstance(rhs, ast.Name):
                for bucket, ref_set in (
                    (import_funcs, import_funcs),
                    (importlib_mods, importlib_mods),
                    (shutil_mods, shutil_mods),
                    (os_mods, os_mods),
                    (subprocess_mods, subprocess_mods),
                    (asyncio_mods, asyncio_mods),
                    (sqlite_mods, sqlite_mods),
                    (io_mods, io_mods),
                ):
                    if rhs.id in ref_set:
                        for t in targets:
                            if t not in bucket:
                                bucket.add(t)
                                changed = True
                continue

            recv_attr, attr_name = _resolve_attr_expr(rhs, assigned_strs=assigned_strs)
            if attr_name == "subprocess" and _is_module_ref(
                recv_attr,
                "asyncio",
                asyncio_mods,
                assigned_strs=assigned_strs,
                import_funcs=import_funcs,
            ):
                for t in targets:
                    if t not in asyncio_mods:
                        asyncio_mods.add(t)
                        changed = True
                continue
            if attr_name == "__import__" or (
                attr_name == "import_module"
                and (
                    recv_attr is None
                    or _is_module_ref(
                        recv_attr,
                        "importlib",
                        importlib_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    )
                )
            ):
                for t in targets:
                    if t not in import_funcs:
                        import_funcs.add(t)
                        changed = True
                continue

            if isinstance(rhs, ast.Call):
                recv_c, attr_c = _resolve_call_attr(rhs, assigned_strs=assigned_strs)
                is_dyn_call = (
                    (isinstance(rhs.func, ast.Name) and rhs.func.id in import_funcs)
                    or attr_c == "__import__"
                    or (
                        attr_c == "import_module"
                        and (
                            recv_c is None
                            or _is_module_ref(
                                recv_c,
                                "importlib",
                                importlib_mods,
                                assigned_strs=assigned_strs,
                                import_funcs=import_funcs,
                            )
                        )
                    )
                )
                if is_dyn_call:
                    arg0 = rhs.args[0] if rhs.args else None
                    if arg0 is None:
                        for kw in rhs.keywords:
                            if kw.arg == "name":
                                arg0 = kw.value
                                break
                    if arg0 is not None:
                        for mod_name in _resolve_ast_str_candidates(arg0, assigned_strs):
                            target_bucket: Optional[Set[str]] = None
                            if mod_name == "shutil":
                                target_bucket = shutil_mods
                            elif mod_name == "os":
                                target_bucket = os_mods
                            elif mod_name == "subprocess":
                                target_bucket = subprocess_mods
                            elif mod_name in ("asyncio", "asyncio.subprocess"):
                                target_bucket = asyncio_mods
                            elif mod_name == "importlib":
                                target_bucket = importlib_mods
                            elif _is_sqlite3_module_name(mod_name):
                                target_bucket = sqlite_mods
                            elif mod_name in ("io", "codecs", "builtins"):
                                target_bucket = io_mods
                            if target_bucket is not None:
                                for t in targets:
                                    if t not in target_bucket:
                                        target_bucket.add(t)
                                        changed = True
        if not changed:
            break


def collect_write_import_aliases(tree: ast.AST) -> Dict[str, Set[str]]:
    """Collect module and function import aliases for file/process write operations."""
    aliases: Dict[str, Set[str]] = {
        "shutil_mods": set(),
        "os_mods": set(),
        "subprocess_mods": set(),
        "asyncio_mods": set(),
        "io_mods": {"io", "codecs", "builtins"},
        "open_funcs": {"open"},
        "shutil_write_funcs": set(),
        "os_replace_funcs": set(),
        "os_open_funcs": set(),
        "os_write_funcs": set(),
        "os_write_flags": set(),
        "os_exec_funcs": set(),
        "subprocess_exec_funcs": set(),
        "asyncio_exec_funcs": set(),
        "asyncio_shell_funcs": set(),
        "importlib_mods": {"importlib"},
        "import_funcs": {"__import__"},
    }
    shutil_write_exports = ("copy", "copy2", "copyfile", "copytree", "move", "rmtree")
    all_nodes = list(ast.walk(tree))
    for node in all_nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "shutil":
                    aliases["shutil_mods"].add(alias.asname or "shutil")
                elif alias.name == "os":
                    aliases["os_mods"].add(alias.asname or "os")
                elif alias.name == "subprocess":
                    aliases["subprocess_mods"].add(alias.asname or "subprocess")
                elif alias.name == "asyncio":
                    aliases["asyncio_mods"].add(alias.asname or "asyncio")
                elif alias.name == "asyncio.subprocess":
                    aliases["asyncio_mods"].add(alias.asname or "asyncio")
                elif alias.name in ("io", "codecs", "builtins"):
                    aliases["io_mods"].add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module == "shutil":
                for alias in node.names:
                    if alias.name == "*":
                        aliases["shutil_write_funcs"].update(shutil_write_exports)
                    elif alias.name in shutil_write_exports:
                        aliases["shutil_write_funcs"].add(alias.asname or alias.name)
            elif node.module == "os":
                for alias in node.names:
                    if alias.name == "*":
                        aliases["os_replace_funcs"].add("replace")
                        aliases["os_open_funcs"].add("open")
                        aliases["os_write_funcs"].add("write")
                        aliases["os_write_flags"].update(_OS_WRITE_FLAG_NAMES)
                        aliases["os_exec_funcs"].update(_OS_EXEC_FUNC_NAMES)
                    elif alias.name == "replace":
                        aliases["os_replace_funcs"].add(alias.asname or "replace")
                    elif alias.name == "open":
                        aliases["os_open_funcs"].add(alias.asname or "open")
                    elif alias.name == "write":
                        aliases["os_write_funcs"].add(alias.asname or "write")
                    elif alias.name in _OS_WRITE_FLAG_NAMES:
                        aliases["os_write_flags"].add(alias.asname or alias.name)
                    elif alias.name in _OS_EXEC_FUNC_NAMES:
                        aliases["os_exec_funcs"].add(alias.asname or alias.name)
            elif node.module == "subprocess":
                for alias in node.names:
                    if alias.name == "*":
                        aliases["subprocess_exec_funcs"].update(_SUBPROCESS_EXEC_NAMES)
                    elif alias.name in _SUBPROCESS_EXEC_NAMES:
                        aliases["subprocess_exec_funcs"].add(alias.asname or alias.name)
            elif node.module in ("asyncio", "asyncio.subprocess"):
                for alias in node.names:
                    if alias.name == "*":
                        aliases["asyncio_exec_funcs"].add("create_subprocess_exec")
                        aliases["asyncio_shell_funcs"].add("create_subprocess_shell")
                    elif alias.name == "create_subprocess_exec":
                        aliases["asyncio_exec_funcs"].add(alias.asname or "create_subprocess_exec")
                    elif alias.name == "create_subprocess_shell":
                        aliases["asyncio_shell_funcs"].add(alias.asname or "create_subprocess_shell")
                    elif alias.name == "subprocess" and node.module == "asyncio":
                        aliases["asyncio_mods"].add(alias.asname or "subprocess")
            elif node.module in ("io", "builtins", "codecs"):
                for alias in node.names:
                    if alias.name == "*":
                        aliases["open_funcs"].add("open")
                    elif alias.name == "open":
                        aliases["open_funcs"].add(alias.asname or "open")
    assigned_strs = _collect_assigned_str_map(all_nodes)
    _populate_dynamic_write_aliases(all_nodes, assigned_strs, aliases)
    return aliases


def _scope_assigned_write_cmd_vars(
    nodes: Sequence[ast.AST],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> Set[str]:
    str_map = assigned_strs if assigned_strs is not None else _collect_assigned_str_map(nodes)
    assigned: Set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Assign):
            cands = _resolve_ast_str_candidates(node.value, str_map)
            if not cands:
                val_text = extract_ast_string_value(node.value)
                if val_text is not None:
                    cands = [val_text]
            for val_text in cands:
                parts = val_text.strip().split()
                cmd = os.path.basename(parts[0]) if parts else ""
                if cmd in _SUBPROCESS_WRITE_CMDS:
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name):
                            assigned.add(tgt.id)
        elif isinstance(node, ast.AnnAssign) and node.value is not None and isinstance(node.target, ast.Name):
            cands = _resolve_ast_str_candidates(node.value, str_map)
            if not cands:
                val_text = extract_ast_string_value(node.value)
                if val_text is not None:
                    cands = [val_text]
            for val_text in cands:
                parts = val_text.strip().split()
                cmd = os.path.basename(parts[0]) if parts else ""
                if cmd in _SUBPROCESS_WRITE_CMDS:
                    assigned.add(node.target.id)
    for var_name, vals in str_map.items():
        for val_text in vals:
            parts = val_text.strip().split()
            cmd = os.path.basename(parts[0]) if parts else ""
            if cmd in _SUBPROCESS_WRITE_CMDS:
                assigned.add(var_name)
    return assigned


def _looks_like_python_or_shell_expr(
    elt: ast.AST,
    assigned_strs: Dict[str, Set[str]],
) -> bool:
    """Return True if elt represents python/shell executable or sys.executable."""
    if (
        isinstance(elt, ast.Attribute)
        and isinstance(elt.value, ast.Name)
        and elt.value.id == "sys"
        and elt.attr == "executable"
    ):
        return True
    cands = _resolve_ast_str_candidates(elt, assigned_strs)
    if not cands:
        s = extract_ast_string_value(elt)
        if s is not None:
            cands = [s]
    return any(
        _PY_OR_SHELL_EXEC_RE.match(os.path.basename(c.strip()))
        for c in cands
        if c.strip()
    )


def _shell_str_has_write_or_shell(shell_str: str, _depth: int = 0) -> Tuple[bool, bool]:
    """Inspect a shell command string (tokens + command substitutions) for write/shell ops."""
    if _depth > 2:
        return False, False
    sub_tokens, had_error = _split_shell_tokens_partial(shell_str)
    if sub_tokens and _tokens_have_write_or_shell(sub_tokens, _depth=_depth):
        return True, had_error
    if _depth < 2:
        for sub_cmd in _extract_shell_cmd_subs(shell_str):
            sub_hit, _ = _shell_str_has_write_or_shell(sub_cmd, _depth=_depth + 1)
            if sub_hit:
                return True, had_error
    return False, had_error


def _tokens_have_write_or_shell(tokens: Sequence[str], _depth: int = 0) -> bool:
    """Inspect tokenized shell/python command arguments for write ops or nested -c code."""
    if _depth > 2 or not tokens:
        return False
    first_is_py_or_shell = bool(
        _PY_OR_SHELL_EXEC_RE.match(os.path.basename(tokens[0].strip()))
    )
    seen_shell = False
    seen_env = False
    for idx_t, raw_tok in enumerate(tokens):
        if raw_tok in _SHELL_CMD_SEPARATORS:
            seen_shell = False
            seen_env = False
            continue
        stripped = raw_tok.strip()
        if not stripped:
            continue
        if stripped in _SHELL_CMD_SEPARATORS:
            seen_shell = False
            seen_env = False
            continue
        if stripped in (">", ">>"):
            return True
        tok = os.path.basename(stripped.split()[0])
        if tok in _SUBPROCESS_WRITE_CMDS:
            return True
        if seen_env and _depth < 2:
            env_s_code = _extract_env_split_string(stripped, tokens, idx_t)
            if env_s_code is not None:
                env_hit, _ = _shell_str_has_write_or_shell(env_s_code, _depth=_depth + 1)
                if env_hit:
                    return True
        is_c_flag = bool(_PY_SHORT_C_FLAG_RE.fullmatch(stripped)) or (
            seen_shell and bool(_SHELL_SHORT_C_FLAG_RE.fullmatch(stripped))
        )
        if is_c_flag and idx_t + 1 < len(tokens):
            if _inline_code_is_write_or_shell(
                tokens[idx_t + 1], allow_syntax_error=True, _depth=_depth
            ):
                return True
        else:
            m_att = _PY_ATTACHED_C_FLAG_RE.match(stripped)
            if m_att and _inline_code_is_write_or_shell(
                m_att.group(1), allow_syntax_error=first_is_py_or_shell, _depth=_depth
            ):
                return True
        if _SHELL_EXEC_RE.match(tok):
            seen_shell = True
        if tok == "env":
            seen_env = True
    return False


def _inline_code_is_write_or_shell(
    code: str,
    allow_syntax_error: bool = True,
    _depth: int = 0,
) -> bool:
    """Inspect inline -c code string for AST write ops or nested shell commands."""
    try:
        sub_tree = ast.parse(code)
    except SyntaxError:
        if _depth < 2:
            has_write, had_error = _shell_str_has_write_or_shell(code, _depth=_depth + 1)
            if has_write:
                return True
            sub_tokens, _ = _split_shell_tokens_partial(code)
            if not had_error and (len(sub_tokens) >= 2 or bool(_extract_shell_cmd_subs(code))):
                return False
        return allow_syntax_error
    sub_aliases = collect_write_import_aliases(sub_tree)
    sub_nodes = non_docstring_nodes(sub_tree)
    return has_forbidden_sqlite_connect(sub_tree, _depth=_depth + 1) or scope_has_write_op(
        sub_nodes, write_aliases=sub_aliases, _depth=_depth + 1
    )


def _subprocess_call_is_write_or_shell(
    call: ast.Call,
    func_name: str,
    write_cmd_vars: Set[str],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
    seq_vars: Optional[Dict[str, List[ast.AST]]] = None,
    variadic: bool = False,
) -> bool:
    str_map = assigned_strs or {}
    if func_name in ("getoutput", "getstatusoutput", "create_subprocess_shell"):
        return True
    for kw in call.keywords:
        if kw.arg == "shell":
            if not (isinstance(kw.value, ast.Constant) and kw.value.value is False):
                return True
    elts: Optional[List[ast.AST]] = None
    if variadic:
        if not call.args:
            prog_arg = next((kw.value for kw in call.keywords if kw.arg == "program"), None)
            if prog_arg is None:
                return False
            elts = [prog_arg]
        else:
            elts = []
            for arg in call.args:
                if isinstance(arg, ast.Starred):
                    sub_elts = _resolve_ast_seq_elts(arg.value, seq_vars or {})
                    if sub_elts is not None:
                        elts.extend(sub_elts)
                        continue
                elts.append(arg)
    else:
        cmd_arg = call.args[0] if call.args else None
        if cmd_arg is None:
            for kw in call.keywords:
                if kw.arg in ("args", "cmd", "command"):
                    cmd_arg = kw.value
                    break
        if cmd_arg is None:
            return False
        str_cands = _resolve_ast_str_candidates(cmd_arg, str_map)
        str_cmd = extract_ast_string_value(cmd_arg)
        if str_cands or str_cmd is not None:
            return True
        elts = _resolve_ast_seq_elts(cmd_arg, seq_vars or {})
    if elts is not None:
        first_is_py_or_shell = bool(elts) and _looks_like_python_or_shell_expr(elts[0], str_map)
        seen_shell = False
        seen_env = False
        pending_py = False
        saw_py_c = False
        for idx_e, elt in enumerate(elts):
            elt_cands = _resolve_ast_str_candidates(elt, str_map)
            if not elt_cands:
                s = extract_ast_string_value(elt)
                if s is not None:
                    elt_cands = [s]
            elt_has_shell = False
            elt_has_env = False
            elt_saw_py_c = False
            for s in elt_cands:
                stripped = s.strip()
                if not stripped:
                    continue
                tok = os.path.basename(stripped.split()[0])
                if pending_py:
                    is_py_c = bool(_PY_SHORT_C_FLAG_RE.fullmatch(stripped))
                    m_att_py = None if is_py_c else _PY_ATTACHED_C_FLAG_RE.match(stripped)
                    if is_py_c or m_att_py:
                        elt_saw_py_c = True
                    elif stripped == "-m" or stripped.startswith("-m") or not stripped.startswith("-"):
                        return True
                is_py_tok = bool(_PY_EXEC_RE.match(tok))
                if tok in _SUBPROCESS_WRITE_CMDS and not (is_py_tok and not seen_shell and not seen_env):
                    return True
                if is_py_tok and not seen_shell and not seen_env:
                    pending_py = True
                if _SHELL_EXEC_RE.match(tok):
                    elt_has_shell = True
                if tok == "env":
                    elt_has_env = True
                if seen_env:
                    env_s_cands: List[str] = []
                    if stripped == "--split-string" or _ENV_SPLIT_FLAG_RE.fullmatch(stripped):
                        if idx_e + 1 < len(elts):
                            env_s_cands = _resolve_ast_str_candidates(elts[idx_e + 1], str_map)
                            if not env_s_cands:
                                env_s_val = extract_ast_string_value(elts[idx_e + 1])
                                if env_s_val is not None:
                                    env_s_cands = [env_s_val]
                    elif stripped.startswith("--split-string="):
                        env_s_cands = [stripped.split("=", 1)[1]]
                    else:
                        m_env_att = _ENV_ATTACHED_SPLIT_FLAG_RE.match(stripped)
                        if m_env_att:
                            env_s_cands = [m_env_att.group(1)]
                    for env_s_code in env_s_cands:
                        env_hit, _ = _shell_str_has_write_or_shell(env_s_code, _depth=1)
                        if env_hit:
                            return True
                is_c_flag = bool(_PY_SHORT_C_FLAG_RE.fullmatch(stripped)) or (
                    seen_shell and bool(_SHELL_SHORT_C_FLAG_RE.fullmatch(stripped))
                )
                if is_c_flag and idx_e + 1 < len(elts):
                    inline_cands = _resolve_ast_str_candidates(elts[idx_e + 1], str_map)
                    if not inline_cands:
                        inline_code = extract_ast_string_value(elts[idx_e + 1])
                        if inline_code is not None:
                            inline_cands = [inline_code]
                    if not inline_cands and (pending_py or first_is_py_or_shell or seen_shell):
                        return True
                    for inline_code in inline_cands:
                        if _inline_code_is_write_or_shell(inline_code, allow_syntax_error=True):
                            return True
                else:
                    m_att = _PY_ATTACHED_C_FLAG_RE.match(stripped)
                    if m_att and _inline_code_is_write_or_shell(
                        m_att.group(1), allow_syntax_error=first_is_py_or_shell
                    ):
                        return True
            if elt_saw_py_c:
                saw_py_c = True
                break
            if elt_has_shell:
                seen_shell = True
            if elt_has_env:
                seen_env = True
        if pending_py and not saw_py_c:
            return True
        if elts and isinstance(elts[0], ast.Name):
            if elts[0].id in write_cmd_vars:
                return True
        return False
    return True


def _scope_assigned_open_aliases(
    nodes: Sequence[ast.AST],
    aliases: Dict[str, Set[str]],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> Tuple[Set[str], Set[str]]:
    """Collect variable names bound to builtin/io/codecs open vs Path.open."""
    open_aliases: Set[str] = set(aliases.get("open_funcs", {"open"})) | {"open"}
    path_open_aliases: Set[str] = set()
    os_mods = aliases.get("os_mods", set())
    io_mods = aliases.get("io_mods", {"io", "codecs", "builtins"})
    import_funcs = aliases.get("import_funcs", {"__import__"})

    for node in nodes:
        if isinstance(node, ast.ImportFrom) and node.module in ("io", "builtins", "codecs"):
            for alias in node.names:
                if alias.name == "*":
                    open_aliases.add("open")
                elif alias.name == "open":
                    open_aliases.add(alias.asname or "open")

    assign_nodes = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign))]
    for _ in range(min(max(len(assign_nodes), 1), 4)):
        changed = False
        for anode in assign_nodes:
            rhs: Optional[ast.AST] = None
            targets: List[str] = []
            if isinstance(anode, ast.Assign):
                rhs = anode.value
                targets = [t.id for t in anode.targets if isinstance(t, ast.Name)]
            elif (
                isinstance(anode, ast.AnnAssign)
                and anode.value is not None
                and isinstance(anode.target, ast.Name)
            ):
                rhs = anode.value
                targets = [anode.target.id]
            if rhs is None or not targets:
                continue
            if isinstance(rhs, ast.Name):
                if rhs.id in open_aliases:
                    for t in targets:
                        if t not in open_aliases:
                            open_aliases.add(t)
                            changed = True
                elif rhs.id in path_open_aliases:
                    for t in targets:
                        if t not in path_open_aliases:
                            path_open_aliases.add(t)
                            changed = True
                continue
            recv, attr = _resolve_attr_expr(rhs, assigned_strs=assigned_strs)
            if attr != "open":
                continue
            if _is_module_ref(
                recv,
                "os",
                os_mods,
                assigned_strs=assigned_strs,
                import_funcs=import_funcs,
            ):
                continue
            is_io = any(
                _is_module_ref(
                    recv,
                    mod,
                    io_mods,
                    assigned_strs=assigned_strs,
                    import_funcs=import_funcs,
                )
                for mod in ("io", "codecs", "builtins")
            )
            target_set = open_aliases if is_io else path_open_aliases
            for t in targets:
                if t not in target_set:
                    target_set.add(t)
                    changed = True
        if not changed:
            break
    return open_aliases, path_open_aliases


def _scope_assigned_write_func_vars(
    nodes: Sequence[ast.AST],
    aliases: Dict[str, Set[str]],
    assigned_strs: Optional[Dict[str, Set[str]]] = None,
) -> Tuple[Set[str], Set[str], Set[str], Set[str]]:
    """Collect variable names bound via attr/getattr/alias to write, os.open, or subprocess exec funcs."""
    write_funcs: Set[str] = (
        set(aliases.get("shutil_write_funcs", set()))
        | set(aliases.get("os_replace_funcs", set()))
        | set(aliases.get("os_write_funcs", set()))
        | set(aliases.get("os_exec_funcs", set()))
        | set(aliases.get("asyncio_shell_funcs", set()))
        | set(_PY_WRITE_FUNC_NAMES)
    )
    os_open_vars: Set[str] = set(aliases.get("os_open_funcs", set()))
    sub_exec_vars: Set[str] = set(aliases.get("subprocess_exec_funcs", set()))
    asyncio_exec_vars: Set[str] = set(aliases.get("asyncio_exec_funcs", set()))
    shutil_mods = aliases.get("shutil_mods", set())
    os_mods = aliases.get("os_mods", set())
    subprocess_mods = aliases.get("subprocess_mods", set())
    asyncio_mods = aliases.get("asyncio_mods", set())
    import_funcs = aliases.get("import_funcs", {"__import__"})

    assign_nodes = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign))]
    for _ in range(min(max(len(assign_nodes), 1), 4)):
        changed = False
        for node in assign_nodes:
            rhs: Optional[ast.AST] = None
            targets: List[str] = []
            if isinstance(node, ast.Assign):
                rhs = node.value
                targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            elif isinstance(node, ast.AnnAssign) and node.value is not None and isinstance(node.target, ast.Name):
                rhs = node.value
                targets = [node.target.id]
            if rhs is None or not targets:
                continue
            if isinstance(rhs, ast.Name):
                for target_set in (write_funcs, os_open_vars, sub_exec_vars, asyncio_exec_vars):
                    if rhs.id in target_set:
                        for tgt in targets:
                            if tgt not in target_set:
                                target_set.add(tgt)
                                changed = True
                continue
            recv, attr = _resolve_attr_expr(rhs, assigned_strs=assigned_strs)
            if attr is None:
                continue
            dest_set: Optional[Set[str]] = None
            if (
                attr in _PY_WRITE_METHOD_NAMES
                or (
                    attr == "copy"
                    and _is_module_ref(
                        recv,
                        "shutil",
                        shutil_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    )
                )
                or (
                    attr in (_OS_EXEC_FUNC_NAMES | {"replace", "write"})
                    and _is_module_ref(
                        recv,
                        "os",
                        os_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    )
                )
                or (
                    attr == "create_subprocess_shell"
                    and _is_asyncio_subprocess_ref(
                        recv,
                        asyncio_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    )
                )
            ):
                dest_set = write_funcs
            elif attr == "open" and _is_module_ref(
                recv,
                "os",
                os_mods,
                assigned_strs=assigned_strs,
                import_funcs=import_funcs,
            ):
                dest_set = os_open_vars
            elif attr in _SUBPROCESS_EXEC_NAMES and _is_module_ref(
                recv,
                "subprocess",
                subprocess_mods,
                assigned_strs=assigned_strs,
                import_funcs=import_funcs,
            ):
                dest_set = sub_exec_vars
            elif attr == "create_subprocess_exec" and _is_asyncio_subprocess_ref(
                recv,
                asyncio_mods,
                assigned_strs=assigned_strs,
                import_funcs=import_funcs,
            ):
                dest_set = asyncio_exec_vars
            if dest_set is not None:
                for tgt in targets:
                    if tgt not in dest_set:
                        dest_set.add(tgt)
                        changed = True
        if not changed:
            break
    return write_funcs, os_open_vars, sub_exec_vars, asyncio_exec_vars


def scope_has_write_op(
    nodes: Sequence[ast.AST],
    write_aliases: Optional[Dict[str, Set[str]]] = None,
    _depth: int = 0,
) -> bool:
    """Return True if scope executes file/directory/os/shutil/subprocess write ops."""
    aliases: Dict[str, Set[str]] = {
        k: set(v) for k, v in (write_aliases or {}).items()
    }
    assigned_strs = _collect_assigned_str_map(nodes)
    seq_vars = _collect_assigned_seq_map(nodes)
    _populate_dynamic_write_aliases(nodes, assigned_strs, aliases)
    shutil_mods = aliases.get("shutil_mods", set())
    os_mods = aliases.get("os_mods", set())
    subprocess_mods = aliases.get("subprocess_mods", set())
    asyncio_mods = aliases.get("asyncio_mods", set())
    io_mods = aliases.get("io_mods", {"io", "codecs", "builtins"})
    import_funcs = aliases.get("import_funcs", {"__import__"})
    shutil_write_funcs = aliases.get("shutil_write_funcs", set())
    os_replace_funcs = aliases.get("os_replace_funcs", set())
    os_open_funcs = set(aliases.get("os_open_funcs", set()))
    os_write_funcs = aliases.get("os_write_funcs", set())
    os_write_flag_aliases = aliases.get("os_write_flags", set())
    os_exec_funcs = aliases.get("os_exec_funcs", set())
    subprocess_exec_funcs = set(aliases.get("subprocess_exec_funcs", set()))
    asyncio_exec_funcs = set(aliases.get("asyncio_exec_funcs", set()))
    asyncio_shell_funcs = set(aliases.get("asyncio_shell_funcs", set()))
    extra_write_funcs, extra_os_open_vars, extra_sub_exec_vars, extra_asyncio_exec_vars = _scope_assigned_write_func_vars(
        nodes, aliases, assigned_strs=assigned_strs
    )
    open_aliases, path_open_aliases = _scope_assigned_open_aliases(
        nodes, aliases, assigned_strs=assigned_strs
    )
    os_open_funcs.update(extra_os_open_vars)
    subprocess_exec_funcs.update(extra_sub_exec_vars)
    asyncio_exec_funcs.update(extra_asyncio_exec_vars)
    write_cmd_vars = _scope_assigned_write_cmd_vars(nodes, assigned_strs=assigned_strs)
    write_flag_vars = _scope_assigned_write_flag_vars(
        nodes,
        os_write_flag_aliases=os_write_flag_aliases,
        assigned_strs=assigned_strs,
    )

    for node in nodes:
        if isinstance(node, ast.Call):
            recv, attr = _resolve_call_attr(node, assigned_strs=assigned_strs)
            if attr is not None:
                if attr in _PY_WRITE_METHOD_NAMES:
                    return True
                if attr == "copy":
                    if _is_module_ref(
                        recv,
                        "shutil",
                        shutil_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    ):
                        return True
                    if (len(node.args) + len(node.keywords)) >= 2:
                        return True
                if attr == "replace":
                    if _is_module_ref(
                        recv,
                        "os",
                        os_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    ):
                        return True
                    if (len(node.args) + len(node.keywords)) == 1:
                        return True
                if attr == "write" and _is_module_ref(
                    recv,
                    "os",
                    os_mods,
                    assigned_strs=assigned_strs,
                    import_funcs=import_funcs,
                ):
                    return True
                if attr in _OS_EXEC_FUNC_NAMES and _is_module_ref(
                    recv,
                    "os",
                    os_mods,
                    assigned_strs=assigned_strs,
                    import_funcs=import_funcs,
                ):
                    return True
                if (
                    attr in _SUBPROCESS_EXEC_NAMES
                    and _is_module_ref(
                        recv,
                        "subprocess",
                        subprocess_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    )
                    and _subprocess_call_is_write_or_shell(
                        node, attr, write_cmd_vars, assigned_strs=assigned_strs, seq_vars=seq_vars
                    )
                ):
                    return True
                if attr == "create_subprocess_shell" and _is_asyncio_subprocess_ref(
                    recv,
                    asyncio_mods,
                    assigned_strs=assigned_strs,
                    import_funcs=import_funcs,
                ):
                    return True
                if (
                    attr == "create_subprocess_exec"
                    and _is_asyncio_subprocess_ref(
                        recv,
                        asyncio_mods,
                        assigned_strs=assigned_strs,
                        import_funcs=import_funcs,
                    )
                    and _subprocess_call_is_write_or_shell(
                        node,
                        attr,
                        write_cmd_vars,
                        assigned_strs=assigned_strs,
                        seq_vars=seq_vars,
                        variadic=True,
                    )
                ):
                    return True
            if isinstance(node.func, ast.Name):
                fid = node.func.id
                if (
                    fid in _PY_WRITE_FUNC_NAMES
                    or fid in shutil_write_funcs
                    or fid in os_replace_funcs
                    or fid in os_write_funcs
                    or fid in os_exec_funcs
                    or fid in asyncio_shell_funcs
                    or fid in extra_write_funcs
                ):
                    return True
                if fid in subprocess_exec_funcs and _subprocess_call_is_write_or_shell(
                    node, fid, write_cmd_vars, assigned_strs=assigned_strs, seq_vars=seq_vars
                ):
                    return True
                if fid in asyncio_exec_funcs and _subprocess_call_is_write_or_shell(
                    node,
                    "create_subprocess_exec",
                    write_cmd_vars,
                    assigned_strs=assigned_strs,
                    seq_vars=seq_vars,
                    variadic=True,
                ):
                    return True
            if _is_write_open_call(
                node,
                os_mods=os_mods,
                os_open_funcs=os_open_funcs,
                write_flag_vars=write_flag_vars,
                assigned_strs=assigned_strs,
                import_funcs=import_funcs,
                open_aliases=open_aliases,
                path_open_aliases=path_open_aliases,
                io_mods=io_mods,
                os_write_flag_aliases=os_write_flag_aliases,
            ):
                return True
    if _depth < 2:
        for sub_tree in _iter_subprocess_c_trees(nodes, assigned_strs=assigned_strs):
            sub_aliases = collect_write_import_aliases(sub_tree)
            sub_nodes = non_docstring_nodes(sub_tree)
            if has_forbidden_sqlite_connect(sub_tree, _depth=_depth + 1) or scope_has_write_op(
                sub_nodes, write_aliases=sub_aliases, _depth=_depth + 1
            ):
                return True
    return False
