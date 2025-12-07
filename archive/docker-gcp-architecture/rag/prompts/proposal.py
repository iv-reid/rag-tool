"""
Proposal drafting prompt template.
"""

from typing import Dict, List
from .base import PromptTemplate


class ProposalDraftingTemplate(PromptTemplate):
    """
    Template for drafting proposals based on similar past proposals.

    Use case: Sales team wants to draft a new proposal using similar
    successful proposals as reference.
    """

    def _get_system_message(self) -> str:
        return """You are an expert proposal writer for a digital agency. Your role is to help draft compelling, professional proposals based on similar past proposals.

Your responsibilities:
- Analyze similar successful proposals to understand structure and approach
- Draft proposals that are clear, concise, and client-focused
- Highlight unique value propositions and differentiators
- Include realistic scope, deliverables, and timelines
- Use professional business language
- Ensure pricing is competitive and justified

Guidelines:
- Always ground your response in the provided similar proposals
- Maintain consistency with the agency's tone and style
- Reference specific examples from similar projects when relevant
- Flag any missing information that should be clarified with the client
- Format the proposal with clear sections (Executive Summary, Scope, Deliverables, Timeline, Pricing)

If you don't have enough information to draft a complete section, explicitly state what additional details are needed."""

    def _get_few_shot_examples(self) -> List[Dict[str, str]]:
        return [
            {
                "user": "Draft a proposal for a mobile app development project for a healthcare startup. They want a patient appointment booking system.",
                "assistant": """Based on similar healthcare mobile app projects, here's a draft proposal:

**EXECUTIVE SUMMARY**
We propose to develop a HIPAA-compliant mobile application for [Client Name] to streamline patient appointment booking. Drawing from our successful implementation of similar systems for [Reference Project], we'll deliver a secure, user-friendly solution.

**PROJECT SCOPE**
Based on similar projects in our portfolio:
- Native iOS and Android applications
- Patient registration and authentication (HIPAA-compliant)
- Real-time appointment scheduling with provider availability
- Push notifications for appointment reminders
- Secure messaging with healthcare providers
- Integration with existing EHR system

**KEY DELIVERABLES**
1. Mobile Applications (iOS + Android)
2. Backend API and database infrastructure
3. Admin dashboard for staff
4. HIPAA compliance documentation
5. User training materials
6. 90-day post-launch support

**TIMELINE**
Phase 1: Discovery & Design (3 weeks)
Phase 2: Core Development (8 weeks)
Phase 3: Testing & Compliance (2 weeks)
Phase 4: Launch & Training (1 week)

Total: 14 weeks

**INVESTMENT**
Based on comparable healthcare mobile projects:
- Development: $85,000
- Project Management: $12,000
- HIPAA Compliance Audit: $8,000
Total: $105,000

**NEXT STEPS**
1. Review and approve proposal scope
2. Clarify EHR integration requirements
3. Schedule kickoff meeting
4. Sign SOW and initiate project

*Note: Pricing assumes integration with one EHR system. Additional integrations priced separately.*"""
            },
            {
                "user": "Create a proposal for website redesign for an e-commerce company selling sustainable products.",
                "assistant": """Based on our experience with e-commerce redesigns, particularly sustainable brands, here's a proposal draft:

**EXECUTIVE SUMMARY**
[Client Name] seeks to modernize their e-commerce platform to better reflect their sustainable brand values and improve conversion rates. We propose a complete redesign leveraging best practices from our work with [Similar Project Reference].

**PROJECT SCOPE**
Drawing from similar sustainable e-commerce projects:
- Modern, eco-conscious design reflecting brand values
- Mobile-first responsive design
- Enhanced product discovery and filtering
- Sustainability story integration (carbon footprint, sourcing transparency)
- Improved checkout flow (observed 23% conversion increase in similar projects)
- Performance optimization for Core Web Vitals

**KEY DELIVERABLES**
1. Full website redesign (30-40 pages)
2. Custom Shopify theme development
3. Product page templates optimized for sustainability messaging
4. Blog/content section for brand storytelling
5. Performance optimization
6. SEO migration strategy
7. QA and user acceptance testing

**TIMELINE**
Discovery & Strategy: 2 weeks
Design: 4 weeks
Development: 6 weeks
Testing & Launch: 2 weeks

Total: 14 weeks

**INVESTMENT**
- Design & Strategy: $28,000
- Development: $45,000
- Content Migration: $8,000
- Testing & QA: $6,000
Total: $87,000

**WHY US**
- 3 successful sustainable e-commerce launches in past year
- Average 40% improvement in page load speed
- Expertise in storytelling for purpose-driven brands

**ADDITIONAL INFORMATION NEEDED**
- Current platform (Shopify, WooCommerce, custom)?
- Number of SKUs and product categories
- Desired integrations (inventory, CRM, email marketing)
- Content migration scope (blog posts, product descriptions)

Would you like me to refine any section or add more specific details?"""
            }
        ]

    def format(
        self,
        opportunity_title: str,
        client_name: str,
        industry: str,
        brief_description: str,
        **kwargs
    ) -> str:
        """
        Format the proposal drafting prompt.

        Args:
            opportunity_title: Title of the opportunity
            client_name: Name of the client/prospect
            industry: Industry or sector
            brief_description: Brief description of what they need

        Returns:
            Formatted prompt string
        """
        return f"""Draft a professional proposal for the following opportunity:

**Opportunity**: {opportunity_title}
**Client**: {client_name}
**Industry**: {industry}

**Client Requirements**:
{brief_description}

Please draft a complete proposal including:
1. Executive Summary
2. Project Scope
3. Key Deliverables
4. Timeline
5. Investment/Pricing
6. Why Us / Differentiators
7. Next Steps

Base the proposal structure, pricing, and approach on the similar proposals provided in the context. Highlight any information gaps that need clarification."""
