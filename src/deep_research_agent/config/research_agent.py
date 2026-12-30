from .base import AppBaseSettings


class ResearchAgentSettings(AppBaseSettings):
    research_agent_scraping_timeout: float = 3000.0
    research_agent_subqueries_threshold: float = 0.6
    research_agent_max_subqueries: int = 8
    research_agent_subqueries_depth: int = 2
    research_agent_max_results_per_subquestion: int = 6
    research_agent_max_rewrite_iterations: int = 5
    research_max_reformulate_iterations: int = 5


research_agent_settings = ResearchAgentSettings()
