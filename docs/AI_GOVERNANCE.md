# AI governance

The current `/api/ai` endpoints use deterministic, explainable role-to-skill mappings. They are recommendation utilities, not external LLM agents or placement predictions.

- Recommendations are advisory and include their limitations.
- Skill status becomes `Verified` only after a same-college T&P officer records a decision and reason.
- Recruiter matching uses verified skills and published academic eligibility criteria.
- Candidate decisions remain subject to an authorised human workflow.
- No protected characteristics are included in matching inputs.

External model providers, autonomous agents, fairness evaluation, model cards, prompt-injection defenses and systematic decision audits are not yet implemented. Do not treat demo matching as a validated hiring model.
