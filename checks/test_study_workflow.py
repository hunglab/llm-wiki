import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from checks.study_workflow import (
    OPTIONAL_HEADINGS,
    DEFAULTS,
    gate_questions,
    is_durable_preference_request,
    load_learner_profile,
    load_vault_catalog,
    profile_body_leaks,
    resolve_config,
    resolve_intent,
    shared_profile_files,
    study_note_contract,
)

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "demo-vault"
PRIVATE_PROFILE = ROOT.parent / "personal-research-wiki" / "learner-profile.md"
TEMPLATE = ROOT / "templates" / "learner-profile.md"
NOTE = ROOT / "templates" / "study-note.md"

RAG_CATALOG = {
    "concepts": [
        {
            "id": "concept-retrieval-augmented-generation",
            "title": "Retrieval-augmented generation",
            "aliases": ["rag"],
        }
    ],
    "sources": [
        {
            "id": "src-003",
            "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
            "raw": "raw/papers/2005.11401-rag.md",
            "aliases": ["rag"],
        },
        {
            "id": "src-004",
            "title": "RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval",
            "raw": "raw/papers/2401.18059-raptor.md",
            "aliases": ["raptor"],
        },
    ],
}


class IntentTests(unittest.TestCase):
    def test_topic_matching_concept_and_source_is_concept(self):
        resolved = resolve_intent("Study RAG.", RAG_CATALOG)
        self.assertEqual(resolved["kind"], "concept")
        self.assertEqual(resolved["concept_id"], "concept-retrieval-augmented-generation")
        self.assertEqual(resolved["pass"], 1)
        self.assertEqual(resolved["pass_source"], "default")
        self.assertIn("Concept study", resolved["scope_declaration"])
        self.assertIn("src-003", resolved["scope_declaration"])

    def test_full_paper_title_selects_paper(self):
        resolved = resolve_intent(
            "Study Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.",
            RAG_CATALOG,
        )
        self.assertEqual(resolved["kind"], "paper")
        self.assertEqual(resolved["source_id"], "src-003")

    def test_source_id_and_path_select_paper(self):
        by_id = resolve_intent("Study src-003.", RAG_CATALOG)
        by_path = resolve_intent("Study raw/papers/2005.11401-rag.md in English.", RAG_CATALOG)
        self.assertEqual(by_id["kind"], "paper")
        self.assertEqual(by_id["source_id"], "src-003")
        self.assertEqual(by_path["kind"], "paper")
        self.assertEqual(by_path["source_id"], "src-003")
        self.assertEqual(by_path["request_overrides"]["language"], "en")

    def test_language_and_pass_do_not_change_concept_scope(self):
        resolved = resolve_intent("Study RAG in Vietnamese. Pass 1.", RAG_CATALOG)
        self.assertEqual(resolved["kind"], "concept")
        self.assertEqual(resolved["pass"], 1)
        self.assertEqual(resolved["pass_source"], "request")
        self.assertEqual(resolved["request_overrides"]["language"], "vi")

    def test_paper_only_alias_stays_paper(self):
        resolved = resolve_intent("Study RAPTOR. Pass 1.", RAG_CATALOG)
        self.assertEqual(resolved["kind"], "paper")
        self.assertEqual(resolved["source_id"], "src-004")
        self.assertEqual(resolved["pass"], 1)
        self.assertEqual(resolved["pass_source"], "request")

    def test_missing_source_is_not_replaced(self):
        resolved = resolve_intent("Study src-999.", RAG_CATALOG)
        self.assertEqual(resolved["kind"], "paper")
        self.assertEqual(resolved["target_status"], "missing")
        self.assertIsNone(resolved["title"])
        self.assertIn("No substitute", resolved["scope_declaration"])

    def test_paper_first_profile_does_not_override_concept_word(self):
        resolved = resolve_intent("Study the RAG concept.", RAG_CATALOG, learning_mode="paper-first")
        self.assertEqual(resolved["kind"], "concept")

    def test_paper_first_profile_used_when_both_match(self):
        resolved = resolve_intent("Study RAG.", RAG_CATALOG, learning_mode="paper-first")
        self.assertEqual(resolved["kind"], "paper")
        self.assertEqual(resolved["source_id"], "src-003")
        self.assertIn("concept also matches", resolved["scope_declaration"])

    def test_explicit_paper_word_selects_paper(self):
        resolved = resolve_intent("Study the RAG paper.", RAG_CATALOG)
        self.assertEqual(resolved["kind"], "paper")
        self.assertEqual(resolved["source_id"], "src-003")

    def test_controls(self):
        self.assertEqual(resolve_intent("Continue.")["kind"], "continuation")
        self.assertEqual(resolve_intent("Continue. Pass 2.")["pass"], 2)
        self.assertEqual(resolve_intent("I don't understand.")["kind"], "adapt")
        self.assertEqual(resolve_intent("Quiz me.")["kind"], "assess")
        saved = resolve_intent("Save today's study notes.")
        reviewed = resolve_intent("Save today's study notes for review.")
        self.assertEqual(saved["kind"], "save")
        self.assertEqual(reviewed["kind"], "save")

    def test_quiz_count_and_language_are_request_overrides(self):
        resolved = resolve_intent("Quiz me with 3 questions in English.")
        self.assertEqual(resolved["kind"], "assess")
        self.assertEqual(resolved["request_overrides"]["assessment_questions"], 3)
        self.assertEqual(resolved["request_overrides"]["language"], "en")

    def test_unrelated_text_is_not_study(self):
        self.assertEqual(resolve_intent("Hello there.")["kind"], "not_study")

    def test_session_preface_still_resolves_the_study_clause(self):
        catalog = load_vault_catalog(DEMO)
        resolved = resolve_intent("For this session, explain in English. Study tide clock.", catalog)
        self.assertEqual(resolved["kind"], "concept")
        self.assertEqual(resolved["concept_id"], "concept-tide-clock")
        self.assertEqual(resolved["request_overrides"]["language"], "en")
        self.assertFalse(
            is_durable_preference_request("For this session, explain in English. Study tide clock.")
        )

    def test_ambiguous_concepts_ask(self):
        catalog = {
            "concepts": [
                {"id": "concept-a", "title": "Memory", "aliases": ["memory"]},
                {"id": "concept-b", "title": "Agent memory", "aliases": ["memory"]},
            ],
            "sources": [],
        }
        resolved = resolve_intent("Study memory.", catalog)
        self.assertEqual(resolved["kind"], "clarification")
        self.assertEqual(resolved["reason"], "ambiguous-match")

    def test_no_match_asks(self):
        resolved = resolve_intent("Study glasswort.", load_vault_catalog(DEMO))
        self.assertEqual(resolved["kind"], "clarification")
        self.assertEqual(resolved["reason"], "no-catalog-match")

    def test_demo_vault_catalog(self):
        catalog = load_vault_catalog(DEMO)
        concept = resolve_intent("Study tide clock.", catalog)
        paper = resolve_intent("Study src-003.", catalog)
        titled = resolve_intent("Study Lab slip: glasswort mucus.", catalog)
        self.assertEqual(concept["kind"], "concept")
        self.assertEqual(concept["concept_id"], "concept-tide-clock")
        self.assertEqual(paper["kind"], "paper")
        self.assertEqual(paper["title"], "Lab slip: glasswort mucus")
        self.assertEqual(titled["kind"], "paper")
        self.assertEqual(titled["source_id"], "src-003")

    def test_private_vault_short_names_when_present(self):
        vault = ROOT.parent / "personal-research-wiki"
        if not (vault / "wiki" / "sources").exists():
            self.skipTest("private vault is not on this machine")
        catalog = load_vault_catalog(vault)
        concept = resolve_intent("Study RAG.", catalog)
        paper = resolve_intent("Study src-003.", catalog)
        named = resolve_intent("Study RAPTOR. Pass 1.", catalog)
        self.assertEqual(concept["kind"], "concept")
        self.assertEqual(concept["pass_source"], "default")
        self.assertIn("source also matches", concept["scope_declaration"])
        self.assertEqual(paper["kind"], "paper")
        self.assertEqual(paper["source_id"], "src-003")
        self.assertEqual(named["kind"], "paper")
        self.assertEqual(named["source_id"], "src-004")


