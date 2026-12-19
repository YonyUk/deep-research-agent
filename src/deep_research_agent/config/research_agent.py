from .base import AppBaseSettings


class ResearchAgentSettings(AppBaseSettings):
    research_agent_scraping_timeout: float = 3000.0


research_agent_settings = ResearchAgentSettings()
