"""Executable rules for Study Workflow v0.2.

The prose contract is RESEARCH_READING.md. This module checks the parts
that can be decided without a model: intent, profile precedence, assessment
prerequisites, and study-note shape. It is not a tutor and not a service.
"""

from __future__ import annotations

import re
from pathlib import Path

DEFAULTS = {
    "language": "match-request",
    "technical_terminology": "en",
    "learning_mode": "concept-first",
    "depth": "progressive",
    "pace": "incremental",
    "teaching_approach": "intuition-first",
    "verbosity": "moderate",
    "structure": "learning-units",
    "diagrams": "when-helpful",
    "examples": "concrete",
    "code": "when-helpful",
    "math_depth": "progressive",
    "engineering_bridge": "when-relevant",
    "assessment_frequency": "after-learning-unit",
    "assessment_difficulty": "adaptive",
    "assessment_questions": 2,
    "study_notes": "on-request",
}

CHOICES = {
    "technical_terminology": {"en", "match-language"},
    "learning_mode": {"concept-first", "paper-first"},
    "depth": {"overview", "progressive", "deep"},
    "pace": {"incremental", "condensed"},
    "teaching_approach": {"intuition-first", "formal-first", "balanced"},
    "verbosity": {"brief", "moderate", "detailed"},
    "structure": {"learning-units", "continuous"},
    "diagrams": {"off", "when-helpful", "often"},
    "examples": {"off", "concrete", "practical-engineering"},
    "code": {"off", "when-helpful", "often"},
    "math_depth": {"none", "intuition", "progressive", "formal"},
    "assessment_frequency": {"off", "after-learning-unit", "on-request"},
    "assessment_difficulty": {"foundational", "adaptive", "challenging"},
    "study_notes": {"on-request", "never"},
}

LOCKED = {"evidence_integrity", "privacy", "untrusted_sources", "auto_ingest"}
IGNORED = {"type"}

REQUIRED_FRONTMATTER = (
    "type",
    "topic",
    "language",
    "pass",
    "date",
    "review_status",
    "sources",
)
REQUIRED_HEADINGS = (
    "Problem and prerequisites",
    "Core idea and author claims",
    "AI tutor explanation",
    "My understanding",
    "Open questions and limitations",
)
OPTIONAL_HEADINGS = (
    "Translation",
    "Exercises and recall",
    "Corrected misconceptions",
    "Engineering insights",
    "Next steps",
)

_LANGUAGE = re.compile(r"^[a-z]{2}(?:-[a-z]{2})?$")
_SOURCE_ID = re.compile(r"\bsrc-\d{3}\b")
_PASS = re.compile(r"\b(?:start with\s+)?pass\s*([123])\b")
_QUESTIONS = re.compile(r"\bwith\s+(\d+)\s+questions?\b")
_LANG_PHRASE = re.compile(
    r"\b(?:in english|in vietnamese|bằng tiếng anh|bằng tiếng việt)\b"
)
_PAPER_FORCE = re.compile(r"\b(?:paper|source)\b")
_CONCEPT_FORCE = re.compile(r"\bconcept\b")
_STUDY_VERB = re.compile(r"^(?:study|learn|học)\b")

_SAVE = (
    "save today's study notes for review",
    "save today's study notes",
    "save todays study notes",
)
_ASSESS = ("quiz me", "test me", "kiểm tra tôi", "kiem tra toi")
_ADAPT = (
    "i don't understand",
    "i dont understand",
    "i do not understand",
    "i'm confused",
    "i am confused",
    "tôi không hiểu",
    "toi khong hieu",
)
_CONTINUE = ("continue", "go on", "next", "tiếp tục", "tiep tuc")

_DURABLE = (
    "update my learner profile",
    "update my profile",
    "remember that i",
    "remember this preference",
    "save this preference",
    "save this as my default",
    "change my default",
    "set my preference",
    "cập nhật hồ sơ",
    "ghi nhớ rằng",
)
_SESSION_SCOPE = ("for this session", "just this session", "chỉ buổi này", "chi buoi nay")


def normalize(text: str) -> str:
    value = text.strip().casefold().replace("’", "'")
    value = re.sub(r"[!?]+$", "", value)
    value = re.sub(r"\.+$", "", value)
    value = re.sub(r"\s+", " ", value)
    return value


def _language_phrase(text: str):
    if "in english" in text or "bằng tiếng anh" in text:
        return "en"
    if "in vietnamese" in text or "bằng tiếng việt" in text:
        return "vi"
    return None