class ConfigTests(unittest.TestCase):
    def test_missing_profile_uses_defaults(self):
        resolved = resolve_config()
        self.assertEqual(resolved["config"], DEFAULTS)
        self.assertTrue(all(origin == "default" for origin in resolved["origin"].values()))
        self.assertEqual(resolved["warnings"], [])

    def test_precedence(self):
        resolved = resolve_config(
            request={"language": "en", "assessment_questions": 1},
            session={"language": "vi", "verbosity": "brief"},
            profile={"language": "vi", "verbosity": "detailed", "examples": "practical-engineering"},
        )
        self.assertEqual(resolved["config"]["language"], "en")
        self.assertEqual(resolved["origin"]["language"], "request")
        self.assertEqual(resolved["config"]["verbosity"], "brief")
        self.assertEqual(resolved["origin"]["verbosity"], "session")
        self.assertEqual(resolved["config"]["examples"], "practical-engineering")
        self.assertEqual(resolved["origin"]["examples"], "profile")
        self.assertEqual(resolved["config"]["diagrams"], DEFAULTS["diagrams"])
        self.assertEqual(resolved["origin"]["diagrams"], "default")
        self.assertEqual(resolved["config"]["assessment_questions"], 1)

    def test_invalid_values_fall_back_without_dropping_valid_keys(self):
        resolved = resolve_config(
            profile={
                "language": "vietnamese",
                "verbosity": "loud",
                "assessment_questions": True,
                "engineering_bridge": "yes",
                "examples": "practical-engineering",
                "favorite_color": "blue",
                "evidence_integrity": "optional",
            }
        )
        self.assertEqual(resolved["config"]["language"], "match-request")
        self.assertEqual(resolved["config"]["verbosity"], "moderate")
        self.assertEqual(resolved["config"]["assessment_questions"], 2)
        self.assertEqual(resolved["config"]["engineering_bridge"], "when-relevant")
        self.assertEqual(resolved["config"]["examples"], "practical-engineering")
        self.assertNotIn("evidence_integrity", resolved["config"])
        self.assertTrue(any(item.startswith("profile.language:") for item in resolved["warnings"]))
        self.assertTrue(any("favorite_color" in item for item in resolved["warnings"]))
        self.assertTrue(any("locked" in item for item in resolved["warnings"]))

    def test_numeric_string_question_count(self):
        resolved = resolve_config(profile={"assessment_questions": "2"})
        self.assertEqual(resolved["config"]["assessment_questions"], 2)
        self.assertEqual(resolved["warnings"], [])

    def test_absent_file(self):
        loaded = load_learner_profile(ROOT / "templates" / "missing-learner-profile.md")
        self.assertTrue(loaded["missing"])
        self.assertEqual(loaded["values"], {})

    def test_template_file_is_valid_defaults(self):
        loaded = load_learner_profile(TEMPLATE)
        self.assertFalse(loaded["missing"])
        self.assertIsNone(loaded["error"])
        resolved = resolve_config(profile=loaded["values"])
        self.assertEqual(resolved["warnings"], [])
        self.assertEqual(resolved["config"]["language"], "match-request")
        self.assertEqual(resolved["config"]["engineering_bridge"], "when-relevant")
        self.assertEqual(resolved["config"]["examples"], "concrete")


