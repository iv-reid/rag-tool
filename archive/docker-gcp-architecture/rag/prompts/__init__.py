"""
RAG prompt templates for Agency OS.

Provides prompt templates for different use cases:
- Proposal drafting
- Status report generation
- FAQ answering
"""

from .base import PromptTemplate
from .proposal import ProposalDraftingTemplate
from .status_report import StatusReportTemplate
from .faq import FAQTemplate

__all__ = [
    "PromptTemplate",
    "ProposalDraftingTemplate",
    "StatusReportTemplate",
    "FAQTemplate",
]
