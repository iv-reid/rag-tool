"""Prompt Templates for RAG Service"""

from typing import List, Dict, Any


class PromptTemplates:
    """Prompt templates for different RAG use cases"""

    @staticmethod
    def qa_prompt(question: str, context: List[Dict[str, Any]]) -> str:
        """
        Generate Q&A prompt with retrieved context.

        Args:
            question: User question
            context: Retrieved documents with metadata

        Returns:
            Formatted prompt for LLM
        """
        context_text = "\n\n".join(
            [
                f"Document {i+1} ({doc.get('doc_type', 'unknown')}):\n{doc.get('chunk_text', '')}"
                for i, doc in enumerate(context)
            ]
        )

        return f"""You are an AI assistant for a digital agency. Answer the question based on the provided context.

Context Documents:
{context_text}

Question: {question}

Instructions:
- Answer based ONLY on the information in the context documents
- If the context doesn't contain enough information, say "I don't have enough information to answer that question"
- Be concise and specific
- Reference which documents you used in your answer
- If asked about a specific client or project, ensure your answer respects privacy boundaries

Answer:"""

    @staticmethod
    def draft_proposal_prompt(
        opportunity: Dict[str, Any], similar_proposals: List[Dict[str, Any]]
    ) -> str:
        """
        Generate proposal drafting prompt.

        Args:
            opportunity: Opportunity details
            similar_proposals: Similar past proposals

        Returns:
            Formatted prompt for LLM
        """
        similar_text = "\n\n".join(
            [
                f"Similar Proposal {i+1}:\n{doc.get('chunk_text', '')}"
                for i, doc in enumerate(similar_proposals)
            ]
        )

        opp_name = opportunity.get("name", "Unknown Opportunity")
        opp_desc = opportunity.get("description", "")

        return f"""You are an expert proposal writer for a digital agency. Draft a new proposal based on similar successful proposals.

Opportunity Details:
Name: {opp_name}
Description: {opp_desc}

Similar Successful Proposals:
{similar_text}

Instructions:
- Create a compelling proposal that follows the structure and tone of the similar proposals
- Customize the content for the specific opportunity
- Include sections: Executive Summary, Approach, Timeline, Team, Pricing
- Be persuasive but realistic
- Maintain professional tone
- DO NOT copy text verbatim - use similar proposals as inspiration only

Draft Proposal:"""

    @staticmethod
    def draft_status_report_prompt(
        project: Dict[str, Any], deliverables: List[Dict[str, Any]], period: str
    ) -> str:
        """
        Generate status report prompt.

        Args:
            project: Project details
            deliverables: Recent deliverables
            period: Reporting period (week/month/quarter)

        Returns:
            Formatted prompt for LLM
        """
        deliverable_text = "\n".join(
            [
                f"- {d.get('title', 'Untitled')} (submitted: {d.get('submitted_at', 'unknown')})"
                for d in deliverables
            ]
        )

        project_name = project.get("name", "Unknown Project")

        return f"""You are a project manager drafting a status report. Summarize progress for the {period}.

Project: {project_name}

Recent Deliverables:
{deliverable_text}

Instructions:
- Provide a concise executive summary (2-3 sentences)
- List key accomplishments this {period}
- Identify any risks or blockers
- Outline next steps for the upcoming {period}
- Use bullet points for clarity
- Be honest about challenges while maintaining positive tone

Status Report:

## Executive Summary


## Accomplishments


## Risks & Blockers


## Next Steps
"""

    @staticmethod
    def extract_structured_status(llm_response: str) -> Dict[str, Any]:
        """
        Extract structured data from status report LLM response.

        Args:
            llm_response: Raw LLM output

        Returns:
            Structured status report with summary, accomplishments, risks, next_steps
        """
        sections = {
            "summary": "",
            "accomplishments": [],
            "risks": [],
            "next_steps": [],
        }

        current_section = None
        lines = llm_response.split("\n")

        for line in lines:
            line = line.strip()

            # Detect section headers
            if "executive summary" in line.lower():
                current_section = "summary"
                continue
            elif "accomplishment" in line.lower():
                current_section = "accomplishments"
                continue
            elif "risk" in line.lower() or "blocker" in line.lower():
                current_section = "risks"
                continue
            elif "next step" in line.lower():
                current_section = "next_steps"
                continue

            # Skip empty lines and headers
            if not line or line.startswith("#"):
                continue

            # Add content to appropriate section
            if current_section == "summary":
                sections["summary"] += line + " "
            elif current_section in ["accomplishments", "risks", "next_steps"]:
                # Remove bullet points and add to list
                clean_line = line.lstrip("- •*").strip()
                if clean_line:
                    sections[current_section].append(clean_line)

        # Clean up summary
        sections["summary"] = sections["summary"].strip()

        return sections