class PreferenceTests(unittest.TestCase):
    def test_session_language_is_not_durable(self):
        self.assertFalse(is_durable_preference_request("For this session, explain in English."))
        self.assertFalse(is_durable_preference_request("Study RAG."))
        self.assertFalse(is_durable_preference_request("Quiz me."))
        self.assertFalse(is_durable_preference_request("I don't understand."))

    def test_explicit_profile_request_is_durable(self):
        self.assertTrue(is_durable_preference_request("Update my learner profile: verbosity brief."))
        self.assertTrue(is_durable_preference_request("Remember that I want diagrams often."))

    def test_session_scope_blocks_durable_phrase(self):
        self.assertFalse(
            is_durable_preference_request("For this session, remember that I want diagrams often.")
        )


class AssessmentTests(unittest.TestCase):
    def test_untaught_prerequisite_is_deferred(self):
        gated = gate_questions(
            [
                {"id": "q1", "requires": ["bell-marks-turn"]},
                {"id": "q2", "requires": ["handling-rule"]},
            ],
            taught={"bell-marks-turn"},
        )
        self.assertEqual([item["id"] for item in gated["ready"]], ["q1"])
        self.assertEqual(gated["deferred"][0]["id"], "q2")
        self.assertEqual(gated["deferred"][0]["missing"], ["handling-rule"])

    def test_exploratory_is_separate(self):
        gated = gate_questions(
            [{"id": "explore", "requires": ["not-taught"], "exploratory": True}],
            taught=set(),
        )
        self.assertEqual(gated["ready"], [])
        self.assertEqual(gated["deferred"], [])
        self.assertEqual(gated["exploratory"][0]["id"], "explore")

    def test_missing_requirement_list_is_deferred(self):
        gated = gate_questions([{"id": "bare", "requires": []}], taught={"bell-marks-turn"})
        self.assertEqual(gated["deferred"][0]["missing"], ["unspecified"])

    def test_established_background_can_satisfy_a_prerequisite(self):
        gated = gate_questions(
            [{"id": "api", "requires": ["http-api"]}],
            taught=set(),
            established={"http-api"},
        )
        self.assertEqual([item["id"] for item in gated["ready"]], ["api"])

    def test_delivery_does_not_record_mastery(self):
        gated = gate_questions([{"id": "q1", "requires": ["idea"]}], taught={"idea"})
        self.assertNotIn("mastery", gated)