def _strip_modifiers(text: str):
    language = _language_phrase(text)
    pass_match = _PASS.search(text)
    question_match = _QUESTIONS.search(text)
    cleaned = _PASS.sub(" ", text)
    cleaned = _LANG_PHRASE.sub(" ", cleaned)
    cleaned = _QUESTIONS.sub(" ", cleaned)
    cleaned = re.sub(r"\.(?=\s|$)", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    overrides = {}
    if language:
        overrides["language"] = language
    questions = None
    if question_match:
        questions = int(question_match.group(1))
        overrides["assessment_questions"] = questions
    pass_number = int(pass_match.group(1)) if pass_match else None
    return cleaned, overrides, pass_number


def _starts(text: str, phrases) -> bool:
    return any(text == phrase or text.startswith(phrase + " ") for phrase in phrases)


def _match_entry(entry: dict, subject: str):
    title = normalize(entry.get("title") or "")
    if subject and subject == title:
        return "title"
    aliases = [normalize(alias) for alias in entry.get("aliases") or []]
    if subject in aliases:
        return "alias"
    return None


def resolve_intent(prompt: str, catalog: dict | None = None, learning_mode: str = "concept-first") -> dict:
    """Resolve a study prompt. Does not invent a source or a topic."""
    catalog = catalog or {"sources": [], "concepts": []}
    if learning_mode not in CHOICES["learning_mode"]:
        learning_mode = DEFAULTS["learning_mode"]
    cleaned, overrides, pass_number = _strip_modifiers(normalize(prompt))
    result = {
        "kind": "not_study",
        "pass": pass_number,
        "pass_source": "request" if pass_number else None,
        "request_overrides": overrides,
        "target_status": None,
        "scope_declaration": None,
        "reason": None,
        "candidates": [],
        "source_id": None,
        "concept_id": None,
        "title": None,
        "learning_mode": learning_mode,
    }
    if not cleaned:
        result["kind"] = "clarification"
        result["reason"] = "empty"
        return result

    if _starts(cleaned, _SAVE):
        result["kind"] = "save"
        return result
    if _starts(cleaned, _ASSESS):
        result["kind"] = "assess"
        return result
    if _starts(cleaned, _ADAPT):
        result["kind"] = "adapt"
        return result
    if _starts(cleaned, _CONTINUE):
        result["kind"] = "continuation"
        result["reason"] = "resume-active-context"
        return result

    verb = _STUDY_VERB.match(cleaned)
    if not verb:
        embedded = re.search(r"\b(?:study|learn|học)\b", cleaned)
        if embedded and embedded.start() > 0:
            cleaned = cleaned[embedded.start() :]
            verb = _STUDY_VERB.match(cleaned)
    if not verb:
        return result
    subject = cleaned[verb.end() :].strip()
    if not subject:
        result["kind"] = "clarification"
        result["reason"] = "missing-subject"
        return result

    paper_force = _PAPER_FORCE.search(subject) is not None
    concept_force = _CONCEPT_FORCE.search(subject) is not None
    if paper_force and concept_force:
        result["kind"] = "clarification"
        result["reason"] = "paper-and-concept-requested"
        return result

    ids = _SOURCE_ID.findall(subject)
    if len(ids) > 1:
        result["kind"] = "clarification"
        result["reason"] = "multiple-source-ids"
        result["candidates"] = ids
        return result
    if len(ids) == 1:
        source_id = ids[0]
        source = next((item for item in catalog.get("sources") or [] if item.get("id") == source_id), None)
        result["kind"] = "paper"
        result["source_id"] = source_id
        result["pass"] = 1 if pass_number is None else pass_number
        result["pass_source"] = "default" if pass_number is None else "request"
        if source is None:
            result["target_status"] = "missing"
            result["scope_declaration"] = (
                f"Source {source_id} is not in the catalog. No substitute was selected."
            )
        else:
            result["target_status"] = "catalog"
            result["title"] = source.get("title")
            result["scope_declaration"] = f"Paper study of {source_id}."
        return result

    path_like = "/" in subject or subject.endswith((".md", ".markdown", ".txt"))
    if path_like:
        found = []
        for source in catalog.get("sources") or []:
            raw = normalize(source.get("raw") or "")
            if raw and (subject == raw or raw.endswith("/" + subject) or subject.endswith("/" + raw)):
                found.append(source)
        result["pass"] = 1 if pass_number is None else pass_number
        result["pass_source"] = "default" if pass_number is None else "request"
        if len(found) == 1:
            result["kind"] = "paper"
            result["target_status"] = "catalog"
            result["source_id"] = found[0].get("id")
            result["title"] = found[0].get("title")
            result["scope_declaration"] = f"Paper study of {found[0].get('id')}."
        else:
            result["kind"] = "clarification"
            result["reason"] = "path-not-found" if not found else "multiple-paths"
            result["candidates"] = [item.get("id") for item in found]
        return result

    match_subject = re.sub(r"^(?:the|a|an)\s+", "", subject)
    match_subject = re.sub(r"\s+(?:paper|concept|source)$", "", match_subject).strip()
    concepts = []
    sources = []
    for concept in catalog.get("concepts") or []:
        kind = _match_entry(concept, match_subject)
        if kind:
            concepts.append((kind, concept))
    for source in catalog.get("sources") or []:
        kind = _match_entry(source, match_subject)
        if kind:
            sources.append((kind, source))

    if paper_force:
        title_sources = [item for kind, item in sources if kind == "title"]
        chosen = title_sources or [item for _, item in sources]
        if len(chosen) == 1:
            return _paper(result, chosen[0], pass_number)
        result["kind"] = "clarification"
        result["reason"] = "paper-not-resolved"
        result["candidates"] = [item.get("id") for item in chosen]
        return result
    if concept_force:
        if len(concepts) == 1:
            return _concept(result, concepts[0][1], pass_number, None)
        result["kind"] = "clarification"
        result["reason"] = "concept-not-resolved"
        result["candidates"] = [item.get("id") for _, item in concepts]
        return result

    if len(concepts) > 1 or len(sources) > 1:
        result["kind"] = "clarification"
        result["reason"] = "ambiguous-match"
        result["candidates"] = [item.get("id") for _, item in concepts + sources]
        return result
    if concepts and sources:
        concept_kind, concept = concepts[0]
        source_kind, source = sources[0]
        if source_kind == "title" and concept_kind != "title":
            return _paper(result, source, pass_number)
        if learning_mode == "paper-first":
            declared = _paper(result, source, pass_number)
            declared["scope_declaration"] = (
                f"Paper study of {source.get('id')}. A concept also matches this name."
            )
            return declared
        declared = _concept(result, concept, pass_number, source)
        declared["scope_declaration"] = (
            f"Concept study. A source also matches this name ({source.get('id')}); "
            "use the paper title, source ID, or path to study that paper."
        )
        return declared
    if concepts:
        return _concept(result, concepts[0][1], pass_number, None)
    if sources:
        return _paper(result, sources[0][1], pass_number)
    result["kind"] = "clarification"
    result["reason"] = "no-catalog-match"
    return result


def _paper(result, source, pass_number):
    result["kind"] = "paper"
    result["target_status"] = "catalog"
    result["source_id"] = source.get("id")
    result["title"] = source.get("title")
    result["pass"] = 1 if pass_number is None else pass_number
    result["pass_source"] = "default" if pass_number is None else "request"
    result["scope_declaration"] = f"Paper study of {source.get('id')}."
    return result


def _concept(result, concept, pass_number, also_source):
    result["kind"] = "concept"
    result["target_status"] = "catalog"
    result["concept_id"] = concept.get("id")
    result["title"] = concept.get("title")
    result["source_id"] = None if also_source is None else also_source.get("id")
    result["pass"] = 1 if pass_number is None else pass_number
    result["pass_source"] = "default" if pass_number is None else "request"
    result["scope_declaration"] = f"Concept study of {concept.get('title')}."
    return result


def _coerce(key: str, value):
    if key == "language":
        if value == "match-request":
            return True, value, ""
        if isinstance(value, str) and _LANGUAGE.match(value.strip().casefold()):
            return True, value.strip().casefold(), ""
        return False, None, "unsupported language"
    if key == "engineering_bridge":
        if isinstance(value, bool):
            return True, value, ""
        if isinstance(value, str) and value.strip().casefold() in {"true", "false"}:
            return True, value.strip().casefold() == "true", ""
        if value == "when-relevant":
            return True, value, ""
        return False, None, "unsupported engineering_bridge"
    if key == "assessment_questions":
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return False, None, "unsupported assessment_questions"
        if isinstance(value, str):
            if not value.strip().isdigit():
                return False, None, "unsupported assessment_questions"
            value = int(value.strip())
        if value < 0 or value > 5:
            return False, None, "assessment_questions out of range"
        return True, value, ""
    allowed = CHOICES.get(key)
    if allowed is None:
        return False, None, "unsupported setting"
    if isinstance(value, str) and value in allowed:
        return True, value, ""
    return False, None, f"unsupported {key}"


def resolve_config(request=None, session=None, profile=None) -> dict:
    """Precedence: request, session, profile, then shared defaults."""
    layers = (
        ("request", request or {}),
        ("session", session or {}),
        ("profile", profile or {}),
    )
    warnings = []
    config = {}
    origin = {}
    for key in DEFAULTS:
        selected = None
        selected_from = None
        for layer_name, layer in layers:
            if key not in layer or layer[key] is None:
                continue
            ok, value, message = _coerce(key, layer[key])
            if ok:
                selected = value
                selected_from = layer_name
                break
            warnings.append(f"{layer_name}.{key}: {message}")
        if selected is None:
            selected = DEFAULTS[key]
            selected_from = "default"
        config[key] = selected
        origin[key] = selected_from
    for layer_name, layer in layers:
        for key in layer:
            if key in LOCKED:
                warnings.append(f"{layer_name}.{key}: ignored locked setting")
            elif key not in DEFAULTS and key not in IGNORED:
                warnings.append(f"{layer_name}.{key}: ignored unsupported setting")
    return {"config": config, "origin": origin, "warnings": warnings}


def parse_frontmatter(text: str) -> dict:
    """Read a flat YAML frontmatter block. Lists and nested keys are rejected."""
    if not text.startswith("---"):
        raise ValueError("missing frontmatter")
    end = text.find("\n---", 3)
    if end < 0:
        raise ValueError("unterminated frontmatter")
    values = {}
    for raw_line in text[3:end].splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.startswith((" ", "\t", "-")):
            raise ValueError("nested frontmatter is unsupported")
        if ":" not in line:
            raise ValueError("invalid frontmatter line")
        key, raw_value = line.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()
        if not raw_value:
            raise ValueError(f"{key} requires a scalar")
        values[key] = _scalar(raw_value)
    return values


def _scalar(raw_value: str):
    if (raw_value.startswith('"') and raw_value.endswith('"')) or (
        raw_value.startswith("'") and raw_value.endswith("'")
    ):
        return raw_value[1:-1]
    if raw_value.startswith("[") and raw_value.endswith("]"):
        inner = raw_value[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part.strip()) for part in inner.split(",")]
    lowered = raw_value.casefold()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if raw_value.isdigit():
        return int(raw_value)
    return raw_value


