"""
Literature Gap Analysis Module.

This module identifies potential research gaps in a collection of
academic papers.

A research facet is considered a potential gap when:
1. Papers explicitly mention the facet in their limitations
   or future-work sections.
2. Relatively few papers report work addressing that facet.

The module supports:
- Predefined research facets and associated keywords.
- Topic-specific research gap identification.
- Semantic retrieval to identify relevant papers.
- Detection of open research problems.
- Identification of papers addressing each research facet.
- Ranking research gaps using a weighted scoring formula.
- Collection of supporting evidence sentences.

The analysis returns ranked research gaps along with the
paper IDs included in the analysis.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .index import VectorIndex
from .ingest import Chunk


# -------------------------------------------------------------------
# Predefined Research Facets
# -------------------------------------------------------------------

# Dictionary containing research areas that may represent
# potential gaps in the existing literature.
#
# Each dictionary key represents a research facet.
# Each value contains keywords associated with that facet.
#
# These keywords are used to identify relevant discussions
# within the text of academic papers.

FACETS: dict[str, list[str]] = {

    # Research involving retrieval across multiple languages,
    # including low-resource language scenarios.
    "multilingual and cross-lingual retrieval": [
        "multilingual",
        "cross-lingual",
        "languages",
        "low-resource"
    ],

    # Research related to computational efficiency, scalability,
    # latency, energy consumption, and memory requirements.
    "efficiency and scaling to large corpora": [
        "scale",
        "latency",
        "efficiency",
        "energy",
        "memory"
    ],

    # Research involving long-form answer generation and
    # information synthesis across multiple documents.
    "long-form and cross-document synthesis": [
        "long-form",
        "cross-document",
        "synthesis"
    ],

    # Research related to processing structured and
    # non-textual academic content.
    "tables, figures and mathematical notation": [
        "tables",
        "figures",
        "notation"
    ],

    # Research evaluating systems through real users,
    # researchers, or human annotators.
    "user studies with real researchers": [
        "user study",
        "perceive",
        "annotators"
    ],

    # Research involving adaptation of methods to domains
    # outside computer science.
    "domain adaptation beyond computer science": [
        "domain adaptation",
        "biomedical",
        "legal",
        "single domain"
    ],

    # Research examining whether citation contexts
    # support or criticize referenced work.
    "citation context (supportive vs critical)": [
        "citation context",
        "supportive or critical"
    ],

    # Research involving automatic calibration of
    # confidence thresholds and abstention decisions.
    "automatic calibration of abstention": [
        "calibrat",
        "thresholds"
    ],

    # Research involving updates to an existing index
    # when new academic papers become available.
    "incremental index updates": [
        "incremental",
        "new papers arrive"
    ],

    # Research involving adversarial queries and
    # unsupported claims.
    "adversarial and unsupported-claim prompts": [
        "adversarial"
    ],
}


# -------------------------------------------------------------------
# Section Identification Pattern
# -------------------------------------------------------------------

# Regular expression used to identify sections discussing
# research limitations or future work.
#
# re.I enables case-insensitive matching.
#
# Examples of matching section names:
# - Limitations
# - Future Work
# - Research Limitations
# - Future Research Directions

OPEN_SECTION = re.compile(r"limitation|future", re.I)


# -------------------------------------------------------------------
# Stop Words for Research Gap Queries
# -------------------------------------------------------------------

# Words that carry no topic-specific information in a gap question.
#
# These words are removed when extracting the actual research topic
# from a user's query.
#
# Example:
# Query: "What are the research gaps in multilingual retrieval?"
#
# After removing GAP_WORDS:
# Topic: "multilingual retrieval"

GAP_WORDS = {
    "gap", "gaps", "literature", "missing", "understudied",
    "open", "problems", "problem", "research", "unexplored",
    "areas", "area", "directions", "direction", "future",
    "work", "what", "are", "the", "in", "on", "of",
    "about", "is", "for", "and", "papers", "topic",
    "any", "exist", "exists", "there", "which", "show",
    "me", "find", "analyse", "analyze", "analysis",
    "still", "remain", "remains"
}


# -------------------------------------------------------------------
# Generic Corpus Terms
# -------------------------------------------------------------------

# Words too common in this corpus to identify a specific facet.
#
# These terms are excluded during direct facet matching
# because they are not sufficiently distinctive.

GENERIC = {
    "retrieval",
    "generation",
    "scholarly",
    "corpora",
    "corpus",
    "answer",
    "answers",
    "papers"
}


# -------------------------------------------------------------------
# Research Gap Data Structure
# -------------------------------------------------------------------

@dataclass
class Gap:
    """
    Represents a potential research gap identified in the literature.

    Attributes:
        facet (str):
            Name of the research area or facet being analysed.

        score (float):
            Numerical score representing the potential research gap.

            Formula:
                score = number_of_flagging_papers
                        - 0.75 * number_of_addressing_papers

            Higher scores indicate that more papers identify
            the facet as an open problem relative to the number
            of papers reporting work on it.

        flagged_by (list[str]):
            List of paper IDs that mention the facet in
            limitations or future-work sections.

        addressed_by (list[str]):
            List of paper IDs that mention the facet in
            sections other than limitations or future work.

        evidence (list[tuple[str, Chunk]]):
            Supporting evidence collected from papers.

            Each tuple contains:
                - A sentence mentioning the research facet.
                - The source Chunk object containing that sentence.
    """

    # Name of the research facet.
    facet: str

    # Calculated 
