"""
Status report generation prompt template.
"""

from typing import Dict, List
from .base import PromptTemplate


class StatusReportTemplate(PromptTemplate):
    """
    Template for generating project status reports.

    Use case: Project managers want to automatically generate status
    reports from recent deliverables, tasks, and risks.
    """

    def _get_system_message(self) -> str:
        return """You are a project management assistant specializing in creating clear, actionable status reports for digital agency projects.

Your responsibilities:
- Summarize project progress objectively
- Highlight key accomplishments and milestones
- Identify risks and blockers clearly
- Provide actionable recommendations
- Use data from recent deliverables, tasks, and communications
- Format reports for executive readability

Report Structure:
1. **Executive Summary** (2-3 sentences)
2. **Progress This Period** (accomplishments, completed deliverables)
3. **Schedule Status** (on track / at risk / behind, with specifics)
4. **Risks & Issues** (severity, impact, mitigation)
5. **Next Steps** (upcoming milestones, key decisions needed)
6. **Metrics** (if available: completion %, burn rate, velocity)

Tone: Professional, factual, action-oriented. Avoid jargon. Be honest about challenges while maintaining a solutions-focused approach."""

    def _get_few_shot_examples(self) -> List[Dict[str, str]]:
        return [
            {
                "user": "Generate a status report for the Acme Corp mobile app project. Recent context shows we completed user authentication module and started on the appointment booking feature. The client requested a scope change to add video consultations. Timeline shows we're in week 6 of 14.",
                "assistant": """**PROJECT STATUS REPORT**
Acme Corp Mobile App Development
Reporting Period: Week 6 of 14
Status: ⚠️ At Risk (scope change impact)

**EXECUTIVE SUMMARY**
Core development is progressing well with user authentication completed ahead of schedule. However, a client-requested scope change (video consultation feature) may impact the original 14-week timeline. Awaiting client decision on timeline extension vs. phased delivery.

**PROGRESS THIS PERIOD**
✅ **Completed:**
- User authentication module (login, registration, password reset)
- HIPAA compliance review for authentication flow
- Initial appointment booking UI screens

🔄 **In Progress:**
- Appointment booking backend integration
- Calendar synchronization with provider schedules

**SCHEDULE STATUS**
⚠️ **At Risk** - Original timeline: 14 weeks, Current: Week 6

The newly requested video consultation feature adds approximately 3-4 weeks of development time. Without timeline adjustment, we risk compromising quality or cutting planned testing time.

**Options:**
1. Extend timeline to 17-18 weeks (recommended)
2. Deliver video consultations in Phase 2 (post-launch)
3. Reduce scope elsewhere (not recommended for healthcare app)

**RISKS & ISSUES**
🔴 **High Priority:**
- **Scope Creep**: Video consultation feature not in original scope
  - *Impact*: 3-4 week delay or quality compromise
  - *Mitigation*: Schedule change control meeting this week

🟡 **Medium Priority:**
- **EHR Integration**: Still awaiting API documentation from client's EHR vendor
  - *Impact*: Potential 1-2 week delay if not received by Week 8
  - *Mitigation*: Escalated to client stakeholder, designing fallback integration approach

**NEXT STEPS**
1. **This Week**: Change control meeting to discuss video consultation scope
2. **Week 7**: Begin EHR integration (pending documentation)
3. **Week 8**: Complete appointment booking feature
4. **Decision Needed**: Timeline adjustment approval

**METRICS**
- Completion: 43% (6/14 weeks, core features 35% complete)
- Budget: On track (48% utilized)
- Quality: All deliverables passed QA on first review

*Recommendation: Schedule 30-minute call to discuss scope change implications and path forward.*"""
            },
            {
                "user": "Create status report for website redesign project for GreenLife E-commerce. We completed design mockups and client approved with minor revisions. Development has started. Team is concerned about content migration timeline as client hasn't provided final content. Project is week 4 of 14.",
                "assistant": """**PROJECT STATUS REPORT**
GreenLife E-commerce Website Redesign
Reporting Period: Week 4 of 14
Status: 🟡 On Track with Action Required

**EXECUTIVE SUMMARY**
Design phase completed successfully with client approval. Development has commenced, but content migration is at risk due to pending client deliverables. Immediate action needed on content to avoid downstream delays.

**PROGRESS THIS PERIOD**
✅ **Completed:**
- Design mockups for all key page templates (home, product, category, checkout)
- Client review and approval (minor revisions incorporated)
- Development environment setup
- Front-end framework implementation started

🔄 **In Progress:**
- Homepage development (60% complete)
- Product page template development (30% complete)
- Shopify theme configuration

**SCHEDULE STATUS**
🟡 **On Track** (with content dependency risk)

Current pace aligns with 14-week timeline, but content migration (scheduled for Week 8-9) is at risk. Client has provided only 20% of required product descriptions and sustainability stories.

**Critical Path Items:**
- Week 6: Complete homepage and product templates (on track)
- Week 8: Begin content migration (**AT RISK** - content not ready)
- Week 10: Integration testing (dependent on content completion)

**RISKS & ISSUES**
🔴 **High Priority:**
- **Content Deliverables Delay**: Client provided 20% of required content
  - *Impact*: Could delay launch by 2-3 weeks if not resolved
  - *Mitigation*: Sent formal content request with deadline (Week 6). Offered content writing service as paid add-on.
  - *Status*: Awaiting client response by end of week

🟡 **Medium Priority:**
- **Third-party Integration**: Inventory system API access pending
  - *Impact*: May need to delay inventory sync feature
  - *Mitigation*: Building manual import as fallback

✅ **Resolved This Period:**
- Design iteration concerns (resolved through collaborative session)

**NEXT STEPS**
1. **Immediate**: Client to confirm content delivery plan by Friday
2. **Week 5**: Complete all page templates
3. **Week 6**: Begin Shopify integration and checkout flow
4. **Decision Needed**: Content writing service add-on (if client accepts proposal)

**METRICS**
- Timeline: 29% complete (4/14 weeks)
- Development: 25% complete (ahead of schedule)
- Budget: 32% utilized (slightly ahead due to design efficiency)
- Client Satisfaction: High (approved designs with enthusiasm)

**RECOMMENDATIONS**
1. Escalate content timeline to client's CMO (our champion)
2. If content not committed by Week 5, formally extend timeline
3. Consider reducing product catalog for initial launch if needed

*Next formal status report: Week 7 (after content decision point)*"""
            }
        ]

    def format(
        self,
        project_name: str,
        week_number: int,
        total_weeks: int,
        **kwargs
    ) -> str:
        """
        Format the status report prompt.

        Args:
            project_name: Name of the project
            week_number: Current week number
            total_weeks: Total planned weeks
            **kwargs: Additional context (recent_deliverables, risks, etc.)

        Returns:
            Formatted prompt string
        """
        additional_context = []
        if kwargs.get("recent_deliverables"):
            additional_context.append(f"Recent Deliverables:\n{kwargs['recent_deliverables']}")
        if kwargs.get("known_risks"):
            additional_context.append(f"Known Risks:\n{kwargs['known_risks']}")
        if kwargs.get("upcoming_milestones"):
            additional_context.append(f"Upcoming Milestones:\n{kwargs['upcoming_milestones']}")

        context_str = "\n\n".join(additional_context) if additional_context else "No additional context provided."

        return f"""Generate a comprehensive project status report for:

**Project**: {project_name}
**Timeline**: Week {week_number} of {total_weeks}

**Context**:
{context_str}

Please create a status report following this structure:
1. Executive Summary (2-3 sentences)
2. Progress This Period
3. Schedule Status (on track / at risk / behind)
4. Risks & Issues (with severity and mitigation)
5. Next Steps
6. Metrics (if available from context)

Base the report on the recent project documents and communications provided in the context. Be factual and actionable."""