def load_learner_profile(path: Path) -> dict:
    if not path.exists():
        return {"missing": True, "values": {}, "error": None}
    try:
        values = parse_frontmatter(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        return {"missing": False, "values": {}, "error": str(exc)}
    return {"missing": False, "values": values, "error": None}


def profile_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    end = text.find("\n---", 3)
    if not text.startswith("---") or end < 0:
        return text
    return text[end + 4 :]


def is_durable_preference_request(text: str) -> bool:
    """True only for explicit durable-profile phrases.

    This list is a regression fixture, not a complete language classifier.
    A session-scope phrase blocks a durable write.
    """
    normalized = normalize(text)
    if any(phrase in normalized for phrase in _SESSION_SCOPE):
        return False
    return any(phrase in normalized for phrase in _DURABLE)


def gate_questions(questions, taught=None, established=None) -> dict:
    """Split questions by whether their prerequisites were already established.

    Teaching a topic does not create a mastery result.
    """
    known = set(taught or ()) | set(established or ())
    ready = []
    deferred = []
    exploratory = []
    for question in questions:
        if question.get("exploratory"):
            exploratory.append(dict(question))
            continue
        requires = list(question.get("requires") or [])
        if not requires:
            deferred.append({**question, "missing": ["unspecified"]})
            continue
        missing = [item for item in requires if item not in known]
        if missing:
            deferred.append({**question, "missing": missing})
        else:
            ready.append(dict(question))
    return {"ready": ready, "deferred": deferred, "exploratory": exploratory}


def frontmatter_block(text: str) -> str:
    if not text.startswith("---"):
        raise ValueError("missing frontmatter")
    end = text.find("\n---", 3)
    if end < 0:
        raise ValueError("unterminated frontmatter")
    return text[3:end]


def study_note_contract(text: str) -> dict:
    try:
        block = frontmatter_block(text)
        error = None
    except ValueError as exc:
        block = ""
        error = str(exc)
    keys = []
    type_value = None
    for raw_line in block.splitlines():
        if not raw_line or raw_line[0] in " \t#-":
            continue
        if ":" not in raw_line:
            continue
        key, raw_value = raw_line.split(":", 1)
        key = key.strip()
        keys.append(key)
        if key == "type":
            type_value = raw_value.strip().strip("\"'")
    headings = re.findall(r"^## (.+)$", text, flags=re.MULTILINE)
    missing_frontmatter = [key for key in REQUIRED_FRONTMATTER if key not in keys]
    missing_headings = [heading for heading in REQUIRED_HEADINGS if heading not in headings]
    return {
        "ok": error is None and type_value == "study-note" and not missing_frontmatter and not missing_headings,
        "error": error,
        "missing_frontmatter": missing_frontmatter,
        "missing_headings": missing_headings,
        "optional_present": [heading for heading in OPTIONAL_HEADINGS if heading in headings],
    }


def _acronym(title: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", title)
    skipped = {"of", "and", "for", "the", "to", "a", "an", "with", "on", "in"}
    return "".join(word[0] for word in words if word.casefold() not in skipped).casefold()


def _add_alias(entry: dict, alias: str) -> None:
    cleaned = alias.strip()
    if not cleaned:
        return
    existing = {item.casefold() for item in entry["aliases"]}
    if cleaned.casefold() not in existing and cleaned.casefold() != entry.get("title", "").casefold():
        entry["aliases"].append(cleaned)


def load_vault_catalog(vault_root: Path) -> dict:
    """Build source and concept names from vault pages.

    An entity title becomes a source alias when that entity lists the source.
    It becomes a concept alias only when it matches the concept title or its acronym.
    """
    sources = []
    concepts = []
    for path in sorted((vault_root / "wiki" / "sources").glob("*.md")):
        meta = parse_frontmatter(path.read_text(encoding="utf-8"))
        sources.append(
            {
                "id": meta.get("id"),
                "title": meta.get("title") or "",
                "raw": meta.get("raw") or "",
                "aliases": [],
            }
        )
    for path in sorted((vault_root / "wiki" / "concepts").glob("*.md")):
        meta = parse_frontmatter(path.read_text(encoding="utf-8"))
        slug = path.stem.replace("-", " ")
        concepts.append(
            {
                "id": meta.get("id"),
                "title": meta.get("title") or "",
                "aliases": [slug] if slug else [],
            }
        )
    entity_dir = vault_root / "wiki" / "entities"
    if entity_dir.exists():
        for path in sorted(entity_dir.glob("*.md")):
            meta = parse_frontmatter(path.read_text(encoding="utf-8"))
            title = str(meta.get("title") or "")
            listed = meta.get("sources") or []
            if isinstance(listed, str):
                listed = [listed]
            for source in sources:
                if source.get("id") in listed:
                    _add_alias(source, title)
            for concept in concepts:
                concept_name = concept.get("title") or ""
                if title.casefold() == concept_name.casefold() or title.casefold() == _acronym(concept_name):
                    _add_alias(concept, title)
    return {"sources": sources, "concepts": concepts}


def shared_profile_files(shared_root: Path) -> list[str]:
    found = []
    for path in shared_root.rglob("learner-profile.md"):
        if _skipped(path):
            continue
        found.append(str(path.relative_to(shared_root)))
    return found


def profile_body_leaks(shared_root: Path, profile_path: Path) -> list[str]:
    """Return shared paths that contain a private profile body line.

    The returned text does not include the private line.
    """
    if not profile_path.exists():
        return []
    lines = []
    for raw in profile_body(profile_path).splitlines():
        line = raw.strip()
        if len(line) < 24 or line.startswith("#"):
            continue
        lines.append(line)
    leaks = []
    for path in shared_root.rglob("*"):
        if not path.is_file() or _skipped(path):
            continue
        if path.suffix.lower() not in {".md", ".py", ".yml", ".yaml", ".json", ".txt"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        if any(line in text for line in lines):
            leaks.append(str(path.relative_to(shared_root)))
    return leaks


def _skipped(path: Path) -> bool:
    return any(part in {".git", "__pycache__", ".pytest_cache"} for part in path.parts)