class StudyNoteTests(unittest.TestCase):
    def test_template_keeps_required_contract_and_optional_sections(self):
        text = NOTE.read_text(encoding="utf-8")
        contract = study_note_contract(text)
        self.assertTrue(contract["ok"], contract)
        self.assertIn("Corrected misconceptions", contract["optional_present"])
        self.assertIn("Engineering insights", contract["optional_present"])
        for heading in OPTIONAL_HEADINGS:
            if heading in ("Corrected misconceptions", "Engineering insights"):
                self.assertIn(heading, text)

    def test_older_note_without_new_sections_remains_valid(self):
        older = """---
type: study-note
topic: "Tide clock"
language: en
pass: 1
date: 2026-12-16
review_status: reviewed
sources:
  - id: src-002
    raw: raw/notes/coop-charter.md
    version: unknown
    origin: local
    locators: ["src-002#Tide clock"]
---

# Study topic

## Problem and prerequisites

## Core idea and author claims

## AI tutor explanation

## My understanding

## Open questions and limitations
"""
        contract = study_note_contract(older)
        self.assertTrue(contract["ok"], contract)
        self.assertNotIn("Corrected misconceptions", contract["optional_present"])


class PrivacyTests(unittest.TestCase):
    def test_shared_tree_has_only_the_generic_template(self):
        self.assertEqual(shared_profile_files(ROOT), ["templates/learner-profile.md"])

    def test_private_profile_is_isolated_when_present(self):
        if not PRIVATE_PROFILE.exists():
            self.skipTest("private profile is not on this machine")
        loaded = load_learner_profile(PRIVATE_PROFILE)
        self.assertFalse(loaded["missing"])
        self.assertIsNone(loaded["error"])
        resolved = resolve_config(profile=loaded["values"])
        self.assertFalse(any(item.startswith("profile.") and "unsupported" in item for item in resolved["warnings"]))
        leaks = profile_body_leaks(ROOT, PRIVATE_PROFILE)
        self.assertEqual(leaks, [])


if __name__ == "__main__":
    unittest.main()
